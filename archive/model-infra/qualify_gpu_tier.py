"""Run the exact shared qualification on another real Modal accelerator."""
import sys,uuid,json
from pathlib import Path
import modal
app=modal.App("renderlab-gpu-tier-qualification")
if modal.is_local():
    from modal_app import lab_image,models,lab_volume
else:
    lab_image=modal.Image.debian_slim(python_version="3.12")
    models=modal.Volume.from_name("renderlab-models",environment_name="main")
    lab_volume=modal.Volume.from_name("renderlab-lab",environment_name="main")

def run(run_id,only):
    sys.path.insert(0,"/opt/renderlab/lab")
    from qualification import run_qualification
    return run_qualification(run_id,only,models,lab_volume)

@app.function(image=lab_image,gpu="L40S",cpu=2,memory=16384,volumes={"/models":models,"/lab":lab_volume},timeout=600,max_containers=1)
def qualify_l40s(run_id,only):
    return run(run_id,only)

@app.local_entrypoint()
def main(execute:bool=False):
    if not execute:
        print("Dry run: L40S, FIBO four-reference and BiRefNet synthetic cases; no production state")
        return
    rid="qualification-"+uuid.uuid4().hex
    print("RUN_ID="+rid,flush=True)
    rows=qualify_l40s.remote(rid,["fibo-four-references","birefnet-background-removal"])
    for row in rows:
        print(json.dumps({k:row.get(k) for k in ("id","status","seconds","peak_vram_gb","error")}),flush=True)
    assert rows and all(r["status"]=="ok" for r in rows)
