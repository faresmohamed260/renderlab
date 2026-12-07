"""Offline identity boundary tests. No provider accounts or GPU."""
import base64
import json
import unittest
from io import BytesIO
from urllib.error import HTTPError, URLError
from auth_boundary import (AuthError, AuthUnavailable, Forbidden, BadRequest,
                           SupabaseIdentity, dispatch, native_request)

REF = "rashyleshocuvpgcooxy"
USER = "12345678-1234-4234-8234-123456789abc"
OTHER = "87654321-4321-4321-8321-cba987654321"
SESSION = "12345678-1234-4234-8234-123456789def"
KEY = "sb_publishable_fake"
ISS = f"https://{REF}.supabase.co/auth/v1"

def token(**overrides):
    claims = dict(iss=ISS, sub=USER, session_id=SESSION, role="authenticated",
                  aud="authenticated", exp=1600, aal="aal1", is_anonymous=False)
    claims.update(overrides)
    enc = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    return "Bearer e30." + enc + ".signature"

class Response(BytesIO):
    status = 200

class BoundaryTest(unittest.TestCase):
    def setUp(self):
        self.user = dict(id=USER,is_anonymous=False,email_confirmed_at="verified",factors=[])
        self.calls = []
        self.invocations = []
        self.provider = SupabaseIdentity(REF, KEY, opener=self.open, clock=lambda:1000)

    def open(self, req, timeout):
        self.calls.append((req.full_url, req.get_header("Authorization"), timeout))
        return Response(json.dumps(self.user).encode())

    def call(self, body, auth=None, active=True):
        return dispatch(self.provider, auth or token(), body,
                        lambda req:self.invocations.append(req) or req,
                        session_active=lambda _:active)

    def test_verified_owner(self):
        self.assertEqual(self.call({"action":"app_catalog"}), {"action":"app_catalog","owner":f"supabase:{REF}:{USER}"})
        self.assertEqual(self.calls,[(ISS+"/user",token(),8)])

    def test_distinct_owners(self):
        a=self.call({"action":"list"})
        self.user["id"]=OTHER
        b=self.call({"action":"list"},token(sub=OTHER))
        self.assertNotEqual(a["owner"],b["owner"])

    def test_invalid_claims(self):
        for changes in ({"sub":OTHER},{"iss":"https://wrong.invalid"},{"role":"service_role"},
                        {"aud":"wrong"},{"exp":1000},{"session_id":"missing"},{"exp":True}):
            with self.subTest(changes=changes),self.assertRaises(AuthError):
                self.call({"action":"list"},token(**changes))
        self.assertFalse(self.invocations)

    def test_anonymous_unverified(self):
        self.user["is_anonymous"]=True
        with self.assertRaises(Forbidden): self.call({"action":"list"})
        self.user["is_anonymous"]=False
        self.user["email_confirmed_at"]=None
        with self.assertRaises(Forbidden): self.call({"action":"list"})

    def test_mfa(self):
        self.user["factors"]=[{"status":"verified"}]
        with self.assertRaises(Forbidden): self.call({"action":"list"})
        self.assertEqual(self.call({"action":"list"},token(aal="aal2"))["action"],"list")

    def test_revocation_and_lookup_failure(self):
        with self.assertRaises(AuthError): self.call({"action":"list"},active=False)
        def fail(_): raise OSError()
        with self.assertRaises(AuthUnavailable):
            dispatch(self.provider,token(),{"action":"list"},self.invocations.append,session_active=fail)
        self.assertFalse(self.invocations)

    def test_provider_denial_redirect_outage(self):
        for status,error in ((401,AuthError),(403,AuthError),(302,AuthUnavailable),(500,AuthUnavailable)):
            def fail(req,timeout): raise HTTPError(req.full_url,status,"",{},None)
            with self.subTest(status=status),self.assertRaises(error):
                SupabaseIdentity(REF,KEY,opener=fail).authenticate(token())
        def outage(req,timeout): raise URLError("offline")
        with self.assertRaises(AuthUnavailable): SupabaseIdentity(REF,KEY,opener=outage).authenticate(token())

    def test_bad_bearer(self):
        for auth in (None,"","Basic nope","Bearer nope","Bearer a.b.c, Bearer d.e.f"):
            with self.assertRaises(AuthError): self.provider.authenticate(auth)
        self.assertFalse(self.calls)

    def test_allowlist(self):
        for body in ({"action":"list","owner":OTHER},{"action":"run"},{"action":"delete","id":"20261207-123456789-abcd"},
                     {"action":"batch_shared_delete"},{"action":"app_get","key":""},
                     {"action":"get","id":"../bad"},{"action":"file","id":"20261207-123456789-abcd","file":"../bad"},
                     {"action":"app_run","key":"k","request":{"appId":"create-image","values":{},"files":{},"owner":OTHER}},
                     {"action":"app_run","key":"k","request":{"appId":"create-image","values":{},"files":{},"prepared":{}}}):
            with self.subTest(body=body),self.assertRaises(BadRequest): self.call(body)
        self.assertFalse(self.invocations)

    def test_stable_payload(self):
        body={"action":"app_run","key":"stable-1","request":{"appId":"create-image","values":{"instruction":"cube"},"files":{}}}
        result=self.call(body)
        self.assertEqual(result["key"],"stable-1")
        self.assertEqual(result["request"],body["request"])
        self.assertNotIn("owner",body)

    def test_no_unverified_identity_or_secret_key(self):
        with self.assertRaises(AuthError): native_request(None,{"action":"list"})
        with self.assertRaises(ValueError): SupabaseIdentity(REF,"sb_secret_test")

    def test_live_path_checks_same_bearer_and_no_caller_ids(self):
        requests=[]
        def open_request(req, timeout):
            requests.append(req)
            if req.full_url.endswith("/user"):
                return Response(json.dumps(self.user).encode())
            return Response(b"true")
        provider=SupabaseIdentity(REF, KEY, opener=open_request, clock=lambda:1000)
        result=dispatch(provider,token(),{"action":"list"},lambda r:r)
        self.assertEqual(result["owner"],f"supabase:{REF}:{USER}")
        self.assertEqual(len(requests),2)
        self.assertTrue(requests[1].full_url.endswith("/rpc/renderlab_session_active"))
        self.assertEqual(requests[1].get_header("Authorization"),token())
        self.assertEqual(requests[1].data,b"{}")

    def test_rpc_rejects_revoked_and_invalid_response(self):
        for value,error in [(b"false",AuthError),(b"null",AuthUnavailable),(b"{}",AuthUnavailable)]:
            def opener(req, timeout):
                return Response(json.dumps(self.user).encode()) if req.full_url.endswith("/user") else Response(value)
            provider=SupabaseIdentity(REF, KEY, opener=opener, clock=lambda:1000)
            with self.subTest(value=value),self.assertRaises(error):
                dispatch(provider,token(),{"action":"list"},self.invocations.append)
        self.assertFalse(self.invocations)

if __name__=="__main__": unittest.main()
