"""AWS Signature V4 for Cloudflare R2 (S3 API), standard library only.

presign():  short-lived GET links handed to a signed-in owner (B3). Pure local math: no network,
            no shared state, so any number of API containers can sign in parallel.
request():  header-signed GET/PUT/DELETE/HEAD used by the media_derive worker.
Credentials are passed in by the caller from a Modal secret and never logged.
"""
import hashlib
import hmac
import re
from datetime import datetime, timezone
from urllib.parse import quote
from urllib.request import Request, urlopen

KEY = re.compile(r"v1/(history/\d{8}-\d{9}-[0-9a-f]{4}/(input|out)-[a-z0-9_-]+\.[a-z0-9]{1,5}"
                 r"|batches/[a-f0-9]{64}/[a-f0-9]{64}-input-[a-z0-9_-]+\.[a-z0-9]{1,5})")
MAX_EXPIRES = 900


def _enc(value, safe="-_.~"):
    return quote(value, safe=safe)


def _key(secret, date, region, service):
    k = hmac.new(("AWS4" + secret).encode(), date.encode(), hashlib.sha256).digest()
    for part in (region, service, "aws4_request"):
        k = hmac.new(k, part.encode(), hashlib.sha256).digest()
    return k


class Signer:
    def __init__(self, account, bucket, access_key, secret_key, *, host=None, region="auto", path_style=True):
        if host is None:
            if not re.fullmatch(r"[a-f0-9]{32}", account or ""):
                raise ValueError("Invalid R2 account")
            host = account + ".r2.cloudflarestorage.com"
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket or "") or not access_key or not secret_key:
            raise ValueError("R2 configuration is incomplete")
        self.host, self.bucket, self.region = host, bucket, region
        self._access, self._secret, self._path_style = access_key, secret_key, path_style

    def _path(self, key):
        return ("/" + _enc(self.bucket) if self._path_style else "") + "/" + _enc(key, safe="-_.~/")

    def _sign(self, method, path, query, headers, payload_hash, now):
        amz = now.strftime("%Y%m%dT%H%M%SZ")
        date = amz[:8]
        scope = f"{date}/{self.region}/s3/aws4_request"
        canon_query = "&".join(f"{_enc(k)}={_enc(v)}" for k, v in sorted(query.items()))
        names = sorted(headers)
        canon_headers = "".join(f"{n}:{headers[n].strip()}\n" for n in names)
        signed = ";".join(names)
        creq = "\n".join([method, path, canon_query, canon_headers, signed, payload_hash])
        sts = "\n".join(["AWS4-HMAC-SHA256", amz, scope, hashlib.sha256(creq.encode()).hexdigest()])
        sig = hmac.new(_key(self._secret, date, self.region, "s3"), sts.encode(), hashlib.sha256).hexdigest()
        return scope, signed, sig, canon_query

    def list_keys(self, prefix, *, timeout=60, limit=10000):
        """[(key, last_modified_iso)] under prefix (ListObjectsV2, paged). Raises on any non-200."""
        import xml.etree.ElementTree as ET
        out, token = [], None
        while len(out) < limit:
            query = {"list-type": "2", "prefix": prefix, "max-keys": "1000"}
            if token:
                query["continuation-token"] = token
            now = datetime.now(timezone.utc)
            payload = hashlib.sha256(b"").hexdigest()
            headers = {"host": self.host, "x-amz-content-sha256": payload, "x-amz-date": now.strftime("%Y%m%dT%H%M%SZ")}
            path = ("/" + _enc(self.bucket)) if self._path_style else "/"
            scope, signed, sig, canon_query = self._sign("GET", path, query, headers, payload, now)
            headers["authorization"] = (f"AWS4-HMAC-SHA256 Credential={self._access}/{scope}, "
                                        f"SignedHeaders={signed}, Signature={sig}")
            req = Request(f"https://{self.host}{path}?{canon_query}", method="GET",
                          headers={k: v for k, v in headers.items() if k != "host"})
            import ssl
            try:
                import certifi
                context = ssl.create_default_context(cafile=certifi.where())
            except ImportError:
                context = ssl.create_default_context()
            with urlopen(req, timeout=timeout, context=context) as r:
                root = ET.fromstring(r.read())
            ns = {"s": root.tag.split("}")[0].strip("{")} if root.tag.startswith("{") else {}
            find = (lambda el, name: el.find("s:" + name, ns)) if ns else (lambda el, name: el.find(name))
            for item in (root.findall("s:Contents", ns) if ns else root.findall("Contents")):
                out.append((find(item, "Key").text, find(item, "LastModified").text))
            truncated = find(root, "IsTruncated")
            token_el = find(root, "NextContinuationToken")
            if truncated is None or truncated.text != "true" or token_el is None:
                break
            token = token_el.text
        return out

    def presign(self, key, expires=300, *, filename=None, cache_seconds=None, now=None, check_key=True):
        """Query-signed GET for exactly one object."""
        if check_key and not KEY.fullmatch(key) and not re.fullmatch(
                r"v1/history/\d{8}-\d{9}-[0-9a-f]{4}/(input|out)-[a-z0-9_-]+_(thumb|preview)\.webp", key):
            raise ValueError("Invalid media object key")
        if not 1 <= expires <= MAX_EXPIRES:
            raise ValueError("Invalid link lifetime")
        now = now or datetime.now(timezone.utc)
        amz = now.strftime("%Y%m%dT%H%M%SZ")
        query = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256",
                 "X-Amz-Credential": f"{self._access}/{amz[:8]}/{self.region}/s3/aws4_request",
                 "X-Amz-Date": amz, "X-Amz-Expires": str(expires), "X-Amz-SignedHeaders": "host"}
        if filename is not None:
            if not re.fullmatch(r"[A-Za-z0-9_.-]{1,255}", filename):
                raise ValueError("Invalid filename")
            query["response-content-disposition"] = f'inline; filename="{filename}"'
        if cache_seconds is not None:
            query["response-cache-control"] = f"private, max-age={int(cache_seconds)}"
        path = self._path(key)
        _, _, sig, canon_query = self._sign("GET", path, query, {"host": self.host}, "UNSIGNED-PAYLOAD", now)
        return f"https://{self.host}{path}?{canon_query}&X-Amz-Signature={sig}"

    def request(self, method, key, body=b"", content_type=None, metadata=None, timeout=30, create_only=False):
        """Header-signed request; returns (status, body bytes, headers). Raises on network errors.

        create_only (PUT): `If-None-Match: *`, so the write succeeds only if the object does not exist yet;
        otherwise R2 answers 412 and nothing is written (FMEA F21: one claim per render task)."""
        now = datetime.now(timezone.utc)
        payload = hashlib.sha256(body).hexdigest()
        headers = {"host": self.host, "x-amz-content-sha256": payload, "x-amz-date": now.strftime("%Y%m%dT%H%M%SZ")}
        if content_type:
            headers["content-type"] = content_type
        if create_only:
            if method != "PUT":
                raise ValueError("create_only is for PUT")
            headers["if-none-match"] = "*"
        for k, v in (metadata or {}).items():
            headers["x-amz-meta-" + k] = v
        path = self._path(key)
        scope, signed, sig, _ = self._sign(method, path, {}, headers, payload, now)
        headers["authorization"] = (f"AWS4-HMAC-SHA256 Credential={self._access}/{scope}, "
                                    f"SignedHeaders={signed}, Signature={sig}")
        req = Request(f"https://{self.host}{path}", data=body if method == "PUT" else None, method=method,
                      headers={k: v for k, v in headers.items() if k != "host"})
        from urllib.error import HTTPError
        import ssl
        try:
            import certifi
            context = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            context = ssl.create_default_context()
        try:
            with urlopen(req, timeout=timeout, context=context) as r:
                return r.status, r.read(), r.headers
        except HTTPError as e:
            return e.code, e.read(4096), e.headers
