"""Narrow authenticated RenderLab API; ASGI factory, not a deployment."""
import base64
import binascii
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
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


def unavailable(exc, message):
    """FMEA F2: a 503 that names its observed cause (database_unavailable when Postgres itself failed);
    anything else keeps the generic message (cause not observed, not guessed)."""
    from render_worker import classify, FAILURE_MESSAGES
    note = classify(exc, "starting")
    if note["error"] == "database_unavailable":
        return JSONResponse({"error": FAILURE_MESSAGES["database_unavailable"], "code": "database_unavailable"},
                            status_code=503, headers={"Cache-Control": "no-store", "Retry-After": "60"})
    return error(503, message)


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


JOB_SWEEP_SECONDS = 60  # = the dispatch grace period (async_jobs: a `dispatching` job is checked after 60 s)


def start_job_sweep(jobs, every=JOB_SWEEP_SECONDS):
    """FMEA F3: one background thread settles jobs nobody polls (reads and app_recover only, never a re-run)."""
    import threading

    def loop():
        while True:
            time.sleep(every)
            try:
                report = jobs.sweep()
                if report["checked"] or report["errors"]:
                    print(json.dumps({"event": "job_sweep", **report}), flush=True)
            except Exception as exc:  # database briefly unreachable: next pass
                print(json.dumps({"event": "job_sweep_failed", "error": type(exc).__name__}), flush=True)
    thread = threading.Thread(target=loop, name="job-sweep", daemon=True)
    thread.start()
    return thread


def request_validator(app_root, registry):
    """FMEA F0: the writer's own validator (creative_routing.resolve over the same checked-in files). A
    broken catalog raises as a server error (503 at submit, nothing created), never as the user's fault."""
    def validate(app_request):
        from creative_apps import catalog
        from creative_routing import resolve
        from render_worker import RequestRejected
        catalog(app_root, registry)
        try:
            resolve(app_request, app_root=app_root, registry=registry)
        except ValueError as exc:
            raise RequestRejected(str(exc)) from None

    def prewarm():  # the first build takes ~0.5 s on Oracle (measured): do it at start-up, not on a user
        try:
            from creative_apps import catalog
            catalog(app_root, registry)
        except Exception as exc:  # the first submit then builds it (or reports the server error itself)
            print(json.dumps({"event": "validator_prewarm_failed", "error": type(exc).__name__}), flush=True)
    import threading
    threading.Thread(target=prewarm, name="validator-prewarm", daemon=True).start()
    return validate


