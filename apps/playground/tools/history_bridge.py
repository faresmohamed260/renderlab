"""Owner-scoped committed history reads; native writer remains sole mutator."""
import base64,hashlib,json,re,sys,math
from form_catalog import REGISTRY
import action_bridge as a
from managed_batch import child_key
from concurrent.futures import ThreadPoolExecutor
FILE=re.compile(r"^(input|out)-[a-z0-9_-]{1,64}\.[a-z0-9]{1,5}$")
HEX=re.compile(r"^[a-f0-9]{64}$")
MIME={"png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg","webp":"image/webp"}
LIMIT=24*1024*1024
def volumes():
    import modal
    return (modal.Volume.from_name("renderlab-history-state",environment_name="main"),
            modal.Volume.from_name("renderlab-inference-state",environment_name="main"))
def owned(h,rid):
    if not isinstance(rid,str) or not a.RUN.fullmatch(rid):raise ValueError("Invalid run")
    e=a.read_json(h,"runs/"+rid+"/meta.json")
    if not e or e.get("id")!=rid or e.get("owner")!=a.OWNER or e.get("deleted") or e.get("status")=="deleting":raise ValueError("Run unavailable")
    return e
def correlations():
    out={}
    if a.ROOT.is_dir():
        for p in a.ROOT.iterdir():
            if not p.is_dir():continue
            try:
                k=a.valid_id(p.name);r=a.load(k)
                if r and not r.get("rejected"):
                    if r.get("batchCount"):
                        for i in range(r["batchCount"]):
                            ck=child_key(a.OWNER,k,i);out[a.key_for(a.OWNER,a.key_for(a.OWNER,ck))]=(ck,k,i)
                    else:out[a.key_for(a.OWNER,a.key_for(a.OWNER,k))]=k
            except (ValueError,OSError):continue
    return out
def terminal_verified(e,h,c,key):
    if e["status"] not in a.TERMINAL:return False
    j=e.get("job")
    if not j:
        # Without a claim, only a known local action whose gateway refused or never reserved may be deleted.
        if not key or e["status"]=="succeeded":return False
        claim=a.read_json(c,"submission-keys/"+hashlib.sha256(a.key_for(a.OWNER,key).encode()).hexdigest()+".json")
        return not claim or claim.get("phase")=="refused"
    if not a.JOB.fullmatch(j):return False
    ack=a.read_json(h,"acks/"+j+".json")
    if not ack or ack.get("run_id")!=e["id"] or ack.get("job_id")!=j or ack.get("status")!=e["status"] or not a.same_outputs(ack.get("outputs"),e.get("outputs")):return False
    ck=ack.get("claim","")
    if not HEX.fullmatch(ck):return False
    if key and ck!=hashlib.sha256(a.key_for(a.OWNER,key).encode()).hexdigest():return False
    claim=a.read_json(c,"submission-keys/"+ck+".json")
    return bool(claim and claim.get("phase")=="accepted" and claim.get("job_id")==j and claim.get("scratch_epoch")==ack.get("epoch"))
def safe_file(o,output=False):
    f=o.get("file","");name=o.get("name","")
    if not FILE.fullmatch(f) or not isinstance(name,str) or o.get("type")!="image" or f.rsplit(".",1)[1] not in MIME:return None
    if (output or "sha256" in o or "size_bytes" in o) and (not HEX.fullmatch(o.get("sha256","")) or type(o.get("size_bytes"))!=int or o["size_bytes"]<=0):return None
    return {"file":f,"name":name[:200],"type":"image","sizeBytes":o.get("size_bytes"),"sha256":o.get("sha256")}
