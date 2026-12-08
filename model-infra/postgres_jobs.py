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
    def __init__(self, *, dsn, project_ref, expected_host, ca_file, transport, clock=None, admission=None, require_management_schema=False):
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
        self.transport = transport
        self.clock = clock or time.time
        self.admission = admission
        # Runtime must never create/migrate schema or elevate its privileges.
        with self.transaction() as db:
            row = db.execute("SELECT version FROM schema_version").fetchone()
            if row is None or row["version"] not in ((2,) if require_management_schema else (1,2)):
                raise RuntimeError("Job receipt schema is not qualified")

    @contextmanager
    def transaction(self):
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(**self._config, row_factory=dict_row,
                             prepare_threshold=None) as conn:
            with conn.transaction():
                conn.execute("SET LOCAL search_path = pg_catalog, renderlab_jobs")
                conn.execute("SET LOCAL statement_timeout = '5000ms'")
                conn.execute("SET LOCAL lock_timeout = '3000ms'")
                role = conn.execute("SELECT current_user AS role").fetchone()
                if role["role"] != ROLE:
                    raise RuntimeError("Unexpected database role")
                conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
                yield _Connection(conn)
