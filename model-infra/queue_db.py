"""P4 M4: the render queue on Postgres, login role renderlab_render_queue (render tables only).

Same strict connection rules as the other writer roles (fixed host and role, TLS verify-full, pinned
CA). Every queue transaction takes one advisory lock, so the writer (enqueue), the dispatcher and the
waiters' reads never interleave decisions. Short statements only; workers never use this.
"""
import os
import tempfile
import threading
from contextlib import contextmanager

ROLE = "renderlab_render_queue"
LOCK = 726830094202  # receipts use ...201
PROJECT_REF = "rashyleshocuvpgcooxy"


class _Connection:
    """RenderQueue writes `?` placeholders (sqlite style); psycopg wants `%s`."""

    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params=()):
        return self.connection.execute(sql.replace("?", "%s"), params)


class QueueDatabase:
    def __init__(self, config, connect=None):
        self._config, self._connect = config, connect
        self._conn, self._lock = None, threading.Lock()

    def _open(self):
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(**self._config, row_factory=dict_row, prepare_threshold=None, autocommit=True)
        try:
            conn.execute("SET search_path = pg_catalog, renderlab_jobs")
            conn.execute("SET statement_timeout = '5000ms'")
            conn.execute("SET lock_timeout = '3000ms'")
            conn.execute("SET idle_in_transaction_session_timeout = '15s'")
            if conn.execute("SELECT current_user AS role").fetchone()["role"] != ROLE:
                raise RuntimeError("Unexpected database role")
        except Exception:
            conn.close()
            raise
        return conn

    def _connect_with_retry(self, attempts=4):
        """Opening a session is safe to retry (nothing ran yet); a busy role limit is usually brief."""
        import time
        for attempt in range(attempts):
            try:
                return self._open()
            except Exception as exc:
                if attempt == attempts - 1 or "too many connections" not in str(exc):
                    raise
                time.sleep(0.5 * 2 ** attempt)

    @contextmanager
    def transaction(self):
        # One connection per container, one transaction at a time; a failed connection is never reused.
        with self._lock:
            if self._conn is None or self._conn.closed:
                self._conn = self._connect_with_retry()
            conn = self._conn
            try:
                with conn.transaction():
                    conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
                    yield _Connection(conn)
            except BaseException:
                conn.close()
                raise


_queue = None


def render_queue():
    """RenderQueue for this container from secret renderlab-render-queue, or None when not configured."""
    global _queue
    if _queue is None:
        if not os.environ.get("RENDERLAB_QUEUE_DSN"):
            return None
        from psycopg.conninfo import conninfo_to_dict
        from db_ca import normalize_ca_pem
        from library_index import connection_config
        from render_queue import RenderQueue
        with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", prefix="renderlab-queue-ca-", suffix=".pem",
                                         delete=False) as f:
            f.write(normalize_ca_pem(os.environ["RENDERLAB_QUEUE_DB_CA_PEM"]))
        dsn = os.environ["RENDERLAB_QUEUE_DSN"]
        config = connection_config(dsn, PROJECT_REF, conninfo_to_dict(dsn).get("host", ""), f.name, ROLE,
                                   "renderlab-render-queue")
        from progress_events import RealtimeSend
        # PP6: live progress messages in the same transactions (needs perceived-performance-realtime.sql, P7)
        _queue = RenderQueue(QueueDatabase(config).transaction, publish=RealtimeSend())
    return _queue
