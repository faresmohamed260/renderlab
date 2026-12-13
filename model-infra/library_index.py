"""P1 library index: a Postgres read model of committed history runs.

The history volume stays the source of truth. Only the single history writer
projects rows (after each committed change, from an outbox, and by a full
reconcile), so rows never race each other. The API only reads, owner-scoped,
and falls back to the writer if the index is unavailable.
"""
import json
import re
from contextlib import contextmanager
from pathlib import Path

RUN_ID = re.compile(r"\d{8}-\d{9}-[0-9a-f]{4}")
SCHEMA_VERSION = 1  # B3 additions (runs.objects, derivatives) are additive; see library-index-v2.sql
MEDIA_FILE = re.compile(r"(?:input|out)-[a-z0-9_-]+\.(?:png|jpe?g|webp)")
ANY_FILE = re.compile(r"(?:input|out)-[a-z0-9_-]+\.[a-z0-9]{1,5}")
PAGE_MAX = 100
LINK_SECONDS = 300
WRITER_ROLE = "renderlab_library_writer"
READER_ROLE = "renderlab_job_writer"  # the API's existing server-only role (SELECT only here)
LIST_LIMIT = 300  # same as History.list today


def object_key_ok(run_id, file, key):
    """Exact R2 key layouts written by the history media store."""
    return isinstance(key, str) and (key == f"v1/history/{run_id}/{file}" or (
        file.startswith("input-") and re.fullmatch(r"v1/batches/[a-f0-9]{64}/[a-f0-9]{64}-" + re.escape(file), key)
        is not None))


def row_from_projection(item):
    """Validate one Node projection item: {id, owner, status, view} or {id, owner: None} (gone)."""
    if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not RUN_ID.fullmatch(item["id"]):
        raise ValueError("Invalid library projection")
    if item.get("owner") is None:
        return item["id"], None
    owner, status, view = item.get("owner"), item.get("status"), item.get("view")
    objects = item.get("objects", {})
    if (not isinstance(objects, dict) or len(objects) > 64 or any(
            not isinstance(f, str) or not ANY_FILE.fullmatch(f) or not object_key_ok(item["id"], f, k)
            for f, k in objects.items())):
        raise ValueError("Invalid library projection")
    if (not isinstance(owner, str) or not 1 <= len(owner) <= 200 or not isinstance(status, str)
            or not 1 <= len(status) <= 40 or not isinstance(view, dict) or view.get("id") != item["id"]
            or "owner" in view or "actionHash" in view):
        raise ValueError("Invalid library projection")
    return item["id"], (owner, status, view, objects)


def connection_config(dsn, project_ref, expected_host, ca_file, role, application):
    """Same strict rules as the receipt store: fixed host, role, TLS verify-full, pinned CA."""
    from psycopg.conninfo import conninfo_to_dict
    if not re.fullmatch(r"[a-z0-9]{20}", project_ref):
        raise ValueError("Invalid Supabase project")
    direct = f"db.{project_ref}.supabase.co"
    if expected_host != direct and not re.fullmatch(r"aws-[0-9]+-[a-z0-9-]+\.pooler\.supabase\.com", expected_host):
        raise ValueError("Explicit Supabase database host required")
    config = conninfo_to_dict(dsn)
    if set(config) - {"host", "port", "dbname", "user", "password", "sslmode"}:
        raise ValueError("Unsupported database connection settings")
    expected_user = role if expected_host == direct else f"{role}.{project_ref}"
    if (config.get("host") != expected_host or config.get("port", "5432") != "5432"
            or config.get("dbname") != "postgres" or config.get("user") != expected_user
            or not config.get("password") or config.get("sslmode", "verify-full") != "verify-full"):
        raise ValueError("Dedicated session-mode database connection required")
    ca = Path(ca_file)
    if not ca.is_absolute() or not ca.is_file():
        raise ValueError("Pinned database CA file required")
    return {**config, "sslmode": "verify-full", "sslrootcert": str(ca),
            "connect_timeout": 5, "application_name": application}


