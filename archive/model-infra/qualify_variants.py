"""Opt-in controlled BF16/INT8 comparison on real Modal GPUs."""
import json,sys,uuid
import modal
app=modal.App("renderlab-full-lite-qualification")
if modal.is_local():
    from modal_app import lab_image,models,lab_volume
else:
    lab_image=modal.Image.debian_slim(python_version="3.12")
    models=modal.Volume.from_name("renderlab-models",environment_name="main")
    lab_volume=modal.Volume.from_name("renderlab-lab",environment_name="main")

def run(rid,ids):
    sys.path.insert(0,"/opt/renderlab/lab")
    from qualification import run_qualification
    rows=run_qualification(rid,ids,models,lab_volume)
    for row in rows:
        full=row["variant"]=="full"
        expect=["fibo2_edit_turbo_bf16.safetensors","qwen3vl_4b_bf16.safetensors"] if full else ["fibo2_edit_turbo_int8_convrot.safetensors","qwen3vl_4b_int8_convrot.safetensors"]
        if row["status"]=="ok":
            assert set(expect+["flux2-vae.safetensors"])==set(row["bound_weights"]),row["bound_weights"]
        print(json.dumps({k:row.get(k) for k in ("id","variant","status","seconds","peak_vram_gb","peak_ram_gb","offloaded","bound_weights","error")}),flush=True)
    return rows

@app.function(image=lab_image,gpu="L40S",cpu=2,memory=32768,volumes={"/models":models,"/lab":lab_volume},timeout=900,max_containers=1)
def l40s(rid,ids):return run(rid,ids)

@app.function(image=lab_image,gpu="A10G",cpu=2,memory=16384,volumes={"/models":models,"/lab":lab_volume},timeout=900,max_containers=1)
def a10g(rid,ids):return run(rid,ids)

@app.local_entrypoint()
def main(execute:bool=False,tier:str="a10g"):
    if not execute:
        print("Dry run: same prompt/seed/input, BF16 vs INT8; real GPU, no production state")
        return
    if tier not in ("a10g","l40s"):raise ValueError("Unknown GPU tier")
    rid="qualification-"+uuid.uuid4().hex
    print("RUN_ID="+rid,flush=True)
    ids=["fibo-generation","fibo-generation-bf16","fibo-single-reference","fibo-single-reference-bf16"]
    rows=(a10g if tier=="a10g" else l40s).remote(rid,ids)
    assert len(rows)==4 and all(r["status"]=="ok" for r in rows)
