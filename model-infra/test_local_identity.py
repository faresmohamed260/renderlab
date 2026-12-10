"""P4 phase 3: local ES256 token verification + database session check (offline)."""
import base64
import io
import json
import unittest
import uuid

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from auth_boundary import AuthError, AuthUnavailable, Forbidden, LocalSupabaseIdentity, authenticate_session

REF = "rashyleshocuvpgcooxy"
ISS = f"https://{REF}.supabase.co/auth/v1"
NOW = 1_800_000_000


def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def jwk(key, kid):
    n = key.public_key().public_numbers()
    return {"kty": "EC", "crv": "P-256", "alg": "ES256", "use": "sig", "kid": kid,
            "x": b64(n.x.to_bytes(32, "big")), "y": b64(n.y.to_bytes(32, "big"))}


def token(key, kid, **over):
    claims = {"iss": ISS, "sub": str(uuid.UUID(int=1)), "session_id": str(uuid.UUID(int=2)), "aud": "authenticated",
              "role": "authenticated", "exp": NOW + 600, "aal": "aal1", "is_anonymous": False, **over}
    head = b64(json.dumps({"alg": "ES256", "kid": kid, "typ": "JWT"}).encode())
    body = b64(json.dumps(claims).encode())
    r, s = decode_dss_signature(key.sign(f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256())))
    return f"Bearer {head}.{body}.{b64(r.to_bytes(32, 'big') + s.to_bytes(32, 'big'))}"


class Resp(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class LocalIdentityTests(unittest.TestCase):
    def setUp(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.keys = [jwk(self.key, "k1")]
        self.fetches = 0
        self.now = NOW

        def opener(req, timeout):
            self.assertEqual(req.full_url, ISS + "/.well-known/jwks.json")
            self.fetches += 1
            return Resp(json.dumps({"keys": self.keys}).encode())
        self.p = LocalSupabaseIdentity(REF, opener=opener, clock=lambda: self.now)

    def test_valid_token_needs_no_call_per_request(self):
        for _ in range(5):
            ident = self.p.authenticate(token(self.key, "k1"))
        self.assertEqual(ident.owner, f"supabase:{REF}:{uuid.UUID(int=1)}")
        self.assertEqual((ident.session_id, ident.assurance), (str(uuid.UUID(int=2)), "aal1"))
        self.assertEqual(self.fetches, 1)  # keys fetched once, then cached

    def test_forged_expired_or_wrong_claims_refused(self):
        other = ec.generate_private_key(ec.SECP256R1())
        good = token(self.key, "k1")
        head, body, sig = good[7:].split(".")
        bad_body = b64(json.dumps({**json.loads(base64.urlsafe_b64decode(body + "==")), "sub": str(uuid.UUID(int=9))}).encode())
        cases = [token(other, "k1"), f"Bearer {head}.{bad_body}.{sig}",
                 token(self.key, "k1", exp=NOW - 1), token(self.key, "k1", iss="https://evil.supabase.co/auth/v1"),
                 token(self.key, "k1", aud="other"), token(self.key, "k1", role="service_role"),
                 token(self.key, "k1", aal="aal3"), "Bearer x.y.z", "Basic abc"]
        for bad in cases:
            with self.subTest(bad=bad[:30]), self.assertRaises(AuthError):
                self.p.authenticate(bad)
        with self.assertRaises(Forbidden):
            self.p.authenticate(token(self.key, "k1", is_anonymous=True))
        # alg confusion: HS256 header with the same body is refused before any key lookup
        hs = b64(json.dumps({"alg": "HS256", "kid": "k1"}).encode())
        with self.assertRaises(AuthError):
            self.p.authenticate(f"Bearer {hs}.{body}.{sig}")

    def test_key_rotation_refetches_at_most_once_a_minute(self):
        self.p.authenticate(token(self.key, "k1"))
        new = ec.generate_private_key(ec.SECP256R1())
        self.keys = [jwk(self.key, "k1"), jwk(new, "k2")]
        with self.assertRaises(AuthError):
            self.p.authenticate(token(new, "k2"))  # refreshed less than a minute ago: not refetched
        self.now += 61
        self.assertTrue(self.p.authenticate(token(new, "k2")))
        self.assertEqual(self.fetches, 2)

    def test_keys_unavailable_is_503(self):
        p = LocalSupabaseIdentity(REF, opener=lambda req, timeout: (_ for _ in ()).throw(OSError()), clock=lambda: NOW)
        with self.assertRaises(AuthUnavailable):
            p.authenticate(token(self.key, "k1"))

    def test_session_check_is_mandatory_and_instant(self):
        t = token(self.key, "k1")
        active = {"v": True}
        self.assertTrue(authenticate_session(self.p, t, session_active=lambda i: active["v"]))
        active["v"] = False  # signed out: the very next request is refused
        with self.assertRaises(AuthError):
            authenticate_session(self.p, t, session_active=lambda i: active["v"])
        with self.assertRaises(AuthUnavailable):
            authenticate_session(self.p, t)  # never token-only

    def test_session_sql_matches_existing_rules(self):
        from pathlib import Path
        sql = (Path(__file__).parent / "auth-api-session-check.sql").read_text(encoding="utf-8")
        old = (Path(__file__).parent / "auth-own-session-rpc.sql").read_text(encoding="utf-8")
        for rule in ("s.not_after>pg_catalog.now()", "u.deleted_at IS NULL", "u.email_confirmed_at IS NOT NULL",
                     "NOT u.is_anonymous", "u.banned_until<=pg_catalog.now()", "s.oauth_client_id IS NULL",
                     "f.status::text='verified'"):
            self.assertIn(rule, sql)
            self.assertIn(rule, old)
        self.assertIn("SECURITY DEFINER SET search_path = ''", sql)
        self.assertIn("TO renderlab_job_writer;", sql)
        self.assertIn("FROM PUBLIC, anon, authenticated, service_role", sql)


if __name__ == "__main__":
    unittest.main()
