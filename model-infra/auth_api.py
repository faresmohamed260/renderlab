"""Narrow authenticated RenderLab API; ASGI factory, not a deployment."""
import base64
import binascii
import json
import os
import re
import time
from datetime import datetime
from threading import BoundedSemaphore
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.middleware.cors import CORSMiddleware

from auth_boundary import (AuthError, BadRequest, SupabaseIdentity,
                           authenticate_session, native_request, uuid_text)
from async_jobs import JOB_ID, JobStore, JobConflict, JobMissing, ModalTransport, RoutingTransport

READ_ACTIONS = frozenset({"app_catalog", "app_validate", "app_get", "list", "get", "batch_get"})
CREATIVE_ACTIONS = frozenset({"app_run", "app_recover"})
MAX_BODY = 16 * 1024 * 1024
MAX_MEDIA = 32 * 1024 * 1024
RUN_ID = re.compile(r"\d{8}-\d{9}-[0-9a-f]{4}")
EXPORT_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def timestamp(value):
    """PostgREST timestamptz (trimmed microseconds, offset) to epoch seconds; Python 3.10 safe."""
    m = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d{1,6}))?([+-]\d\d:\d\d|Z)", value)
    if not m:
        raise ValueError("Invalid timestamp")
    zone = "+00:00" if m[3] == "Z" else m[3]
    return datetime.fromisoformat(f"{m[1]}.{(m[2] or '').ljust(6, '0')}{zone}").timestamp()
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


