"""ASGI runtime tests with simulated verified identity and native history."""
import unittest
from fastapi.testclient import TestClient
from auth_boundary import AuthError, AuthUnavailable, Identity
from auth_api import create_app

A="12345678-1234-4234-8234-123456789abc"
B="87654321-4321-4321-8321-cba987654321"
SID="12345678-1234-4234-8234-123456789def"
REF="rashyleshocuvpgcooxy"
ORIGIN="https://renderlab.example.invalid"

class Provider:
    def authenticate(self, token):
        if token == "Bearer outage":
            raise AuthUnavailable("Identity provider unavailable")
        uid={"Bearer a": A, "Bearer b": B}.get(token)
        if uid is None:
            raise AuthError("Invalid or expired session")
        return Identity(f"supabase:{REF}:{uid}",uid,SID,"aal1")

class RuntimeTest(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        self.revoked=set()
        self.rows={f"supabase:{REF}:{A}":[{"id":"20261207-123456789-abcd"}]}
        def invoke(payload):
            self.calls.append(payload)
            return self.rows.get(payload["owner"],[]) if payload["action"]=="list" else {"ok":True}
        self.client=TestClient(create_app(Provider(),lambda i:i.user_id not in self.revoked,
                                         invoke,allowed_origins=[ORIGIN]))

    def send(self, body, token="a", **kwargs):
        return self.client.post("/v1/actions",json=body,headers={"Authorization":"Bearer "+token},**kwargs)

    def test_health_and_verified_session(self):
        self.assertEqual(self.client.get("/health").json(),{"status":"ok"})
        r=self.client.get("/v1/session",headers={"Authorization":"Bearer a"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json(),{"userId":A,"assurance":"aal1"})
        self.assertEqual(r.headers["cache-control"],"no-store")

    def test_missing_invalid_outage_revoked(self):
        self.assertEqual(self.client.get("/v1/session").status_code,401)
        self.assertEqual(self.send({"action":"list"},"wrong").status_code,401)
        self.assertEqual(self.send({"action":"list"},"outage").status_code,503)
        self.revoked.add(A)
        self.assertEqual(self.send({"action":"list"}).status_code,401)
        self.assertFalse(self.calls)

    def test_owner_scoped_read(self):
        self.assertEqual(len(self.send({"action":"list"}).json()["result"]),1)
        self.assertEqual(self.send({"action":"list"},"b").json()["result"],[])
        self.assertNotEqual(self.calls[0]["owner"],self.calls[1]["owner"])
        self.assertEqual(self.send({"action":"list","owner":B}).status_code,400)

    def test_unqualified_mutations_blocked(self):
        for body in [{"action":"app_run","key":"k","request":{"appId":"create-image","values":{},"files":{}}},
                     {"action":"app_recover","key":"k"},{"action":"file","id":"20261207-123456789-abcd","file":"out.png"},
                     {"action":"delete","id":"20261207-123456789-abcd"}]:
            self.assertEqual(self.send(body).status_code,400)
        self.assertFalse(self.calls)

    def test_bad_json_duplicate_and_nonfinite(self):
        for body in ['{"action":"list","action":"get"}','{"action":"list","x":NaN}','{','[]']:
            r=self.client.post("/v1/actions",content=body,headers={"Authorization":"Bearer a","Content-Type":"application/json"})
            self.assertEqual(r.status_code,400)
        self.assertFalse(self.calls)

    def test_request_size_limit(self):
        from unittest.mock import patch
        with patch("auth_api.MAX_BODY", 8):
            self.assertEqual(self.send({"action":"list"}).status_code,400)
        self.assertFalse(self.calls)

    def test_content_type_and_duplicate_authorization(self):
        self.assertEqual(self.client.post("/v1/actions",content="{}",headers={"Authorization":"Bearer a"}).status_code,400)
        self.assertEqual(self.client.get("/v1/session",headers=[("Authorization","Bearer a"),("Authorization","Bearer b")]).status_code,401)

    def test_explicit_origin_only(self):
        h={"Authorization":"Bearer a","Origin":ORIGIN}
        r=self.client.get("/v1/session",headers=h)
        self.assertEqual(r.headers["access-control-allow-origin"],ORIGIN)
        self.assertEqual(self.client.get("/v1/session",headers={**h,"Origin":"https://evil.invalid"}).status_code,403)
        self.assertEqual(self.client.options("/v1/actions",headers={"Origin":ORIGIN,"Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"authorization,content-type"}).status_code,200)

    def test_failure_sanitized(self):
        def fail(_): raise RuntimeError("internal secret")
        c=TestClient(create_app(Provider(),lambda _:True,fail))
        r=c.post("/v1/actions",json={"action":"list"},headers={"Authorization":"Bearer a"})
        self.assertEqual(r.status_code,502)
        self.assertNotIn("internal secret",r.text)

if __name__=="__main__": unittest.main()
