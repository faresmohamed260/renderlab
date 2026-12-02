"""Durable CPU history service, adapted from Freefield's CPU deployment pattern.
Native Modal API only: trusted operator/server, no public web endpoint.
One writer; keep native invocation alive through archive; synchronous commits.
GPU state is intentionally unchanged until safe scratch cleanup is qualified.
"""
import hashlib
import json
import os
import subprocess
from pathlib import Path

import modal

app = modal.App("renderlab-history")
root = Path(__file__).resolve().parent.parent / "workflow-registry"
state = modal.Volume.from_name("renderlab-history-state", create_if_missing=True, environment_name="main")
image = (
    modal.Image.from_registry("node:22.12.0-bookworm-slim", add_python="3.12")
    .add_local_file(root / "package.json", "/registry/package.json", copy=True)
    .add_local_file(root / "package-lock.json", "/registry/package-lock.json", copy=True)
    .run_commands("cd /registry && npm ci --omit=dev --no-audit --no-fund")
    .add_local_file(root / "renderlab.ts", "/registry/renderlab.ts")
    .add_local_dir(root / "server", "/registry/server")
    .add_local_dir(root / "apps", "/registry/apps")
    .add_local_dir(root / "schema", "/registry/schema")
)
secrets = [
    modal.Secret.from_name("renderlab-r2", environment_name="main",
        required_keys=["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"]),
    modal.Secret.from_name("renderlab-inference-auth", environment_name="main",
        required_keys=["RENDERLAB_INFERENCE_TOKEN"]),
    modal.Secret.from_name("renderlab-history-edge", environment_name="main",
        required_keys=["MODAL_KEY", "MODAL_SECRET"]),
]


def gateway_key(owner, key):
    return hashlib.sha256(json.dumps([owner,key],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()


def accepted_job(owner, key):
    """Read the already committed claim without contacting/waking the GPU."""
    claims = modal.Volume.from_name("renderlab-inference-state", environment_name="main")
    name = hashlib.sha256(gateway_key(owner,key).encode()).hexdigest()
    try:
        claim = json.loads(b"".join(claims.read_file("submission-keys/"+name+".json")))
    except FileNotFoundError:
        return None
    return claim.get("job_id") if claim.get("phase") == "accepted" else None


@app.function(image=image, cpu=1, memory=2048, timeout=8*3600,
    min_containers=0, max_containers=1, scaledown_window=15,
    volumes={"/history":state}, secrets=secrets)
def history_action(request: dict):
    """Use .spawn() for a long generation. All actions serialize on one CPU writer."""
    if not isinstance(request, dict) or request.get("action") not in {"run","recover","list","get","file","delete"}:
        raise ValueError("Unknown history action")
    request = dict(request)
    request.pop("job_id",None)
    owner = request.get("owner")
    if not isinstance(owner,str) or not owner.strip() or len(owner)>200:
        raise ValueError("Trusted owner required")
    if request["action"] == "recover":
        key = request.get("key")
        if not isinstance(key,str) or not 1<=len(key)<=200:
            raise ValueError("Stable action key required")
        request["job_id"] = accepted_job(owner,key)
    state.reload()
    gpu = modal.Cls.from_name("renderlab-inference","Inference",environment_name="main")().serve
    prep = modal.Function.from_name("renderlab-inference","prepare_workflow",environment_name="main")
    env = {**os.environ,"RENDERLAB_GPU_URL":gpu.get_web_url(),"RENDERLAB_PREP_URL":prep.get_web_url(),
        "RENDERLAB_HISTORY_DIR":"/history/runs"}
    # The small stdin/stdout checkpoint protocol keeps commit-before-submit and
    # commit-before-success explicit, rather than relying on a periodic flush.
    proc = subprocess.Popen(["node","--experimental-strip-types","server/history-service.ts"],
        cwd="/registry",env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf-8",bufsize=1)
    try:
        proc.stdin.write(json.dumps(request,ensure_ascii=False)+"\n")
        proc.stdin.flush()
        for line in proc.stdout:
            message = json.loads(line)
            if message.get("checkpoint"):
                state.commit()
                proc.stdin.write("committed\n")
                proc.stdin.flush()
            elif "result" in message:
                if proc.wait()!=0:
                    raise RuntimeError("History child failed")
                return message["result"]
            else:
                raise RuntimeError("History action failed; inspect durable state before retry")
        raise RuntimeError("History child terminated before acknowledgment")
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
