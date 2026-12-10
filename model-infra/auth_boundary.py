"""Server-only Supabase identity boundary; not a public endpoint."""
import base64
import json
import re
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

class AuthError(ValueError):
    status = 401

class AuthUnavailable(AuthError):
    status = 503

class Forbidden(AuthError):
    status = 403

class BadRequest(ValueError):
    status = 400

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def uuid_text(value):
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError()
        return value
    except (ValueError, TypeError, AttributeError):
        raise AuthError("Invalid identity") from None

@dataclass(frozen=True)
class Identity:
    owner: str
    user_id: str
    session_id: str
    assurance: str

class SupabaseIdentity:
    def __init__(self, project_ref, publishable_key, *, opener=None, clock=time.time):
        if not isinstance(project_ref, str) or not re.fullmatch(r"[a-z0-9]{20}", project_ref):
            raise ValueError("Invalid project reference")
        if not isinstance(publishable_key, str) or not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", publishable_key):
            raise ValueError("Publishable key required")
        self.project_ref = project_ref
        self.issuer = f"https://{project_ref}.supabase.co/auth/v1"
        self._key = publishable_key
        self._open = opener or build_opener(NoRedirect()).open
        self._clock = clock

    def authenticate(self, authorization):
        if not isinstance(authorization, str) or len(authorization) > 16384:
            raise AuthError("Authentication required")
        match = re.fullmatch(r"Bearer ([A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)", authorization, re.IGNORECASE)
        if not match:
            raise AuthError("Authentication required")
        token = match[1]
        req = Request(self.issuer + "/user", headers={
            "Authorization": "Bearer " + token, "apikey": self._key,
            "Accept": "application/json"}, method="GET")
        try:
            with self._open(req, timeout=8) as response:
                if response.status != 200:
                    raise AuthUnavailable("Identity provider unavailable")
                raw = response.read(262145)
                if len(raw) > 262144:
                    raise AuthUnavailable("Identity provider unavailable")
                user = json.loads(raw)
        except HTTPError as e:
            if e.code in (400, 401, 403):
                raise AuthError("Invalid or expired session") from None
            raise AuthUnavailable("Identity provider unavailable") from None
        except (URLError, OSError, ValueError, TypeError):
            raise AuthUnavailable("Identity provider unavailable") from None
        if not isinstance(user, dict):
            raise AuthUnavailable("Identity provider unavailable")
        # Decode claims only AFTER the provider has verified this exact bearer.
        try:
            part = token.split(".")[1]
            claims = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
            if not isinstance(claims, dict):
                raise ValueError()
        except (ValueError, TypeError, UnicodeError):
            raise AuthError("Invalid session") from None
        user_id = uuid_text(user.get("id"))
        sid = uuid_text(claims.get("session_id"))
        exp, aud = claims.get("exp"), claims.get("aud")
        if (claims.get("iss") != self.issuer or claims.get("sub") != user_id
                or claims.get("role") != "authenticated"
                or not (aud == "authenticated" or isinstance(aud, list) and "authenticated" in aud)
                or type(exp) is not int or exp <= self._clock()):
            raise AuthError("Invalid or expired session")
        if (user.get("is_anonymous") is not False or claims.get("is_anonymous") is True
                or not user.get("email_confirmed_at")):
            raise Forbidden("Verified permanent account required")
        factors = user.get("factors", [])
        if not isinstance(factors, list) or any(not isinstance(f, dict) for f in factors):
            raise AuthUnavailable("Identity provider unavailable")
        aal = claims.get("aal", "aal1")
        if aal not in ("aal1", "aal2"):
            raise AuthError("Invalid session assurance")
        if any(f.get("status") == "verified" for f in factors) and aal != "aal2":
            raise Forbidden("Additional authentication required")
        return Identity(f"supabase:{self.project_ref}:{user_id}", user_id, sid, aal)

    def session_active(self, authorization, identity):
        """Check only the caller's own signed session through Supabase Data API."""
        req = Request(f"https://{self.project_ref}.supabase.co/rest/v1/rpc/renderlab_session_active",
                      data=b"{}", headers={"Authorization": authorization,
                      "apikey": self._key, "Content-Type": "application/json",
                      "Accept": "application/json"}, method="POST")
        try:
            with self._open(req, timeout=8) as response:
                if response.status != 200:
                    raise AuthUnavailable("Session validation unavailable")
                raw = response.read(1025)
                if len(raw) > 1024:
                    raise AuthUnavailable("Session validation unavailable")
                result = json.loads(raw)
        except HTTPError as exc:
            if exc.code in (401, 403):
                return False
            raise AuthUnavailable("Session validation unavailable") from None
        except (URLError, OSError, ValueError, TypeError):
            raise AuthUnavailable("Session validation unavailable") from None
        if type(result) is not bool:
            raise AuthUnavailable("Session validation unavailable")
        return result

    def export_record(self, authorization, export_id):
        """The caller's own export row via their own token (renderlab_exports RPC); None if not theirs."""
        req = Request(f"https://{self.project_ref}.supabase.co/rest/v1/rpc/renderlab_exports",
                      data=b"{}", headers={"Authorization": authorization,
                      "apikey": self._key, "Content-Type": "application/json",
                      "Accept": "application/json"}, method="POST")
        try:
            with self._open(req, timeout=8) as response:
                if response.status != 200:
                    raise AuthUnavailable("Export lookup unavailable")
                raw = response.read(65537)
                if len(raw) > 65536:
                    raise AuthUnavailable("Export lookup unavailable")
                rows = json.loads(raw)
        except HTTPError as exc:
            if exc.code in (401, 403):
                raise AuthError("Authentication required") from None
            raise AuthUnavailable("Export lookup unavailable") from None
        except (URLError, OSError, ValueError, TypeError):
            raise AuthUnavailable("Export lookup unavailable") from None
        if not isinstance(rows, list) or any(not isinstance(r, dict) for r in rows):
            raise AuthUnavailable("Export lookup unavailable")
        return next((r for r in rows if r.get("export_id") == export_id), None)