def bounded_parameters(e):
    # The committed values may contain private implementation data. Only a
    # declared scalar option or bounded numeric input can be auto-projected.
    result={}
    workflow=e.get("app","")
    if not isinstance(workflow,str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",workflow):return result
    values=e.get("values",{})
    if not isinstance(values,dict):return result
    try:manifest=json.loads((REGISTRY/"apps"/workflow/"app.json").read_text(encoding="utf-8"))
    except (OSError,ValueError):return result
    if manifest.get("id")!=workflow:return result
    for field in manifest["inputs"]:
        k=field["id"];x=values.get(k);typ=field["type"]
        if typ=="select" and not field.get("multiple") and type(x) in (str,int,float,bool) and any(type(x)==type(o["value"]) and x==o["value"] for o in field.get("options",[])) and len(str(x))<=200:
            result[k]=x
        elif typ in ("number","slider","seed") and "min" in field and "max" in field and type(x) in (int,float) and math.isfinite(x) and field["min"]<=x<=field["max"]:
            step=field.get("step")
            if not step or abs((x-field["min"])/step-round((x-field["min"])/step))<1e-8:result[k]=x
        elif typ=="toggle" and type(x)==bool:result[k]=x
    return result
def project(e,h,c,keys,detail=False):
    key=keys.get(e.get("actionHash"));batch=None;index=None
    if isinstance(key,tuple):key,batch,index=key
    verified=terminal_verified(e,h,c,key) if detail else False
    v={"id":e["id"],"workflow":e["app"],"status":e["status"],"variant":e.get("variant") or "full","created":e.get("created"),"seconds":e.get("seconds"),"total":e.get("total"),"actionId":batch or key,"batchId":batch,"batchIndex":index,"jobId":e.get("job"),"outputCount":len(e.get("outputs",[]))}
    creative=e.get("creative")
    if isinstance(creative,dict) and creative.get("workflowId")==e.get("app") and creative.get("variant")==v["variant"]:
        fields=("appId","implementationId","modelId","modeId")
        if all(isinstance(creative.get(k),str) and re.fullmatch(r"[a-z0-9]+(?:[-_][a-z0-9]+)*",creative[k]) and len(creative[k])<=64 for k in fields):
            v.update({k:creative[k] for k in fields})
    if detail:
        # Raw values can contain internal data. Project only bounded model parameters.
        params=bounded_parameters(e)
        for k in ("seed","steps","width","height","negative_prompt","cfg","vgl"):
            x=e.get("values",{}).get(k)
            if type(x) in (int,float,bool) or isinstance(x,str) and len(x)<=100000:params[k]=x
        v.update(verified=verified,canDelete=verified and not batch,canRecover=bool(key and e["status"] in ("lost","expired","archive_pending")),
                 started=e.get("started"),finished=e.get("finished"),parameters=params,
                 error="Execution failed; inspect managed state." if e.get("error") else None,
                 inputs=[f for o in e.get("inputs",[]) if (f:=safe_file(o))],
                 outputs=[f for o in e.get("outputs",[]) if (f:=safe_file(o,True))] if verified and e["status"]=="succeeded" else [])
    return v
def list_runs(h,c,offset=0):
    if type(offset)!=int or not 0<=offset<=10000:raise ValueError("Invalid page")
    paths=sorted((str(x.path).lstrip("/") for x in h.iterdir("runs",recursive=True) if re.fullmatch(r"runs/\d{8}-\d{9}-[0-9a-f]{4}/meta.json",str(x.path).lstrip("/"))),reverse=True)
    # Bounded scan of committed metadata; cursor is a scan offset, not another owner's ID.
    keys=correlations();items=[];i=offset
    def read_owned(path):
        try:return owned(h,path.split("/")[1])
        except ValueError:return None
    # Bounded ordered batches: avoid submitting a full page once filled.
    with ThreadPoolExecutor(max_workers=12) as pool:
        for start in range(offset,min(offset+40,len(paths)),12):
            batch=paths[start:min(start+12,offset+40)]
            for e in pool.map(read_owned,batch):
                i+=1
                if e:items.append(project(e,h,c,keys))
                if len(items)>=20:break
            if len(items)>=20:break
    return {"items":items,"nextOffset":i if i<len(paths) else None}
def get_run(h,c,rid):return project(owned(h,rid),h,c,correlations(),True)
def read_media(h,c,rid,file):
    v=get_run(h,c,rid)
    hit=next((x for x in v["inputs"]+v["outputs"] if x["file"]==file),None)
    if not hit:raise ValueError("Media unavailable")
    if (hit.get("sizeBytes") or 0)>LIMIT:raise ValueError("Media exceeds 24 MiB")
    r=a.native().remote({"action":"file","owner":a.OWNER,"id":rid,"file":file})
    if not r:raise ValueError("Media unavailable")
    b=base64.b64decode(r["data_base64"],validate=True)
    if not 0<len(b)<=LIMIT:raise ValueError("Media exceeds limit")
    if hit["sha256"] and (len(b)!=hit["sizeBytes"] or hashlib.sha256(b).hexdigest()!=hit["sha256"]):raise ValueError("Archive checksum mismatch")
    from PIL import Image
    import io
    with Image.open(io.BytesIO(b)) as im:
        if {"PNG":"image/png","JPEG":"image/jpeg","WEBP":"image/webp"}.get(im.format)!=MIME[file.rsplit(".",1)[1]]:raise ValueError("Invalid archive image")
        im.verify()
    return {"data_base64":r["data_base64"],"content_type":MIME[file.rsplit(".",1)[1]]}
def delete(h,c,rid):
    v=get_run(h,c,rid)
    if not v["canDelete"]:raise ValueError("Resolve run before deletion")
    if a.native().remote({"action":"delete","owner":a.OWNER,"id":rid}) is not True:raise ValueError("Deletion not confirmed")
    return {"deleted":True,"id":rid}
if __name__=="__main__":
    try:
        p=json.load(sys.stdin);h,c=volumes()
        op=p["op"]
        if op=="list":r=list_runs(h,c,p.get("offset",0))
        elif op=="get":r=get_run(h,c,p["id"])
        elif op=="file":r=read_media(h,c,p["id"],p["file"])
        elif op=="delete":r=delete(h,c,p["id"])
        else:raise ValueError("Invalid operation")
        print(json.dumps(r,ensure_ascii=True))
    except ValueError as e:print(json.dumps({"error":str(e)[:180]}))
    except Exception:print(json.dumps({"error":"History service unavailable; refresh before retrying"}))
