"""Shared model definitions and preparation contract. Configuration is trusted checked-in code."""
import importlib.util
import json
import re
from pathlib import Path

ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
LOCAL = Path(__file__).resolve().parent.parent / "workflow-registry"
REGISTRY = LOCAL if (LOCAL / "models").is_dir() else Path("/opt/renderlab/registry")

def catalog(root=REGISTRY):
    root = Path(root)
    entries, owned = {}, set()
    for folder in sorted((root / "models").iterdir()):
        if not folder.is_dir() or not (folder / "model.json").is_file():
            continue
        info = json.loads((folder / "model.json").read_text(encoding="utf-8"))
        mid = info["id"]
        if not isinstance(mid,str) or not ID.fullmatch(mid) or mid != folder.name:
            raise ValueError("Invalid model definition")
        workflows = info["workflows"]
        if not isinstance(workflows,list) or not workflows or len(set(workflows)) != len(workflows):
            raise ValueError("Invalid workflow list")
        for wid in workflows:
            if not isinstance(wid,str) or not ID.fullmatch(wid) or wid in owned:
                raise ValueError("Invalid or duplicate model workflow")
            manifest = json.loads((root/"apps"/wid/"app.json").read_text(encoding="utf-8"))
            if manifest["id"] != wid or manifest["pack"] != info["pack"]:
                raise ValueError("Workflow does not match model")
            owned.add(wid)
        proc = info.get("preprocessor")
        if proc is not None and (proc != "preparation.py" or not (folder/proc).is_file()):
            raise ValueError("Invalid processor")
        entries[mid] = info
    return entries

def load_processor(mid, root=REGISTRY):
    info = catalog(root).get(mid)
    if not info or not info.get("preprocessor"):
        raise ValueError("No registered preprocessor")
    path = Path(root)/"models"/mid/info["preprocessor"]
    spec = importlib.util.spec_from_file_location("renderlab_processor_"+mid.replace("-","_"),path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def prepare_model(mid, inputs, root=REGISTRY):
    if not isinstance(mid,str) or not ID.fullmatch(mid) or not isinstance(inputs,dict):
        raise ValueError("Expected model_id and inputs")
    root = Path(root)
    info = catalog(root).get(mid)
    if not info:
        raise ValueError("Unknown model")
    if info.get("preprocessor"):
        result = load_processor(mid,root).preprocess(inputs)
    else:
        result = {"workflow_id":inputs.get("workflow_id"),"values":inputs.get("values",{}),
                  "uploads":inputs.get("uploads",[]),"metadata":{}}
    if not isinstance(result,dict) or result.get("workflow_id") not in info["workflows"]:
        raise ValueError("Workflow not registered for model")
    manifest = json.loads((root/"apps"/result["workflow_id"]/"app.json").read_text(encoding="utf-8"))
    fields = {v["id"]:v for v in manifest["inputs"]}
    values,uploads,metadata = (result.get(k) for k in ("values","uploads","metadata"))
    media = ("image","video","audio")
    if not isinstance(values,dict) or not isinstance(uploads,list) or not isinstance(metadata,dict):
        raise ValueError("Invalid preparation result")
    if any(k not in fields or fields[k]["type"] in media for k in values):
        raise ValueError("Unknown or file-valued scalar input")
    seen = set()
    for item in uploads:
        if not isinstance(item,dict) or set(item) != {"input_id","file_path","content_type","data_base64"}:
            raise ValueError("Invalid prepared upload")
        key = item["input_id"]
        if key in seen or key not in fields or fields[key]["type"] not in media:
            raise ValueError("Invalid or duplicate file input")
        name = item["file_path"]
        if not isinstance(name,str) or "/" in name or "\\" in name or name in ("",".",".."):
            raise ValueError("Invalid asset filename")
        if not isinstance(item["data_base64"],str) or not isinstance(item["content_type"],str):
            raise ValueError("Invalid asset data")
        seen.add(key)
    for key,field in fields.items():
        if field["type"] in media and key not in seen:
            raise ValueError("Missing required file input")
        if field.get("required") and field["type"] not in media and key not in values and "default" not in field:
            raise ValueError("Missing required scalar input")
    return {"model_id":mid,"workflow_id":result["workflow_id"],"values":values,"uploads":uploads,"metadata":metadata}

def legacy_response(result, fmt="legacy", root=REGISTRY):
    """Temporary adapter, not a second workflow builder."""
    from copy import deepcopy
    if fmt not in ("legacy","registry"):
        raise ValueError("Invalid preparation format")
    result = deepcopy(result)
    result.update(result["metadata"])
    if fmt == "legacy":
        folder = Path(root)/"apps"/result["workflow_id"]
        manifest = json.loads((folder/"app.json").read_text(encoding="utf-8"))
        graph = json.loads((folder/manifest["workflow"]).read_text(encoding="utf-8"))
        values = {**result["values"],**{u["input_id"]:u["file_path"] for u in result["uploads"]}}
        for field in manifest["inputs"]:
            if field["id"] in values:
                for binding in field.get("bind",[]):
                    if binding.get("template"):
                        raise ValueError("Legacy templates unsupported")
                    graph[binding["node"]]["inputs"][binding["field"]] = values[field["id"]]
        result["workflow"] = graph
    return result

def deployment_dependencies(root=REGISTRY):
    requirements,secrets = [],{}
    for info in catalog(root).values():
        if not info.get("preprocessor"):
            continue
        for req in info.get("requirements",[]):
            if not isinstance(req,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+(?:==[A-Za-z0-9_.+-]+)?",req):
                raise ValueError("Invalid processor dependency")
            if req not in requirements:
                requirements.append(req)
        for secret in info.get("secrets",[]):
            if not re.fullmatch(r"renderlab-[a-z0-9-]+",secret["name"]) or not re.fullmatch(r"[A-Z0-9_]+",secret["key"]) or type(secret.get("enabled")) is not bool:
                raise ValueError("Invalid secret declaration")
            if secret["name"] in secrets and secrets[secret["name"]] != secret:
                raise ValueError("Conflicting secret declaration")
            secrets[secret["name"]] = secret
    return requirements,list(secrets.values())


def qualification_cases(root=REGISTRY):
    """Collect model-owned qualification fixtures for the original lab engine."""
    root = Path(root)
    cases, ids = [], set()
    for mid, info in catalog(root).items():
        path = root / "models" / mid / "tests" / "cases.json"
        if not path.is_file():
            continue
        for case in json.loads(path.read_text(encoding="utf-8"))["cases"]:
            cid = case["id"]
            if not isinstance(cid,str) or not ID.fullmatch(cid) or cid in ids or case["app"] not in info["workflows"]:
                raise ValueError("Invalid model qualification case")
            ids.add(cid)
            for key, val in case.get("values",{}).items():
                if isinstance(val,str) and val.startswith("asset:"):
                    relative = val[6:]
                    fixture = path.parent / "fixtures" / relative
                    if not relative or "/" in relative or "\\" in relative or relative in (".","..") or not fixture.is_file():
                        raise ValueError("Invalid qualification fixture")
                    case["values"][key] = "asset:" + mid + "/tests/fixtures/" + relative
            cases.append(case)
    return cases
