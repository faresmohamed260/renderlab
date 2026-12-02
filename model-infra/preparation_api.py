"""Authenticated CPU-only workflow preparation; model code lives in model folders."""
import hmac
import json
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from preparation_contract import catalog, load_processor, prepare_model, legacy_response

MAX_BODY = 32 * 1024 * 1024

def make_app(legacy_model_id=None):
    token = os.environ.get("RENDERLAB_INFERENCE_TOKEN")
    if not token:
        raise RuntimeError("Missing inference auth")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def auth(request, call_next):
        if not hmac.compare_digest(request.headers.get("Authorization",""), "Bearer " + token):
            return JSONResponse({"error":"unauthorized"},status_code=401)
        return await call_next(request)

    @app.get("/health")
    async def health():
        entries = catalog()
        info = {mid: {"workflows":m["workflows"],"preprocessing":bool(m.get("preprocessor"))}
                for mid,m in entries.items()}
        result = {"service":"workflow-preparation","models":info,"gpu_required":False}
        if legacy_model_id:
            result.update({"model":entries[legacy_model_id]["name"]})
            proc = load_processor(legacy_model_id)
            if hasattr(proc,"capabilities"):
                result.update(proc.capabilities())
        return result

    @app.post("/prepare")
    async def endpoint(request: Request):
        try:
            chunks = bytearray()
            async for chunk in request.stream():
                chunks.extend(chunk)
                if len(chunks)>MAX_BODY:
                    return JSONResponse({"error":"Request exceeds 32 MiB"},status_code=413)
            data = json.loads(chunks)
            if not isinstance(data,dict):
                raise ValueError("Expected JSON object")
            if legacy_model_id and "model_id" not in data:
                result = await run_in_threadpool(prepare_model,legacy_model_id,data)
                return legacy_response(result,data.get("format","legacy"))
            return await run_in_threadpool(prepare_model,data["model_id"],data["inputs"])
        except (ValueError,TypeError,KeyError):
            return JSONResponse({"error":"Invalid model or workflow inputs"},status_code=422)
        except RuntimeError as exc:
            return JSONResponse({"error":str(exc)},status_code=503)
    return app