def create_app(provider, session_active, invoke, *, allowed_origins=(), qualification_users=(), job_store=None, management=False, cancel_batch=None, deletion_enabled=None, deletion_job_ids=None, export_links=None, production=False, media_redirect=None, render_previews=None):
    # Explicit QA user IDs are server configuration, never request parameters.
    qualified = frozenset(uuid_text(x) for x in qualification_users)
    # B2 production mode: every signed-in user is admitted, but creative work only through durable
    # receipts (POST /v1/jobs). It never mixes with the QA allowlist, scoped deletion or loopback origins.
    if production:
        if qualified:
            raise ValueError("Production mode excludes qualification users")
        if job_store is None or not management or not callable(cancel_batch):
            raise ValueError("Production requires durable receipts and native cancellation")
        if deletion_job_ids is not None:
            raise ValueError("Production deletion is not scoped")
    elif job_store is not None and not qualified:
        raise ValueError("Job transport requires qualification users")
    if deletion_enabled is None:
        deletion_enabled=management
    if deletion_enabled and not management:
        raise ValueError("Deletion requires management")
    if management and (job_store is None or not callable(cancel_batch)):
        raise ValueError("Job management requires durable receipts and native cancellation")
    if deletion_job_ids is not None:
        deletion_job_ids=frozenset(deletion_job_ids)
        if not deletion_enabled or not deletion_job_ids or any(
                not isinstance(j,str) or not JOB_ID.fullmatch(j) for j in deletion_job_ids):
            raise ValueError("Invalid scoped deletion qualification")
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
    if production and (not origins or any(urlsplit(x).scheme != "https" or urlsplit(x).hostname in
                                          ("localhost", "127.0.0.1", "::1") for x in origins)):
        raise ValueError("Production requires explicit public HTTPS origins")

    def admitted(identity):
        return production or identity.user_id in qualified
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(origins),
                           allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"],
                           allow_credentials=False, max_age=300, expose_headers=["Content-Disposition", "Location"])

    @app.middleware("http")
    async def server_timing(request, call_next):
        # P4/P2: time spent inside the API (no identifiers), so measurements separate server from network.
        import time
        started = time.perf_counter()
        response = await call_next(request)
        response.headers["Server-Timing"] = "app;dur=%.1f" % ((time.perf_counter() - started) * 1000)
        return response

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
                    mutation and admitted(identity) and job_store is None):
                raise BadRequest("Action not enabled")
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        # Qualification intentionally waits on the existing single writer.
        # No new job engine, raw Modal call IDs, or automatic retry.
        if mutation and not writer.acquire(blocking=False):
            return error(409, "Creative action in progress; inspect the original key")
        try:
            result = await run_in_threadpool(invoke, payload)
            return {"result": media_view(result) if admitted(identity) else result}
        except Exception:
            if mutation:
                return error(502, "Creative action not confirmed; inspect the original key before recovery")
            return error(502, "Backend request failed")
        finally:
            if mutation:
                writer.release()

    def job_reply(value):
        # No native call ID, credentials, payload, or inferred progress.
        return JSONResponse(value, status_code=202 if value["status"] in (
            "submitted", "submission_unknown", "needs_recovery") else 200,
            headers={"Location": "/v1/jobs/" + value["id"]})

    async def job_identity(request):
        identity = await identity_for(request)
        if job_store is None or not admitted(identity):
            raise JobMissing()
        return identity

    @app.post("/v1/jobs")
    async def submit_job(request: Request):
        try:
            identity = await job_identity(request)
            body = await read_body(request)
            if type(body) is not dict or set(body) != {"key", "request"}:
                raise BadRequest("Invalid job envelope")
            payload = native_request(identity, {"action": "app_run", **body})
            value = await run_in_threadpool(job_store.submit, payload)
            return job_reply(value)
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        except JobMissing:
            return error(404, "Job not found")
        except JobConflict as exc:
            return error(409, str(exc))
        except Exception:
            return error(503, "Job receipt unavailable; retry only with the original action key")

    @app.get("/v1/jobs")
    async def list_jobs(request: Request):
        try:
            identity = await job_identity(request)
            query=request.query_params
            if set(query)-{"limit","before"} or any(len(query.getlist(k))!=1 for k in query):
                raise BadRequest("Invalid receipt pagination")
            raw=query.get("limit","20")
            if not re.fullmatch(r"(?:[1-9]|[1-4][0-9]|50)",raw):
                raise BadRequest("Invalid receipt page size")
            value=await run_in_threadpool(job_store.list_jobs,identity.owner,
                                         limit=int(raw),before=query.get("before"))
            return value
        except (AuthError,BadRequest) as exc:
            return error(exc.status,str(exc))
        except JobMissing:
            return error(404,"Job not found")
        except Exception:
            return error(503,"Job receipt unavailable")

    @app.get("/v1/jobs/{job_id}")
    async def job_status(request: Request, job_id: str):
        try:
            identity = await job_identity(request)
            value = await run_in_threadpool(job_store.status, identity.owner, job_id)
            if render_previews is not None and value.get("status") == "submitted" and value.get("operation") == "run":
                # Stage 2: finished images are shown while history is still recording them (best effort).
                try:
                    previews = await run_in_threadpool(render_previews, identity.owner, value["key"])
                except Exception:
                    previews = []
                if previews:
                    value = {**value, "previews": previews}
            return job_reply(value)
        except AuthError as exc:
            return error(exc.status, str(exc))
        except JobMissing:
            return error(404, "Job not found")
        except Exception:
            return error(503, "Job receipt unavailable")

    @app.post("/v1/jobs/{job_id}/recover")
    async def recover_job(request: Request, job_id: str):
        try:
            identity = await job_identity(request)
            body = await read_body(request)
            if type(body) is not dict or set(body) != {"key"}:
                raise BadRequest("Stable recovery key required")
            # Reuse the native key validation; the recovery target is always
            # the original server-owned action key stored in the journal.
            native_request(identity, {"action": "app_get", "key": body["key"]})
            value = await run_in_threadpool(job_store.recover, identity.owner, job_id, body["key"])
            return job_reply(value)
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        except JobMissing:
            return error(404, "Job not found")
        except JobConflict as exc:
            return error(409, str(exc))
        except Exception:
            return error(503, "Recovery receipt unavailable; use the original recovery key")

    @app.post("/v1/jobs/{job_id}/cancel")
    async def cancel_job(request: Request, job_id: str):
        try:
            identity=await job_identity(request)
            if not management:raise JobMissing()
            body=await read_body(request)
            if type(body) is not dict or body:
                raise BadRequest("Empty cancellation envelope required")
            value=await run_in_threadpool(job_store.cancel,identity.owner,job_id,cancel_batch)
            return JSONResponse(value,status_code=202 if value["requested"] else 409)
        except (AuthError,BadRequest) as exc:
            return error(exc.status,str(exc))
        except JobMissing:
            return error(404,"Job not found")
        except JobConflict as exc:
            return error(409,str(exc))
        except Exception:
            return error(503,"Batch stop not confirmed; inspect original job")

    @app.post("/v1/jobs/{job_id}/delete")
    async def delete_job(request: Request, job_id: str):
        try:
            identity=await job_identity(request)
            if not deletion_enabled or (deletion_job_ids is not None and job_id not in deletion_job_ids):
                raise JobMissing()
            body=await read_body(request)
            if type(body) is not dict or set(body)!={"key"}:
                raise BadRequest("Stable deletion key required")
            native_request(identity,{"action":"app_get","key":body["key"]})
            value=await run_in_threadpool(job_store.delete,identity.owner,job_id,body["key"])
            return job_reply(value)
        except (AuthError,BadRequest) as exc:
            return error(exc.status,str(exc))
        except JobMissing:
            return error(404,"Job not found")
        except JobConflict as exc:
            return error(409,str(exc))
        except Exception:
            return error(503,"Deletion not confirmed; inspect original receipt")

    @app.post("/v1/account/exports/{export_id}/link")
    async def export_link(request: Request, export_id: str):
        # A9: short-lived download link for the caller's own ready export. Ownership comes from the
        # caller's own renderlab_exports() row; the object path is derived from the verified identity.
        try:
            if export_links is None or not EXPORT_ID.fullmatch(export_id):
                return error(404, "Export not found")
            identity = await identity_for(request)
            record = await run_in_threadpool(provider.export_record,
                                             request.headers["authorization"], export_id)
            expires = None
            if record and record.get("state") == "ready" and isinstance(record.get("expires_at"), str):
                expires = timestamp(record["expires_at"])
            if expires is None or expires <= time.time():
                return error(404, "Export not found")
            ref = f"exports/{identity.user_id}/{export_id}.zip"
            url = await run_in_threadpool(export_links, ref, expires)
            return {"url": url, "expiresAt": record["expires_at"]}
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        except Exception:
            return error(503, "Export link unavailable")

    @app.get("/v1/media/{run_id}/{filename}")
    async def media(request: Request, run_id: str, filename: str):
        try:
            identity = await identity_for(request)
            if not admitted(identity):
                return error(404, "Media not found")
            size = request.query_params.get("size", "original")
            if not RUN_ID.fullmatch(run_id) or not MEDIA_NAME.fullmatch(filename) or size not in (
                    "original", "preview", "thumb") or set(request.query_params) - {"size"}:
                return error(404, "Media not found")
            payload = native_request(identity, {"action": "file", "id": run_id, "file": filename})
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        if media_redirect is not None:
            # B3: owner-checked short-lived link straight to private R2; the bytes skip the API and the writer.
            try:
                url = await run_in_threadpool(media_redirect, identity.owner, run_id, filename, size)
            except Exception:
                url = None  # index unavailable: fall back to the original streaming path
            if url:
                return Response(status_code=302, headers={
                    "Location": url, "Cache-Control": "private, no-store", "Referrer-Policy": "no-referrer"})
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


