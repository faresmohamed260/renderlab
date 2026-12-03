"""Narrow isolated R2 orphan audit. No credentials returned, no GPU."""
import hashlib,json,os,sys,subprocess
from pathlib import Path
import modal
app=modal.App("renderlab-orphan-audit")
if modal.is_local():
    root=Path(__file__).resolve().parents[3]
    sys.path.insert(0,str(root/"model-infra"))
    import history_app as ha
    image=ha.image.add_local_file(Path(__file__).with_name("audit-orphan.mts"),"/registry/audit-orphan.mts")
    secret=ha.secrets[0]
else:
    image=modal.Image.from_registry("node:22.12.0-bookworm-slim",add_python="3.12")
    secret=modal.Secret.from_name("renderlab-r2",environment_name="main")
@app.function(image=image,secrets=[secret],cpu=1,memory=1024,timeout=120,serialized=True)
def audit(payload):
    import subprocess,json
    r=subprocess.run(["node","--experimental-strip-types","audit-orphan.mts"],cwd="/registry",input=json.dumps(payload),text=True,capture_output=True,check=True)
    return json.loads(r.stdout)
def main():
    # The failed v3 invocation ran 16:56:57–16:57:08 UTC. Match the exact
    # known synthetic original, time, sole object, and absence of committed references.
    v=modal.Volume.from_name("renderlab-history-state",environment_name="main")
    known=set()
    import re
    for x in v.iterdir("runs",recursive=True):
        m=re.search(r"runs/(\d{8}-\d{9}-[a-f0-9]{4})/",str(x.path))
        if m:known.add(m[1])
    for x in v.iterdir("acks",recursive=True):
        if str(x.path).endswith(".json"):
            z=json.loads(b"".join(v.read_file(str(x.path).lstrip("/"))))
            if z.get("run_id"):known.add(z["run_id"])
    b=Path(__file__).with_name("p6-ref-0.png").read_bytes()
    p={"start":"2026-12-03T16:56:57Z","end":"2026-12-03T16:57:08Z","sha":hashlib.sha256(b).hexdigest(),"size":len(b),"known":sorted(known)}
    if "--delete-verified" in sys.argv:
        evidence=json.loads(Path(os.environ["ORPHAN_AUDIT"]).read_text())
        if len(evidence["candidates"])!=1:raise ValueError("No unique candidate")
        p["delete"]=evidence["candidates"][0]
    with app.run():
        result=audit.remote(p)
        print(json.dumps(result),flush=True)
        if "--delete-verified" not in sys.argv:Path(os.environ["ORPHAN_AUDIT"]).write_text(json.dumps(result),encoding="utf-8")
if __name__=="__main__":main()