def create_app(provider, session_active, invoke, *, allowed_origins=(), qualification_users=(), job_store=None, management=False, cancel_batch=None, deletion_enabled=None, deletion_job_ids=None, export_links=None, production=False, media_redirect=None, render_previews=None, validate_request=None):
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
            "queued", "running") else 200,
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
            if validate_request is not None:
                # FMEA F0: the same validator the writer runs, before any job exists (cached, ~10 ms).
                from render_worker import RequestRejected, rejection_detail, FAILURE_MESSAGES
                try:
                    await run_in_threadpool(validate_request, payload["request"])
                except RequestRejected as exc:
                    detail = rejection_detail(exc)
                    return JSONResponse({"error": "invalid_request", "code": "invalid_request",
                                         "message": FAILURE_MESSAGES["invalid_request"],
                                         **({"detail": detail} if detail else {})},
                                        status_code=400, headers={"Cache-Control": "no-store"})
            value = await run_in_threadpool(job_store.submit, payload)
            return job_reply(value)
        except (AuthError, BadRequest) as exc:
            return error(exc.status, str(exc))
        except JobMissing:
            return error(404, "Job not found")
        except JobConflict as exc:
            return error(409, str(exc))
        except Exception as exc:
            return unavailable(exc, "Job receipt unavailable; retry only with the original action key")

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
        except Exception as exc:
            return unavailable(exc,"Job receipt unavailable")

    @app.get("/v1/jobs/{job_id}")
    async def job_status(request: Request, job_id: str):
        try:
            identity = await job_identity(request)
            value = await run_in_threadpool(job_store.status, identity.owner, job_id)
            if render_previews is not None and value.get("status") == "running" and value.get("operation") == "run":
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
        except Exception as exc:
            return unavailable(exc, "Job receipt unavailable")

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
            # R7 / O1: {} cancels the job; {"image": n} cancels one image of a batch
            if type(body) is not dict or set(body)-{"image"} or ("image" in body and type(body["image"]) is not int):
                raise BadRequest("Cancellation envelope must be {} or {\"image\": n}")
            value=await run_in_threadpool(job_store.cancel,identity.owner,job_id,cancel_batch,body.get("image"))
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
    """The one production API (Oracle host). Server-only configuration; no credentials in source or browser.
    Every signed-in account is served; the job writer is the local service on this server (Unix socket)."""
    ref = os.environ["RENDERLAB_SUPABASE_REF"]
    origins = tuple(x.strip() for x in os.environ.get("RENDERLAB_AUTH_ALLOWED_ORIGINS", "").split(",") if x.strip())
    postgres_dsn = os.environ.get("RENDERLAB_AUTH_JOB_DSN")
    if os.environ.get("RENDERLAB_AUTH_MODE", "production") != "production":
        raise ValueError("Unsupported auth mode")
    if os.environ.get("RENDERLAB_AUTH_JOB_MANAGEMENT", "production") != "production":
        raise ValueError("Unsupported management mode")
    if (os.environ.get("RENDERLAB_AUTH_JOB_DB") or not postgres_dsn
            or os.environ.get("RENDERLAB_AUTH_QUALIFICATION_USERS", "").strip()
            or os.environ.get("RENDERLAB_AUTH_DELETION_JOB_IDS", "").strip()):
        raise ValueError("Shared PostgreSQL receipts required; no allow lists or scoped deletion")

    from oracle_host import WriterClient
    writer_client = WriterClient()
    writer_function = writer_client.function

    def history():
        return writer_function("history_action")

    def invoke(payload):
        return history().remote(payload)

    def render_waiter():
        return writer_function("render_wait")
    # Every app run uses the GPU pools (render_wait).
    transport = RoutingTransport(history, render_waiter)
    transport.local_poll = writer_client.poll

    def cancel_batch(owner, key, fingerprint, image=None):
        if image is None:
            return writer_function("batch_cancel").remote(owner, key, fingerprint)
        return writer_function("batch_cancel").remote(owner, key, fingerprint, image)
    from postgres_jobs import PostgresJobStore
    jobs = PostgresJobStore(dsn=postgres_dsn, project_ref=ref,
                            expected_host=os.environ["RENDERLAB_AUTH_JOB_DB_HOST"],
                            ca_file=os.environ["RENDERLAB_AUTH_JOB_DB_CA"],
                            transport=transport, require_management_schema=True)
    from job_progress import Progress, VolumeReader
    jobs.progress = Progress(VolumeReader(local_history=os.environ.get("RENDERLAB_HISTORY_DIR_LOCAL")))
    jobs.queue_backlog = writer_backlog(history)
    # Token signature checked locally (Supabase public ES256 keys), session checked in the database on every
    # request, so sign-out stays instant with no calls to Supabase per request.
    from auth_boundary import LocalSupabaseIdentity
    provider = LocalSupabaseIdentity(ref)
    # Library list/details from the database index; catalog and form checks on the parallel inspector.
    # Writes and everything else stay on the single job writer.
    from library_index import (LibraryReader, MediaLinks, READER_ROLE, connection_config, media_redirect as
                               redirect_for, reading_invoke, render_previews as previews_for)
    from r2_signing import Signer
    config = connection_config(postgres_dsn, ref, os.environ["RENDERLAB_AUTH_JOB_DB_HOST"],
                               os.environ["RENDERLAB_AUTH_JOB_DB_CA"], READER_ROLE, "renderlab-library-reader")

    def routed(payload):
        if payload.get("action") in ("app_catalog", "app_validate"):
            return writer_function("history_inspect").remote(payload)
        return invoke(payload)
    reader = LibraryReader(config, READER_ROLE, pool_size=2)
    # Read-only R2 key (object read, this bucket only): media and export links are signed here, no network.
    r2 = (os.environ["R2_ACCOUNT_ID"], os.environ["R2_BUCKET_NAME"],
          os.environ["R2_READ_ACCESS_KEY_ID"], os.environ["R2_READ_SECRET_ACCESS_KEY"])
    links = MediaLinks(Signer(*r2))
    from account_worker import R2Exports
    export_links = R2Exports(r2[0], r2[2], r2[3], r2[1]).download_url

    def render_previews(owner, key):
        return previews_for(reader, links.signer, owner, key)
    start_job_sweep(jobs)
    validate_request = request_validator(Path(os.environ.get("RENDERLAB_APP_ROOT", "/apps/creative")),
                                         Path(os.environ.get("RENDERLAB_REGISTRY", "/registry")))
    return create_app(provider, jobs.session_active, reading_invoke(reader, routed, links=links),
                      allowed_origins=origins, job_store=jobs, management=True, cancel_batch=cancel_batch,
                      deletion_enabled=True, deletion_job_ids=None, export_links=export_links, production=True,
                      media_redirect=redirect_for(reader, links), render_previews=render_previews,
                      validate_request=validate_request)
