"""Freefield-derived gateway; ComfyUI remains the only render scheduler.

MIT upstream: neuregex/freefield b9540bc7, infra/gateway.py.
Terminal receipts are local to the single GPU worker and its persistent volume.
"""
import asyncio
import hmac
import json
import logging
import os
import re
import time
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, web, ClientError
from submission_keys import atomic_json, reserve, claim_path, load_json, CLAIMS
import model_manager

PROXY = os.environ.get("RENDERLAB_PROXY_URL", "http://127.0.0.1:8189")
HOP = {"host", "authorization", "content-length", "transfer-encoding",
       "connection", "keep-alive", "content-encoding", "proxy-authorization",
       "modal-key", "modal-secret", "modal-authorization"}
TOKEN = os.environ.get("RENDERLAB_INFERENCE_TOKEN", "")
RECEIPTS = Path(os.environ.get("RENDERLAB_RECEIPTS", "/data/receipts"))
FINAL = {"succeeded", "failed", "canceled"}
JOB = re.compile(r"^/api/v2/jobs/([0-9a-fA-F-]{36})$")
log = logging.getLogger("renderlab.gateway")


def receipt_path(job_id):
    if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", job_id):
        raise ValueError("Invalid job identifier")
    return RECEIPTS / (job_id + ".json")


def read_receipt(job_id):
    try:
        return json.loads(receipt_path(job_id).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def save_receipt(job):
    if job.get("status") not in FINAL:
        return False
    # An output-less success can be legitimate for non-media workflows.
    path = receipt_path(job["id"])
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        atomic_json(path, job)
    return True


async def commit(app):
    await asyncio.to_thread(app["commit_state"])


async def track(app, job):
    job_id = job.get("id")
    if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", job_id):
        raise ValueError("Invalid upstream job identifier")
    if save_receipt(job):
        await commit(app)
        app["holding"].discard(job_id)
        return
    if job.get("status") == "expired" or job_id in app["holding"]:
        return
    app["holding"].add(job_id)
    try:
        await asyncio.to_thread(app["spawn_hold"], job_id)
    except Exception:
        app["holding"].discard(job_id)
        raise


def failure(status, code, message, details=None):
    err = {"code": code, "message": message}
    if details is not None:
        err["details"] = details
    return web.json_response({"error": err}, status=status)


async def submit(request, headers):
    key = request.headers.get("Idempotency-Key")
    if not key or len(key) > 200:
        return failure(422, "invalid_idempotency_key", "A unique Idempotency-Key is required")
    raw = await request.read()
    app = request.app
    async with app["submit_lock"]:
        path = claim_path(key)
        existing = load_json(path)
        if existing is not None:
            details = {"job_id": existing["job_id"]} if existing.get("job_id") else {"submission": "unknown"}
            return failure(422, "idempotency_key_reuse", "Key already claimed; no render was resubmitted", details)
        if len(app["holding"]) >= 16:
            app["holding"].difference_update([j for j in app["holding"] if read_receipt(j) is not None])
            if len(app["holding"]) >= 16:
                return failure(429, "concurrency_limit_exceeded", "Too many active jobs")
        reserve(key)
        try:
            await commit(app)
        except Exception:
            log.exception("Claim commit failed")
            return failure(503, "claim_commit_failed", "Render was not forwarded; do not reuse this key")
        try:
            async with app["session"].post(f"{PROXY}/api/v2/jobs", headers=headers, data=raw,
                                           timeout=ClientTimeout(total=60)) as upstream:
                data = await upstream.read()
                status = upstream.status
                response_headers = {k: v for k, v in upstream.headers.items() if k.lower() not in HOP}
        except (OSError, ClientError, asyncio.TimeoutError):
            return failure(503, "submission_unknown", "Submission outcome unknown; durable claim retained")
        if status in (200, 201):
            job = json.loads(data)
            atomic_json(path, {"phase": "accepted", "job_id": job["id"]})
            try:
                await commit(app)
                await track(app, job)
            except Exception:
                log.exception("Render accepted but native hold setup failed")
                return failure(503, "tracking_setup_failed", "Render accepted; recover using job ID", {"job_id": job["id"]})
        elif 400 <= status < 500:
            atomic_json(path, {"phase": "refused", "upstream_status": status})
            try:
                await commit(app)
            except Exception:
                log.exception("Refusal commit failed")
        return web.Response(status=status, body=relink(data, request), headers=response_headers)

def relink(data, request):
    return data.replace(PROXY.encode(), f"https://{request.host}".encode())


@web.middleware
async def auth(request, handler):
    if not TOKEN or not hmac.compare_digest(
        request.headers.get("Authorization", ""), f"Bearer {TOKEN}"
    ):
        return web.json_response({"error": "unauthorized"}, status=401)
    return await handler(request)


async def forward(request):
    if not request.path.startswith("/api/v2/"):
        raise web.HTTPNotFound()
    if request.method in ("POST", "PUT") and request.path.endswith("/from-path"):
        raise web.HTTPForbidden()

    match = JOB.fullmatch(request.path)
    if request.method == "GET" and match:
        receipt = read_receipt(match.group(1))
        if receipt is not None:
            return web.Response(body=relink(json.dumps(receipt).encode(), request),
                                content_type="application/json")

    session = request.app["session"]
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}

    if request.method == "POST" and request.path == "/api/v2/jobs":
        return await submit(request, headers)

    async def body():
        async for chunk in request.content.iter_chunked(65536):
            yield chunk

    async with session.request(request.method, f"{PROXY}{request.rel_url}",
                               headers=headers, data=body() if request.can_read_body else None,
                               allow_redirects=False) as upstream:
        passthrough = {k: v for k, v in upstream.headers.items() if k.lower() not in HOP}
        if upstream.content_type == "application/json":
            data = await upstream.read()
            is_submit = request.method == "POST" and request.path == "/api/v2/jobs"
            is_status = request.method == "GET" and match
            if upstream.status in (200, 201) and (is_submit or is_status):
                job = json.loads(data)
                if isinstance(job, dict):
                    await track(request.app, job)
            return web.Response(status=upstream.status, body=relink(data, request), headers=passthrough)
        response = web.StreamResponse(status=upstream.status, headers=passthrough)
        await response.prepare(request)
        async for chunk in upstream.content.iter_any():
            await response.write(chunk)
        await response.write_eof()
        return response