def writer_backlog(history, seconds=5):
    """P4 phase 7: renders waiting for the single history writer (Modal backlog), cached a few seconds."""
    import time
    cache = {"at": -1e9, "value": None}

    def backlog():
        if time.monotonic() - cache["at"] > seconds:
            cache["value"], cache["at"] = history().get_current_stats().backlog, time.monotonic()
        return cache["value"]
    return backlog


def build_runtime():
    """Server-only configuration; no credentials in source or browser."""
    import modal
    ref = os.environ["RENDERLAB_SUPABASE_REF"]
    provider = SupabaseIdentity(ref, os.environ["RENDERLAB_SUPABASE_PUBLISHABLE_KEY"])

    # P7: on the Oracle host the job writer is a local service (Unix socket), not the Modal app.
    writer_client = None
    if os.environ.get("RENDERLAB_WRITER") == "local":
        from oracle_host import WriterClient
        writer_client = WriterClient()

    def writer_function(name):
        if writer_client is not None:
            return writer_client.function(name)
        return modal.Function.from_name("renderlab-history", name, environment_name="main")

    def history():
        return writer_function("history_action")

    def invoke(payload):
        return history().remote(payload)

    def render_waiter():
        return writer_function("render_wait")
    # P4 M4 canary: listed account IDs use the render queue for single app runs (empty = nobody).
    queue_owners = tuple(x.strip() for x in os.environ.get("RENDERLAB_RENDER_QUEUE_OWNERS", "").split(",") if x.strip())
    transport = RoutingTransport(history, render_waiter, queue_owners) if queue_owners else ModalTransport(history)
    if writer_client is not None:
        transport.local_poll = writer_client.poll

    origins = tuple(x.strip() for x in os.environ.get("RENDERLAB_AUTH_ALLOWED_ORIGINS", "").split(",") if x.strip())
    qualification_users = tuple(x.strip() for x in
        os.environ.get("RENDERLAB_AUTH_QUALIFICATION_USERS", "").split(",") if x.strip())
    job_db = os.environ.get("RENDERLAB_AUTH_JOB_DB")
    postgres_dsn = os.environ.get("RENDERLAB_AUTH_JOB_DSN")
    auth_mode = os.environ.get("RENDERLAB_AUTH_MODE", "qualification")
    if auth_mode not in ("qualification", "production"):
        raise ValueError("Unsupported auth mode")
    production = auth_mode == "production"
    if job_db and postgres_dsn:
        raise ValueError("Choose exactly one job receipt store")
    if production and (job_db or not postgres_dsn or qualification_users):
        raise ValueError("Production requires shared PostgreSQL receipts and no qualification users")
    if not production and (job_db or postgres_dsn) and (not qualification_users or any(urlsplit(x).hostname not in
                   ("localhost", "127.0.0.1", "::1") for x in origins)):
        raise ValueError("Job transport requires local qualification configuration")
    management_mode=os.environ.get("RENDERLAB_AUTH_JOB_MANAGEMENT","off")
    allowed_modes = ("production",) if production else ("off","qualification","cancel_qualification")
    if management_mode not in allowed_modes:
        raise ValueError("Unsupported management mode")
    management=management_mode!="off"
    deletion_enabled=management_mode in ("qualification","production")
    deletion_scope=os.environ.get("RENDERLAB_AUTH_DELETION_JOB_IDS","")
    deletion_job_ids=tuple(x.strip() for x in deletion_scope.split(",")) if deletion_scope else None
    if deletion_job_ids is not None and not deletion_enabled:
        raise ValueError("Deletion scope requires explicit qualification mode")
    if management and not (job_db or postgres_dsn):
        raise ValueError("Management requires durable receipts")
    def cancel_batch(owner,key,fingerprint):
        return writer_function("batch_cancel").remote(owner,key,fingerprint)
    if postgres_dsn:
        from postgres_jobs import PostgresJobStore
        jobs = PostgresJobStore(dsn=postgres_dsn, project_ref=ref,
                    expected_host=os.environ["RENDERLAB_AUTH_JOB_DB_HOST"],
                    ca_file=os.environ["RENDERLAB_AUTH_JOB_DB_CA"],
                    transport=transport,require_management_schema=management)
    else:
        jobs = JobStore(job_db, transport) if job_db else None
    if jobs is not None and production:
        from job_progress import Progress, VolumeReader
        jobs.progress = Progress(VolumeReader(local_history=os.environ.get("RENDERLAB_HISTORY_DIR_LOCAL")
                                              if writer_client is not None else None))
        jobs.queue_backlog = writer_backlog(history)
    media_redirect = None
    render_previews = None
    session_check = None
    if production:
        # P4 phase 3: token signature checked locally (Supabase public ES256 keys), session checked in the
        # database on every request, so sign-out stays instant with no calls to Supabase per request.
        from auth_boundary import LocalSupabaseIdentity
        provider = LocalSupabaseIdentity(ref)
        session_check = jobs.session_active
        # P1: library list/details from the database index; catalog and form checks on the
        # parallel inspector. Writes and everything else stay on the single history writer.
        from library_index import (LibraryReader, MediaLinks, READER_ROLE, connection_config, media_redirect as
                                   redirect_for, reading_invoke)
        from r2_signing import Signer
        config = connection_config(postgres_dsn, ref, os.environ["RENDERLAB_AUTH_JOB_DB_HOST"],
                                   os.environ["RENDERLAB_AUTH_JOB_DB_CA"], READER_ROLE, "renderlab-library-reader")
        writer_invoke = invoke
        def inspect(payload):
            return writer_function("history_inspect").remote(payload)
        def routed(payload):
            return inspect(payload) if payload.get("action") in ("app_catalog", "app_validate") else writer_invoke(payload)
        reader = LibraryReader(config, READER_ROLE, pool_size=2)  # P4: per-container cap
        # B3: read-only R2 token (object read, this bucket only); signing is local, no network.
        links = MediaLinks(Signer(os.environ["R2_ACCOUNT_ID"], os.environ["R2_BUCKET_NAME"],
                                  os.environ["R2_READ_ACCESS_KEY_ID"], os.environ["R2_READ_SECRET_ACCESS_KEY"]))
        invoke = reading_invoke(reader, routed, links=links)
        media_redirect = redirect_for(reader, links)
        from library_index import render_previews as previews_for

        def render_previews(owner, key):
            return previews_for(reader, links.signer, owner, key)
    export_links = None
    if os.environ.get("RENDERLAB_EXPORT_LINKS") == "worker" and os.environ.get("RENDERLAB_EXPORT_SIGNING") == "local":
        # P7 Oracle host: presign the GET with the API's read-only R2 key (bucket read only), no Modal call.
        from account_worker import R2Exports
        export_links = R2Exports(os.environ["R2_ACCOUNT_ID"], os.environ["R2_READ_ACCESS_KEY_ID"],
                                 os.environ["R2_READ_SECRET_ACCESS_KEY"], os.environ["R2_BUCKET_NAME"]).download_url
    elif os.environ.get("RENDERLAB_EXPORT_LINKS") == "worker":
        # Presigning happens inside the account worker app (it already holds R2); the host holds no R2 key.
        def export_links(ref, expires_at):
            return modal.Function.from_name("renderlab-account-worker", "export_download_link",
                                            environment_name="main").remote(ref, expires_at)
    return create_app(provider, session_check, invoke, allowed_origins=origins,
                      qualification_users=qualification_users, job_store=jobs,
                      management=management,cancel_batch=cancel_batch if management else None,
                      deletion_enabled=deletion_enabled,deletion_job_ids=deletion_job_ids,
                      export_links=export_links, production=production, media_redirect=media_redirect,
                      render_previews=render_previews)
