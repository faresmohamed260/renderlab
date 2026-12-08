"""Offline invariants for A9 part 2 profile and profile photo (model-infra/account-profile.sql).

The behavioural proof is the rolled-back live suite in qualification/account_profile_test.sql (33 checks);
these tests stop the reference migration and that suite drifting from the required safeguards.
"""
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SQL = (HERE / "account-profile.sql").read_text(encoding="utf-8")
SUITE = (HERE / "qualification" / "account_profile_test.sql").read_text(encoding="utf-8")


def body(name):
    match = re.search(rf"CREATE FUNCTION renderlab_private\.{name}\(.*?\$\$(.*?)\$\$;", SQL, re.S)
    assert match, name
    return match.group(1)


class ProfileMigrationTests(unittest.TestCase):
    def test_definer_functions_pin_search_path(self):
        headers = re.findall(r"CREATE FUNCTION [\w.]+\(.*?\$\$", SQL, re.S)
        self.assertGreaterEqual(len(headers), 6)
        for header in headers:
            if "SECURITY DEFINER" in header:
                self.assertIn("SET search_path = ''", header)

    def test_profile_rpcs_need_verified_session(self):
        for name in ("get_profile", "update_profile"):
            self.assertIn("caller_session(false)", body(name))
        self.assertNotRegex(SQL, r"GRANT [^;]*\b(anon|service_role)\b")

    def test_display_name_rejects_invisible_and_direction_characters(self):
        upd = body("update_profile")
        for token in ("[:cntrl:]", "chr(173)", "chr(8203) || '-' || chr(8207)", "chr(8234) || '-' || chr(8238)",
                      "chr(8288) || '-' || chr(8297)", "chr(65279)", "> 50"):
            self.assertIn(token, upd)

    def test_email_comes_from_auth_not_profile(self):
        self.assertIn("u.email::text", body("get_profile"))
        self.assertTrue(SQL.isascii())  # invisible characters written as chr() codes, never literally
        self.assertNotRegex(SQL, r"CREATE TABLE renderlab_private\.profiles \([^;]*\bemail\b")

    def test_photo_bucket_private_and_limited(self):
        self.assertIn("VALUES ('avatars', 'avatars', false, 2097152, ARRAY['image/png','image/jpeg','image/webp'])", SQL)
        self.assertNotIn("svg", SQL.lower().split("insert into storage.buckets", 1)[1].split(";", 1)[0])

    def test_photo_policies_exact_owner_path_and_session(self):
        policies = re.findall(r"CREATE POLICY (renderlab_avatar_\w+) ON storage\.objects FOR (\w+) TO authenticated(.*?);", SQL, re.S)
        self.assertEqual({p[1] for p in policies}, {"SELECT", "INSERT", "UPDATE", "DELETE"})
        for name, _, rule in policies:
            self.assertIn("name = (SELECT auth.uid())::text || '/avatar'", rule, name)
            self.assertIn("renderlab_session_active()", rule, name)
            self.assertNotIn("LIKE", rule, name)

    def test_history_triggers_never_block(self):
        for name in ("record_user_change", "record_avatar_change"):
            self.assertIn("EXCEPTION WHEN others THEN NULL;", body(name))


class ProfileSuiteTests(unittest.TestCase):
    def test_suite_always_rolls_back(self):
        self.assertTrue(SUITE.rstrip().endswith("END $$;"))
        self.assertIn("RAISE EXCEPTION 'A9P_RESULTS", SUITE)
        self.assertEqual(len(re.findall(r"pg_temp\.(?:expect|check)\('\d\d ", SUITE)), 33)

    def test_suite_uses_only_synthetic_accounts(self):
        mails = set(re.findall(r"'([\w.-]+@[\w.-]+)'", SUITE))
        self.assertTrue(mails)
        self.assertTrue(all(m.endswith("@example.invalid") for m in mails), mails)


if __name__ == "__main__":
    unittest.main()
