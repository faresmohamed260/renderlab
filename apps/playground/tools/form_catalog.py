"""Validated, projected model catalog. No cloud access."""
import hashlib,json,sys
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT=Path(__file__).resolve().parents[3]
REGISTRY=ROOT/"workflow-registry"
sys.path.insert(0,str(ROOT/"model-infra"))
from preparation_contract import catalog as model_catalog
from managed_batch import capability
MAX_BODY=32*1024*1024
MEDIA={"image","video","audio"}
def read(p):return json.loads(p.read_text(encoding="utf-8-sig"))
def require(ok,msg):
    if not ok:raise ValueError(msg)
def rule_check(r,ids):
    op=r.get("op")
    if op in ("all","any"):
        require(set(r)=={"op","rules"} and isinstance(r["rules"],list) and r["rules"],"Invalid condition")
        for x in r["rules"]:rule_check(x,ids)
    elif op=="not":
        require(set(r)=={"op","rule"},"Invalid condition");rule_check(r["rule"],ids)
    else:
        require(r.get("field") in ids and op in ("present","count","eq"),"Invalid field condition")
        require(set(r)<=({"op","field","value"} if op=="eq" else {"op","field","min","max"} if op=="count" else {"op","field"}),"Unexpected condition attribute")
def from_graph(f):
    v={k:f[k] for k in ("id","label","type","default","required","min","max","step","help") if k in f}
    if f["type"] in MEDIA:
        v["required"]=True
        v["media"]={"minCount":1,"maxCount":1,"ordered":False,"mime":["image/png","image/jpeg","image/webp"] if f["type"]=="image" else [],"maxBytes":int(f.get("limits",{}).get("max_mb",24)*1e6),"maxPixels":16777216}
    if f.get("options"):v["options"]=[{"value":o["value"],"label":o["label"]} for o in f["options"]]
    return v
def catalog():
    lite=read(REGISTRY/"lite/variants.json")["variants"]
    measures=list(read(REGISTRY/"lab/gpu-compatibility.json")["measurements"].values())
    managed=read(REGISTRY/"lab/managed-workflows.json")["evidence"]
    schema=read(REGISTRY/"schema/form.schema.json")
    models=[]
    for mid,model in model_catalog(REGISTRY).items():
        apps={w:read(REGISTRY/"apps"/w/"app.json") for w in model["workflows"]}
        path=REGISTRY/"models"/mid/"form.json"
        if path.is_file():
            form=read(path)
        elif model.get("preprocessor"):
            raise ValueError("Missing model form")
        else:
            form={"version":1,"modes":[{"id":w,"label":a["name"],"workflowIds":[w],"fields":[from_graph(f) for f in a["inputs"]],"constraints":[]} for w,a in apps.items()]}
        Draft202012Validator(schema).validate(form)
        modes=[];seen=set();covered=set()
        for m in form["modes"]:
            require(m["id"] not in seen,"Duplicate mode");seen.add(m["id"])
            require(set(m["workflowIds"])<=set(apps),"Unknown workflow");covered.update(m["workflowIds"])
            selected=[apps[w] for w in m["workflowIds"]]
            ids={f["id"] for f in m["fields"]};require(len(ids)==len(m["fields"]),"Duplicate field")
            if m.get("batch"):capability(REGISTRY,mid,m["id"])
            for f in m["fields"]:
                for k in ("visibleWhen","requiredWhen"):
                    if k in f:rule_check(f[k],ids)
                require(("media" in f)==(f["type"] in MEDIA),"Invalid media declaration")
                if f.get("presentation"):require(f["type"]=="select" and 1<=len(f.get("options",[]))<=4,"Invalid tile presentation")
                if f.get("scaleLabels"):require(f["type"]=="slider","Scale labels require slider")
                if "media" in f:require(f["media"].get("minCount",0)<=f["media"]["maxCount"],"Invalid media count")
            for c in m["constraints"]:require(set(c["fields"])<=ids,"Unknown constraint field")
            defaults={a.get("default_variant","full") for a in selected};require(len(defaults)==1,"Conflicting default variants")
            variants=[]
            for variant in ("lite","full"):
                if variant=="lite" and not all(any(not w.get("optional") and Path(w["file"]).name in lite for w in a["models"]) for a in selected):continue
                pack=model["pack"]+("-lite" if variant=="lite" else "")
                require((REGISTRY/"packs"/(pack+".json")).is_file(),"Missing pack")
                passed={v["app"] for v in measures if v.get("variant")==variant and v.get("status")=="ok" and any(g in v.get("gpu","") for g in ("NVIDIA A10,","NVIDIA A10G,"))}
                managed_passed={v["workflow"] for v in managed if v.get("variant")==variant and v.get("archiveVerified") is True and v.get("configuredGpu")=="A10G" and v.get("runId") and v.get("jobId")}
                workflow_ids=set(m["workflowIds"]);n=len(workflow_ids&(passed|managed_passed));total=len(selected)
                variants.append(dict(id=variant,label="Lite" if variant=="lite" else "Full",pack=pack,staged="unknown",qualification="verified" if n==total else "partial" if n else "unknown",note=f"{n}/{total} graphs qualified on A10G (lab or verified managed run); parameter coverage is limited."))
            default=next(iter(defaults));require(default in {v["id"] for v in variants},"Missing default variant")
            modes.append({**m,"defaultVariant":default,"variants":variants,"outputKinds":sorted({o["type"] for a in selected for o in a["outputs"]}),"status":"ready" if all(a["status"]=="ready" for a in selected) else "draft","transport":"preprocess" if model.get("preprocessor") else "workflow"})
        require(covered==set(apps),"Unrepresented workflow")
        models.append({"id":mid,"name":model["name"],"modes":modes})
    return {"contractVersion":1,"registryRevision":hashlib.sha256(json.dumps(models,sort_keys=True).encode()).hexdigest(),"models":models,"preparationMaxBodyBytes":MAX_BODY}
if __name__=="__main__":
    try:print(json.dumps(catalog(),ensure_ascii=True))
    except Exception:print(json.dumps({"error":"Catalog unavailable"}))
