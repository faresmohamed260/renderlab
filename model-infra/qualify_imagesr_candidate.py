"""Operator-only candidate gate. No production inference/state writes.
Stage explicitly to the existing model volume; isolate node inspection on CPU.
"""
import json,sys,tempfile,subprocess
from pathlib import Path
from urllib.request import urlopen
import modal
import time
COMFY="/opt/ComfyUI"
models=modal.Volume.from_name("renderlab-models",environment_name="main")
ROOT=Path(__file__).resolve().parent.parent
CANDIDATE=ROOT/"workflow-registry/candidates/kandinsky-imagesr-2"
app=modal.App("renderlab-imagesr-candidate")
if modal.is_local():
    from modal_app import base_image,install_custom_nodes,pack_image
    candidate_pack=pack_image.add_local_dir(str(CANDIDATE/"packs"),"/candidate-packs")
    candidate_runtime=install_custom_nodes(base_image,CANDIDATE/"packs")
else:
    candidate_pack=candidate_runtime=modal.Image.debian_slim(python_version="3.12")

def wait_http(url,proc,timeout=600):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if proc.poll() is not None:raise RuntimeError("ComfyUI exited")
        try:
            with urlopen(url,timeout=5) as r:
                if r.status==200:return
        except OSError:pass
        time.sleep(1)
    raise TimeoutError("ComfyUI startup timeout")
@app.function(image=candidate_pack,volumes={"/models":models},cpu=2,memory=4096,timeout=7200)
def stage():
    sys.path.insert(0,"/opt/renderlab")
    from pack_runtime import load_pack,ensure_models,checksum,model_spec
    from download_tracking import PackJournal
    from pack_runtime import inspect_pack
    models.reload()
    p=load_pack("/candidate-packs","kandinsky-imagesr-2")
    journal=PackJournal("/models",p["pack"],models.commit)
    state=journal.start(inspect_pack(p,"/models"))
    result=ensure_models(p,"/models",None,models.commit,lambda *args:journal.event(state,*args))
    journal.finish(state)
    assert not result["failed"] and result["inventory"]["ready"],result
    for m in p["models"]:
        folder,name=model_spec(m)
        assert checksum(Path("/models")/folder/name)==m["sha256"]
    return {"verified":True,"files":len(p["models"]),"bytes":sum(round(m["gb"]*1e9) for m in p["models"])}
@app.function(image=candidate_runtime,cpu=4,memory=8192,timeout=1200)
def nodes():
    import importlib.metadata as md
    with tempfile.TemporaryDirectory() as scratch:
        for name in ("input","output","user"):Path(scratch,name).mkdir()
        proc=subprocess.Popen([sys.executable,f"{COMFY}/main.py","--cpu","--listen","127.0.0.1","--port","8188","--disable-auto-launch","--input-directory",scratch+"/input","--output-directory",scratch+"/output","--user-directory",scratch+"/user"],cwd=COMFY)
        try:
            wait_http("http://127.0.0.1:8188/object_info",proc)
            with urlopen("http://127.0.0.1:8188/object_info",timeout=60) as r:info=json.load(r)
            for key in ("LoadKandinskyImageSR","KandinskyImageSRUpscale","LoadImage","SaveImage","RemoveBackground"):
                assert key in info,key
            return {"versions":{p:md.version(p) for p in ("torch","torchvision","torchaudio","diffusers","transformers","huggingface-hub","safetensors","accelerate","kandinsky-image-sr")},"objectInfo":info}
        finally:
            proc.terminate()
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
@app.local_entrypoint()
def main(case:str="nodes",execute:bool=False,output:str=""):
    if not execute:print("Dry run only");return
    r=stage.remote() if case=="stage" else nodes.remote()
    if output:Path(output).write_text(json.dumps(r,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in r.items() if k!="objectInfo"}),flush=True)