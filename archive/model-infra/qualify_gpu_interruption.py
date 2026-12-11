"""One synthetic managed FIBO job, explicitly interrupt its dedicated GPU container.

Modal container stop sends SIGINT and can reassign native inputs. This is an
actual cloud-worker interruption test, not a claim of host power-loss coverage.
No retry with a new action key, no raw media deletion or service-wide stop.
"""
import argparse
import base64
import hashlib
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path
import modal
from preparation_contract import prepare_model

def containers():
    return json.loads(subprocess.check_output(
        [sys.executable, "-m", "modal", "container", "list", "--json"], encoding="utf-8"))

def read(volume, path):
    try:
        return json.loads(b"".join(volume.read_file(path)))
    except FileNotFoundError:
        return None

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true", help="Authorize one paid synthetic job and stop only its GPU worker")
    if not parser.parse_args().execute:
        parser.print_help()
        return
    if containers():
        raise RuntimeError("Require all Modal containers idle")
    state = modal.Volume.from_name("renderlab-inference-state", environment_name="main")
    if read(state, "scratch-epoch.json") is not None:
        raise RuntimeError("Existing scratch epoch; do not interrupt an unrelated batch")
    owner = "synthetic-gpu-interruption-" + uuid.uuid4().hex
    key = uuid.uuid4().hex
    source = (Path(__file__).resolve().parent.parent / "workflow-registry/models/fibo-2/tests/fixtures/source.png").read_bytes()
    encoded = base64.b64encode(source).decode()
    prep = prepare_model("fibo-2", {"mode":"edit","images":[encoded],
        "vgl_json":{"edit_instruction":"Change the red rectangle to green."},"seed":42,"steps":8})
    request = {"action":"run","owner":owner,"key":key,"prepared":prep,
        "originals":[{"id":"source","kind":"image","name":"source.png","type":"image/png","data_base64":encoded}]}
    # Match the native history and gateway hashing contract exactly.
    action_key = hashlib.sha256(json.dumps([owner,key],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
    claim_name = hashlib.sha256(action_key.encode()).hexdigest()
    claim_path = "submission-keys/"+claim_name+".json"
    f = modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    call = f.spawn(request)
    print("Synthetic action:",owner,key,"call:",call.object_id,flush=True)
    deadline = time.monotonic()+300
    while time.monotonic()<deadline:
        claim = read(state, claim_path)
        if claim and claim.get("phase")=="accepted":
            break
        time.sleep(1)
    else:
        raise RuntimeError("No committed accepted claim; preserve test action")
    job = claim["job_id"]
    assert claim.get("scratch_epoch")
    # Preparation ran locally, so only the GPU class should run in this app.
    active = containers()
    inference = [c for c in active if c.get("App Name",c.get("app_name"))=="renderlab-inference"]
    if len(inference)!=1 or any(c.get("App Name",c.get("app_name")) not in {"renderlab-inference","renderlab-history"} for c in active):
        raise RuntimeError("Cannot isolate synthetic worker; no stop performed")
    if read(state,"receipts/"+job+".json"):
        raise RuntimeError("Job already terminal; no stop performed")
    for item in state.listdir("submission-keys"):
        name=item.path.rstrip("/").split("/")[-1]
        if name==claim_name+".json" or not name.endswith(".json"):
            continue
        other=read(state,"submission-keys/"+name)
        if other and other.get("scratch_epoch")==claim["scratch_epoch"] and other.get("phase")!="refused":
            raise RuntimeError("Unrelated claim shares scratch epoch; no stop performed")
    target = inference[0].get("Container ID",inference[0].get("container_id"))
    print("Accepted job:",job,"epoch:",claim["scratch_epoch"],"target:",target,flush=True)
    # Confirm it is still the only inference worker immediately before stopping.
    current=[c.get("Container ID",c.get("container_id")) for c in containers() if c.get("App Name",c.get("app_name"))=="renderlab-inference"]
    if current!=[target] or read(state,"receipts/"+job+".json"):
        raise RuntimeError("Target changed or completed; no stop performed")
    subprocess.run([sys.executable,"-m","modal","container","stop","--yes",target],check=True)
    print("Cloud worker stop requested",flush=True)
    result=call.get(timeout=300)
    print("History returned:",result["id"],result["status"],"job:",result.get("job"),flush=True)
    run=result["id"]
    assert result.get("job")==job
    assert read(state,claim_path)==claim
    assert base64.b64decode(f.remote({"action":"file","owner":owner,"id":run,"file":"input-source.png"})["data_base64"])==source
    assert f.remote({"action":"get","owner":"unrelated-synthetic-owner","id":run}) is None
    assert f.remote(request)["id"]==run
    print("PASS: original bytes, ownership, same claim and duplicate action identity",flush=True)
    recovered=f.remote({"action":"recover","owner":owner,"key":key})
    assert recovered.get("job")==job and recovered["id"]==run
    print("Recovery status:",recovered["status"],flush=True)
    if recovered["status"]=="succeeded":
        for output in recovered["outputs"]:
            data=base64.b64decode(f.remote({"action":"file","owner":owner,"id":run,"file":output["file"]})["data_base64"])
            assert len(data)==output["size_bytes"] and hashlib.sha256(data).hexdigest()==output["sha256"]
        assert f.remote({"action":"delete","owner":owner,"id":run}) is True
        print("PASS: completed archive recovered and synthetic run deleted",flush=True)
    else:
        print("Retaining synthetic archive and scratch for explicit operator resolution; no regeneration",flush=True)
    print("RESULT:",json.dumps({"run":run,"job":job,"status":recovered["status"],"original_worker":target}),flush=True)

if __name__=="__main__":
    main()
