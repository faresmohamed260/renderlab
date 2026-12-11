"""Explicit native CPU-only A4 deployment smoke. No app_run of valid inputs."""
import argparse,base64,io,json,uuid
from pathlib import Path
from PIL import Image
import modal
def main():
    p=argparse.ArgumentParser();p.add_argument("--execute",action="store_true");p.add_argument("--output",required=True);a=p.parse_args()
    if not a.execute:print("Dry run: catalog, seven route validations, unknown action and legacy read; no inference");return
    out=Path(a.output)
    if out.exists():raise ValueError("Existing evidence")
    f=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    owner="a4-cpu-inspection-"+uuid.uuid4().hex
    key=str(uuid.uuid4())
    def call(action,**kw):return f.remote({"action":action,"owner":owner,**kw})
    c=call("app_catalog")
    assert {x["id"] for x in c["apps"] if "template" not in x}=={"create-image","edit-image","remove-background","enhance-upscale"}
    buf=io.BytesIO();Image.new("RGB",(64,64),"red").save(buf,"PNG")
    image={"name":"source.png","type":"image/png","data":base64.b64encode(buf.getvalue()).decode()}
    cases=[("create-image",{"instruction":"A cube"},{},"fibo-generate","lite")]
    cases.extend(("edit-image",{"instruction":"A cube"},{"images":[{**image,"name":f"ref-{i}.png"} for i in range(n)]},f"fibo-edit-{n}","full") for n in range(1,5))
    cases.extend([("remove-background",{},{"image":[image]},"birefnet-remove-background","full"),("enhance-upscale",{"scale":"x4","creativity":8},{"image":[image]},"kandinsky-imagesr-upscale","full")])
    result={"catalogRevision":c["catalogRevision"],"apps":len(c["apps"]),"routes":[],"readOnly":True}
    for aid,values,files,wid,variant in cases:
        r=call("app_validate",request={"appId":aid,"catalogRevision":c["catalogRevision"],"variant":variant,"values":values,"files":files})
        assert r["workflowId"]==wid and r["variant"]==variant and r["validation"]["valid"] and "modelRequest" not in r
        result["routes"].append({"appId":aid,"workflowId":wid,"variant":variant,"valid":True})
        print("PASS",aid,wid,variant,flush=True)
    assert call("app_get",key=key) is None
    assert call("app_recover",key=key) is None
    assert call("list")==[]
    result.update(unknownGet=True,unknownRecover=True,legacyList=True)
    # Reject invalid input before any durable reservation or preparation call.
    for request in ({"action":"app_run","owner":owner,"key":key,"request":{"appId":"nonexistent","values":{},"files":{}}},
                    {"action":"run","owner":owner,"key":key,"creative":{}}):
        try:f.remote(request)
        except ValueError:pass
        else:raise AssertionError("Invalid public envelope accepted")
        assert call("app_get",key=key) is None
    result.update(invalidRunRejected=True,forgedIdentityRejected=True)
    out.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print("A4 CPU deployment smoke passed",flush=True)
if __name__=="__main__":main()