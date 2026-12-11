"""Authenticated CPU-only workflow preparation; model code lives in model folders."""
import hmac
import json
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from preparation_contract import catalog, prepare_model, warm_processors

MAX_BODY = 32 * 1024 * 1024

def make_app():
    token = os.environ.get("RENDERLAB_INFERENCE_TOKEN")
    if not token:
        raise RuntimeError("Missing inference auth")
    if os.environ.get("RENDERLAB_PREP_WARM") == "1":  # Oracle host (P7): preload at start, not on first request
        warm_processors()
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
            return await run_in_threadpool(prepare_model,data["model_id"],data["inputs"])
        except (ValueError,TypeError,KeyError):
            return JSONResponse({"error":"Invalid model or workflow inputs"},status_code=422)
        except RuntimeError as exc:
            # FMEA F10: the observed cause as a code (prompt_*); the caller shows a fixed message for it.
            code = getattr(exc, "code", None)
            code = code if isinstance(code, str) and code.startswith("prompt_") else "prompt_failed"
            return JSONResponse({"error":str(exc),"code":code},status_code=503)
    return app
