"""Deterministic, declarative one-level template inheritance. No executable bindings."""
import copy
import itertools
import math
import re
from jsonschema import Draft202012Validator
from model_forms import require, MEDIA
from form_validation import validate_scalar, present

def slug(v):
    return isinstance(v,str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",v) is not None

def compile_template(t,bases,schema,folder_id):
    Draft202012Validator(schema).validate(t)
    require(slug(t["id"]) and t["id"]==folder_id and slug(t["baseApp"]) and slug(t["implementationId"]),"Invalid template identity")
    require(t["name"].strip() and t["description"].strip(),"Empty template metadata")
    base=bases.get(t["baseApp"])
    require(base is not None,"Template must inherit a canonical base app (no chains)")
    require(t["status"]!="ready" or base["status"]=="ready","Ready template references draft base")
    impl=next((i for i in base["implementations"] if i["id"]==t["implementationId"]),None)
    require(impl is not None,"Unknown base implementation")
    fields={f["id"]:f for f in impl["fields"]}
    fixed=t["fixed"];used=set(fixed);ids=set();projection=[]
    def field(k):
        require(k in fields,"Unknown template target")
        f=fields[k]
        require("visibleWhen" not in f and f["type"]!="json","Conditional or manual JSON target unsupported")
        return f
    def scalar(f,v):
        require(f["type"] not in MEDIA and present(v),"Invalid scalar preset")
        validate_scalar(f,v)
    for k,v in fixed.items():scalar(field(k),v)
    for c in t["controls"]:
        aid,k=c["id"],c["target"]
        require(slug(aid) and aid not in ids and k not in used and c["label"].strip(),"Duplicate or invalid binding")
        ids.add(aid);used.add(k);f=field(k)
        p=copy.deepcopy(f);p.update(id=aid,label=c["label"])
        p.pop("requiredWhen",None)
        if f["type"] in MEDIA:
            require("choices" not in c and "default" not in c,"Media cannot have presets")
            spec=p["media"];limit=c.get("maxCount",spec["maxCount"])
            require(max(1,spec.get("minCount",0))<=limit<=spec["maxCount"],"Media limit widens base or violates minimum")
            spec["maxCount"]=limit
        else:
            require("maxCount" not in c,"Scalar cannot have media limit")
            if "choices" in c:
                vals=set()
                for choice in c["choices"]:
                    require(slug(choice["value"]) and choice["value"] not in vals and choice["label"].strip(),"Invalid choice")
                    vals.add(choice["value"]);scalar(f,choice["bind"])
                require("default" in c and c["default"] in vals,"Choice default required")
                p={"id":aid,"label":c["label"],"type":"select","options":[{k:o[k] for k in ("value","label")} for o in c["choices"]],"default":c["default"]}
            else:
                if "default" in c:scalar(f,c["default"]);p["default"]=c["default"]
                # Conditional required text becomes required at template boundary.
                if "requiredWhen" in f:p["required"]=True
        projection.append(p)
    # A template may not silently omit a required field or a conditionally
    # required field without a canonical nonempty default. Hidden optional
    # fields retain canonical defaults; only explicit controls are writable.
    for k,f in fields.items():
        if f.get("required") or "requiredWhen" in f:
            require(k in used or present(f.get("default")),"Missing required template target")
    # Validate all finite preset combinations against canonical numeric constraints.
    choices=[[(c["target"],o["bind"]) for o in c["choices"]] for c in t["controls"] if "choices" in c]
    require(math.prod(map(len,choices))<=64,"Too many preset combinations")
    for combo in itertools.product(*choices):
        vals={**{k:f.get("default") for k,f in fields.items()},**fixed,**dict(combo)}
        vals.update({c["target"]:c["default"] for c in t["controls"] if "choices" not in c and "default" in c})
        for rule in impl["constraints"]:
            a,b=rule["fields"]
            require((vals.get(a) or 0)*(vals.get(b) or 0)<=rule["max"],"Preset violates base constraint")
    projected={**copy.deepcopy(impl),"fields":projection,"constraints":[]}
    return {"version":1,"id":t["id"],"name":t["name"],"description":t["description"],"category":base["category"],
            "status":t["status"],"defaultImplementation":impl["id"],"implementations":[projected],
            "template":{"version":1,"baseApp":base["id"],"fixed":copy.deepcopy(fixed),"controls":copy.deepcopy(t["controls"])}}

def bind_inputs(app,values,files):
    """Accept only template controls, then expand to canonical values/files."""
    require(isinstance(values,dict) and isinstance(files,dict) and not set(values)&set(files),"Invalid template inputs")
    fields={f["id"]:f for f in app["implementations"][0]["fields"]}
    require((set(values)|set(files))<=set(fields),"Unknown template control")
    require(all(fields[k]["type"] not in MEDIA for k in values) and all(fields[k]["type"] in MEDIA for k in files),"Invalid template transport")
    result=copy.deepcopy(app["template"]["fixed"]);media={}
    for c in app["template"]["controls"]:
        k=c["id"];f=fields[k];target=c["target"]
        if f["type"] in MEDIA:
            if k in files:
                require(isinstance(files[k],list) and len(files[k])<=f["media"]["maxCount"],"Template file count exceeded")
                media[target]=files[k]
        elif k in values or "default" in f:
            v=values.get(k,f.get("default"))
            if "choices" in c:
                choice=next((o for o in c["choices"] if type(v)==str and o["value"]==v),None)
                require(choice is not None,"Unknown template preset")
                v=choice["bind"]
            else:
                require(not f.get("required") or present(v),"Required template control")
            result[target]=v
        else:require(not f.get("required"),"Required template control")
    return result,media