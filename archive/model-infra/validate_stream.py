"""Live inference qualification. Requires operator credentials; runs paid GPU work.

Run with --secret-file and --proxy-secret-file outside the repository.
A previous job ID is optional and explicitly tests post-restart job lookup.
"""
import uuid
import argparse
import base64
import json
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import modal

parser = argparse.ArgumentParser()
parser.add_argument("--secret-file", type=Path, required=True)
parser.add_argument("--proxy-secret-file", type=Path, required=True)
parser.add_argument("--previous-job-id")
args = parser.parse_args()
token = json.loads(args.secret_file.read_text())["RENDERLAB_INFERENCE_TOKEN"]
headers = {**json.loads(args.proxy_secret_file.read_text()), "Authorization": "Bearer " + token}
base = modal.Cls.from_name("renderlab-inference", "Inference", environment_name="main")().serve.get_web_url().rstrip("/")
origin = urlsplit(base).netloc

def req(method, path, body=None, stream=False):
    url = path if path.startswith("https://") else base + path
    assert urlsplit(url).scheme == "https" and urlsplit(url).netloc == origin
    h = {**headers, "Accept": "text/event-stream" if stream else "*/*"}
    if body is not None:
        h["Content-Type"] = "application/json"
        h["Idempotency-Key"] = str(uuid.uuid4())
    try:
        response = urlopen(Request(url, headers=h, method=method,
                            data=json.dumps(body).encode() if body is not None else None), timeout=150)
        if stream:
            return response
        with response:
            raw = response.read()
            return response.status, json.loads(raw) if response.headers.get_content_type() == "application/json" else raw
    except HTTPError as exc:
        return exc.code, exc.read()

if args.previous_job_id:
    code, old = req("GET", "/api/v2/jobs/" + args.previous_job_id)
    print("Previous job after restart:", code, old.get("status") if isinstance(old, dict) else "unavailable", flush=True)

workflow = json.loads((Path(__file__).resolve().parent / "workflows/diffusion-smoke.json").read_text())
for node in workflow.values():
    if node["class_type"] == "KSampler":
        node["inputs"].update(steps=100, seed=int(time.time()))
    if node["class_type"] == "EmptyLatentImage":
        node["inputs"].update(width=768, height=768)

code, job = req("POST", "/api/v2/jobs", {"workflow": workflow})
assert code == 201, f"Submit failed: {code}"
job_id = job["id"]
print("Submitted:", job_id, flush=True)
preview = False
try:
    with req("GET", job["urls"]["events"], stream=True) as stream:
        event = ""
        for line in stream:
            line = line.decode("utf-8", errors="replace").strip()
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:") and event == "preview":
                data = json.loads(line[5:])
                raw = base64.b64decode(data["data_base64"], validate=True)
                assert raw.startswith((b"\xff\xd8", b"\x89PNG\r\n\x1a\n")), "Invalid preview image"
                preview = True
                print("PASS: live preview image", len(raw), "bytes", flush=True)
                break
            elif event in ("completed", "failed", "canceled", "terminal"):
                break
    assert preview, "No live preview received"
    code, job = req("GET", "/api/v2/jobs/" + job_id)
    assert code == 200 and job["id"] == job_id and job["status"] in ("queued", "running")
    print("PASS: reconnected to active job", flush=True)
finally:
    # Always try to cancel the paid test render, even if a preview assertion fails.
    code, result = req("POST", "/api/v2/jobs/" + job_id + "/cancel")
    print("Cancellation request:", code, flush=True)
for _ in range(30):
    code, job = req("GET", "/api/v2/jobs/" + job_id)
    if isinstance(job, dict) and job.get("status") in ("canceled", "succeeded", "failed", "expired"):
        break
    time.sleep(1)
assert isinstance(job, dict) and job.get("status") == "canceled", f"Cancellation not verified: {code}"
print("PASS: job canceled", flush=True)
