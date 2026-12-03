"""Opt-in stage and hash official Full/Lite weights without changing deployed services."""
import modal
from pathlib import Path
ROOT=Path(__file__).resolve().parent
app=modal.App("renderlab-variant-staging")
volume=modal.Volume.from_name("renderlab-models",environment_name="main")
image=(modal.Image.debian_slim(python_version="3.12")
       .pip_install("huggingface_hub[hf-xet]")
       .add_local_file(ROOT/"pack_runtime.py","/opt/renderlab/pack_runtime.py")
       .add_local_file(ROOT/"download_tracking.py","/opt/renderlab/download_tracking.py")
       .add_local_dir(ROOT.parent/"workflow-registry/packs","/opt/renderlab/packs"))
@app.function(image=image,volumes={"/models":volume},cpu=2,memory=4096,timeout=1200,max_containers=1)
def stage():
    import hashlib,sys
    sys.path.insert(0,"/opt/renderlab")
    from pack_runtime import load_pack,inspect_pack,ensure_models
    from download_tracking import PackJournal
    volume.reload()
    hashes={
        "fibo2_edit_turbo_bf16.safetensors":"028f6cf13af75840d7cc7346a5784fe55887c6b9299d173c8271161ba5ccf7d0",
        "qwen3vl_4b_bf16.safetensors":"36f3ff447ef59201722e8f9ce6020c9819fdcfba6aa2608c4e09b1c0ce114e34",
        "fibo2_edit_turbo_int8_convrot.safetensors":"1f6fa7c499191f405467123f655f11762661eaa5bd479d1da8f161398ef72c3b",
        "qwen3vl_4b_int8_convrot.safetensors":"32de113cbf8282b02cbff0794b637b9d6676da09314a1db5a30bcea9bf4ee01c",
        "flux2-vae.safetensors":"868fe7b343cc8f3a19dbcfcafbc3d5f888802be3f89bd81b65b3621a066ce8f3"
    }
    verified=set()
    for name in ("fibo-2","fibo-2-lite"):
        pack=load_pack("/opt/renderlab/packs",name)
        j=PackJournal("/models",name,volume.commit);state=j.start(inspect_pack(pack,"/models"))
        res=ensure_models(pack,"/models",commit=volume.commit,progress=lambda *a:j.event(state,*a))
        j.finish(state)
        assert res["inventory"]["ready"] and not res["failed"],res["failed"]
        for m in pack["models"]:
            path=Path("/models")/m["dir"]/Path(m["file"]).name
            if path.name in verified:continue
            with path.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
            assert digest==hashes[path.name],path.name
            verified.add(path.name)
            print("VERIFIED",path.name,path.stat().st_size,digest,flush=True)
        print("READY",name,flush=True)
@app.local_entrypoint()
def main(execute:bool=False):
    if execute:stage.remote()
    else:print("Dry run: explicit 25.33 GB additional BF16 download, pinned SHA256 verification")