class _Database:
    """Connections are checked once (role, schema version, session limits) and then reused, so a read
    costs one round trip instead of a fresh TLS login. A connection that errors is closed, never reused."""

    def __init__(self, config, role, connect=None, pool_size=4):
        self._config, self._role = config, role
        self._connect = connect
        self._idle, self._pool_size = [], pool_size
        import threading
        self._lock = threading.Lock()
        # P4 phase 1: hard cap on open connections per container (Supabase Free allows 60 in total).
        self._slots = threading.BoundedSemaphore(pool_size)

    def _open(self):
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(**self._config, row_factory=dict_row, prepare_threshold=None, autocommit=True)
        try:
            conn.execute("SET search_path = pg_catalog, renderlab_library")
            conn.execute("SET statement_timeout = '5000ms'")
            conn.execute("SET lock_timeout = '3000ms'")
            conn.execute("SET idle_in_transaction_session_timeout = '15s'")
            if conn.execute("SELECT current_user AS role").fetchone()["role"] != self._role:
                raise RuntimeError("Unexpected database role")
            if conn.execute("SELECT version FROM schema_version").fetchone()["version"] != SCHEMA_VERSION:
                raise RuntimeError("Library schema is not qualified")
        except Exception:
            conn.close()
            raise
        return conn

    @contextmanager
    def statement(self):
        """P4: a single read statement needs no BEGIN/COMMIT (one database round trip instead of three)."""
        with self.transaction(single=True) as db:
            yield db

    @contextmanager
    def transaction(self, single=False):
        if self._connect is not None:
            with self._connect() as db:
                yield db
            return
        import time
        if not self._slots.acquire(timeout=5):
            raise RuntimeError("Database connections busy")
        try:
            with self._pooled(single) as conn:
                yield conn
        finally:
            self._slots.release()

    @contextmanager
    def _pooled(self, single=False):
        import time
        with self._lock:
            conn, used = self._idle.pop() if self._idle else (None, 0)
        if conn is not None and not conn.closed and time.monotonic() - used > 30:
            try:  # the server may have dropped an idle session; never fail a request on that
                conn.execute("SELECT 1")
            except Exception:
                conn.close()
        if conn is None or conn.closed:
            conn = self._open()
        try:
            if single:
                yield conn
            else:
                with conn.transaction():
                    yield conn
        except Exception:
            conn.close()
            raise
        with self._lock:
            if len(self._idle) < self._pool_size and not conn.closed:
                self._idle.append((conn, time.monotonic()))
                return
        conn.close()


class LibraryWriter(_Database):
    """Used only inside the single history writer."""

    def apply(self, items):
        """Upsert present runs, delete gone ones. Idempotent."""
        rows = [row_from_projection(i) for i in items]
        if not rows:
            return 0
        with self.transaction() as db:
            for rid, value in rows:
                if value is None:
                    db.execute("DELETE FROM runs WHERE id=%s", (rid,))
                else:
                    owner, status, view, objects = value
                    db.execute(
                        "INSERT INTO runs (id, owner, status, view, objects, projected_at) "
                        "VALUES (%s,%s,%s,%s::jsonb,%s::jsonb,now()) "
                        "ON CONFLICT (id) DO UPDATE SET owner=EXCLUDED.owner, status=EXCLUDED.status, "
                        "view=EXCLUDED.view, objects=EXCLUDED.objects, projected_at=now()",
                        (rid, owner, status, json.dumps(view, separators=(",", ":")),
                         json.dumps(objects, separators=(",", ":"))))
        return len(rows)

    def replace_all(self, items):
        """Full reconcile from a complete snapshot taken by the writer."""
        rows = [row_from_projection(i) for i in items]
        present = [rid for rid, value in rows if value is not None]
        self.apply(items)
        with self.transaction() as db:
            if present:
                db.execute("DELETE FROM runs WHERE NOT (id = ANY(%s))", (present,))
            else:
                db.execute("DELETE FROM runs")
        return len(present)