# Exact native envelopes only; destructive operations withheld until recent-auth
# checks are implemented. The existing creative resolver validates form contents.
_FIELDS = {
    "app_catalog": set(), "app_validate": {"request"},
    "app_run": {"request", "key"}, "app_get": {"key"}, "app_recover": {"key"},
    "list": set(), "get": {"id"}, "file": {"id", "file"}, "batch_get": {"key"},
}
# B3 paging: list may carry a cursor (run ID of the last item seen) and a page size (1-100).
_OPTIONAL = {"list": {"before", "limit"}}
_APP_REQUIRED = {"appId", "values", "files"}
_APP_ALLOWED = _APP_REQUIRED | {"implementationId", "variant", "batchCount", "catalogRevision"}

def native_request(identity, body):
    if not isinstance(identity, Identity):
        raise AuthError("Authentication required")
    if type(body) is not dict or not isinstance(body.get("action"), str):
        raise BadRequest("Invalid action envelope")
    fields = _FIELDS.get(body["action"])
    optional = _OPTIONAL.get(body["action"], set())
    if fields is None or not fields | {"action"} <= set(body) <= fields | optional | {"action"}:
        raise BadRequest("Invalid action envelope")
    if "before" in body and (not isinstance(body["before"], str) or not re.fullmatch(r"\d{8}-\d{9}-[0-9a-f]{4}", body["before"])):
        raise BadRequest("Invalid page cursor")
    if "limit" in body and (type(body["limit"]) is not int or not 1 <= body["limit"] <= 100):
        raise BadRequest("Invalid page size")
    if "key" in fields and (not isinstance(body["key"], str) or not 1 <= len(body["key"]) <= 200 or not body["key"].strip()):
        raise BadRequest("Stable action key required")
    if "id" in fields and (not isinstance(body["id"], str) or not re.fullmatch(r"\d{8}-\d{9}-[0-9a-f]{4}", body["id"])):
        raise BadRequest("Invalid run ID")
    if "file" in fields and (not isinstance(body["file"], str) or not body["file"] or len(body["file"]) > 255
                             or body["file"] in (".", "..") or "/" in body["file"] or "\\" in body["file"]):
        raise BadRequest("Invalid media identifier")
    if "request" in fields:
        req = body["request"]
        if type(req) is not dict or not _APP_REQUIRED <= set(req) <= _APP_ALLOWED:
            raise BadRequest("Invalid creative request envelope")
    return {**body, "owner": identity.owner}

def _b64(part):
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


