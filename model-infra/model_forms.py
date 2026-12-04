"""Shared model-mode form sources; independent of any UI or cloud client."""
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from managed_batch import capability
MEDIA={"image","video","audio"}
def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))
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
def model_form(registry,model,apps):
    root=Path(registry)
    path=root/"models"/model["id"]/"form.json"
    if path.is_file():
        form=read(path)
    elif model.get("preprocessor"):
        raise ValueError("Missing model form")
    else:
        form={"version":1,"modes":[{"id":w,"label":a["name"],"workflowIds":[w],"fields":[from_graph(f) for f in a["inputs"]],"constraints":[]} for w,a in apps.items()]}
    Draft202012Validator(read(root/"schema/form.schema.json")).validate(form)
    seen=set();covered=set()
    for m in form["modes"]:
        require(m["id"] not in seen,"Duplicate mode");seen.add(m["id"])
        require(set(m["workflowIds"])<=set(apps),"Unknown workflow");covered.update(m["workflowIds"])
        ids={f["id"] for f in m["fields"]};require(len(ids)==len(m["fields"]),"Duplicate field")
        if m.get("batch"):capability(root,model["id"],m["id"])
        for f in m["fields"]:
            for k in ("visibleWhen","requiredWhen"):
                if k in f:rule_check(f[k],ids)
            require(("media" in f)==(f["type"] in MEDIA),"Invalid media declaration")
            if f.get("presentation"):require(f["type"]=="select" and 1<=len(f.get("options",[]))<=4,"Invalid tile presentation")
            if f.get("scaleLabels"):require(f["type"]=="slider","Scale labels require slider")
            if "media" in f:require(f["media"].get("minCount",0)<=f["media"]["maxCount"],"Invalid media count")
        for c in m["constraints"]:require(set(c["fields"])<=ids,"Unknown constraint field")
    require(covered==set(apps),"Unrepresented workflow")
    return form

def mode_variants(registry,model,mode,apps,lite=None):
    """Return declared usable variants, not a claim of GPU qualification."""
    root=Path(registry)
    if lite is None:lite=read(root/"lite/variants.json")["variants"]
    selected=[apps[w] for w in mode["workflowIds"]]
    defaults={a.get("default_variant","full") for a in selected}
    if len(defaults)!=1:raise ValueError("Conflicting default variants")
    result={}
    for variant in ("lite","full"):
        if variant=="lite" and not all(any(not w.get("optional") and Path(w["file"]).name in lite for w in a["models"]) for a in selected):continue
        pack=model["pack"]+("-lite" if variant=="lite" else "")
        if not (root/"packs"/(pack+".json")).is_file():raise ValueError("Missing pack")
        result[variant]=pack
    default=next(iter(defaults))
    if default not in result:raise ValueError("Missing default variant")
    return default,result