# PP9 (owner 2026-12-13): stored pixel sizes of each derivative travel with the list, so the app can reserve each
# image's box before it loads (no layout jumps). Read from the same rows; no extra query, no image processing.
_ROW_SQL = ("SELECT r.id, r.view, r.objects, COALESCE((SELECT jsonb_object_agg(d.file || ':' || d.kind, d.key) "
            "FROM derivatives d WHERE d.run_id = r.id), '{}'::jsonb) AS derivs, "
            "COALESCE((SELECT jsonb_object_agg(d.file || ':' || d.kind, jsonb_build_array(d.width, d.height)) "
            "FROM derivatives d WHERE d.run_id = r.id AND d.width IS NOT NULL AND d.height IS NOT NULL), "
            "'{}'::jsonb) AS dims FROM runs r ")


class LibraryReader(_Database):
    """Used by the API. Owner comes from the verified session, never the request."""

    def rows(self, owner, before=None, limit=LIST_LIMIT):
        if before is not None and (not isinstance(before, str) or not RUN_ID.fullmatch(before)):
            raise ValueError("Invalid cursor")
        with self.statement() as db:
            if before is None:
                return db.execute(_ROW_SQL + "WHERE r.owner=%s AND r.status<>'deleting' ORDER BY r.id DESC LIMIT %s",
                                  (owner, limit)).fetchall()
            return db.execute(_ROW_SQL + "WHERE r.owner=%s AND r.status<>'deleting' AND r.id<%s "
                              "ORDER BY r.id DESC LIMIT %s", (owner, before, limit)).fetchall()

    def row(self, owner, run_id):
        if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
            return None
        with self.statement() as db:
            return db.execute(_ROW_SQL + "WHERE r.id=%s AND r.owner=%s AND r.status<>'deleting'",
                              (run_id, owner)).fetchone()

    def list(self, owner):
        return [r["view"] for r in self.rows(owner)]

    def get(self, owner, run_id):
        r = self.row(owner, run_id)
        return r["view"] if r else None


class MediaLinks:
    """Adds short-lived signed links (original/preview/thumb) to every archived image in a view."""

    def __init__(self, signer, seconds=LINK_SECONDS):
        self.signer, self.seconds = signer, seconds

    def url(self, row, file, size="original"):
        objects, derivs = row.get("objects") or {}, row.get("derivs") or {}
        if not MEDIA_FILE.fullmatch(file or "") or file not in objects or size not in ("original", "preview", "thumb"):
            return None
        key = objects[file]
        if size == "thumb":
            key = derivs.get(file + ":thumb") or derivs.get(file + ":preview") or key
        elif size == "preview":
            key = derivs.get(file + ":preview") or key
        name = file if key == objects[file] else key.rsplit("/", 1)[1]
        return self.signer.presign(key, self.seconds, filename=name, cache_seconds=self.seconds)

    def decorate(self, row):
        view = json.loads(json.dumps(row["view"]))
        for group in ("inputs", "outputs"):
            for item in view.get(group) or []:
                file = item.get("file") if isinstance(item, dict) else None
                if file and file in (row.get("objects") or {}) and MEDIA_FILE.fullmatch(file):
                    item["links"] = {s: self.url(row, file, s) for s in ("thumb", "preview", "original")}
                    item["linksExpireIn"] = self.seconds
                    sizes = {k: {"width": v[0], "height": v[1]} for k in ("thumb", "preview")
                             if isinstance(v := (row.get("dims") or {}).get(file + ":" + k), list) and len(v) == 2
                             and all(type(n) is int and n > 0 for n in v)}
                    if sizes:
                        item["sizes"] = sizes  # measured pixels of each stored size; absent when not stored
        return view


