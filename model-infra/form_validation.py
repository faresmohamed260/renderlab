"""Shared offline form validation and route planning; no cloud access."""
import base64,io,json,math,re
from pathlib import Path
from PIL import Image
from model_forms import require,read,MEDIA
from preparation_contract import prepare_model,load_processor
MAX_BODY=32*1024*1024

def present(v):
    return v is not None and v!=[] and v!={} and (not isinstance(v,str) or bool(v.strip()))
def applies(r,values):
    if r is None:return True
    op=r["op"]
    if op=="all":return all(applies(x,values) for x in r["rules"])
    if op=="any":return any(applies(x,values) for x in r["rules"])
    if op=="not":return not applies(r["rule"],values)
    v=values.get(r["field"])
    if op=="present":return present(v)
    if op=="eq":return v==r["value"]
    return r.get("min",0)<=(len(v) if isinstance(v,list) else 0)<=r.get("max",10**9)
def validate_scalar(f,v):
    label=f["label"]
    if f["type"] in ("number","slider","seed"):
        require(type(v) in (int,float) and math.isfinite(v) and f.get("min",-1e20)<=v<=f.get("max",1e20),label+": out of range")
        if f.get("step"):
            n=(v-f.get("min",0))/f["step"];require(abs(n-round(n))<1e-8,label+": invalid step")
    elif f["type"]=="json":
        require(isinstance(v,str) and len(v)<=f.get("maxLength",100000),"Invalid JSON length")
        try:v=json.loads(v)
        except ValueError:raise ValueError("Invalid manual JSON") from None
        require(isinstance(v,dict) and bool(v),"Manual JSON must be a nonempty object")
    elif f["type"]=="select":require(v in [o["value"] for o in f["options"]],"Invalid option")
    elif f["type"]=="toggle":require(type(v)==bool,"Invalid toggle")
    else:require(isinstance(v,str) and len(v)<=f.get("maxLength",16000),"Invalid text length")
    return v

