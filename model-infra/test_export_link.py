"""A9 export download link: own ready, unexpired export only; path derived from the verified identity."""
import io
import json
import time
import unittest
from datetime import datetime, timezone
from urllib.error import HTTPError

from fastapi.testclient import TestClient
from auth_api import create_app, timestamp
from auth_boundary import AuthError, Identity, SupabaseIdentity

A = "12345678-1234-4234-8234-123456789abc"
B = "87654321-4321-4321-8321-cba987654321"
SID = "12345678-1234-4234-8234-123456789def"
REF = "rashyleshocuvpgcooxy"
E1 = "11111111-1111-4111-8111-111111111111"
E2 = "22222222-2222-4222-8222-222222222222"


def iso(offset):
    return datetime.fromtimestamp(time.time() + offset, timezone.utc).isoformat()


class Provider:
    def __init__(self, rows):
        self.rows = rows

    def authenticate(self, token):
        uid = {"Bearer a": A, "Bearer b": B}.get(token)
        if uid is None:
            raise AuthError("Invalid or expired session")
        return Identity(f"supabase:{REF}:{uid}", uid, SID, "aal1")

    def export_record(self, authorization, export_id):
        return next((r for r in self.rows.get(authorization, []) if r["export_id"] == export_id), None)


class ExportLinkTests(unittest.TestCase):
    def client(self, rows, links=True, active=True):
        self.signed = []

        def sign(ref, expires):
            self.signed.append((ref, expires))
            return "https://r2.example.invalid/" + ref

        return TestClient(create_app(Provider(rows), lambda i: active, lambda p: None,
                                     export_links=sign if links else None))

    def post(self, c, export_id, token="a"):
        return c.post(f"/v1/account/exports/{export_id}/link", headers={"Authorization": "Bearer " + token})

    def test_own_ready_export_gets_link_for_derived_path(self):
        c = self.client({"Bearer a": [{"export_id": E1, "state": "ready", "expires_at": iso(3600)}]})
        r = self.post(c, E1)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.signed[0][0], f"exports/{A}/{E1}.zip")
        self.assertAlmostEqual(self.signed[0][1], time.time() + 3600, delta=5)
        self.assertEqual(r.headers["cache-control"], "no-store")

    def test_not_ready_expired_foreign_or_disabled_is_404(self):
        rows = {"Bearer a": [{"export_id": E1, "state": "building", "expires_at": None},
                             {"export_id": E2, "state": "ready", "expires_at": iso(-1)}]}
        c = self.client(rows)
        for export_id, token in ((E1, "a"), (E2, "a"), (E1, "b"), ("not-a-uuid", "a")):
            self.assertEqual(self.post(c, export_id, token).status_code, 404)
        self.assertEqual(self.signed, [])
        c = self.client({"Bearer a": [{"export_id": E1, "state": "ready", "expires_at": iso(3600)}]}, links=False)
        self.assertEqual(self.post(c, E1).status_code, 404)

    def test_signed_out_or_locked_account_refused(self):
        c = self.client({"Bearer a": [{"export_id": E1, "state": "ready", "expires_at": iso(3600)}]}, active=False)
        self.assertEqual(self.post(c, E1).status_code, 401)
        self.assertEqual(self.post(c, E1, "zzz").status_code, 401)
        self.assertEqual(self.signed, [])

    def test_postgrest_timestamps(self):
        self.assertEqual(timestamp("2026-12-16T10:00:00+00:00"), 1797415200.0)
        self.assertAlmostEqual(timestamp("2026-12-16T10:00:00.12345+00:00"), 1797415200.12345, places=4)
        self.assertEqual(timestamp("2026-12-16T12:00:00+02:00"), 1797415200.0)
        with self.assertRaises(ValueError):
            timestamp("yesterday")


class ExportRecordTests(unittest.TestCase):
    class Resp(io.BytesIO):
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def identity(self, opener):
        return SupabaseIdentity(REF, "sb_publishable_x", opener=opener)

    def test_uses_callers_own_token_and_finds_row(self):
        seen = []

        def opener(req, timeout):
            seen.append(req)
            return self.Resp(json.dumps([{"export_id": E1, "state": "ready"}]).encode())

        self.assertEqual(self.identity(opener).export_record("Bearer t", E1)["state"], "ready")
        self.assertIsNone(self.identity(opener).export_record("Bearer t", E2))
        self.assertTrue(seen[0].full_url.endswith("/rest/v1/rpc/renderlab_exports"))
        self.assertEqual(seen[0].get_header("Authorization"), "Bearer t")

    def test_rejected_token_is_auth_error(self):
        def opener(req, timeout):
            raise HTTPError(req.full_url, 401, "no", {}, None)

        with self.assertRaises(AuthError):
            self.identity(opener).export_record("Bearer t", E1)


if __name__ == "__main__":
    unittest.main()


class ExportLinkWiringTests(unittest.TestCase):
    def test_host_holds_no_r2_key_and_worker_presigns(self):
        from pathlib import Path
        here = Path(__file__).resolve().parent
        api = (here / "auth_api.py").read_text(encoding="utf-8")
        host = (here / "auth_host.py").read_text(encoding="utf-8")
        app = (here / "account_worker_app.py").read_text(encoding="utf-8")
        self.assertNotIn("R2_SECRET_ACCESS_KEY", api + host)
        self.assertIn('"renderlab-account-worker", "export_download_link"', api)
        self.assertIn('os.environ.setdefault("RENDERLAB_EXPORT_LINKS","worker")', host)
        self.assertIn("def export_download_link(ref: str, expires_at: float) -> str:", app)
        self.assertIn("secrets=[r2_secret]", app)
        self.assertIn('required_keys=["RENDERLAB_SUPABASE_SECRET_KEY"]', app)

    def test_oracle_host_signs_with_read_key_only(self):
        """P7: on Oracle the API presigns export GETs itself with its read-only R2 key."""
        from pathlib import Path
        from account_worker import R2Exports
        api = (Path(__file__).resolve().parent / "auth_api.py").read_text(encoding="utf-8")
        self.assertIn('os.environ.get("RENDERLAB_EXPORT_SIGNING") == "local"', api)
        self.assertIn('os.environ["R2_READ_ACCESS_KEY_ID"]', api)
        now = 1_800_000_000
        signer = R2Exports("a" * 32, "readkeyid", "readsecret", "renderlab-media", clock=lambda: now)
        url = signer.download_url(f"exports/{A}/{E1}.zip", now + 600)
        self.assertIn("X-Amz-Credential=readkeyid%2F", url)
        self.assertIn("X-Amz-Expires=600", url)
        with self.assertRaises(ValueError):
            signer.download_url(f"exports/{A}/{E1}.zip", now - 1)
