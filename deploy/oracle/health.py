"""P7 H3 placeholder service: proves venv + systemd + (on api) Caddy HTTPS. Replaced by real services in H5."""
import json
import os
import socket
import time

STARTED = time.time()
ROLE = os.environ.get("RENDERLAB_ROLE", "unknown")


async def app(scope, receive, send):
    if scope["type"] != "http":
        return
    if scope["path"] != "/healthz":
        body, status = b'{"error":"not_found"}', 404
    else:
        body = json.dumps({"ok": True, "role": ROLE, "host": socket.gethostname(),
                           "uptime_s": int(time.time() - STARTED)}).encode()
        status = 200
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"cache-control", b"no-store")]})
    await send({"type": "http.response.body", "body": body})
