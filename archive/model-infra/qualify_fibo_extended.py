"""Opt-in managed FIBO three/four-reference and inspiration qualification."""
import argparse,base64,hashlib,io,uuid,json
from pathlib import Path
from PIL import Image,ImageDraw
import modal

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only",nargs="+",type=int,choices=[0,3,4],default=[3,4,0])
    p.add_argument("--execute",action="store_true")
    args=p.parse_args()
    if not args.execute:
        print("Dry run: 3 non-commercial synthetic renders, Gemini preprocessing, verified R2")
        return
    owner="qualification-fibo-refs-"+uuid.uuid4().hex
    f=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    prep=modal.Function.from_name("renderlab-inference","prepare_workflow",environment_name="main")
    refs=[]
    for i,(color,shape) in enumerate([("red","rectangle"),("blue","ellipse"),("green","triangle"),("orange","diamond")],1):
        im=Image.new("RGB",(512,512),"white"); d=ImageDraw.Draw(im)
        if shape=="rectangle": d.rectangle((96,150,416,362),fill=color)
        elif shape=="ellipse": d.ellipse((96,96,416,416),fill=color)
        elif shape=="triangle": d.polygon([(256,70),(70,420),(442,420)],fill=color)
        else: d.polygon([(256,64),(448,256),(256,448),(64,256)],fill=color)
        buf=io.BytesIO();im.save(buf,"PNG");refs.append(buf.getvalue())
    def encoded(x):return base64.b64encode(x).decode()
    print("Synthetic owner",owner,flush=True)
    for count in args.only:
        used=refs[:count] if count else refs[:1]
        key=str(count)
        if count:
            inputs={"mode":"edit","images":[encoded(x) for x in used],"instruction":"Combine the distinct colored shapes from all reference images into one clean composition on white. Preserve the colors and shapes.","seed":42,"steps":4}
        else:
            inputs={"mode":"generate","inspiration":encoded(used[0]),"instruction":"Use the reference image as inspiration for a minimal red geometric sculpture on a white background.","width":512,"height":512,"seed":42,"steps":4}
        # Native CPU prep API isn't a regular function callable (ASGI); managed
        # history uses its existing protected endpoint and archives originals.
        originals=[{"id":f"reference-{i}","kind":"image","name":f"reference-{i}.png","type":"image/png","data_base64":encoded(x)} for i,x in enumerate(used,1)]
        req={"action":"run","owner":owner,"key":key,"model_id":"fibo-2","inputs":inputs,"originals":originals}
        print("Starting",count or "inspiration",flush=True)
        run=f.remote(req)
        print("Run",run.get("id"),run.get("status"),"job",run.get("job"),"app",run.get("app"),"seconds",run.get("seconds"),"total",run.get("total"),flush=True)
        assert run["status"]=="succeeded",run.get("error")
        assert run["app"]==("fibo-edit-"+str(count) if count else "fibo-generate")
        assert len(run["inputs"])==len(used) and len(run["outputs"])==1
        for item,expected in zip(run["inputs"],used):
            b=base64.b64decode(f.remote({"action":"file","owner":owner,"id":run["id"],"file":item["file"]})["data_base64"]);assert b==expected
        item=run["outputs"][0]
        b=base64.b64decode(f.remote({"action":"file","owner":owner,"id":run["id"],"file":item["file"]})["data_base64"])
        assert len(b)==item["size_bytes"] and hashlib.sha256(b).hexdigest()==item["sha256"]
        with Image.open(io.BytesIO(b)) as im:im.load();print("Verified output",im.size,im.mode,flush=True)
        assert f.remote({"action":"get","owner":owner+"-other","id":run["id"]}) is None
        assert f.remote(req)["id"]==run["id"]
        assert f.remote({"action":"delete","owner":owner,"id":run["id"]}) is True
        assert f.remote({"action":"get","owner":owner,"id":run["id"]}) is None
        print("PASS: originals, output checksum, owner isolation, idempotency, deletion",flush=True)
    print("QUALIFIED: selected FIBO execution (not subjective editing accuracy)",flush=True)

if __name__=="__main__":main()
