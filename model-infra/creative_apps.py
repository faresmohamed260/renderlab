"""Read-only creative app contract. No dispatch, credentials or UI imports."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from jsonschema import Draft202012Validator
from model_forms import read, model_form, mode_variants
from preparation_contract import catalog as models
from creative_templates import compile_template

ROOT=Path(__file__).resolve().parent.parent
APP_ROOT=ROOT/"apps"/"creative"
REGISTRY=ROOT/"workflow-registry"
SCHEMA=APP_ROOT/"schema"/"app.schema.json"
RESERVED={"schema","tests"}
SKIP_DIRS={"node_modules",".git","__pycache__"}

def require(condition,message):
    if not condition:raise ValueError(message)

def strict_read(path):
    def unique(pairs):
        result={}
        for key,value in pairs:
            require(key not in result,"Duplicate JSON property: "+key)
            result[key]=value
        return result
    return json.loads(Path(path).read_text(encoding="utf-8-sig"),object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Invalid JSON constant: "+value)))

def validate_manifest(manifest,registry=REGISTRY,*,folder_id=None,schema_path=SCHEMA):
    """Validate schema and exact checked-in execution ownership. No runtime admission."""
    schema=Draft202012Validator(strict_read(schema_path))
    schema.validate(manifest)
    require(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",manifest["id"]) is not None,"Invalid app ID")
    if folder_id is not None:require(folder_id==manifest["id"],"App ID must match its folder")
    require(manifest["id"] not in RESERVED,"Reserved app ID")
    available=models(registry)
    root=Path(registry)
    ids=set()
    targets=set()
    result=[]
    for impl in manifest["implementations"]:
        require(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",impl["id"]) is not None,"Invalid implementation ID")
        require(impl["id"] not in ids,"Duplicate implementation ID")
        ids.add(impl["id"])
        target=(impl["modelId"],impl["modeId"])
        require(target not in targets,"Duplicate model/mode target")
        targets.add(target)
        model=available.get(impl["modelId"])
        require(model is not None,"Unknown model")
        graphs={w:read(root/"apps"/w/"app.json") for w in model["workflows"]}
        form=model_form(root,model,graphs)
        matches=[m for m in form["modes"] if m["id"]==impl["modeId"]]
        require(len(matches)==1,"Unknown or ambiguous model mode")
        mode=matches[0]
        require(set(mode["workflowIds"])<=set(graphs),"Model mode references foreign workflow")
        # Reference-count routing remains model-owned. An app cannot accidentally
        # advertise only a subset of a mode's executable branches.
        require(set(impl["workflowIds"])==set(mode["workflowIds"]),"Workflow IDs must match the complete model mode")
        _,variants=mode_variants(root,model,mode,graphs)
        require(set(impl["variants"])<=set(variants),"Unsupported variant")
        require(impl["defaultVariant"] in impl["variants"],"Default variant not allowed")
        selected=[graphs[w] for w in mode["workflowIds"]]
        require(manifest["status"]!="ready" or all(g["status"]=="ready" for g in selected),"Ready app references draft workflow")
        output_kinds=sorted({o["type"] for g in selected for o in g["outputs"]})
        require(manifest["category"] in output_kinds,"App category must match an output media kind")
        result.append({**impl,"modelName":model["name"],"fields":mode["fields"],
                       "constraints":mode["constraints"],"outputKinds":output_kinds,
                       "batch":mode.get("batch"),"formVersion":form["version"]})
    require(manifest["defaultImplementation"] in ids,"Unknown default implementation")
    return {**manifest,"implementations":result}

_CACHE={}

def schema_for(app_root):
    """The schema checked in with the app folders being read (the default root: the repository copy)."""
    path=Path(app_root)/"schema"/"app.schema.json"
    return path if path.is_file() else SCHEMA

def fingerprint(*roots):
    """Identity of every file under the roots (path, inode, size, mtime). Deploys replace files, so any
    change gives a new fingerprint; a missing root raises like the uncached read would."""
    import os
    seen=[]
    for base in roots:
        for top,dirs,files in os.walk(base):
            dirs[:]=sorted(d for d in dirs if d not in SKIP_DIRS)  # Node packages: never read by the catalog
            for name in sorted(files)+dirs:
                st=os.lstat(os.path.join(top,name))
                seen.append((os.path.relpath(os.path.join(top,name),base),st.st_ino,st.st_size,st.st_mtime_ns,st.st_mode))
    return hashlib.sha256(repr(seen).encode()).hexdigest()

def catalog(app_root=APP_ROOT,registry=REGISTRY):
    """Read checked-in app folders only; draft entries are not executable. FMEA F0: the validated catalog is
    reused while no file under the app root, the registry or the schema changes (measured 2026-12-12: the
    uncached build is 190-400 ms per call, which made submit-time validation slow). Callers get a copy."""
    key=(str(app_root),str(registry))
    mark=fingerprint(app_root,registry)
    hit=_CACHE.get(key)
    if hit is None or hit[0]!=mark:
        hit=(mark,_build_catalog(app_root,registry));_CACHE[key]=hit
    return json.loads(hit[1])

def _build_catalog(app_root,registry):
    root=Path(app_root)
    schema_path=schema_for(root)
    entries=[];templates=[]
    Draft202012Validator.check_schema(strict_read(schema_path))
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or folder.name in RESERVED:continue
        if folder.is_symlink():raise ValueError("Symlinked app folder")
        path=folder/"app.json"
        template=folder/"template.json"
        require(not path.is_symlink() and not template.is_symlink() and path.is_file()!=template.is_file(),"Exactly one safe app/template manifest required: "+folder.name)
        if template.is_file():templates.append((folder.name,strict_read(template)))
        else:entries.append(validate_manifest(strict_read(path),registry,folder_id=folder.name,schema_path=schema_path))
    bases={a["id"]:a for a in entries}
    if templates:
        tschema=strict_read(schema_path.with_name("template.schema.json"))
        Draft202012Validator.check_schema(tschema)
        entries.extend(compile_template(t,bases,tschema,folder) for folder,t in templates)
    entries.sort(key=lambda a:a["id"])
    encoded=json.dumps(entries,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    return json.dumps({"contractVersion":1,"catalogRevision":hashlib.sha256(encoded).hexdigest(),"apps":entries})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["validate","catalog","generate"])
    parser.add_argument("--app",help="Derived app ID for generate")
    args=parser.parse_args()
    value=catalog()
    if args.command=="generate":
        require(args.app is not None,"Generate requires --app")
        entry=next((a for a in value["apps"] if a["id"]==args.app and "template" in a),None)
        require(entry is not None,"Unknown template")
        print(json.dumps(entry,ensure_ascii=True,indent=2,sort_keys=True))
    elif args.command=="catalog":print(json.dumps(value,ensure_ascii=True,indent=2))
    else:print(f"{len(value['apps'])} creative apps; contract and references valid")
if __name__=="__main__":main()