"""Validated, projected model catalog. No cloud access."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
REGISTRY=ROOT/"workflow-registry"
sys.path.insert(0,str(ROOT/"model-infra"))
from preparation_contract import catalog as model_catalog
from model_forms import model_form,mode_variants,require,read,MEDIA
from form_validation import MAX_BODY
def catalog():
    lite=read(REGISTRY/"lite/variants.json")["variants"]
    measures=list(read(REGISTRY/"lab/gpu-compatibility.json")["measurements"].values())
    managed=read(REGISTRY/"lab/managed-workflows.json")["evidence"]
    models=[]
    for mid,model in model_catalog(REGISTRY).items():
        apps={w:read(REGISTRY/"apps"/w/"app.json") for w in model["workflows"]}
        form=model_form(REGISTRY,model,apps)
        modes=[]
        for m in form["modes"]:
            selected=[apps[w] for w in m["workflowIds"]]
            default,available=mode_variants(REGISTRY,model,m,apps,lite)
            variants=[]
            for variant,pack in available.items():
                passed={v["app"] for v in measures if v.get("variant")==variant and v.get("status")=="ok" and any(g in v.get("gpu","") for g in ("NVIDIA A10,","NVIDIA A10G,"))}
                managed_passed={v["workflow"] for v in managed if v.get("variant")==variant and v.get("archiveVerified") is True and v.get("configuredGpu")=="A10G" and v.get("runId") and v.get("jobId")}
                workflow_ids=set(m["workflowIds"]);n=len(workflow_ids&(passed|managed_passed));total=len(selected)
                variants.append(dict(id=variant,label="Lite" if variant=="lite" else "Full",pack=pack,staged="unknown",qualification="verified" if n==total else "partial" if n else "unknown",note=f"{n}/{total} graphs qualified on A10G (lab or verified managed run); parameter coverage is limited."))
            modes.append({**m,"defaultVariant":default,"variants":variants,"outputKinds":sorted({o["type"] for a in selected for o in a["outputs"]}),"status":"ready" if all(a["status"]=="ready" for a in selected) else "draft","transport":"preprocess" if model.get("preprocessor") else "workflow"})
        models.append({"id":mid,"name":model["name"],"modes":modes})
    return {"contractVersion":1,"registryRevision":hashlib.sha256(json.dumps(models,sort_keys=True).encode()).hexdigest(),"models":models,"preparationMaxBodyBytes":MAX_BODY}
if __name__=="__main__":
    try:print(json.dumps(catalog(),ensure_ascii=True))
    except Exception:print(json.dumps({"error":"Catalog unavailable"}))
