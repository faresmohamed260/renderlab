"""Narrow authenticated RenderLab API; ASGI factory, not a deployment."""
import json
import os
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware

from auth_boundary import (AuthError, BadRequest, SupabaseIdentity,
                           authenticate_session, native_request)

READ_ACTIONS = frozenset({"app_catalog", "app_validate", "app_get", "list", "get", "batch_get"})
MAX_BODY = 16 * 1024 * 1024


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


def create_app(provider, session_active, invoke, *, allowed_origins=()):
    origins = tuple(allowed_origins)
    for origin in origins:
        url = urlsplit(origin)
        if (url.scheme not in ("http", "https") or not url.netloc or url.username
                or url.password or url.path or url.query or url.fragment or "*" in origin
                or url.scheme == "http" and url.hostname not in ("localhost", "127.0.0.1", "::1")):
            raise ValueError("Explicit HTTPS or loopback origin required")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(origins),
                           allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"],
                           allow_credentials=False, max_age=300)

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
            if payload["action"] not in READ_ACTIONS:
                raise BadRequest("Action not enabled")
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        try:
            return {"result": await run_in_threadpool(invoke, payload)}
        except Exception:
            return error(502, "Backend request failed")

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
    return create_app(provider, None,
                      invoke, allowed_origins=origins)
