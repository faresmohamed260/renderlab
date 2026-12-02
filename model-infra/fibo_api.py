"""On-demand CPU API; all rendering stays on the existing GPU gateway."""
import hmac
import json
import os
import subprocess
import sys
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from fibo_workflows import prepare

ROOT = Path(__file__).resolve().parent
MAX_BODY = 32 * 1024 * 1024

def write_vgl(data):
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("Gemini is not configured; use manual VGL")
    try:
        child = subprocess.run([sys.executable, str(ROOT / "fibo_vgl_worker.py")],
                               input=json.dumps(data), capture_output=True,
                               text=True, timeout=240, check=False)
        result = json.loads(child.stdout)
    except (ValueError, OSError, subprocess.TimeoutExpired):
        raise RuntimeError("Gemini VGL writer failed or timed out") from None
    if child.returncode or not isinstance(result, dict) or "error" in result or not result.get("json_instruction"):
        # Worker returns sanitized errors only. Never expose stderr/provider request.
        raise RuntimeError(result.get("error", "Gemini VGL writer failed") if isinstance(result, dict) else "Gemini VGL writer failed")
    return result

def make_app():
    token = os.environ.get("RENDERLAB_INFERENCE_TOKEN")
    if not token:
        raise RuntimeError("Missing inference auth")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def auth(request, call_next):
        if not hmac.compare_digest(request.headers.get("Authorization", ""), "Bearer " + token):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)

    @app.get("/health")
    async def health():
        return {"model": "FIBO 2.0 Edit Turbo INT8", "manual_vgl": True,
                "gemini_configured": bool(os.environ.get("GEMINI_API_KEY")), "gpu_required": False}

    @app.post("/prepare")
    async def prepare_endpoint(request: Request):
        try:
            chunks = bytearray()
            async for chunk in request.stream():
                chunks.extend(chunk)
                if len(chunks) > MAX_BODY:
                    return JSONResponse({"error": "Request exceeds 32 MiB"}, status_code=413)
            data = json.loads(chunks)
            result = await run_in_threadpool(prepare, data, write_vgl)
            return result
        except (ValueError, TypeError, KeyError):
            return JSONResponse({"error": "Invalid FIBO inputs or VGL JSON"}, status_code=422)
        except RuntimeError as exc:
            return JSONResponse({"error": str(exc)}, status_code=503)
    return app
