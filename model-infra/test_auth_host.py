"""Offline host configuration guard tests. Never deploy or use real secrets."""
import unittest
from auth_host import validate_host_config, normalize_ca_pem
from auth_boundary import BadRequest


class HostConfigTests(unittest.TestCase):
    def setUp(self):
        self.env = {
            "RENDERLAB_AUTH_QUALIFICATION_USERS": "00000000-0000-4000-8000-000000000001",
            "RENDERLAB_AUTH_JOB_DSN": "synthetic",
            "RENDERLAB_AUTH_JOB_DB_HOST": "db.example.invalid",
            "RENDERLAB_AUTH_JOB_DB_CA_PEM": "-----BEGIN CERTIFICATE-----\nsynthetic\n-----END CERTIFICATE-----",
        }

    def test_accepts_server_only_shared_store(self):
        self.assertEqual(validate_host_config(self.env), self.env["RENDERLAB_AUTH_JOB_DB_CA_PEM"])

    def test_requires_explicit_qualification_identities(self):
        for value in ("", " , "):
            with self.assertRaises(RuntimeError):
                validate_host_config({**self.env, "RENDERLAB_AUTH_QUALIFICATION_USERS": value})
        with self.assertRaises((BadRequest, ValueError)):
            validate_host_config({**self.env, "RENDERLAB_AUTH_QUALIFICATION_USERS": "not-a-uuid"})

    def test_management_blocked_until_host_qualification(self):
        with self.assertRaisesRegex(RuntimeError,"not yet qualified"):
            validate_host_config({**self.env,"RENDERLAB_AUTH_JOB_MANAGEMENT":"qualification"})

    def test_scoped_deletion_requires_exact_receipts(self):
        mode={**self.env,"RENDERLAB_AUTH_JOB_MANAGEMENT":"qualification"}
        for scope in ("", "*", "a"*32+",", "a"*32+","+"a"*32, "not-a-job"):
            with self.subTest(scope=scope), self.assertRaises(RuntimeError):
                validate_host_config({**mode,"RENDERLAB_AUTH_DELETION_JOB_IDS":scope})
        scoped={**mode,"RENDERLAB_AUTH_DELETION_JOB_IDS":"a"*32+","+"b"*32}
        self.assertEqual(validate_host_config(scoped),self.env["RENDERLAB_AUTH_JOB_DB_CA_PEM"])
        with self.assertRaises(RuntimeError):
            validate_host_config({**self.env,"RENDERLAB_AUTH_DELETION_JOB_IDS":"a"*32})

    def test_protected_cancel_mode(self):
        self.assertEqual(validate_host_config({**self.env,"RENDERLAB_AUTH_JOB_MANAGEMENT":"cancel_qualification"}),
                         self.env["RENDERLAB_AUTH_JOB_DB_CA_PEM"])

    def test_rejects_every_browser_origin(self):
        for origin in ("https://renderlab.example", "http://127.0.0.1:8769", "*"):
            with self.subTest(origin=origin), self.assertRaises(RuntimeError):
                validate_host_config({**self.env, "RENDERLAB_AUTH_ALLOWED_ORIGINS": origin})

    def test_requires_shared_database_and_host(self):
        for changes in ({"RENDERLAB_AUTH_JOB_DSN": ""},
                        {"RENDERLAB_AUTH_JOB_DB": "/tmp/local.sqlite"},
                        {"RENDERLAB_AUTH_JOB_DB_HOST": ""}):
            with self.subTest(changes=changes), self.assertRaises(RuntimeError):
                validate_host_config({**self.env, **changes})

    def test_ca_line_wrapping_only_and_fingerprint(self):
        import base64, hashlib
        der = b"synthetic certificate bytes" * 8
        b64 = base64.b64encode(der).decode()
        fingerprint = hashlib.sha256(der).hexdigest()
        flat = "-----BEGIN CERTIFICATE-----" + b64 + "-----END CERTIFICATE-----"
        normalized = normalize_ca_pem(flat, fingerprint)
        self.assertEqual(normalize_ca_pem(normalized, fingerprint), normalized)
        for invalid in (flat + flat, flat.replace(b64, "aGVsbG8="), flat.replace("BEGIN", "INVALID")):
            with self.assertRaises(ValueError):
                normalize_ca_pem(invalid, fingerprint)

    def test_rejects_missing_or_oversized_ca(self):
        for pem in ("", "not a certificate", "-----BEGIN CERTIFICATE-----" + "x" * 65536):
            with self.assertRaises(RuntimeError):
                validate_host_config({**self.env, "RENDERLAB_AUTH_JOB_DB_CA_PEM": pem})


if __name__ == "__main__":
    unittest.main()
