"""Headless legacy model-first contract adapter (offline contract tests)."""
import json,sys
from form_catalog import catalog,require,REGISTRY
from form_validation import validate_mode

def validate(p,dispatch=False):
    require(isinstance(p,dict) and set(p)-{"batchCount"}=={"modelId","modeId","variant","values","files"},"Invalid validation envelope")
    model=next((m for m in catalog()["models"] if m["id"]==p["modelId"]),None)
    require(model is not None,"Unknown model")
    mode=next((m for m in model["modes"] if m["id"]==p["modeId"]),None)
    require(mode is not None,"Unknown or unavailable mode")
    facts,request=validate_mode(p,model,mode,REGISTRY)
    return request if dispatch else facts
if __name__=="__main__":
    try:print(json.dumps(validate(json.load(sys.stdin))))
    except ValueError as e:print(json.dumps({"valid":False,"error":str(e)[:200]}))
    except Exception:print(json.dumps({"valid":False,"error":"Invalid form or media"}))
