"""Explicit paid end-to-end smoke test; no production models or app UI.
Run on WANDA with the operator's locally stored credential. Never print it.
"""
import argparse
import json
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import modal

ROOT = Path(__file__).resolve().parent
TERMINAL = {"succeeded", "failed", "canceled", "expired"}
parser = argparse.ArgumentParser()
parser.add_argument("--secret-file", type=Path, required=True)
parser.add_argument("--proxy-secret-file", type=Path, required=True)
parser.add_argument("--workflow", type=Path, default=ROOT / "workflows/smoke.json")
args = parser.parse_args()
token = json.loads(args.secret_file.read_text())["RENDERLAB_INFERENCE_TOKEN"]
proxy_headers = json.loads(args.proxy_secret_file.read_text())
base = modal.Cls.from_name("renderlab-inference", "Inference", environment_name="main")().serve.get_web_url().rstrip("/")
origin = urlsplit(base).netloc

def request(method, url, payload=None, authorized=True, key=None):
    assert urlsplit(url).scheme == "https" and urlsplit(url).netloc == origin, "Unexpected endpoint URL"
    headers = {**proxy_headers, "Authorization": f"Bearer {token}"} if authorized else {}
    if key:
        headers["Idempotency-Key"] = key
    if payload is not None:
        headers["Content-Type"] = "application/json"
    try:
        with urlopen(Request(url, data=json.dumps(payload).encode() if payload is not None else None,
                             headers=headers, method=method), timeout=240) as res:
            raw = res.read()
            return res.status, json.loads(raw) if res.headers.get_content_type() == "application/json" else raw
    except HTTPError as exc:
        return exc.code, exc.read()

assert request("GET", base + "/api/v2/health", authorized=False)[0] == 401
assert request("GET", base + "/api/v2/health")[0] == 200
print("PASS: authenticated health; unauthenticated request rejected", flush=True)
key = str(uuid.uuid4())
workflow = json.loads(args.workflow.read_text())
status, job = request("POST", base + "/api/v2/jobs", {"workflow": workflow}, key=key)
assert status == 201, f"Submit failed: {status} {job}"
job_id = job["id"]
print("PASS: submitted job", job_id, flush=True)
# Fresh HTTP request each time: client reconnect by job ID, without resubmitting.
deadline = time.monotonic() + 300
while job["status"] not in TERMINAL:
    assert time.monotonic() < deadline, "job timed out"
    time.sleep(2)
    code, job = request("GET", base + "/api/v2/jobs/" + job_id)
    assert code == 200 and job["id"] == job_id
assert job["status"] == "succeeded" and job["outputs"], f"Job failed: {job}"
print("PASS: same job ID reattached and completed", flush=True)
code, content = request("GET", job["outputs"][0]["url"])
assert code == 200 and isinstance(content, bytes) and content.startswith(b"\x89PNG\r\n\x1a\n")
print("PASS: real PNG downloaded", len(content), "bytes", flush=True)
print("NOTE: this test does not prove live diffusion preview or restart durability.", flush=True)
