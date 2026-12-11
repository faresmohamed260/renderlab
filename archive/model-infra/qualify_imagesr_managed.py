"""Explicit synthetic managed smoke, including runtime switching. Never replay a journal."""
import argparse,base64,hashlib,io,json,uuid
from pathlib import Path
from PIL import Image
import modal
ROOT=Path(__file__).resolve().parent.parent
def main():
    p=argparse.ArgumentParser();p.add_argument("--execute",action="store_true");p.add_argument("--journal",required=True);args=p.parse_args()
    if not args.execute:print("Dry run: x1, BiRefNet, x2, FIBO Lite and Full, synthetic owner only");return
    path=Path(args.journal)
    if path.exists():raise ValueError("Existing journal: inspect original identities, no replay")
    owner="qualification-imagesr-"+uuid.uuid4().hex
    rows=[]
    def save():path.write_text(json.dumps({"owner":owner,"rows":rows},indent=2),encoding="utf-8")
    save()
    f=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    def action(a,**kw):return f.remote({"action":a,"owner":owner,**kw})
    def encoded(b):return base64.b64encode(b).decode()
    def sha(b):return hashlib.sha256(b).hexdigest()
    source=(ROOT/"workflow-registry/models/kandinsky-imagesr-2/tests/fixtures/source.png").read_bytes()
    bg=(ROOT/"workflow-registry/models/birefnet/tests/fixtures/source.png").read_bytes()
    for kind,variant in (("x1","full"),("birefnet","full"),("x2","full"),("fibo-2","lite"),("fibo-2","full")):
        key=str(uuid.uuid4())
        if kind.startswith("x"):
            mid="kandinsky-imagesr-2";wid="kandinsky-imagesr-upscale";raw=source
            values={"scale":kind,"creativity":0 if kind=="x1" else 8}
            dims=(257*int(kind[-1]),193*int(kind[-1]))
        elif kind=="birefnet":
            mid="birefnet";wid="birefnet-remove-background";raw=bg;values={}
            with Image.open(io.BytesIO(bg)) as im:dims=im.size
        else:
            mid="fibo-2";wid="fibo-generate";raw=None;dims=(512,512)
        if raw is not None:
            inputs={"workflow_id":wid,"values":values,"uploads":[{"input_id":"image","file_path":"source.png","content_type":"image/png","data_base64":encoded(raw)}]}
            originals=[{"id":"image-1","kind":"image","name":"source.png","type":"image/png","data_base64":encoded(raw)}]
        else:
            inputs={"mode":"generate","vgl_json":{"short_description":"A blue geometric cube on white."},"width":512,"height":512,"seed":42,"steps":2}
            originals=[]
        row={"key":key,"case":kind,"workflow":wid,"variant":variant,"phase":"dispatching"};rows.append(row);save()
        print("SUBMIT",kind,variant,key,flush=True)
        run=action("run",key=key,model_id=mid,variant=variant,inputs=inputs,originals=originals)
        row.update(runId=run["id"],jobId=run.get("job"),phase=run["status"],gpuSeconds=run.get("seconds"));save()
        assert run["status"]=="succeeded" and run["job"] and len(run["outputs"])==1,run["status"]
        out=run["outputs"][0];b=base64.b64decode(action("file",id=run["id"],file=out["file"])["data_base64"])
        assert len(b)==out["size_bytes"] and sha(b)==out["sha256"]
        with Image.open(io.BytesIO(b)) as im:
            assert im.size==dims,(im.size,dims)
            assert im.mode==("RGBA" if kind=="birefnet" else "RGB"),im.mode
            row["output"]=list(im.size);row["mode"]=im.mode
        row["outputSha256"]=sha(b)
        if raw is not None:
            assert len(run["inputs"])==1
            inp=run["inputs"][0]
            assert base64.b64decode(action("file",id=run["id"],file=inp["file"])["data_base64"])==raw
            assert inp["sha256"]==sha(raw)
            row["originalSha256"]=sha(raw)
        assert f.remote({"action":"get","owner":owner+"-other","id":run["id"]}) is None
        row["archiveVerified"]=True;save()
        assert action("delete",id=run["id"]) is True
        assert action("get",id=run["id"]) is None
        row["deleted"]=True;save();print("PASS",kind,variant,row["gpuSeconds"],row["output"],flush=True)
if __name__=="__main__":main()