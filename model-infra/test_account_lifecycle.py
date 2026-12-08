"""Offline invariants for A9 part 3a account deletion and data export (model-infra/account-lifecycle.sql).

The behavioural proof is the rolled-back live suite in qualification/account_lifecycle_test.sql (39 checks);
these tests stop the reference migration and that suite drifting from the owner decisions and safeguards.
"""
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SQL = (HERE / "account-lifecycle.sql").read_text(encoding="utf-8")
SUITE = (HERE / "qualification" / "account_lifecycle_test.sql").read_text(encoding="utf-8")


def body(name):
    match = re.search(rf"FUNCTION renderlab_private\.{name}\(.*?\$\$(.*?)\$\$;", SQL, re.S)
    assert match, name
    return match.group(1)


class LifecycleMigrationTests(unittest.TestCase):
    def test_ascii_and_definer_search_path(self):
        self.assertTrue(SQL.isascii())
        headers = re.findall(r"CREATE (?:OR REPLACE )?FUNCTION [\w.]+\(.*?\$\$", SQL, re.S)
        self.assertGreaterEqual(len(headers), 19)
        for header in headers:
            if "SECURITY DEFINER" in header:
                self.assertIn("SET search_path = ''", header)

    def test_seven_day_grace_and_export_link(self):
        self.assertIn("CHECK (purge_after >= requested_at + interval '7 days')", SQL)
        self.assertIn("pg_catalog.now() + interval '7 days'", body("request_deletion"))
        self.assertIn("expires_at = ready_at + interval '7 days'", SQL)
        self.assertIn("pg_catalog.now() + interval '7 days'", body("complete_export"))

    def test_deletion_locks_every_renderlab_session(self):
        self.assertIn("NOT EXISTS (SELECT 1 FROM renderlab_private.account_deletions d WHERE d.user_id=s.user_id)",
                      body("session_active"))
        request = body("request_deletion")
        self.assertIn("caller_session(true)", request)
        self.assertIn("DELETE FROM auth.sessions WHERE user_id = auth.uid() AND id <> v_session", request)

    def test_cancel_only_before_purge_with_recent_sign_in(self):
        cancel = body("cancel_deletion")
        self.assertIn("locked_caller(true)", cancel)
        self.assertIn("IF v_state <> 'scheduled' THEN", cancel)
        self.assertIn("v_aal = 'aal2' OR NOT EXISTS", body("locked_caller"))

    def test_finish_never_forced(self):
        finish = body("finish_account_deletion")
        for guard in ("cleanup steps not confirmed", "profile photo still stored", "export file still stored",
                      "unsettled jobs need inspection", "l.phase <> 'settled'"):
            self.assertIn(guard, finish)
        self.assertLess(finish.index("unsettled jobs"), finish.index("DELETE FROM auth.users"))

    def test_worker_steps_granted_to_nobody(self):
        grant = re.search(r"GRANT EXECUTE ON FUNCTION renderlab_private\.(.*?) TO authenticated;", SQL, re.S).group(1)
        for worker in ("claim_due_deletion", "record_deletion_step", "finish_account_deletion", "account_snapshot",
                       "claim_export", "complete_export", "fail_export", "clear_export_artifact"):
            self.assertNotIn(worker, grant)
            self.assertNotRegex(SQL, rf"GRANT[^;]*{worker}")

    def test_snapshot_excludes_secrets(self):
        snap = body("account_snapshot")
        for secret in ("encrypted_password", "secret", "code_hash", "token"):
            self.assertNotIn(secret, snap.replace("COALESCE(u.encrypted_password, '') <> ''", ""))
        self.assertIn("'has_password', COALESCE(u.encrypted_password, '') <> ''", snap)

    def test_no_user_quota(self):
        # One in-progress export per account is idempotency (repeat requests return it), not a usage limit.
        self.assertEqual(SQL.lower().count("quota"), 1)
        self.assertIn("idempotency, not a quota", SQL)
        self.assertNotRegex(SQL.lower(), r"credits|subscription|per hour|rate limit")


class LifecycleSuiteTests(unittest.TestCase):
    def test_suite_always_rolls_back_with_39_checks(self):
        self.assertTrue(SUITE.rstrip().endswith("END $$;"))
        self.assertIn("RAISE EXCEPTION 'A9L_RESULTS", SUITE)
        self.assertEqual(len(re.findall(r"pg_temp\.(?:check|expect)\('\d\d ", SUITE)), 39)
        self.assertIn("@example.invalid", SUITE)


if __name__ == "__main__":
    unittest.main()
