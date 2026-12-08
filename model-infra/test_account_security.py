"""Offline invariants for A9 part 1 account security (model-infra/account-security.sql).

The behavioural proof is the rolled-back live suite in qualification/account_security_test.sql (32 checks);
these tests stop the reference migration and that suite drifting from the required safeguards.
"""
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SQL = (HERE / "account-security.sql").read_text(encoding="utf-8")
SUITE = (HERE / "qualification" / "account_security_test.sql").read_text(encoding="utf-8")
PUBLIC_RPCS = ("renderlab_recovery_codes_generate", "renderlab_recovery_code_use", "renderlab_sessions",
               "renderlab_session_revoke", "renderlab_sessions_revoke_others", "renderlab_security_events")


def body(name):
    match = re.search(rf"CREATE FUNCTION renderlab_private\.{name}\(.*?\$\$(.*?)\$\$;", SQL, re.S)
    assert match, name
    return match.group(1)


class AccountSecurityMigrationTests(unittest.TestCase):
    def test_definer_functions_pin_search_path(self):
        headers = re.findall(r"CREATE FUNCTION [\w.]+\(.*?\$\$", SQL, re.S)
        self.assertGreaterEqual(len(headers), 16)
        for header in headers:
            if "SECURITY DEFINER" in header:
                self.assertIn("SET search_path = ''", header)

    def test_public_rpcs_are_invoker_and_authenticated_only(self):
        for name in PUBLIC_RPCS:
            self.assertRegex(SQL, re.compile(rf"CREATE FUNCTION public\.{name}\([^$]*?SECURITY INVOKER", re.S))
        revoke = re.search(r"REVOKE ALL ON FUNCTION public\.(.*?) FROM PUBLIC, anon, service_role;", SQL, re.S).group(1)
        grant = re.search(r"GRANT EXECUTE ON FUNCTION public\.(.*?) TO authenticated;", SQL, re.S).group(1)
        for name in PUBLIC_RPCS:
            self.assertIn(f"{name}(", revoke)
            self.assertIn(f"{name}(", grant)
        self.assertNotRegex(SQL, r"GRANT [^;]*\b(anon|service_role)\b")

    def test_codes_are_random_hashed_and_replaced(self):
        gen = body("generate_recovery_codes")
        self.assertIn("caller_session(true)", gen)           # active AAL2 session + signed in within 10 minutes
        self.assertIn("gen_random_bytes(10)", gen)            # 80-bit codes
        self.assertIn("digest(v_raw, 'sha256')", gen)
        self.assertIn("DELETE FROM renderlab_private.recovery_codes WHERE user_id = v_user", gen)
        self.assertIn("FOR i IN 1..10", gen)
        self.assertNotRegex(SQL, r"\(\s*\w+ uuid[^;]*\bcode text\b")  # no plaintext code column

    def test_code_use_counts_failures_without_raising(self):
        use = body("use_recovery_code")
        wrong = use.split("IF NOT FOUND THEN", 1)[1].split("END IF;\n  RETURN false;", 1)[0]
        self.assertNotIn("RAISE", wrong)                      # a raise would roll back the failure count
        self.assertIn("v_fail >= 5", use)
        self.assertIn("interval '15 minutes'", use)
        self.assertIn("consumed_at IS NULL", use)             # single use
        self.assertIn("DELETE FROM auth.sessions WHERE user_id = v_user AND id <> v_session", use)

    def test_history_triggers_never_block_auth(self):
        for name in ("record_session_insert", "record_factor_change"):
            self.assertIn("EXCEPTION WHEN others THEN NULL;", body(name))
        self.assertRegex(SQL, r"AFTER INSERT ON auth\.sessions")
        self.assertRegex(SQL, r"AFTER UPDATE OR DELETE ON auth\.mfa_factors")

    def test_one_year_retention(self):
        self.assertIn("interval '1 year'", body("list_security_events"))
        self.assertRegex(SQL, re.compile(r"cron\.schedule\('renderlab-security-retention'.*?interval '1 year'", re.S))

    def test_current_device_uses_sign_out(self):
        self.assertIn("p_session = v_session", body("revoke_session"))


class AccountSecuritySuiteTests(unittest.TestCase):
    def test_suite_always_rolls_back(self):
        self.assertTrue(SUITE.rstrip().endswith("END $$;"))
        self.assertIn("RAISE EXCEPTION 'A9_RESULTS", SUITE)
        self.assertEqual(len(re.findall(r"pg_temp\.(?:expect|check)\('\d\d ", SUITE)), 32)

    def test_suite_uses_only_synthetic_accounts(self):
        mails = set(re.findall(r"'([\w.-]+@[\w.-]+)'", SUITE))
        self.assertTrue(mails)
        self.assertTrue(all(m.endswith("@example.invalid") for m in mails), mails)


if __name__ == "__main__":
    unittest.main()
