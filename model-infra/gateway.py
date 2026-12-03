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
from datetime import datetime, timezone
from urllib.request import urlopen
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, web, ClientError
from submission_keys import atomic_json, reserve, claim_path, load_json, CLAIMS
import model_manager
from recovery_evidence import build_manifest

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


def native_timing(job, history):
    """Use only the exact prompt's native ComfyUI execution lifecycle events."""
    job_id = job["id"]
    if not isinstance(history, dict):
        return {}
    entry = history.get(job_id)
    if not isinstance(entry, dict) or not isinstance(entry.get("status"), dict):
        return {}
    terminal_event = {"succeeded": "execution_success", "failed": "execution_error",
                      "canceled": "execution_interrupted"}.get(job.get("status"))
    if not terminal_event:
        return {}
    messages = entry["status"].get("messages")
    if not isinstance(messages, list):
        return {}
    start = end = None
    for item in messages:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            continue
        kind, data = item
        if not isinstance(data, dict) or data.get("prompt_id") != job_id:
            continue
        ts = data.get("timestamp")
        if type(ts) is not int or not 0 < ts < 253402300799999:
            continue
        if kind == "execution_start" and start is None:
            start = ts
        if kind == terminal_event:
            end = ts
    if start is None or end is None or end < start:
        return {}
    def iso(ms):
        return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()
    return {"started_at": iso(start), "completed_at": iso(end)}


def record_terminal(job):
    """Enrich the terminal receipt from ComfyUI history, without delaying recovery on failure."""
    if job.get("status") not in FINAL:
        return False
    job_id = job["id"]
    old = read_receipt(job_id)
    if old is not None:
        job.update(old)
        return True
    if job.get("status") == "succeeded" or not job.get("started_at") or not job.get("completed_at"):
        try:
            comfy = os.environ.get("RENDERLAB_COMFY_URL", "http://127.0.0.1:8188").rstrip("/")
            with urlopen(f"{comfy}/history/{job_id}", timeout=5) as response:
                history = json.load(response)
            if not job.get("started_at") or not job.get("completed_at"):
                job.update(native_timing(job, history))
            if job.get("status") == "succeeded":
                marker=load_json(RECEIPTS.parent/"scratch-epoch.json")
                if marker:
                    manifest=build_manifest(job,history,RECEIPTS.parent/"scratch-v1/output",marker["epoch"])
                    atomic_json(RECEIPTS.parent/"recovery"/(job_id+".json"),manifest)
        except (OSError, ValueError, OverflowError, TypeError, KeyError, AttributeError):
            log.warning("Native execution or recovery evidence unavailable for job %s", job_id)
    saved = save_receipt(job)
    # Both the hold and HTTP poll may observe completion. Return the committed
    # receipt if the other observer won the race; never change terminal identity.
    if saved:
        job.update(read_receipt(job_id) or {})
    return saved


async def commit(app):
    await asyncio.to_thread(app["commit_state"])


async def track(app, job):
    job_id = job.get("id")
    if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", job_id):
        raise ValueError("Invalid upstream job identifier")
    if await asyncio.to_thread(record_terminal, job):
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
        epoch = app.get("scratch_epoch")
        reserve(key, epoch)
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
            atomic_json(path, {"phase": "accepted", "job_id": job["id"], **({"scratch_epoch": epoch} if epoch else {})})
            try:
                await commit(app)
                await track(app, job)
                data = json.dumps(job).encode()
            except Exception:
                log.exception("Render accepted but native hold setup failed")
                return failure(503, "tracking_setup_failed", "Render accepted; recover using job ID", {"job_id": job["id"]})
        elif 400 <= status < 500:
            atomic_json(path, {"phase": "refused", "upstream_status": status, **({"scratch_epoch": epoch} if epoch else {})})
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
                    data = json.dumps(job).encode()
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


def make_app(commit_state, spawn_hold, scratch_epoch=None):
    if not TOKEN:
        raise RuntimeError("RENDERLAB_INFERENCE_TOKEN required")
    app = web.Application(middlewares=[auth], client_max_size=100 * 1024 * 1024)
    app["commit_state"] = commit_state
    app["spawn_hold"] = spawn_hold
    app["scratch_epoch"] = scratch_epoch
    app.router.add_post("/models/prepare", model_manager.prepare)
    app.router.add_get("/models/status", model_manager.status)
    app.router.add_get("/models/inventory", model_manager.models)
    app.router.add_route("*", "/{tail:.*}", forward)
    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    return app
