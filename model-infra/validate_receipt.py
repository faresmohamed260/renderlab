"""Test a render with no client polling, then retrieve it after GPU recycle."""
import uuid
import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import modal

p = argparse.ArgumentParser()
p.add_argument("--secret-file", type=Path, required=True)
p.add_argument("--proxy-secret-file", type=Path, required=True)
p.add_argument("--recover")
args = p.parse_args()
headers = {**json.loads(args.proxy_secret_file.read_text()), "Authorization": "Bearer " +
           json.loads(args.secret_file.read_text())["RENDERLAB_INFERENCE_TOKEN"]}
base = modal.Cls.from_name("renderlab-inference", "Inference", environment_name="main")().serve.get_web_url().rstrip("/")
def request(method, path, payload=None):
    url = path if path.startswith("https://") else base + path
    assert urlsplit(url).scheme == "https" and urlsplit(url).netloc == urlsplit(base).netloc
    h = dict(headers)
    if payload is not None:
        h["Content-Type"] = "application/json"
        h["Idempotency-Key"] = str(uuid.uuid4())
    with urlopen(Request(url, method=method, headers=h, data=json.dumps(payload).encode() if payload is not None else None), timeout=180) as r:
        data = r.read()
        return r.status, json.loads(data) if r.headers.get_content_type() == "application/json" else data
if args.recover:
    status, job = request("GET", "/api/v2/jobs/" + args.recover)
    assert status == 200 and job["id"] == args.recover and job["status"] == "succeeded", (status, job.get("status"))
    assert job["outputs"], "No outputs"
    print("PASS: original completed job recovered after GPU restart", args.recover, flush=True)
    status, image = request("GET", job["outputs"][0]["url"])
    assert status == 200 and isinstance(image, bytes) and image.startswith(b"\x89PNG\r\n\x1a\n")
    print("PASS: original PNG downloaded after restart", len(image), "bytes; SHA256", hashlib.sha256(image).hexdigest(), flush=True)
else:
    workflow = json.loads((Path(__file__).resolve().parent / "workflows/diffusion-smoke.json").read_text())
    for node in workflow.values():
        if node["class_type"] == "KSampler":
            node["inputs"]["seed"] = int(time.time())
    status, job = request("POST", "/api/v2/jobs", {"workflow": workflow})
    assert status == 201
    print("JOB_ID=" + job["id"], flush=True)
    print("Client disconnected without polling or fetching the output.", flush=True)
