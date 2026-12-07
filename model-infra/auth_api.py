"""Narrow authenticated RenderLab API; ASGI factory, not a deployment."""
import base64
import binascii
import json
import os
import re
from threading import BoundedSemaphore
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware

from auth_boundary import (AuthError, BadRequest, SupabaseIdentity,
                           authenticate_session, native_request, uuid_text)

READ_ACTIONS = frozenset({"app_catalog", "app_validate", "app_get", "list", "get", "batch_get"})
CREATIVE_ACTIONS = frozenset({"app_run", "app_recover"})
MAX_BODY = 16 * 1024 * 1024
MAX_MEDIA = 32 * 1024 * 1024
RUN_ID = re.compile(r"\d{8}-\d{9}-[0-9a-f]{4}")
MEDIA_NAME = re.compile(r"(?:input|out)-[a-z0-9_-]+\.(?:png|jpe?g|webp)")
MEDIA_TYPES = {"png": "image/png", "jpg": "image/jpeg",
               "jpeg": "image/jpeg", "webp": "image/webp"}


def media_view(value):
    """Project only native archive URLs, not arbitrary client strings or live previews."""
    if isinstance(value, list):
        return [media_view(x) for x in value]
    if not isinstance(value, dict):
        return value
    projected = {k: media_view(v) for k, v in value.items()}
    file = value.get("file")
    url = value.get("url")
    if isinstance(file, str) and MEDIA_NAME.fullmatch(file) and isinstance(url, str):
        match = re.fullmatch(r"/api/history/(\d{8}-\d{9}-[0-9a-f]{4})/files/([^/]+)", url)
        if match and match[2] == file:
            projected["url"] = f"/v1/media/{match[1]}/{file}"
    # Preview is not an archived object and the serialized history service
    # cannot provide a live preview through this API.
    if isinstance(value.get("id"), str) and RUN_ID.fullmatch(value["id"]) and "preview" in value:
        projected["preview"] = None
    return projected


def decode_media(value, name):
    if type(value) is not dict or set(value) != {"data_base64", "content_type"}:
        raise ValueError("Invalid native media response")
    mime = MEDIA_TYPES[name.rsplit(".", 1)[1]]
    encoded = value["data_base64"]
    if (value["content_type"] != mime or not isinstance(encoded, str)
            or len(encoded) > 4 * ((MAX_MEDIA + 2) // 3)):
        raise ValueError("Invalid or oversized native media")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError("Invalid native media encoding") from None
    if not data or len(data) > MAX_MEDIA:
        raise ValueError("Invalid or oversized native media")
    valid = (mime == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n")
             or mime == "image/jpeg" and data.startswith(b"\xff\xd8\xff")
             or mime == "image/webp" and len(data) >= 12
             and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    if not valid:
        raise ValueError("Native image signature mismatch")
    return data, mime



def error(status, message):
    return JSONResponse({"error": message}, status_code=status,
                        headers={"Cache-Control": "no-store"})


def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate field")
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError("Nonfinite JSON number")


async def read_body(request):
    if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
        raise BadRequest("JSON body required")
    raw = bytearray()
    try:
        async for chunk in request.stream():
            if len(raw) + len(chunk) > MAX_BODY:
                raise BadRequest("Request too large")
            raw.extend(chunk)
        return json.loads(raw, object_pairs_hook=strict_object, parse_constant=reject_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise BadRequest("Invalid or oversized JSON request") from None


def create_app(provider, session_active, invoke, *, allowed_origins=(), qualification_users=()):
    # Explicit QA user IDs are server configuration, never request parameters.
    qualified = frozenset(uuid_text(x) for x in qualification_users)
    writer = BoundedSemaphore(1)
    origins = tuple(allowed_origins)
    for origin in origins:
        url = urlsplit(origin)
        if (url.scheme not in ("http", "https") or not url.netloc or url.username
                or url.password or url.path or url.query or url.fragment or "*" in origin
                or url.scheme == "http" and url.hostname not in ("localhost", "127.0.0.1", "::1")):
            raise ValueError("Explicit HTTPS or loopback origin required")
    if qualified and any(urlsplit(x).hostname not in ("localhost", "127.0.0.1", "::1") for x in origins):
        raise ValueError("Creative qualification requires loopback origins")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(origins),
                           allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"],
                           allow_credentials=False, max_age=300, expose_headers=["Content-Disposition"])

    @app.middleware("http")
    async def boundary_headers(request, call_next):
        if request.headers.get("origin") and request.headers["origin"] not in origins:
            return error(403, "Origin not allowed")
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    async def identity_for(request):
        values = request.headers.getlist("authorization")
        if len(values) != 1:
            raise AuthError("Authentication required")
        return await run_in_threadpool(authenticate_session, provider, values[0],
                                       session_active=session_active)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/v1/session")
    async def session(request: Request):
        try:
            identity = await identity_for(request)
            return {"userId": identity.user_id, "assurance": identity.assurance}
        except AuthError as exc:
            return error(exc.status, str(exc))

    @app.post("/v1/actions")
    async def actions(request: Request):
        try:
            identity = await identity_for(request)
            body = await read_body(request)
            payload = native_request(identity, body)
            mutation = payload["action"] in CREATIVE_ACTIONS
            if payload["action"] not in READ_ACTIONS and not (
                    mutation and identity.user_id in qualified):
                raise BadRequest("Action not enabled")
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        # Qualification intentionally waits on the existing single writer.
        # No new job engine, raw Modal call IDs, or automatic retry.
        if mutation and not writer.acquire(blocking=False):
            return error(409, "Creative action in progress; inspect the original key")
        try:
            result = await run_in_threadpool(invoke, payload)
            return {"result": media_view(result) if identity.user_id in qualified else result}
        except Exception:
            if mutation:
                return error(502, "Creative action not confirmed; inspect the original key before recovery")
            return error(502, "Backend request failed")
        finally:
            if mutation:
                writer.release()

    @app.get("/v1/media/{run_id}/{filename}")
    async def media(request: Request, run_id: str, filename: str):
        try:
            identity = await identity_for(request)
            if identity.user_id not in qualified:
                return error(404, "Media not found")
            if not RUN_ID.fullmatch(run_id) or not MEDIA_NAME.fullmatch(filename):
                return error(404, "Media not found")
            payload = native_request(identity, {"action": "file", "id": run_id, "file": filename})
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        try:
            result = await run_in_threadpool(invoke, payload)
            if result is None:
                return error(404, "Media not found")
            data, mime = decode_media(result, filename)
            return Response(data, media_type=mime,
                            headers={"Content-Disposition": f'inline; filename="{filename}"',
                                     "Cross-Origin-Resource-Policy": "same-origin",
                                     "Cache-Control": "private, no-store"})
        except Exception:
            return error(502, "Media unavailable")

    return app


def build_runtime():
    """Server-only configuration; no credentials in source or browser."""
    import modal
    ref = os.environ["RENDERLAB_SUPABASE_REF"]
    provider = SupabaseIdentity(ref, os.environ["RENDERLAB_SUPABASE_PUBLISHABLE_KEY"])

    def invoke(payload):
        return modal.Function.from_name("renderlab-history", "history_action",
                                        environment_name="main").remote(payload)

    origins = tuple(x.strip() for x in os.environ.get("RENDERLAB_AUTH_ALLOWED_ORIGINS", "").split(",") if x.strip())
    qualification_users = tuple(x.strip() for x in
        os.environ.get("RENDERLAB_AUTH_QUALIFICATION_USERS", "").split(",") if x.strip())
    return create_app(provider, None, invoke, allowed_origins=origins,
                      qualification_users=qualification_users)