class LocalSupabaseIdentity:
    """P4 phase 3: verify Supabase's ES256 access token locally with its public keys (no call to Supabase
    per request). Instant sign-out is kept: the caller must also pass the database session check
    (renderlab_private.api_session_active) on every request, which fails for signed-out, deleted, banned,
    unconfirmed or MFA-incomplete sessions."""
    KEY_REFRESH_SECONDS = 60

    def __init__(self, project_ref, *, opener=None, clock=time.time):
        if not isinstance(project_ref, str) or not re.fullmatch(r"[a-z0-9]{20}", project_ref):
            raise ValueError("Invalid project reference")
        self.project_ref = project_ref
        self.issuer = f"https://{project_ref}.supabase.co/auth/v1"
        self._open = opener or build_opener(NoRedirect()).open
        self._clock = clock
        self._keys, self._fetched = {}, None
        import threading
        self._lock = threading.Lock()

    def _load_keys(self):
        req = Request(self.issuer + "/.well-known/jwks.json", headers={"Accept": "application/json"}, method="GET")
        try:
            with self._open(req, timeout=8) as response:
                raw = response.read(65537)
            if response.status != 200 or len(raw) > 65536:
                raise ValueError()
            keys = json.loads(raw)["keys"]
            from cryptography.hazmat.primitives.asymmetric import ec
            out = {}
            for k in keys:
                if k.get("kty") == "EC" and k.get("crv") == "P-256" and k.get("alg", "ES256") == "ES256" \
                        and isinstance(k.get("kid"), str) and k.get("use", "sig") == "sig":
                    x, y = (int.from_bytes(_b64(k[c]), "big") for c in ("x", "y"))
                    out[k["kid"]] = ec.EllipticCurvePublicNumbers(x, y, ec.SECP256R1()).public_key()
        except Exception:
            raise AuthUnavailable("Identity keys unavailable") from None
        if not out:
            raise AuthUnavailable("Identity keys unavailable")
        self._keys, self._fetched = out, self._clock()

    def _key(self, kid):
        with self._lock:
            if kid not in self._keys and (self._fetched is None or self._clock() - self._fetched >= self.KEY_REFRESH_SECONDS):
                self._load_keys()  # first use, or an unknown key after rotation (at most once a minute)
            key = self._keys.get(kid)
        if key is None:
            raise AuthError("Invalid session")
        return key

    def authenticate(self, authorization):
        if not isinstance(authorization, str) or len(authorization) > 16384:
            raise AuthError("Authentication required")
        match = re.fullmatch(r"Bearer ([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)\.([A-Za-z0-9_-]+)", authorization, re.IGNORECASE)
        if not match:
            raise AuthError("Authentication required")
        try:
            header, claims, sig = json.loads(_b64(match[1])), json.loads(_b64(match[2])), _b64(match[3])
            if not isinstance(header, dict) or not isinstance(claims, dict) or len(sig) != 64:
                raise ValueError()
        except (ValueError, TypeError, UnicodeError):
            raise AuthError("Invalid session") from None
        if header.get("alg") != "ES256" or not isinstance(header.get("kid"), str) or set(header) - {"alg", "kid", "typ"}:
            raise AuthError("Invalid session")
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
        try:
            self._key(header["kid"]).verify(
                encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")),
                (match[1] + "." + match[2]).encode("ascii"), ec.ECDSA(hashes.SHA256()))
        except InvalidSignature:
            raise AuthError("Invalid session") from None
        user_id = uuid_text(claims.get("sub"))
        sid = uuid_text(claims.get("session_id"))
        exp, aud, aal = claims.get("exp"), claims.get("aud"), claims.get("aal", "aal1")
        if (claims.get("iss") != self.issuer or claims.get("role") != "authenticated"
                or not (aud == "authenticated" or isinstance(aud, list) and "authenticated" in aud)
                or type(exp) is not int or exp <= self._clock()):
            raise AuthError("Invalid or expired session")
        if claims.get("is_anonymous") is not False:
            raise Forbidden("Verified permanent account required")
        if aal not in ("aal1", "aal2"):
            raise AuthError("Invalid session assurance")
        return Identity(f"supabase:{self.project_ref}:{user_id}", user_id, sid, aal)

    def session_active(self, authorization, identity):
        raise AuthUnavailable("Database session check required")  # never trust the token alone


def authenticate_session(provider, authorization, *, session_active=None):
    """Require authoritative server-side session lookup, never a client flag."""
    identity = provider.authenticate(authorization)
    try:
        active = provider.session_active(authorization, identity) if session_active is None else session_active(identity)
    except Exception:
        raise AuthUnavailable("Session validation unavailable") from None
    if active is not True:
        raise AuthError("Invalid or expired session")
    return identity


def dispatch(provider, authorization, body, invoke, *, session_active=None):
    identity = authenticate_session(provider, authorization, session_active=session_active)
    return invoke(native_request(identity, body))
