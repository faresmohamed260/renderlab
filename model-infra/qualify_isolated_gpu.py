"""Opt-in isolated live GPU queue and abrupt process-loss qualification.

Uses the deployed image and real model files, but only local temporary state.
Never mounts inference/history state, uses production secrets, or calls production endpoints.
"""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import modal
from urllib.request import urlopen
if modal.is_local():
    from modal_app import lab_image, models, GPU, COMFY
else:
    # Deployment-side image assembly is not needed when executing the mounted code.
    lab_image=modal.Image.debian_slim(python_version="3.12")
    models=modal.Volume.from_name("renderlab-models",environment_name="main")
    GPU="A10G"
    COMFY="/opt/ComfyUI"

def wait_http(url,proc,timeout):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if proc.poll() is not None:raise RuntimeError("Child process exited")
        try:
            with urlopen(url,timeout=5) as r:
                if r.status==200:return
        except OSError:pass
        time.sleep(1)
    raise TimeoutError("Local service did not start")

app = modal.App("renderlab-isolated-reliability")

@app.function(image=lab_image,gpu=GPU,cpu=2,memory=16384,
              volumes={"/models":models},timeout=900,max_containers=1)
def qualify():
    import secrets
    from aiohttp import web,ClientSession,ClientTimeout
    from PIL import Image
    sys.path.insert(0,"/opt/renderlab")
    # No production state or auth. Only local loopback.
    root=Path("/opt/renderlab/registry")
    models.reload()
    for pack in ("birefnet","fibo-2"):
        from pack_runtime import load_pack,inspect_pack
        assert inspect_pack(load_pack("/opt/renderlab/packs",pack),"/models")["ready"]
    f=json.loads((root/"apps/fibo-generate/workflow.api.json").read_text())
    f["5"]["inputs"].update(prompt=json.dumps({"short_description":"A red cube on a white background."}),width=512,height=512)
    f["6"]["inputs"].update(steps=8,seed=14159)
    f["8"]["inputs"]["filename_prefix"]="queue-fibo"
    b=json.loads((root/"apps/birefnet-remove-background/workflow.api.json").read_text())
    b["1"]["inputs"]["image"]="source.png"
    b["6"]["inputs"]["filename_prefix"]="queue-birefnet"
    token=secrets.token_hex(24)
    os.environ["RENDERLAB_INFERENCE_TOKEN"]=token
    import gateway,submission_keys
    from scratch_lifecycle import ScratchBatch
    headers={"Authorization":"Bearer "+token}

    async def request(session,method,path,body=None,key=None):
        h=dict(headers)
        if key:h["Idempotency-Key"]=key
        async with session.request(method,"http://127.0.0.1:8000"+path,json=body,headers=h) as response:
            return response.status,await response.json()
    async def queue(session):
        async with session.get("http://127.0.0.1:8188/queue") as response:
            response.raise_for_status()
            return await response.json()
    async def prep(session,name):
        status,r=await request(session,"POST","/models/prepare",{"app":name,"models":name})
        assert status==200,r
        return r
    async def submit(session,graph,key):
        status,r=await request(session,"POST","/api/v2/jobs",{"workflow":graph},key)
        assert status==201,(status,r.get("error",{}).get("code"))
        return r["id"]
    async def terminal(session,jid):
        deadline=time.monotonic()+180
        while time.monotonic()<deadline:
            status,r=await request(session,"GET","/api/v2/jobs/"+jid)
            if status==200 and r["status"] in {"succeeded","failed","canceled"}:
                assert r["status"]=="succeeded",r["status"]
                assert r.get("started_at") and r.get("completed_at")
                return r
            await asyncio.sleep(1)
        raise TimeoutError("Isolated job did not finish")
    async def run_phase(state,crash=False):
        state.mkdir()
        claims=state/"claims";receipts=state/"receipts"
        claims.mkdir();receipts.mkdir()
        gateway.CLAIMS=submission_keys.CLAIMS=claims
        gateway.RECEIPTS=receipts
        batch=ScratchBatch(state,claims,receipts,lambda job:None)
        epoch=batch.ensure()
        batch.reconcile_interrupted("original-process",lambda:None)
        work=batch.path
        for name in ("input","output","user","proxy"): (work/name).mkdir()
        shutil.copyfile(root/"models/birefnet/tests/fixtures/source.png",work/"input/source.png")
        comfy=subprocess.Popen([sys.executable,COMFY+"/main.py","--listen","127.0.0.1","--port","8188",
            "--input-directory",str(work/"input"),"--output-directory",str(work/"output"),
            "--user-directory",str(work/"user"),"--disable-auto-launch"],cwd=COMFY)
        proxy=None;runner=None
        try:
            await asyncio.to_thread(wait_http,"http://127.0.0.1:8188/system_stats",comfy,180)
            proxy=subprocess.Popen(["comfy-api-proxy","--comfyui","http://127.0.0.1:8188","--port","8189",
                "--comfyui-base-dir",str(work),"--state-dir",str(work/"proxy")])
            await asyncio.to_thread(wait_http,"http://127.0.0.1:8189/api/v2/health",proxy,60)
            runner=web.AppRunner(gateway.make_app(lambda:None,lambda j:None,epoch))
            await runner.setup()
            await web.TCPSite(runner,"127.0.0.1",8000).start()
            async with ClientSession(timeout=ClientTimeout(total=80)) as session:
                await prep(session,"fibo-2")
                jid=await submit(session,f,"fibo")
                q=await queue(session)
                assert q.get("queue_running") or q.get("queue_pending"),"First job already finished"
                if crash:
                    # Abrupt local subprocess loss, NOT a Modal physical host failure.
                    comfy.kill()
                    await asyncio.to_thread(comfy.wait,15)
                    assert comfy.returncode != 0
                    assert not any((work/"output").rglob("*"))
                    # Actual accepted claim produced by gateway; no output or receipt.
                    assert gateway.read_receipt(jid) is None
                    # No more requests or local writer. Model the next worker's startup
                    # against the isolated directory, with exact production reconciliation.
                    await runner.cleanup();runner=None
                    proxy.terminate()
                    await asyncio.to_thread(proxy.wait,15);proxy=None
                    assert batch.reconcile_interrupted("replacement-process",lambda:None)=="interrupted_settled"
                    receipt=gateway.read_receipt(jid)
                    assert receipt["error"]["code"]=="worker_interrupted" and receipt["outputs"]==[]
                    assert batch.ready()==(False,"archive_unacknowledged")
                    print("PASS: abrupt ComfyUI process kill, exact accepted job recovered as interrupted; scratch retained without archive acknowledgment",jid,flush=True)
                    return
                busy=await prep(session,"birefnet")
                assert busy.get("skipped") and busy.get("reason")=="queue_busy" and busy["freed"] is False,busy
                jid2=await submit(session,b,"birefnet")
                assert jid!=jid2
                q=await queue(session)
                print("Live overlapping queue lengths",len(q.get("queue_running",[])),len(q.get("queue_pending",[])),flush=True)
                assert q.get("queue_running") and q.get("queue_pending"),"No live overlap observed"
                a,z=await asyncio.gather(terminal(session,jid),terminal(session,jid2))
                assert a["outputs"] and z["outputs"]
                from recovery_evidence import materialize_manifest
                for recovered_id,receipt,key in ((jid,a,"fibo"),(jid2,z,"birefnet")):
                    manifest=json.loads((state/"recovery"/(recovered_id+".json")).read_text())
                    claim=json.loads(submission_keys.claim_path(key).read_text())
                    dest=state/("restore-"+key);dest.mkdir()
                    recovered=materialize_manifest(manifest,receipt,claim,
                        lambda rel:iter([(work/"output"/rel).read_bytes()]),dest)
                    assert recovered["outputs"]
                    with Image.open(recovered["outputs"][0]["local_file"]) as im:
                        im.load();assert im.size==(512,512)
                print("PASS: live native output manifests verified against accepted claims and committed file hashes",flush=True)
                for prefix in ("queue-fibo","queue-birefnet"):
                    files=list((work/"output").glob(prefix+"*.png"));assert len(files)==1
                    with Image.open(files[0]) as result:
                        result.load()
                        assert result.size==(512,512)
                        if prefix=="queue-birefnet":
                            assert result.mode=="RGBA"
                            lo,hi=result.getchannel("A").getextrema();assert lo<128<hi
                idle=await prep(session,"birefnet")
                assert idle.get("freed") is True,idle
                assert not (await prep(session,"birefnet")).get("freed")
                print("PASS: real simultaneous queued FIBO and BiRefNet jobs; busy unload blocked, idle switch freed weights, same pack no unload",jid,jid2,flush=True)
        finally:
            if runner is not None:await runner.cleanup()
            for proc in (proxy,comfy):
                if proc is not None and proc.poll() is None:
                    proc.terminate()
                    try: await asyncio.to_thread(proc.wait,10)
                    except subprocess.TimeoutExpired:
                        proc.kill();await asyncio.to_thread(proc.wait)
    with tempfile.TemporaryDirectory(prefix="renderlab-isolated-") as tmp:
        asyncio.run(run_phase(Path(tmp)/"queue"))
        asyncio.run(run_phase(Path(tmp)/"crash",crash=True))
    print("QUALIFIED: isolated live queue and abrupt process loss; no production state touched",flush=True)

@app.local_entrypoint()
def main(execute:bool=False):
    if not execute:
        print("Dry run: two queued jobs and one intentionally interrupted isolated GPU job")
        return
    qualify.remote()
