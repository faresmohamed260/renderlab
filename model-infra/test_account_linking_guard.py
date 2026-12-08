"""Offline invariants for the A7 account-linking guard (model-infra/account-linking-guard.sql).

The behavioural proof is the rolled-back live suite in qualification/account_linking_guard_test.sql;
these tests stop the reference migration and that suite drifting from the required safeguards.
"""
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SQL = (HERE / "account-linking-guard.sql").read_text(encoding="utf-8")
SUITE = (HERE / "qualification" / "account_linking_guard_test.sql").read_text(encoding="utf-8")


def functions(sql):
    return re.findall(r"CREATE FUNCTION ([\w.]+)\((.*?)\)\s*RETURNS (\w+) LANGUAGE (\w+)(.*?) AS \$\$", sql, re.S)


class GuardMigrationTests(unittest.TestCase):
    def test_all_identity_writes_are_guarded(self):
        for op in ("INSERT", "DELETE", "UPDATE"):
            self.assertRegex(SQL, rf"CREATE TRIGGER renderlab_identity_{op.lower()}_guard BEFORE {op} ON auth\.identities\s+FOR EACH ROW")

    def test_definer_functions_pin_search_path(self):
        found = functions(SQL)
        self.assertGreaterEqual(len(found), 6)
        for name, _, _, _, attrs in found:
            if "SECURITY DEFINER" in attrs:
                self.assertIn("SET search_path = ''", attrs, name)

    def test_private_objects_not_exposed(self):
        self.assertRegex(SQL, r"REVOKE ALL ON renderlab_private\.link_grants, renderlab_private\.security_events FROM PUBLIC, anon, authenticated, service_role")
        for fn in ("guard_identity_insert", "usable_methods_after"):
            self.assertIn(f"renderlab_private.{fn}(", SQL)
        self.assertNotRegex(SQL, r"GRANT [^;]*\bTO anon\b")
        self.assertNotRegex(SQL, r"GRANT EXECUTE ON FUNCTION renderlab_private\.(guard_|usable_)")

    def test_grant_policy(self):
        self.assertIn("renderlab_private.session_active(v_session, v_user, auth.jwt()->>'aal')", SQL)
        self.assertIn("auth.mfa_amr_claims", SQL)  # server-side sign-in time, not a client claim
        self.assertIn("interval '10 minutes'", SQL)
        self.assertIn("p_provider IS DISTINCT FROM 'google'", SQL)
        self.assertIn("user_id uuid PRIMARY KEY", SQL)  # one outstanding grant per account
        self.assertIn("FOR UPDATE", SQL)  # per-account serialization

    def test_grants_are_single_use_and_expire(self):
        self.assertEqual(SQL.count("DELETE FROM renderlab_private.link_grants"), 2)
        self.assertEqual(SQL.count("expires_at > pg_catalog.now()"), 2)

    def test_last_method_and_revocation_enforced_in_trigger(self):
        delete_guard = SQL.split("guard_identity_delete()", 1)[1].split("END $$;", 1)[0]
        self.assertIn("usable_methods_after(OLD.user_id, OLD.id) < 1", delete_guard)
        self.assertIn("DELETE FROM auth.sessions WHERE user_id = OLD.user_id AND id <> v_grant.session_id", delete_guard)

    def test_identities_cannot_move_between_accounts(self):
        self.assertIn("NEW.user_id IS DISTINCT FROM OLD.user_id", SQL)


class QualificationSuiteTests(unittest.TestCase):
    REQUIRED = ("direct link without grant denied", "stale sign-in denied", "foreign session denied",
                "forged aal claim denied", "grant replay denied", "cross-owner unlink denied",
                "unlink without grant denied", "reparent denied", "other sessions revoked",
                "last method blocked even with grant", "oauth-only last method denied",
                "expired grant denied", "newer grant supersedes older", "MFA account needs AAL2",
                "security events recorded", "account deletion cascade allowed")

    def test_suite_covers_every_safeguard(self):
        for label in self.REQUIRED:
            self.assertIn(label, SUITE)

    def test_suite_always_rolls_back_and_uses_synthetic_data(self):
        self.assertTrue(SUITE.rstrip().endswith("END $$;"))
        self.assertIn("RAISE EXCEPTION 'A7_RESULTS", SUITE)
        self.assertNotRegex(SUITE, r"(?i)\bCOMMIT\b")
        self.assertNotIn("@gmail", SUITE)
        self.assertIn("@example.invalid", SUITE)


if __name__ == "__main__":
    unittest.main()
