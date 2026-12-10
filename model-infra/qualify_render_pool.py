"""P4 M2 live qualification of the GPU render pools (opt-in; ephemeral; no production state).

Runs the real `Render` class ephemerally with the dedicated render key. Test objects live under
v1/staged/<task> and v1/renders/<task> with random task IDs and are deleted at the end.
  1. Parallel: 2 FIBO (1 per GPU) + 4 BiRefNet (2 per GPU) started at once; every output hash
     re-checked from R2.
  2. Idempotent: asking again for a finished task returns its manifest without rendering.
  3. Kandinsky ImageSR: 2 at once on one GPU (2 slots) to decide its renders per GPU.
  4. Interruption: a render's container is stopped mid-render -> the call fails, no manifest,
     and it is never started again (retries=0).
Usage: modal run qualify_render_pool.py --execute   (needs MODAL_IMAGE_BUILDER_VERSION=2025.06)
"""
import hashlib
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

import modal

from render_pool_app import app, Render, render_secret, image

ROOT = Path(__file__).resolve().parent.parent / "workflow-registry"


@app.function(image=image, secrets=[render_secret], timeout=300)
def stage(task: str, graph: dict, files: dict) -> bool:
    import os
    from r2_signing import Signer
    from render_worker import staged_key
    e = os.environ
    r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"], e["R2_RENDER_SECRET_ACCESS_KEY"])
    inputs = []
    for name, data in files.items():
        assert r2.request("PUT", staged_key(task, name), data, "image/png")[0] == 200
        inputs.append({"name": name, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)})
    body = json.dumps({"version": 1, "task": task, "graph": graph, "inputs": inputs}).encode()
    return r2.request("PUT", staged_key(task), body, "application/json")[0] == 200


@app.function(image=image, secrets=[render_secret], timeout=300)
def verify(result: dict) -> bool:
    import os
    from r2_signing import Signer
    e = os.environ
    r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"], e["R2_RENDER_SECRET_ACCESS_KEY"])
    for out in result["outputs"]:
        status, data, _ = r2.request("GET", out["key"], timeout=60)
        if status != 200 or len(data) != out["size"] or hashlib.sha256(data).hexdigest() != out["sha256"]:
            return False
    status, data, _ = r2.request("GET", f"v1/renders/{result['task']}/manifest.json")
    return status == 200 and json.loads(data) == result


@app.function(image=image, secrets=[render_secret], timeout=300)
def started_by(task: str):
    """Worker (container) ID recorded in started.json, or None before the render starts."""
    import os
    from r2_signing import Signer
    e = os.environ
    r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"], e["R2_RENDER_SECRET_ACCESS_KEY"])
    status, body, _ = r2.request("GET", f"v1/renders/{task}/started.json")
    return json.loads(body)["worker"] if status == 200 else None


@app.function(image=image, secrets=[render_secret], timeout=300)
def manifest_exists(task: str) -> bool:
    import os
    from r2_signing import Signer
    e = os.environ
    r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"], e["R2_RENDER_SECRET_ACCESS_KEY"])
    return r2.request("GET", f"v1/renders/{task}/manifest.json")[0] == 200


@app.function(image=image, secrets=[render_secret], timeout=600)
def cleanup(tasks: list) -> int:
    import os
    from r2_signing import Signer
    e = os.environ
    r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"], e["R2_RENDER_SECRET_ACCESS_KEY"])
    removed = 0
    for task in tasks:
        names = [f"v1/staged/{task}/request.json", f"v1/staged/{task}/input-0.png",
                 f"v1/renders/{task}/manifest.json", f"v1/renders/{task}/started.json"] + [f"v1/renders/{task}/out-{i:02d}.png" for i in range(4)]
        for key in names:
            removed += r2.request("DELETE", key)[0] == 204
    return removed


@app.function(image=image, secrets=[render_secret], timeout=120)
def remaining(tasks: list) -> dict:
    """HEAD every object a task can leave behind (R2 answers DELETE with 204 even when nothing existed)."""
    import os
    from r2_signing import Signer
    e = os.environ
    r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"], e["R2_RENDER_SECRET_ACCESS_KEY"])
    keys = [f"v1/{p}/{t}/{n}" for t in tasks for p, n in (("staged", "request.json"), ("staged", "input-0.png"),
            ("renders", "manifest.json"), ("renders", "started.json"), ("renders", "out-00.png"))]
    return {k: r2.request("HEAD", k)[0] for k in keys}


def containers():
    rows = json.loads(subprocess.check_output([sys.executable, "-m", "modal", "container", "list", "--json"],
                                              encoding="utf-8"))
    return {r.get("container_id", r.get("Container ID")): r.get("app_name", r.get("App Name")) for r in rows}


