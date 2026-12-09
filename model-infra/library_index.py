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
WRITER_ROLE = "renderlab_library_writer"
READER_ROLE = "renderlab_job_writer"  # the API's existing server-only role (SELECT only here)
LIST_LIMIT = 300  # same as History.list today


def row_from_projection(item):
    """Validate one Node projection item: {id, owner, status, view} or {id, owner: None} (gone)."""
    if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not RUN_ID.fullmatch(item["id"]):
        raise ValueError("Invalid library projection")
    if item.get("owner") is None:
        return item["id"], None
    owner, status, view = item.get("owner"), item.get("status"), item.get("view")
    if (not isinstance(owner, str) or not 1 <= len(owner) <= 200 or not isinstance(status, str)
            or not 1 <= len(status) <= 40 or not isinstance(view, dict) or view.get("id") != item["id"]
            or "owner" in view or "actionHash" in view):
        raise ValueError("Invalid library projection")
    return item["id"], (owner, status, view)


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
    def __init__(self, config, role, connect=None):
        self._config, self._role = config, role
        self._connect = connect

    @contextmanager
    def transaction(self):
        if self._connect is not None:
            with self._connect() as db:
                yield db
            return
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(**self._config, row_factory=dict_row, prepare_threshold=None) as conn:
            with conn.transaction():
                conn.execute("SET LOCAL search_path = pg_catalog, renderlab_library")
                conn.execute("SET LOCAL statement_timeout = '5000ms'")
                conn.execute("SET LOCAL lock_timeout = '3000ms'")
                if conn.execute("SELECT current_user AS role").fetchone()["role"] != self._role:
                    raise RuntimeError("Unexpected database role")
                if conn.execute("SELECT version FROM schema_version").fetchone()["version"] != 1:
                    raise RuntimeError("Library schema is not qualified")
                yield conn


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
                    owner, status, view = value
                    db.execute(
                        "INSERT INTO runs (id, owner, status, view, projected_at) VALUES (%s,%s,%s,%s::jsonb,now()) "
                        "ON CONFLICT (id) DO UPDATE SET owner=EXCLUDED.owner, status=EXCLUDED.status, "
                        "view=EXCLUDED.view, projected_at=now()",
                        (rid, owner, status, json.dumps(view, separators=(",", ":"))))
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


class LibraryReader(_Database):
    """Used by the API. Owner comes from the verified session, never the request."""

    def list(self, owner):
        with self.transaction() as db:
            rows = db.execute("SELECT view FROM runs WHERE owner=%s AND status<>'deleting' ORDER BY id DESC LIMIT %s",
                              (owner, LIST_LIMIT)).fetchall()
        return [r["view"] for r in rows]

    def get(self, owner, run_id):
        if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
            return None
        with self.transaction() as db:
            row = db.execute("SELECT view FROM runs WHERE id=%s AND owner=%s AND status<>'deleting'",
                             (run_id, owner)).fetchone()
        return row["view"] if row else None


def reading_invoke(reader, fallback, log=print):
    """Serve list/get from the index; everything else (and any index failure) uses the writer path."""
    def invoke(payload):
        action = payload.get("action")
        if action in ("list", "get"):
            try:
                if action == "list":
                    return reader.list(payload["owner"])
                return reader.get(payload["owner"], payload.get("id"))
            except Exception as exc:  # degrade to the original path, never fail the read
                log("library index unavailable, using history writer: " + type(exc).__name__)
        return fallback(payload)
    return invoke
