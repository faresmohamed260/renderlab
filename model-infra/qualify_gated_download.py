"""Opt-in isolated gated download qualification using the shared pack runtime."""
import json
import modal
from pathlib import Path

ROOT=Path(__file__).resolve().parent
app=modal.App("renderlab-gated-download-qualification")
image=(modal.Image.debian_slim(python_version="3.12")
       .pip_install("huggingface_hub[hf-xet]")
       .add_local_file(ROOT/"pack_runtime.py","/opt/renderlab/pack_runtime.py")
       .add_local_file(ROOT/"download_tracking.py","/opt/renderlab/download_tracking.py")
       .add_local_file(ROOT/"huggingface_access.py","/opt/renderlab/huggingface_access.py"))
SECRET=modal.Secret.from_name("renderlab-huggingface",environment_name="main",required_keys=["HF_TOKEN"])

@app.function(image=image,secrets=[SECRET],cpu=1,memory=2048,timeout=300)
def qualify():
    import hashlib,os,sys,tempfile
    from huggingface_hub import HfApi,hf_hub_download
    sys.path.insert(0,"/opt/renderlab")
    from pack_runtime import ensure_models,inspect_pack
    from download_tracking import PackJournal
    from huggingface_access import access
    repo="briaai/Fibo-2.0-edit-turbo"
    rev="f14db8d1c94a314a5cb803d2fafb9db5664e1ddc"
    token=os.environ["HF_TOKEN"]
    assert HfApi().whoami(token=token)["name"]=="faresmohamed260"
    assert access(repo,"model_index.json",token,rev)=="ok"
    with tempfile.TemporaryDirectory() as tmp:
        # First prove actual authenticated GET, not merely HEAD access.
        cfg=Path(hf_hub_download(repo,"model_index.json",revision=rev,token=token,cache_dir=tmp+"/cache"))
        b=cfg.read_bytes()
        assert len(b)==438 and hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()=="e9cb915b39418f62c7be1e2435279ac77f509c72"
        print("PASS: pinned gated metadata download and Git blob integrity",flush=True)
        pack={"pack":"qualification-gated-fibo","models":[{"repo":repo,"file":"vae/diffusion_pytorch_model.safetensors","revision":rev,"dir":"vae","gb":0.336213556,"gated":True,"license":"bria-fibo"}]}
        m=pack["models"][0]
        assert access(repo,m["file"],"",rev) in ("token","license")
        assert access(repo,m["file"],token,rev)=="ok"
        root=Path(tmp)/"models"
        journal=PackJournal(root,pack["pack"])
        state=journal.start(inspect_pack(pack,root))
        result=ensure_models(pack,root,token,progress=lambda *args:journal.event(state,*args))
        journal.finish(state)
        assert not result["failed"] and result["inventory"]["ready"]
        with (root/"vae/diffusion_pytorch_model.safetensors").open("rb") as f:
            digest=hashlib.file_digest(f,"sha256").hexdigest()
        assert digest=="d64f3a68e1cc4f9f4e29b6e0da38a0204fe9a49f2d4053f0ec1fa1ca02f9c4b5"
        assert journal.read()["state"]=="done"
        print("PASS: gated 336213556-byte safetensors download, SHA256 matches upstream, journal complete",flush=True)
    print("QUALIFIED: isolated CPU staging; no persistent model files, no GPU",flush=True)

@app.local_entrypoint()
def main(execute:bool=False):
    if execute:qualify.remote()
    else:print("Dry run: isolated 336 MB gated download with existing Modal secret")