async def startup(app):
    RECEIPTS.mkdir(parents=True, exist_ok=True)
    app["session"] = ClientSession(timeout=ClientTimeout(total=None, sock_connect=30))
    CLAIMS.mkdir(parents=True, exist_ok=True)
    app["holding"] = set()
    app["submit_lock"] = asyncio.Lock()
    app["model_manager"] = model_manager.ModelManager(app["session"], os.environ.get("RENDERLAB_COMFY_URL", "http://127.0.0.1:8188"))


async def cleanup(app):
    await app["session"].close()


def make_app(commit_state, spawn_hold):
    if not TOKEN:
        raise RuntimeError("RENDERLAB_INFERENCE_TOKEN required")
    app = web.Application(middlewares=[auth], client_max_size=100 * 1024 * 1024)
    app["commit_state"] = commit_state
    app["spawn_hold"] = spawn_hold
    app.router.add_post("/models/prepare", model_manager.prepare)
    app.router.add_get("/models/status", model_manager.status)
    app.router.add_get("/models/inventory", model_manager.models)
    # Deprecated compatibility aliases; canonical routes are /models/*.
    app.router.add_post("/freefield/prepare", model_manager.prepare)
    app.router.add_get("/freefield/status", model_manager.status)
    app.router.add_get("/freefield/models", model_manager.models)
    app.router.add_route("*", "/{tail:.*}", forward)
    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    return app
