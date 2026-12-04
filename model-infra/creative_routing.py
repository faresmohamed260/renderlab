"""A3 trusted offline app-to-model routing. No submission, history, or cloud calls."""
import argparse
import json
import sys
from pathlib import Path
from creative_apps import APP_ROOT, REGISTRY, catalog, require
from preparation_contract import catalog as models
from model_forms import read, model_form, mode_variants
from form_validation import validate_mode
from creative_templates import bind_inputs

def resolve(request, *, app_root=APP_ROOT, registry=REGISTRY):
    """Resolve a checked-in app into validated native inputs.

    The predicted workflow must be checked again against actual preparation in
    A4 before GPU admission. This plan is not a persisted action or receipt.
    """
    require(isinstance(request,dict),"Invalid app request")
    required={"appId","values","files"}
    optional={"implementationId","variant","batchCount","catalogRevision"}
    require(required<=set(request)<=required|optional,"Invalid app request envelope")
    c=catalog(app_root,registry)
    if "catalogRevision" in request:
        require(request["catalogRevision"]==c["catalogRevision"],"Stale app catalog")
    app=next((a for a in c["apps"] if a["id"]==request["appId"]),None)
    require(app is not None and app["status"]=="ready","Unknown or unavailable app")
    implementation=request.get("implementationId",app["defaultImplementation"])
    impl=next((i for i in app["implementations"] if i["id"]==implementation),None)
    require(impl is not None,"Unknown app implementation")
    variant=request.get("variant",impl["defaultVariant"])
    require(variant in impl["variants"],"Variant not allowed by app")
    root=Path(registry)
    model=models(root)[impl["modelId"]]
    graphs={w:read(root/"apps"/w/"app.json") for w in model["workflows"]}
    form=model_form(root,model,graphs)
    mode=next(m for m in form["modes"] if m["id"]==impl["modeId"])
    _,variants=mode_variants(root,model,mode,graphs)
    selected=[graphs[w] for w in mode["workflowIds"]]
    mode={**mode,"status":"ready" if all(g["status"]=="ready" for g in selected) else "draft",
          "transport":"preprocess" if model.get("preprocessor") else "workflow",
          "variants":[{"id":v} for v in impl["variants"] if v in variants]}
    count=request.get("batchCount",1)
    values,files=request["values"],request["files"]
    if "template" in app:values,files=bind_inputs(app,values,files)
    envelope={"modelId":model["id"],"modeId":mode["id"],"variant":variant,
              "values":values,"files":files,"batchCount":count}
    facts,native=validate_mode(envelope,model,mode,root)
    require(facts["workflowId"] in impl["workflowIds"],"Workflow not allowed by app")
    return {"contractVersion":1,"catalogRevision":c["catalogRevision"],"appId":app["id"],
            "implementationId":impl["id"],"modelId":model["id"],"modeId":mode["id"],
            "workflowId":facts["workflowId"],"variant":variant,"batchCount":count,
            "validation":facts,"modelRequest":native}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    # CLI prints route facts only; native input bytes stay in the trusted Python plan.
    try:
        result=resolve(json.loads(sys.stdin.buffer.read().decode("utf-8-sig")))
        print(json.dumps({k:v for k,v in result.items() if k!="modelRequest"},ensure_ascii=True))
    except (ValueError,TypeError,KeyError):
        print(json.dumps({"error":"Invalid or unavailable creative app route"}),file=sys.stderr)
        return 1
    return 0
if __name__=="__main__":sys.exit(main())