"""Paid qualification: no browser, no polling during a >120s render.
Run submit once and save its key; run verify after the hold finishes.
"""
import argparse
import json
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
import modal

p = argparse.ArgumentParser()
p.add_argument("--secret-file", type=Path, required=True)
p.add_argument("--proxy-secret-file", type=Path, required=True)
p.add_argument("--record", type=Path, required=True)
p.add_argument("--verify", action="store_true")
p.add_argument("--steps", type=int, default=1200)
args = p.parse_args()
headers = {**json.loads(args.proxy_secret_file.read_text()), "Authorization": "Bearer " +
           json.loads(args.secret_file.read_text())["RENDERLAB_INFERENCE_TOKEN"]}
base = modal.Cls.from_name("renderlab-inference", "Inference", environment_name="main")().serve.get_web_url().rstrip("/")

def request(method, path, data=None, key=None):
    url = path if path.startswith("https://") else base + path
    assert urlsplit(url).scheme == "https" and urlsplit(url).netloc == urlsplit(base).netloc
    h = dict(headers)
    if data is not None:
        h["Content-Type"] = "application/json"
    if key:
        h["Idempotency-Key"] = key
    try:
        with urlopen(Request(url, method=method, headers=h, data=json.dumps(data).encode() if data is not None else None), timeout=180) as r:
            raw = r.read()
            return r.status, json.loads(raw) if r.headers.get_content_type() == "application/json" else raw
    except HTTPError as e:
        raw = e.read()
        return e.code, json.loads(raw) if e.headers.get_content_type() == "application/json" else raw

if args.verify:
    record = json.loads(args.record.read_text())
    status, job = request("GET", "/api/v2/jobs/" + record["job_id"])
    assert status == 200 and job["status"] == "succeeded", (status, job.get("status"))
    print("PASS: unattended job recovered", job["id"], flush=True)
    code, image = request("GET", job["outputs"][0]["url"])
    assert code == 200 and image.startswith(b"\x89PNG\r\n\x1a\n")
    print("PASS: real output recovered", len(image), "bytes", flush=True)
    code, result = request("POST", "/api/v2/jobs", record["payload"], record["key"])
    assert code == 422 and result["error"]["code"] == "idempotency_key_reuse"
    assert result["error"]["details"]["job_id"] == record["job_id"]
    print("PASS: duplicate key rejected across worker restart, original job ID preserved", flush=True)
else:
    if args.record.exists():
        raise SystemExit("Record exists; refusing a second test submit")
    workflow = json.loads((Path(__file__).resolve().parent / "workflows/diffusion-smoke.json").read_text())
    for node in workflow.values():
        if node["class_type"] == "KSampler":
            node["inputs"].update(steps=args.steps, seed=int(time.time()))
        if node["class_type"] == "EmptyLatentImage":
            node["inputs"].update(width=1024, height=1024)
    key = str(uuid.uuid4())
    payload = {"workflow": workflow}
    record = {"key": key, "payload": payload}
    args.record.write_text(json.dumps(record))
    code, job = request("POST", "/api/v2/jobs", payload, key)
    assert code == 201, (code, str(job)[:500])
    record.update(job_id=job["id"], submitted_at=time.time())
    args.record.write_text(json.dumps(record))
    print("JOB_ID=" + job["id"], flush=True)
    code, result = request("POST", "/api/v2/jobs", payload, key)
    assert code == 422 and result["error"]["code"] == "idempotency_key_reuse"
    assert result["error"]["details"]["job_id"] == job["id"]
    print("PASS: duplicate rejected while worker active", flush=True)
    print("Disconnecting; no further client requests until completion and GPU shutdown.", flush=True)
