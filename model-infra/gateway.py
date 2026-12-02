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

from aiohttp import ClientSession, ClientTimeout, web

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
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as file:
        json.dump(job, file, separators=(",", ":"))
        file.flush()
        os.fsync(file.fileno())
    tmp.replace(path)
    return True


async def observe(app, job_id):
    """Record completion while this worker is alive; never dispatch or retry renders."""
    deadline = time.monotonic() + 24 * 3600
    expired_count = 0
    try:
        while time.monotonic() < deadline:
            try:
                async with app["session"].get(f"{PROXY}/api/v2/jobs/{job_id}",
                                             timeout=ClientTimeout(total=15)) as res:
                    if res.status == 200:
                        job = await res.json()
                        if job.get("id") == job_id and save_receipt(job):
                            return
                        if job.get("status") == "expired":
                            expired_count += 1
                            # Proxy can race a job's queue -> history transition.
                            if expired_count >= 4:
                                return
                        else:
                            expired_count = 0
            except (OSError, asyncio.TimeoutError, ValueError):
                log.warning("Receipt lookup failed for %s", job_id)
            await asyncio.sleep(2)
    finally:
        app["observers"].pop(job_id, None)


def track(app, job):
    job_id = job.get("id")
    if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", job_id):
        return
    if save_receipt(job) or job.get("status") == "expired":
        return
    if job_id not in app["observers"]:
        app["observers"][job_id] = asyncio.create_task(observe(app, job_id))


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
                    track(request.app, job)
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
    app["observers"] = {}


async def cleanup(app):
    tasks = list(app["observers"].values())
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await app["session"].close()


def make_app():
    if not TOKEN:
        raise RuntimeError("RENDERLAB_INFERENCE_TOKEN required")
    app = web.Application(middlewares=[auth], client_max_size=100 * 1024 * 1024)
    app.router.add_route("*", "/{tail:.*}", forward)
    app.on_startup.append(startup)
    app.on_cleanup.append(cleanup)
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    web.run_app(make_app(), host="0.0.0.0", port=8000)
