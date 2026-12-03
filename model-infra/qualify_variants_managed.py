"""Opt-in default Lite -> explicit Full -> explicit Lite managed verification."""
import argparse,base64,hashlib,io,json,re,uuid
from PIL import Image
import modal

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--execute",action="store_true")
    p.add_argument("--resume-full-run",help="Existing synthetic Full run ID; resume checks without regeneration")
    a=p.parse_args()
    if not a.execute:
        print("Dry run: three synthetic managed generation jobs, real GPU and R2")
        return
    f=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    owner="qualification-variants-"+uuid.uuid4().hex
    if a.resume_full_run:
        assert re.fullmatch(r"\d{8}-\d{9}-[0-9a-f]{4}",a.resume_full_run)
        v=modal.Volume.from_name("renderlab-history-state",environment_name="main")
        old=json.loads(b"".join(v.read_file("runs/"+a.resume_full_run+"/meta.json")))
        owner=old["owner"]
        assert owner.startswith("qualification-variants-") and old["status"]=="succeeded" and old.get("variant","full")=="full"
    inputs={"mode":"generate","vgl_json":{"short_description":"A red cube on a white background."},"width":512,"height":512,"seed":42,"steps":4}
    ids=[]
    for i,requested in enumerate((None,"full","lite"),1):
        if a.resume_full_run and i==1:continue
        request={"action":"run","owner":owner,"key":str(i),"model_id":"fibo-2","inputs":inputs,"originals":[]}
        if requested:request["variant"]=requested
        actual=requested or "lite"
        r=f.remote(request)
        print("Run",requested or "default",r.get("status"),r.get("variant"),r.get("id"),r.get("job"),r.get("seconds"),flush=True)
        assert r["status"]=="succeeded",r.get("error")
        assert r.get("variant","full")==actual
        if a.resume_full_run and i==2:assert r["id"]==a.resume_full_run
        ids.append(r["job"])
        assert len(set(ids))==len(ids)
        assert len(r["outputs"])==1
        out=r["outputs"][0]
        b=base64.b64decode(f.remote({"action":"file","owner":owner,"id":r["id"],"file":out["file"]})["data_base64"])
        assert len(b)==out["size_bytes"] and hashlib.sha256(b).hexdigest()==out["sha256"]
        with Image.open(io.BytesIO(b)) as image:
            image.load()
            assert image.size==(512,512)
            graph=json.loads(image.info["prompt"])
            expected={"fibo2_edit_turbo_bf16.safetensors","qwen3vl_4b_bf16.safetensors"} if actual=="full" else {"fibo2_edit_turbo_int8_convrot.safetensors","qwen3vl_4b_int8_convrot.safetensors"}
            actual_weights={v for n in graph.values() for v in n["inputs"].values() if isinstance(v,str) and v.endswith(".safetensors")}
            assert actual_weights==expected|{"flux2-vae.safetensors"},actual_weights
            print("Verified PNG graph weights",sorted(actual_weights),flush=True)
        assert f.remote({"action":"get","owner":owner+"-other","id":r["id"]}) is None
        assert f.remote(request)["job"]==r["job"]
        assert f.remote({"action":"delete","owner":owner,"id":r["id"]}) is True
        assert f.remote({"action":"get","owner":owner,"id":r["id"]}) is None
        print("PASS: checksum, ownership, idempotency and synthetic deletion",flush=True)
    print("QUALIFIED: default and explicit variant switch end-to-end",flush=True)

if __name__=="__main__":main()
