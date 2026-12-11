"""Opt-in A6 derived app execution qualification. Journal before dispatch; never replay."""
import argparse,base64,copy,hashlib,io,json,uuid
from pathlib import Path
from PIL import Image
import modal
from creative_routing import resolve
from managed_batch import digest
ROOT=Path(__file__).resolve().parent.parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def file(path,name=None):
    return {"name":name or path.name,"type":"image/png","data":base64.b64encode(path.read_bytes()).decode()}
def cases():
    ref=file(ROOT/"model-infra/qualification/p6-ref-0.png")
    yield "product-photography",{"appId":"product-photography","values":{"style":"editorial","seed":42},"files":{"source":[ref]},"variant":"lite"}
    yield "image-relighting",{"appId":"image-relighting","values":{"lighting":"dramatic","seed":42},"files":{"source":[ref]},"variant":"full"}
    yield "ghost-mannequin",{"appId":"ghost-mannequin","values":{},"files":{"source":[ref]},"variant":"lite"}
    yield "faithful-upscale",{"appId":"faithful-upscale","values":{},"files":{"source":[file(ROOT/"workflow-registry/models/kandinsky-imagesr-2/tests/fixtures/source.png")]}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--execute",action="store_true");p.add_argument("--journal",required=True);p.add_argument("--case",action="append");a=p.parse_args()
    selected=[(label,r) for label,r in cases() if not a.case or label in a.case]
    assert selected
    for label,r in selected:resolve(r)
    if not a.execute:print("Offline valid:",[label for label,_ in selected]);return
    path=Path(a.journal)
    if path.exists():raise ValueError("Existing journal; inspect original actions, never replay")
    owner="qualification-a6-"+uuid.uuid4().hex
    rows=[]
    def save():path.write_text(json.dumps({"owner":owner,"rows":rows},indent=2),encoding="utf-8")
    save()
    h=modal.Function.from_name("renderlab-history","history_action",environment_name="main")
    def call(action,**kw):return h.remote({"action":action,"owner":owner,**kw})
    catalog=call("app_catalog")
    assert catalog==__import__("creative_apps").catalog()
    assert len([a for a in catalog["apps"] if "template" in a])==4
    # Validate all finite presets on the deployed CPU before any real app_run.
    for app in catalog["apps"]:
        if "template" not in app:continue
        reference=next(r for label,r in cases() if label==app["id"])
        controls=[c for c in app["template"]["controls"] if "choices" in c]
        for vals in ([{controls[0]["id"]:o["value"]} for o in controls[0]["choices"]] if controls else [{}]):
            req={**reference,"values":vals,"catalogRevision":catalog["catalogRevision"]}
            expected=resolve(req);actual=call("app_validate",request=req)
            assert actual=={k:v for k,v in expected.items() if k!="modelRequest"}
            print("VALID",app["id"],vals,flush=True)
    bad={**selected[0][1],"values":{"instruction":"untrusted override"}}
    badkey=str(uuid.uuid4())
    try:call("app_run",key=badkey,request=bad)
    except ValueError:pass
    else:raise AssertionError("Invalid template override admitted")
    assert call("app_get",key=badkey) is None
    for label,request in selected:
        request={**request,"catalogRevision":catalog["catalogRevision"]}
        planned=resolve(request)
        key=str(uuid.uuid4())
        row={"case":label,"key":key,"phase":"dispatching","workflow":planned["workflowId"],"variant":planned["variant"],"requestHash":digest(request)}
        rows.append(row);save();print("SUBMIT",label,key,flush=True)
        native=h.spawn({"action":"app_run","owner":owner,"key":key,"request":request})
        row["callId"]=native.object_id;save()
        view=native.get(timeout=1200)
        row["phase"]=view["status"];row["route"]=view["route"];row["runId"]=(view["result"] or {}).get("id");row["jobId"]=(view["result"] or {}).get("job");save()
        assert view["status"]=="succeeded",view["status"]
        route=view["route"];run=view["result"]
        for field in ("appId","implementationId","modelId","modeId","workflowId","variant","catalogRevision","batchCount"):assert route[field]==planned[field],field
        assert route["requestHash"]==row["requestHash"] and run["creative"]==route and run["app"]==route["workflowId"]
        rid=run["id"];assert run["job"] and len(run["outputs"])==1
        assert call("app_get",key=key)==view
        assert call("get",id=rid)["creative"]==route
        assert h.remote({"action":"app_get","owner":owner+"-other","key":key}) is None
        assert h.remote({"action":"get","owner":owner+"-other","id":rid}) is None
        # On every run read back exact archive bytes; do not preserve private media.
        expected={o["id"]:base64.b64decode(o["data_base64"]) for o in planned["modelRequest"]["originals"]}
        assert len(run["inputs"])==len(expected)
        for f in run["inputs"]+run["outputs"]:
            b=base64.b64decode(call("file",id=rid,file=f["file"])["data_base64"])
            assert sha(b)==f["sha256"] and len(b)==f["size_bytes"]
            if f in run["inputs"]:assert b==expected[f["id"]]
            else:
                with Image.open(io.BytesIO(b)) as im:
                    dims=(514,386) if label=="faithful-upscale" else (1024,1024)
                    assert im.size==dims and im.mode=="RGB"
                    row.update(output=list(im.size),mode=im.mode,outputSha256=sha(b),gpuSeconds=run.get("seconds"))
        row["archiveVerified"]=True;save()
        if label=="product-photography":
            assert call("app_run",key=key,request=request)==view
            assert call("app_recover",key=key)==view
            modified=copy.deepcopy(request);modified["values"]["seed"]=43
            try:call("app_run",key=key,request=modified)
            except ValueError:row["changedRejected"]=True
            else:raise AssertionError("Changed request accepted")
            try:call("run",key=key,**planned["modelRequest"])
            except ValueError:row["legacyCollisionRejected"]=True
            else:raise AssertionError("Legacy collision accepted")
            row["duplicateVerified"]=True;save()
        assert call("delete",id=rid) is True
        assert call("get",id=rid) is None
        deleted=call("app_get",key=key);assert deleted["status"]=="deleted" and deleted["route"]==route
        row["deleted"]=True;save();print("PASS",label,row["gpuSeconds"],row["output"],flush=True)
if __name__=="__main__":main()