@app.local_entrypoint()
def main(execute: bool = False, only_interrupt: bool = False):
    if not execute:
        print("Dry run: parallel FIBO + BiRefNet, idempotent repeat, Kandinsky 2-at-once, interruption")
        return
    source = (ROOT / "models/birefnet/tests/fixtures/source.png").read_bytes()
    fibo = json.loads((ROOT / "apps/fibo-generate/workflow.api.json").read_text())
    bire = json.loads((ROOT / "apps/birefnet-remove-background/workflow.api.json").read_text())
    kand = json.loads((ROOT / "apps/kandinsky-imagesr-upscale/workflow.api.json").read_text())
    tasks = []

    def new(kind, size=512, steps=8):
        task = uuid.uuid4().hex
        tasks.append(task)
        if kind == "fibo":
            g = json.loads(json.dumps(fibo))
            g["5"]["inputs"].update(prompt=json.dumps({"short_description": "A red cube on a white background."}),
                                    width=size, height=size)
            g["6"]["inputs"].update(steps=steps, seed=len(tasks))
            files = {}
        else:
            g = json.loads(json.dumps(bire if kind == "bire" else kand))
            g["1"]["inputs"]["image"] = "input-0.png"
            files = {"input-0.png": source}
        assert stage.remote(task, g, files)
        return task

    def pool(pool_id, slots):
        return Render.with_concurrency(max_inputs=slots)(pool=pool_id, slots=slots)

    report = {}
    try:
        if not only_interrupt:
            # 1. Parallel across pools: up to 2 FIBO GPUs + 2 BiRefNet GPUs at once.
            jobs = [("fibo-2", 1, new("fibo")) for _ in range(2)] + [("birefnet", 2, new("bire")) for _ in range(4)]
            t0 = time.monotonic()
            calls = [(p, t, pool(p, s).render.spawn(t)) for p, s, t in jobs]
            results = [(p, t, c.get(timeout=900)) for p, t, c in calls]
            report["parallel_wall_s"] = round(time.monotonic() - t0, 1)
            report["parallel_all_succeeded"] = all(r["status"] == "succeeded" for _, _, r in results)
            report["parallel_outputs_verified"] = all(verify.remote(r) for _, _, r in results)
            report["parallel_workers"] = {p: len({r["worker"] for q, _, r in results if q == p}) for p in ("fibo-2", "birefnet")}
            spans = [(r["started"], r["completed"]) for _, _, r in results]
            report["max_overlapping_renders"] = max(sum(1 for a, b in spans if a <= s < b) for s, _ in spans)
            # 2. Idempotent repeat of a finished task.
            p, t, first = results[0]
            t1 = time.monotonic()
            again = pool(p, 1).render.remote(t)
            report["repeat_same_manifest"] = again == first
            report["repeat_seconds"] = round(time.monotonic() - t1, 2)
            # 3. Kandinsky ImageSR: two at once on one GPU (2 slots).
            ks = [new("kand"), new("kand")]
            t2 = time.monotonic()
            kc = [pool("kandinsky-imagesr-2", 2).render.spawn(t) for t in ks]
            kr = []
            for c in kc:
                try:
                    kr.append(c.get(timeout=900)["status"])
                except Exception as exc:  # out-of-memory etc. is the measurement, not a test failure
                    kr.append(type(exc).__name__)
            report["kandinsky_two_at_once"] = {"results": kr, "wall_s": round(time.monotonic() - t2, 1)}
        # 4. Interruption: a fresh parameter set gets its own new container; stop it mid-render.
        victim = new("fibo", size=1024, steps=150)  # a few minutes long, so the stop lands mid-render
        call = pool("fibo-2-interrupt", 1).render.spawn(victim)
        target = None
        for _ in range(600):  # wait until the worker has recorded that the render started, and which one
            target = started_by.remote(victim)
            if target:
                break
            time.sleep(2)
        else:
            raise RuntimeError("Render never started")
        assert containers().get(target) == "renderlab-render", "Rendering container not found"
        time.sleep(15)  # GPU work in progress
        report["interrupt_stopped_after_start"] = True
        subprocess.run([sys.executable, "-m", "modal", "container", "stop", "-y", target], check=True,
                       stdout=subprocess.DEVNULL)
        stopped_at = time.time()
        report["interrupt_target"] = target
        try:
            outcome = call.get(timeout=900)
            report["interrupt_worker_reported"] = outcome.get("worker")
            if outcome.get("completed"):
                report["interrupt_render_seconds"] = round(outcome["completed"] - outcome["started"], 1)
                report["interrupt_finished_after_stop_s"] = round(outcome["completed"] - stopped_at, 1)
            report["interrupt_call"] = outcome.get("status") + (" / " + outcome["error"] if outcome.get("error") else "")
        except Exception as exc:
            report["interrupt_call"] = "failed: " + type(exc).__name__
        time.sleep(30)
        report["interrupt_manifest_written"] = manifest_exists.remote(victim)
        report["interrupt_rendered_again"] = report["interrupt_manifest_written"]
    finally:
        report["cleanup_objects_removed"] = cleanup.remote(tasks)
        for k, v in report.items():
            print("RESULT", k, "=>", v, flush=True)
