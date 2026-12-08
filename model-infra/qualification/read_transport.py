"""Bounded, read-only hosted qualification transport. Never retries mutations."""
import json
import re
import time
from urllib.error import URLError
from http.client import RemoteDisconnected, IncompleteRead
from urllib.parse import urlsplit

_TRANSIENT = frozenset({502, 503, 504})
_READ = re.compile(r"/v1/(?:session|jobs(?:/[0-9a-f]{32})?|media/\d{8}-\d{9}-[0-9a-f]{4}/(?:input|out)-[a-z0-9_-]+\.(?:png|jpe?g|webp))")

class ReadUnavailable(RuntimeError):
    """No verified response within the fixed read retry budget."""

def read_with_retry(call, path, *, media=False, pause=time.sleep):
    """call(path) performs one GET with its own finite network timeout.

    Return (HTTP status, JSON or bytes). No retry for definitive application
    errors, redirects, TLS verification failures, or any mutation request.
    """
    parsed = urlsplit(path)
    if (parsed.scheme or parsed.netloc or parsed.fragment
            or not _READ.fullmatch(parsed.path)
            or (media != parsed.path.startswith("/v1/media/"))
            or (parsed.query and parsed.path != "/v1/jobs")):
        raise ValueError("Only approved GET paths may be retried")
    for attempt in range(4):
        try:
            status, raw, headers = call(path)
        except (TimeoutError, ConnectionError, RemoteDisconnected, IncompleteRead):
            pass
        except URLError as exc:
            if not isinstance(exc.reason, (TimeoutError, ConnectionError)):
                raise ReadUnavailable("Read transport rejected") from None
        else:
            if status not in _TRANSIENT:
                if 300 <= status < 400:
                    raise ReadUnavailable("Unexpected redirect")
                if headers.get("X-Content-Type-Options", "").lower() != "nosniff":
                    if not 200 <= status < 300:
                        raise ReadUnavailable("Unverified application response")
                elif media and status == 200:
                    return status, raw
                else:
                    try:
                        return status, json.loads(raw)
                    except (ValueError, UnicodeError):
                        if not 200 <= status < 300:
                            raise ReadUnavailable("Invalid application error") from None
        if attempt < 3:
            pause((0.5, 1.0, 2.0)[attempt])
    raise ReadUnavailable("Read retry budget exhausted")
