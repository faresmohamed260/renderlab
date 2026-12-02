"""Freefield HF access probe (MIT b9540bc7); revision-pinned, no redirects."""
import json, urllib.request, urllib.error, urllib.parse
ENDPOINT = "https://huggingface.co"

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):   # a 302 to the CDN already says the file can be read
        return None


def _ask(url: str, tok: str, method: str = "GET", timeout: float = 15) -> tuple[int, bytes]:
    headers = {"User-Agent": "freefield"}
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    req = urllib.request.Request(url, method=method, headers=headers)
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=timeout) as r:
            return r.status, (r.read() if method == "GET" else b"")
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (urllib.error.URLError, OSError, ValueError):
        return 0, b""


def whoami(tok: str) -> tuple[str, str]:
    """("ok", account name), ("bad", "") when Hugging Face refuses the token, ("unknown", "") without an answer."""
    code, body = _ask(f"{ENDPOINT}/api/whoami-v2", tok)
    if code == 200:
        try:
            return "ok", str(json.loads(body).get("name") or "?")
        except ValueError:
            return "ok", "?"
    return ("bad", "") if code == 401 else ("unknown", "")


def access(repo: str, file: str, tok: str, revision: str) -> str:
    """Can this token read the file? "ok"; "token" (no token, or one Hugging Face does not take); "license" (the
    account has not accepted the repo's license, or the token is fine-grained without access to gated repos);
    "missing" (the file is gone upstream); "unknown" (no answer)."""
    code, _ = _ask(f"{ENDPOINT}/{repo}/resolve/{revision}/{urllib.parse.quote(file)}", tok, "HEAD")
    if 200 <= code < 400:
        return "ok"
    return {401: "token", 403: "license", 404: "missing"}.get(code, "unknown")