TASK_HEX = re.compile(r"[0-9a-f]{32}")
RENDER_OUT = re.compile(r"v1/renders/([0-9a-f]{32})/out-[0-9]{2}\.(png|jpg|jpeg|webp)")
_PREVIEW_SQL = ("SELECT id, action_key, phase, manifest, progress_step, progress_total FROM renderlab_jobs.render_tasks "
                "WHERE owner=%s AND action_key = ANY(%s) AND ("
                "(manifest IS NOT NULL AND (phase='rendered' OR (phase='settled' AND outcome='succeeded'))) "
                "OR (phase='submitted' AND progress_step IS NOT NULL))")


def render_previews(reader, signer, owner, key, seconds=LINK_SECONDS):
    """Stage 2 (direct path): short-lived links to finished images straight from private render storage,
    while history is still recording them, and (final=False) each image's latest step preview while it renders. Owner from the verified session; only this action's own tasks
    (the action key and its batch child keys); only GPU outputs whose key belongs to that task. The image
    bytes were checksummed by the GPU; history re-verifies them when it archives (render_record)."""
    from managed_batch import child_key
    if not isinstance(owner, str) or not owner or not isinstance(key, str) or not 0 < len(key) <= 200:
        return []
    keys = [key] + [child_key(owner, key, i) for i in range(4)]
    with reader.statement() as db:
        rows = db.execute(_PREVIEW_SQL, (owner, keys)).fetchall()
    previews = []
    for row in rows:
        index = keys.index(row["action_key"]) - 1 if row["action_key"] != key else 0
        if row["phase"] == "submitted":
            # Still rendering: the latest step preview (low-detail frame, sharper each step). Not an output.
            step, total = row["progress_step"], row["progress_total"]
            if type(step) is int and type(total) is int and 0 < step <= total and TASK_HEX.fullmatch(row["id"]):
                k = f"v1/renders/{row['id']}/preview.jpg"
                previews.append({"index": index, "final": False, "step": step, "total": total, "expiresIn": seconds,
                                 "url": signer.presign(k, seconds, filename="preview.jpg", check_key=False)})
            continue
        try:
            manifest = json.loads(row["manifest"])
        except (TypeError, ValueError):
            continue
        if not isinstance(manifest, dict) or manifest.get("status") != "succeeded" or manifest.get("task") != row["id"]:
            continue
        for out in manifest.get("outputs") or []:
            k = out.get("key") if isinstance(out, dict) else None
            m = RENDER_OUT.fullmatch(k) if isinstance(k, str) else None
            if not m or m.group(1) != row["id"]:
                continue
            previews.append({"index": index, "final": True, "contentType": out.get("contentType"), "size": out.get("size"),
                             "sha256": out.get("sha256"), "expiresIn": seconds,
                             "url": signer.presign(k, seconds, filename=k.rsplit("/", 1)[1], cache_seconds=seconds,
                                                   check_key=False)})
    return sorted(previews, key=lambda p: (p["index"], p["url"]))


def reading_invoke(reader, fallback, log=print, links=None):
    """Serve list/get from the index; everything else (and any index failure) uses the writer path."""
    def show(row):
        return links.decorate(row) if links else row["view"]

    def invoke(payload):
        action = payload.get("action")
        if action in ("list", "get"):
            try:
                if action == "list":
                    limit = payload.get("limit", LIST_LIMIT)
                    return [show(r) for r in reader.rows(payload["owner"], payload.get("before"), limit)]
                row = reader.row(payload["owner"], payload.get("id"))
                return show(row) if row else None
            except Exception as exc:  # degrade to the original path, never fail the read
                log("library index unavailable, using history writer: " + type(exc).__name__)
            if action == "list":
                result = fallback({k: v for k, v in payload.items() if k not in ("before", "limit")})
                if isinstance(result, list):
                    before = payload.get("before")
                    result = [v for v in result if before is None or str(v.get("id", "")) < before]
                    return result[:payload.get("limit", LIST_LIMIT)]
                return result
        return fallback(payload)
    return invoke


def media_redirect(reader, links):
    """(owner, run_id, file, size) -> signed URL, or None (unknown, not archived yet, or not the owner's)."""
    def url(owner, run_id, file, size="original"):
        row = reader.row(owner, run_id)
        return links.url(row, file, size) if row else None
    return url