def validate_mode(p,model,mode,registry):
    """Return validated route facts and the existing native model request separately."""
    registry=Path(registry)
    require(isinstance(p,dict) and set(p)-{"batchCount"}=={"modelId","modeId","variant","values","files"},"Invalid validation envelope")
    require(p["modelId"]==model["id"] and p["modeId"]==mode["id"],"Mismatched model or mode")
    require(mode["status"]=="ready","Unknown or unavailable mode")
    require(p["variant"] in {v["id"] for v in mode["variants"]},"Unsupported variant")
    count=p.get("batchCount",1)
    require(type(count)==int and 1<=count<=mode.get("batch",{}).get("maxCount",1),"Batch count unsupported or outside bounds")
    fields={f["id"]:f for f in mode["fields"]}
    raw,files=p["values"],p["files"]
    require(isinstance(raw,dict) and isinstance(files,dict) and (set(raw)|set(files))<=set(fields) and not set(raw)&set(files),"Unknown or duplicate fields")
    require(all(fields[k]["type"] not in MEDIA for k in raw) and all(fields[k]["type"] in MEDIA for k in files),"Invalid field transport")
    vals={**{f["id"]:f["default"] for f in fields.values() if "default" in f},**raw,**files}
    clean={};uploads=[];originals=[]
    for k,f in fields.items():
        v=vals.get(k);label=f["label"]
        if not applies(f.get("visibleWhen"),vals):
            require(not present(v),label+" is not available with these inputs");continue
        if f["type"] in MEDIA:
            require(v is None or isinstance(v,list),"Invalid media list")
            v=v or [];spec=f["media"]
            require(spec.get("minCount",0)<=len(v)<=spec["maxCount"],label+": invalid file count")
            for i,item in enumerate(v):
                require(isinstance(item,dict) and set(item)=={"name","type","data"},"Invalid file")
                name,mime,encoded=item["name"],item["type"],item["data"]
                require(isinstance(name,str) and 0<len(name)<=200 and name not in (".","..") and not re.search(r"[/\\\x00-\x1f]",name),"Invalid filename")
                require(isinstance(encoded,str) and len(encoded)<=spec["maxBytes"]*4//3+4,"File exceeds size limit")
                try:data=base64.b64decode(encoded,validate=True)
                except Exception:raise ValueError("Invalid file encoding") from None
                require(0<len(data)<=spec["maxBytes"],"File exceeds size limit")
                require(f["type"]=="image" and mime in spec["mime"],"Unsupported media type")
                try:
                    with Image.open(io.BytesIO(data)) as im:
                        require({"PNG":"image/png","JPEG":"image/jpeg","WEBP":"image/webp"}.get(im.format)==mime,"Image signature mismatch")
                        require(im.width*im.height<=spec["maxPixels"],"Image exceeds pixel limit")
                        im.verify()
                    # FMEA F0 (2026-12-12): verify() checks chunk checksums only; an image whose pixel data does
                    # not decode passed it and failed later on the GPU. Decode it fully here (the size is capped
                    # above), so a corrupt upload is invalid_request at submit and no GPU is started for it.
                    with Image.open(io.BytesIO(data)) as im:
                        im.load()
                except (OSError,ValueError,SyntaxError,Image.DecompressionBombError):raise ValueError("Invalid image bytes") from None
                originals.append({"id":k+"-"+str(i+1),"kind":"image","name":name,"type":mime,"data_base64":encoded})
                uploads.append({"input_id":k,"file_path":name,"content_type":mime,"data_base64":encoded})
            if v:clean[k]=[x["data"] for x in v] if spec["maxCount"]>1 else v[0]["data"]
            continue
        required=f.get("required",False) or ("requiredWhen" in f and applies(f["requiredWhen"],vals))
        if not present(v):
            require(not required,label+" is required");continue
        v=validate_scalar(f,v)
        clean[k]=v
    for c in mode["constraints"]:
        a,b=c["fields"];require(clean.get(a,0)*clean.get(b,0)<=c["max"],c["message"])
    require(mode["transport"]=="preprocess" or len(mode["workflowIds"])==1,"Ambiguous direct workflow mode")
    inputs={"mode":mode["id"],**clean} if mode["transport"]=="preprocess" else {"workflow_id":mode["workflowIds"][0],"values":{k:v for k,v in clean.items() if fields[k]["type"] not in MEDIA},"uploads":uploads}
    size=len(json.dumps({"model_id":model["id"],"inputs":inputs},ensure_ascii=False,separators=(",",":")).encode())
    require(size<=MAX_BODY,"Encoded preparation request exceeds 32 MiB")
    # Offline writer stub exercises actual preprocessing, never returns a fake generated result.
    if mode["transport"]=="preprocess":
        proc=load_processor(model["id"],registry)
        prepared=proc.prepare(inputs,lambda _:{"json_instruction":'{"validation_only":true}',"model":"offline-validation","seconds":0})
        wid=prepared["workflow_id"];require(wid in mode["workflowIds"],"Unexpected workflow")
        limits={f["id"]:int(f.get("limits",{}).get("max_mb",24)*1e6) for f in read(registry/"apps"/wid/"app.json")["inputs"] if f["type"] in MEDIA}
        for u in prepared["uploads"]:require(len(base64.b64decode(u["data_base64"]))<=limits[u["input_id"]],"Prepared PNG exceeds workflow upload limit")
    else:wid=prepare_model(model["id"],inputs,registry)["workflow_id"]
    require(wid in mode["workflowIds"],"Unexpected workflow")
    result={"model_id":model["id"],"variant":p["variant"],"inputs":inputs,"originals":originals}
    if count>1:result.update(batch_count=count,mode_id=mode["id"])
    return {"valid":True,"workflowId":wid,"encodedBytes":size,"originalCount":len(originals)},result
