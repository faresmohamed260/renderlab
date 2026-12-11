"""Offline PostgreSQL adapter checks; live restricted-role connection remains a release gate."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from async_jobs import JobStore, JobConflict
from postgres_jobs import PostgresJobStore, _Connection, LOCK, ROLE

REF="rashyleshocuvpgcooxy"
HOST=f"db.{REF}.supabase.co"

class PostgresAdapterTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.ca=Path(temp.name)/"ca.pem"
        self.ca.write_text("synthetic CA placeholder")
        self.transport=MagicMock()
        self.params={"dsn":f"host={HOST} port=5432 dbname=postgres user={ROLE} password=synthetic sslmode=verify-full",
                     "project_ref":REF,"expected_host":HOST,"ca_file":str(self.ca),"transport":self.transport}
    def connection(self):
        c=MagicMock()
        c.__enter__.return_value=c
        def execute(sql,params=()):
            cursor=MagicMock()
            cursor.fetchone.return_value=({"role":ROLE} if "current_user" in sql else {"active":True} if "api_session_active" in sql else {"version":1})
            return cursor
        c.execute.side_effect=execute
        return c

    def test_connection_settings_and_short_transaction_lock(self):
        c=self.connection()
        with patch("psycopg.connect",return_value=c) as connect:
            s=PostgresJobStore(**self.params)
            args=connect.call_args.kwargs
            self.assertEqual(args["sslmode"],"verify-full")
            self.assertEqual(args["sslrootcert"],str(self.ca))
            self.assertEqual(args["connect_timeout"],5)
            self.assertIsNone(args["prepare_threshold"])
            calls=c.execute.call_args_list
            self.assertTrue(any(x.args==("SELECT pg_advisory_xact_lock(%s)",(LOCK,)) for x in calls))
            self.assertTrue(any("statement_timeout" in x.args[0] for x in calls))
            self.assertTrue(any("lock_timeout" in x.args[0] for x in calls))
            self.assertTrue(any("search_path = pg_catalog, renderlab_jobs" in x.args[0] for x in calls))
            self.assertFalse(any("CREATE " in x.args[0] for x in calls))
            c.execute.reset_mock()
            with s.transaction() as db: db.execute("SELECT * FROM jobs WHERE owner=? AND id=?",("owner","id"))
            c.execute.assert_any_call("SELECT * FROM jobs WHERE owner=%s AND id=%s",("owner","id"))
        self.transport.spawn.assert_not_called()

    def test_connections_reused_closed_on_error_and_rechecked_when_idle(self):
        conns=[]
        def make(**kw):
            c=self.connection(); c.closed=False
            c.close.side_effect=lambda: setattr(c,"closed",True)
            conns.append(c); return c
        with patch("psycopg.connect",side_effect=make) as connect:
            s=PostgresJobStore(**self.params)
            opened=connect.call_count
            for _ in range(3):
                with s.transaction() as db: db.execute("SELECT 1",())
            self.assertEqual(connect.call_count,opened)  # warm connection reused, no new login
            self.assertTrue(connect.call_args.kwargs["autocommit"])
            with self.assertRaises(RuntimeError):
                with s.transaction(): raise RuntimeError("boom")
            self.assertTrue(conns[-1].closed)  # never reused after an error
            with s.transaction() as db: db.execute("SELECT 1",())
            self.assertEqual(connect.call_count,opened+1)
            c,_=s._idle[0]; s._idle[0]=(c,0)  # idle long ago: pinged before reuse
            c.execute.side_effect=OSError("dropped")
            with s.transaction() as db: pass
            self.assertEqual(connect.call_count,opened+2)

    def test_reads_skip_writer_lock_and_connections_are_capped(self):
        import threading
        c=self.connection(); c.closed=False
        with patch("psycopg.connect",return_value=c):
            s=PostgresJobStore(**self.params)
            c.execute.reset_mock()
            with s.read_transaction() as db: db.execute("SELECT 1",())
            calls=[x.args[0] for x in c.execute.call_args_list]
            self.assertIn("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY",calls)
            self.assertIn("COMMIT",calls)
            self.assertFalse(any("advisory" in x for x in calls))
            c.execute.reset_mock()
            with s.transaction() as db: pass
            self.assertTrue(any("advisory" in x.args[0] for x in c.execute.call_args_list))
            # Hard cap: with POOL_SIZE sessions held, another waits and then reports busy.
            held=[s._slots.acquire() for _ in range(s.POOL_SIZE)]
            with patch.object(s._slots,"acquire",wraps=lambda timeout: False):
                with self.assertRaises(RuntimeError):
                    with s.read_transaction(): pass
            for _ in held: s._slots.release()
            with s.read_transaction(): pass
            # Session check: one autocommit statement, no BEGIN/COMMIT and no lock.
            c.execute.reset_mock()
            ident=type("I",(),{"session_id":"s","user_id":"u","assurance":"aal1"})()
            s.session_active(ident)
            calls=[x.args[0] for x in c.execute.call_args_list]
            self.assertEqual(len(calls),1); self.assertIn("api_session_active",calls[0])
            # P4 (Oracle): a one-statement read is one trip: no BEGIN/COMMIT, no lock.
            c.execute.reset_mock()
            with s.read_statement() as db: db.execute("SELECT 1",())
            calls=[x.args[0] for x in c.execute.call_args_list]
            self.assertEqual(calls,["SELECT 1"])
            self.assertEqual(s.POOL_SIZE,6)

    def test_pooler_role_and_session_port(self):
        host="aws-0-eu-west-1.pooler.supabase.com"
        args={**self.params,"expected_host":host,"dsn":f"host={host} dbname=postgres user={ROLE}.{REF} password=synthetic sslmode=verify-full"}
        with patch("psycopg.connect",return_value=self.connection()):
            PostgresJobStore(**args)
            with self.assertRaises(ValueError):PostgresJobStore(**{**args,"dsn":args["dsn"]+" port=6543"})
            with self.assertRaises(ValueError):PostgresJobStore(**{**args,"dsn":args["dsn"].replace(f"{ROLE}.{REF}",ROLE)})

    def test_reject_privileged_roles_nonverified_tls_or_alternate_hosts(self):
        bad=[
            self.params["dsn"].replace(f"user={ROLE}","user=postgres"),
            self.params["dsn"].replace("sslmode=verify-full","sslmode=require"),
            self.params["dsn"].replace(HOST,"elsewhere.invalid"),
            self.params["dsn"]+" options='-c role=postgres'",
            self.params["dsn"]+" hostaddr=127.0.0.1",
            self.params["dsn"].replace(" password=synthetic",""),
        ]
        with patch("psycopg.connect") as connect:
            for dsn in bad:
                with self.subTest(dsn=dsn):
                    with self.assertRaises(ValueError):PostgresJobStore(**{**self.params,"dsn":dsn})
            with self.assertRaises(ValueError):PostgresJobStore(**{**self.params,"ca_file":"relative.pem"})
            connect.assert_not_called()

    def test_actual_database_role_and_schema_must_match(self):
        for wrong in ({"role":"postgres"},{"version":3}):
            c=self.connection()
            def execute(sql,params=()):
                cursor=MagicMock()
                cursor.fetchone.return_value=(wrong if ("role" in wrong and "current_user" in sql) or ("version" in wrong and "schema_version" in sql) else {"role":ROLE,"version":1})
                return cursor
            c.execute.side_effect=execute
            with patch("psycopg.connect",return_value=c):
                with self.assertRaises(RuntimeError):PostgresJobStore(**self.params)
        self.transport.spawn.assert_not_called()

    def test_management_requires_schema_two(self):
        with patch("psycopg.connect",return_value=self.connection()):
            with self.assertRaises(RuntimeError):
                PostgresJobStore(**self.params,require_management_schema=True)
        c=self.connection()
        original=c.execute.side_effect
        def execute(sql,params=()):
            cursor=original(sql,params)
            if "schema_version" in sql:cursor.fetchone.return_value={"version":2}
            return cursor
        c.execute.side_effect=execute
        with patch("psycopg.connect",return_value=c):
            PostgresJobStore(**self.params,require_management_schema=True)
            PostgresJobStore(**self.params)

    def test_parameters_never_interpolated(self):
        c=MagicMock()
        _Connection(c).execute("SELECT * FROM jobs WHERE owner=? AND action_key=?",("owner","'; DROP TABLE jobs; --"))
        c.execute.assert_called_once_with("SELECT * FROM jobs WHERE owner=%s AND action_key=%s",("owner","'; DROP TABLE jobs; --"))

if __name__=="__main__":unittest.main()
