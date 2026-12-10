"""B2 production mode: offline only (no cloud, secrets or deploy)."""
import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from async_jobs import JobStore
from auth_api import build_runtime, create_app
from production_host import PRODUCTION_ORIGIN, production_env, validate_production_config
from test_async_jobs import REQ, Transport
from test_auth_api import A, B, REF, Provider

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16
RID = "20261207-123456789-abcd"


class ProductionAppTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.transport = Transport()
        self.store = JobStore(Path(tmp.name) / "receipts.db", self.transport, clock=lambda: 1000)
        self.native = []

    def invoke(self, payload):
        self.native.append(payload)
        if payload["action"] == "file":
            return {"data_base64": base64.b64encode(PNG).decode(), "content_type": "image/png"}
        return {"apps": []}

    def app(self, **kw):
        args = dict(allowed_origins=[PRODUCTION_ORIGIN], job_store=self.store, management=True,
                    cancel_batch=lambda *a: True, production=True)
        args.update(kw)
        return create_app(Provider(), lambda i: True, self.invoke, **args)

    def client(self, **kw):
        return TestClient(self.app(**kw), base_url=PRODUCTION_ORIGIN)

    def h(self, token="a"):
        return {"Authorization": "Bearer " + token, "Origin": PRODUCTION_ORIGIN}

    def test_guards(self):
        for bad in (dict(qualification_users=(A,)), dict(job_store=None), dict(management=False),
                    dict(cancel_batch=None), dict(deletion_job_ids=("a" * 32,)),
                    dict(allowed_origins=[]), dict(allowed_origins=["http://127.0.0.1:8769"]),
                    dict(allowed_origins=["https://localhost"])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.app(**bad)

    def test_any_signed_in_user_submits_through_receipts_only(self):
        c = self.client()
        for token in ("a", "b"):  # neither is on any allowlist
            r = c.post("/v1/jobs", json=REQ, headers=self.h(token))
            self.assertEqual(r.status_code, 202, r.text)
        self.assertEqual(len(self.transport.calls), 2)
        self.assertEqual({call["owner"] for call in self.transport.calls},
                         {f"supabase:{REF}:{A}", f"supabase:{REF}:{B}"})
        # Same key again: no second dispatch.
        self.assertEqual(c.post("/v1/jobs", json=REQ, headers=self.h("a")).status_code, 202)
        self.assertEqual(len(self.transport.calls), 2)
        # The synchronous path stays closed for creative actions.
        r = c.post("/v1/actions", json={"action": "app_run", **REQ}, headers=self.h("a"))
        self.assertEqual(r.status_code, 400)
        self.assertFalse(any(p["action"] == "app_run" for p in self.native))

    def test_owner_isolation(self):
        c = self.client()
        jid = c.post("/v1/jobs", json=REQ, headers=self.h("a")).json()["id"]
        self.assertEqual(c.get("/v1/jobs/" + jid, headers=self.h("b")).status_code, 404)
        self.assertEqual(c.post(f"/v1/jobs/{jid}/recover", json={"key": "r-1"}, headers=self.h("b")).status_code, 404)
        self.assertEqual(c.post(f"/v1/jobs/{jid}/cancel", json={}, headers=self.h("b")).status_code, 404)
        self.assertEqual(c.get("/v1/jobs/" + jid, headers=self.h("a")).status_code, 202)

    def test_reads_and_media_for_signed_in_users(self):
        c = self.client()
        self.assertEqual(c.post("/v1/actions", json={"action": "app_catalog"}, headers=self.h("b")).status_code, 200)
        r = c.get(f"/v1/media/{RID}/out-1.png", headers=self.h("b"))
        self.assertEqual((r.status_code, r.content), (200, PNG))
        self.assertEqual(self.native[-1]["owner"], f"supabase:{REF}:{B}")

    def test_media_redirects_to_signed_link_without_the_writer(self):
        calls = []
        def redirect(owner, run_id, file, size):
            calls.append((owner, run_id, file, size))
            return "https://r2.example/signed" if owner.endswith(A) else None
        c = self.client(media_redirect=redirect)
        r = c.get(f"/v1/media/{RID}/out-1.png?size=thumb", headers=self.h("a"), follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["location"], "https://r2.example/signed")
        self.assertIn("no-store", r.headers["cache-control"])
        self.assertEqual(r.headers["referrer-policy"], "no-referrer")
        self.assertEqual(calls[-1], (f"supabase:{REF}:{A}", RID, "out-1.png", "thumb"))
        self.assertFalse(any(p["action"] == "file" for p in self.native))  # writer untouched
        # Not the owner's (or not in the index yet): the original owner-checked path answers.
        r = c.get(f"/v1/media/{RID}/out-1.png", headers=self.h("b"), follow_redirects=False)
        self.assertEqual((r.status_code, r.content), (200, PNG))
        for q in ("?size=huge", "?size=thumb&x=1"):
            self.assertEqual(c.get(f"/v1/media/{RID}/out-1.png{q}", headers=self.h("a")).status_code, 404)
        def broken(*a):
            raise OSError("index down")
        r = self.client(media_redirect=broken).get(f"/v1/media/{RID}/out-1.png", headers=self.h("a"), follow_redirects=False)
        self.assertEqual(r.status_code, 200)

    def test_anonymous_and_foreign_origin_refused(self):
        c = self.client()
        self.assertEqual(c.post("/v1/jobs", json=REQ, headers={"Origin": PRODUCTION_ORIGIN}).status_code, 401)
        self.assertEqual(c.get(f"/v1/media/{RID}/out-1.png").status_code, 401)
        bad = {"Authorization": "Bearer a", "Origin": "https://evil.example"}
        self.assertEqual(c.post("/v1/jobs", json=REQ, headers=bad).status_code, 403)
        self.assertEqual(self.transport.calls, [])
        pre = c.options("/v1/jobs", headers={"Origin": PRODUCTION_ORIGIN, "Access-Control-Request-Method": "POST",
                                             "Access-Control-Request-Headers": "authorization,content-type"})
        self.assertEqual(pre.headers.get("access-control-allow-origin"), PRODUCTION_ORIGIN)
        self.assertNotIn("access-control-allow-credentials", pre.headers)


PEM = "-----BEGIN CERTIFICATE-----\nsynthetic\n-----END CERTIFICATE-----"


class ProductionHostConfigTests(unittest.TestCase):
    def setUp(self):
        self.env = {"RENDERLAB_SUPABASE_REF": REF, "RENDERLAB_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_x",
                    "RENDERLAB_AUTH_JOB_DSN": "synthetic", "RENDERLAB_AUTH_JOB_DB_HOST": "db.example.invalid",
                    "RENDERLAB_AUTH_JOB_DB_CA_PEM": PEM}

    def test_fixed_settings(self):
        env = production_env(self.env)
        self.assertEqual(env["RENDERLAB_AUTH_ALLOWED_ORIGINS"], "https://renderlab.faresuniform.uk")
        self.assertEqual((env["RENDERLAB_AUTH_MODE"], env["RENDERLAB_AUTH_JOB_MANAGEMENT"]), ("production", "production"))
        for key, value in (("RENDERLAB_AUTH_ALLOWED_ORIGINS", "https://evil.example"),
                           ("RENDERLAB_AUTH_MODE", "qualification"), ("RENDERLAB_AUTH_JOB_MANAGEMENT", "off")):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                production_env({**self.env, key: value})

    def test_validation(self):
        self.assertEqual(validate_production_config(self.env), PEM)
        for bad in ({"RENDERLAB_AUTH_QUALIFICATION_USERS": A}, {"RENDERLAB_AUTH_DELETION_JOB_IDS": "a" * 32},
                    {"RENDERLAB_AUTH_JOB_DB": "/tmp/x.db"}, {"RENDERLAB_AUTH_JOB_DSN": ""},
                    {"RENDERLAB_AUTH_JOB_DB_HOST": ""}, {"RENDERLAB_SUPABASE_REF": "bad"},
                    {"RENDERLAB_SUPABASE_PUBLISHABLE_KEY": "sb_secret_x"}, {"RENDERLAB_AUTH_JOB_DB_CA_PEM": ""}):
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                validate_production_config({**self.env, **bad})

    def test_runtime_refuses_mixed_configuration(self):
        base = {"RENDERLAB_SUPABASE_REF": REF, "RENDERLAB_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_x",
                "RENDERLAB_AUTH_MODE": "production", "RENDERLAB_AUTH_ALLOWED_ORIGINS": PRODUCTION_ORIGIN,
                "RENDERLAB_AUTH_JOB_MANAGEMENT": "production", "RENDERLAB_AUTH_JOB_DSN": "synthetic"}
        for bad in ({"RENDERLAB_AUTH_QUALIFICATION_USERS": A}, {"RENDERLAB_AUTH_JOB_DB": "x.db"},
                    {"RENDERLAB_AUTH_JOB_DSN": ""}, {"RENDERLAB_AUTH_JOB_MANAGEMENT": "off"},
                    {"RENDERLAB_AUTH_MODE": "public"}):
            env = {**base, **bad}
            with self.subTest(bad=bad), patch.dict(os.environ, env, clear=True), self.assertRaises(ValueError):
                build_runtime()

    def test_host_source_boundaries(self):
        src = (Path(__file__).resolve().parent / "production_host.py").read_text(encoding="utf-8")
        self.assertIn('modal.App("renderlab-api")', src)
        self.assertIn('@modal.asgi_app(label="renderlab-api")', src)
        self.assertIn('routing_region="eu-west"', src)  # P4: EU entry point
        self.assertNotIn("requires_proxy_auth", src)
        self.assertNotIn("R2_SECRET_ACCESS_KEY", src)
        self.assertNotIn("SECRET_KEY", src.replace("never a secret key", ""))
        qa = (Path(__file__).resolve().parent / "auth_host.py").read_text(encoding="utf-8")
        self.assertIn("requires_proxy_auth=True", qa)


if __name__ == "__main__":
    unittest.main()
