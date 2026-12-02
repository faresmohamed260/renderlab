"""Minimal Freefield-derived forwarding gateway; no render scheduling.
Based on neuregex/freefield infra/gateway.py (MIT), upstream b9540bc7.
The bearer token is for trusted backend clients only, never browsers.
"""
import hmac
import os
from aiohttp import ClientSession, ClientTimeout, web

PROXY = "http://127.0.0.1:8189"
HOP = {"host", "authorization", "content-length", "transfer-encoding",
       "connection", "keep-alive", "content-encoding", "proxy-authorization",
       "modal-key", "modal-secret", "modal-authorization"}
TOKEN = os.environ.get("RENDERLAB_INFERENCE_TOKEN", "")

@web.middleware
async def auth(request, handler):
    if not TOKEN or not hmac.compare_digest(
        request.headers.get("Authorization", ""), f"Bearer {TOKEN}"
    ):
        return web.json_response({"error": "unauthorized"}, status=401)
    return await handler(request)

async def forward(request):
    # Only the documented inference surface is exposed, not ComfyUI's admin API.
    if not request.path.startswith("/api/v2/"):
        raise web.HTTPNotFound()
    # Model files must be staged using the operator-only Modal function.
    if request.method in ("POST", "PUT") and request.path.endswith("/from-path"):
        raise web.HTTPForbidden()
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
            # Modal terminates TLS; Freefield discovered the SDK follows absolute links.
            public = f"https://{request.host}"
            data = (await upstream.read()).replace(PROXY.encode(), public.encode())
            return web.Response(status=upstream.status, body=data, headers=passthrough)
        response = web.StreamResponse(status=upstream.status, headers=passthrough)
        await response.prepare(request)
        async for chunk in upstream.content.iter_any():
            await response.write(chunk)
        await response.write_eof()
        return response

async def startup(app):
    app["session"] = ClientSession(timeout=ClientTimeout(total=None, sock_connect=30))
async def cleanup(app):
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
    web.run_app(make_app(), host="0.0.0.0", port=8000)
