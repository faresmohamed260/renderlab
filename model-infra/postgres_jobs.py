"""Shared receipt persistence for an independently hosted API.

The database is a private metadata journal, not an execution queue. A dedicated
server-only role can read/insert receipts and update attempt outcomes. No DDL,
credentials, payloads, or provider calls occur in database transactions.
"""
from contextlib import contextmanager
from pathlib import Path
from async_jobs import JobStore

ROLE = "renderlab_job_writer"
# Short metadata transactions only. Keep the same transaction serialization
# contract as SQLite across independently restarted/replicated API processes.
LOCK = 726830094201


class _Connection:
    """Translate only the fixed parameterized SQL of JobStore."""
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, params=()):
        return self.connection.execute(sql.replace("?", "%s"), params)


class PostgresJobStore(JobStore):
    def __init__(self, *, dsn, project_ref, expected_host, ca_file, transport, clock=None, require_management_schema=False):
        import re
        import time
        from psycopg.conninfo import conninfo_to_dict

        if not re.fullmatch(r"[a-z0-9]{20}", project_ref):
            raise ValueError("Invalid Supabase project")
        direct = f"db.{project_ref}.supabase.co"
        if expected_host != direct and not re.fullmatch(r"aws-[0-9]+-[a-z0-9-]+\.pooler\.supabase\.com", expected_host):
            raise ValueError("Explicit Supabase database host required")
        # Restrict conninfo rather than permitting options that can change
        # the role, TLS identity, destination or session behavior.
        config = conninfo_to_dict(dsn)
        if set(config) - {"host", "port", "dbname", "user", "password", "sslmode"}:
            raise ValueError("Unsupported database connection settings")
        expected_user = ROLE if expected_host == direct else f"{ROLE}.{project_ref}"
        if (config.get("host") != expected_host or config.get("port", "5432") != "5432"
                or config.get("dbname") != "postgres" or config.get("user") != expected_user
                or not config.get("password") or config.get("sslmode", "verify-full") != "verify-full"):
            raise ValueError("Dedicated session-mode database connection required")
        ca = Path(ca_file)
        if not ca.is_absolute() or not ca.is_file():
            raise ValueError("Pinned database CA file required")
        self._config = {**config, "sslmode": "verify-full", "sslrootcert": str(ca),
                        "connect_timeout": 5, "application_name": "renderlab-job-api"}
        import threading
        self._idle, self._pool_lock = [], threading.Lock()
        self._slots = threading.BoundedSemaphore(self.POOL_SIZE)
        self.transport = transport
        self.clock = clock or time.time
        # Runtime must never create/migrate schema or elevate its privileges.
        with self.transaction() as db:
            row = db.execute("SELECT version FROM schema_version").fetchone()
            if row is None or row["version"] not in ((2,) if require_management_schema else (1,2)):
                raise RuntimeError("Job receipt schema is not qualified")

    # P4: at most POOL_SIZE open connections (hard cap). One API process on Oracle (2026-12-11 load test:
    # 2 was the queue under 100 users); Supabase Free allows 60 in total, ~10 used by everything else.
    POOL_SIZE = 6

    def _open(self):
        """New session: role and limits are checked/set once, then the connection is reused (B3 item 6)."""
        import psycopg
        from psycopg.rows import dict_row

        conn = psycopg.connect(**self._config, row_factory=dict_row, prepare_threshold=None, autocommit=True)
        try:
            conn.execute("SET search_path = pg_catalog, renderlab_jobs")
            conn.execute("SET statement_timeout = '5000ms'")
            conn.execute("SET lock_timeout = '3000ms'")
            conn.execute("SET idle_in_transaction_session_timeout = '15s'")
            role = conn.execute("SELECT current_user AS role").fetchone()
            if role["role"] != ROLE:
                raise RuntimeError("Unexpected database role")
        except Exception:
            conn.close()
            raise
        return conn

    @contextmanager
    def transaction(self):
        """Writes: one short transaction under the global advisory lock (unchanged contract)."""
        with self._session(read_only=False) as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
            yield _Connection(conn)

    def session_active(self, identity):
        """P4 phase 3: is this exact signed session still active? One short query, no lock."""
        with self._session(read_only=None) as conn:  # single autocommit statement: one round trip
            row = conn.execute("SELECT renderlab_private.api_session_active(%s::uuid, %s::uuid, %s) AS active",
                               (identity.session_id, identity.user_id, identity.assurance)).fetchone()
        return row["active"] is True

    @contextmanager
    def read_transaction(self):
        """P4 phase 2: reads take one consistent snapshot and no lock, so status checks never queue."""
        with self._session(read_only=True) as conn:
            yield _Connection(conn)

    @contextmanager
    def read_statement(self):
        """P4 (Oracle): exactly one read statement in autocommit: consistent on its own, one database trip
        (no BEGIN/COMMIT). Callers with more than one statement use read_transaction."""
        with self._session(read_only=None) as conn:
            yield _Connection(conn)

    @contextmanager
    def _session(self, *, read_only):
        if not self._slots.acquire(timeout=5):
            raise RuntimeError("Database connections busy")
        try:
            with self._pooled(read_only) as conn:
                yield conn
        finally:
            self._slots.release()

    @contextmanager
    def _pooled(self, read_only):
        import time
        with self._pool_lock:
            conn, used = self._idle.pop() if self._idle else (None, 0)
        if conn is not None and not conn.closed and time.monotonic() - used > 30:
            try:  # the server may have dropped an idle session; never fail a request on that
                conn.execute("SELECT 1")
            except Exception:
                conn.close()
        if conn is None or conn.closed:
            conn = self._open()
        try:
            if read_only is None:
                yield conn
            elif read_only:
                # One round trip opens the snapshot (instead of BEGIN + SET TRANSACTION).
                conn.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
                try:
                    yield conn
                except BaseException:
                    try:
                        conn.execute("ROLLBACK")
                    except Exception:
                        pass  # the connection is closed below either way
                    raise
                conn.execute("COMMIT")
            else:
                with conn.transaction():
                    yield conn
        except BaseException:
            conn.close()  # never reuse a connection after any error
            raise
        with self._pool_lock:
            if len(self._idle) < self.POOL_SIZE and not conn.closed:
                self._idle.append((conn, time.monotonic()))
                return
        conn.close()
