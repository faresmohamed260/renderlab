"""P4 M3 live check of the recorder, isolated (opt-in; ephemeral; production history untouched).

One CPU function runs the real Node history writer against a throwaway history folder in its own
container, with the real private R2 archive, and a real BiRefNet render on the M2 GPU pool:
  1. create a run the same way the writer does before a render (inputs archived to R2);
  2. stage the render, render it on the `birefnet` pool;
  3. record it: manifest + hashes verified, outputs archived under v1/history/<run>/, run succeeded;
  4. read the archived output back through the writer and compare its hash with the render manifest;
  5. record again: same run, nothing changes; acknowledgment file present (source render-queue);
  6. delete through the writer's normal deletion guard (which requires that acknowledgment);
  7. a second run recorded as `interrupted`: settles failed without any GPU, then deleted.
All R2 objects it created are removed. Not covered here: library index and thumbnails (need the
production database; they run on the same checkpoint hooks as today) and the queue (M4).
Usage: modal run qualify_render_record.py --execute   (needs MODAL_IMAGE_BUILDER_VERSION=2025.06)
"""
import hashlib
import json
from pathlib import Path

import modal

from render_pool_app import app, Render, render_secret
from history_app import image as history_image

ROOT = Path(__file__).resolve().parent.parent / "workflow-registry"
image = (history_image.add_local_file(Path(__file__).resolve().parent / "history_child.py", "/root/history_child.py")
         .add_local_file(Path(__file__).resolve().parent / "render_record.py", "/root/render_record.py")
         .add_local_file(Path(__file__).resolve().parent / "render_worker.py", "/root/render_worker.py")
         # This script imports both modules at load time, inside the container too.
         .add_local_file(Path(__file__).resolve().parent / "render_pool_app.py", "/root/render_pool_app.py")
         .add_local_file(Path(__file__).resolve().parent / "history_app.py", "/root/history_app.py"))
main_r2 = modal.Secret.from_name("renderlab-r2", environment_name="main", required_keys=[
    "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"])
OWNER = "p4-record-qa"  # synthetic owner, throwaway history folder only

START = r"""
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {History} from "./server/history.ts";
import {R2MediaStore} from "./server/media-storage.ts";
import {loadRegistry} from "./server/registry.ts";
import {resolveValues} from "./server/runner.ts";
const [owner,key,source]=process.argv.slice(2);
const app=loadRegistry().apps.find(a=>a.id==="birefnet-remove-background");
const history=new History(process.env.RENDERLAB_HISTORY_DIR,R2MediaStore.fromEnv(),{});
const values=resolveValues(app,{image:{name:"source.png",type:"image/png",bytes:new Uint8Array(readFileSync(source))}});
// Same action hash the writer uses (history-service.ts) so `recover` finds this run by its key.
const hashed=createHash("sha256").update(JSON.stringify([owner,key])).digest("hex");
const entry=await history.start(app,values,undefined,owner,"full",{actionKey:hashed});
process.stdout.write(JSON.stringify({id:entry.id,status:entry.status})+"\n");
"""


@app.function(image=image, secrets=[main_r2, render_secret], cpu=1, memory=2048, timeout=1800)
def e2e(source: bytes, graph: dict) -> dict:
    import os
    import subprocess
    import tempfile
    import uuid
    from history_child import run_history_child
    from r2_signing import Signer
    from render_record import record, job_id
    from render_worker import staged_key, render_key
    e = os.environ
    render_r2 = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_RENDER_ACCESS_KEY_ID"], e["R2_RENDER_SECRET_ACCESS_KEY"])
    main = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_ACCESS_KEY_ID"], e["R2_SECRET_ACCESS_KEY"])
    home = Path(tempfile.mkdtemp(prefix="p4-record-"))
    (home / "runs").mkdir()
    env = {**e, "RENDERLAB_HISTORY_DIR": str(home / "runs"), "RENDERLAB_GPU_URL": "https://render-pools.invalid",
           "RENDERLAB_PREP_URL": "https://render-pools.invalid", "RENDERLAB_INFERENCE_TOKEN": "unused",
           "MODAL_KEY": "unused", "MODAL_SECRET": "unused"}
    commits = []
    child = lambda request: run_history_child(request, env, lambda: commits.append(1))

    def read(key):
        status, body, _ = main.request("GET", key, timeout=60)
        return body if status == 200 else None if status == 404 else (_ for _ in ()).throw(RuntimeError(status))

    def write_ack(job, ack):
        (home / "acks").mkdir(exist_ok=True)
        (home / "acks" / (job + ".json")).write_text(json.dumps(ack))

    def start(key):
        (home / "source.png").write_bytes(source)
        Path("/registry/qa-start.ts").write_text(START)
        out = subprocess.run(["node", "--experimental-strip-types", "qa-start.ts", OWNER, key, str(home / "source.png")],
                             cwd="/registry", env=env, capture_output=True, text=True, check=True)
        return json.loads(out.stdout.strip().splitlines()[-1])

    report, tasks, runs = {}, [], []
    try:
        key = "qa-" + uuid.uuid4().hex
        run = start(key)
        runs.append(run["id"])
        report["1_run_created"] = run["status"]
        task = uuid.uuid4().hex
        tasks.append(task)
        print("qa task", task, "run", run["id"], flush=True)
        g = json.loads(json.dumps(graph))
        g["1"]["inputs"]["image"] = "input-0.png"
        assert render_r2.request("PUT", staged_key(task, "input-0.png"), source, "image/png")[0] == 200
        bundle = {"version": 1, "task": task, "graph": g,
                  "inputs": [{"name": "input-0.png", "sha256": hashlib.sha256(source).hexdigest(), "size": len(source)}]}
        assert render_r2.request("PUT", staged_key(task), json.dumps(bundle).encode(), "application/json")[0] == 200
        rendered = Render.with_concurrency(max_inputs=2)(pool="birefnet", slots=2).render.remote(task)
        report["2_render"] = rendered["status"]
        with tempfile.TemporaryDirectory() as scratch:
            result = record(OWNER, key, task, "succeeded", read, child, write_ack, scratch)
        report["3_recorded"] = {"status": result["status"], "job_is_task": result["job"] == job_id(task),
                                "outputs": [o["file"] for o in result["outputs"]]}
        file = child({"action": "file", "owner": OWNER, "id": run["id"], "file": result["outputs"][0]["file"]})
        import base64
        got = hashlib.sha256(base64.b64decode(file["data_base64"])).hexdigest()
        report["4_archived_hash_matches_render"] = got == rendered["outputs"][0]["sha256"]
        with tempfile.TemporaryDirectory() as scratch:
            again = record(OWNER, key, task, "succeeded", read, child, write_ack, scratch)
        report["5_repeat_unchanged"] = again == result
        ack = json.loads((home / "acks" / (job_id(task) + ".json")).read_text())
        report["5_ack"] = {"source": ack["source"], "status": ack["status"], "run": ack["run_id"] == run["id"]}
        report["6_deleted"] = child({"action": "delete", "owner": OWNER, "id": run["id"]})
        if report["6_deleted"]:
            runs.remove(run["id"])
        report["6_r2_history_gone"] = read(f"v1/history/{run['id']}/{result['outputs'][0]['file']}") is None
        key2 = "qa-" + uuid.uuid4().hex
        run2 = start(key2)
        runs.append(run2["id"])
        lost = uuid.uuid4().hex
        with tempfile.TemporaryDirectory() as scratch:
            settled = record(OWNER, key2, lost, "interrupted", read, child, write_ack, scratch)
        report["7_interrupted"] = {"status": settled["status"], "error": (settled.get("error") or {}).get("message")}
        report["7_deleted"] = child({"action": "delete", "owner": OWNER, "id": run2["id"]})
        if report["7_deleted"]:
            runs.remove(run2["id"])
        report["checkpoint_commits"] = len(commits)
    except Exception:
        # Return the failure as data: Modal could not send the raw exception back (attempt 2026-12-10).
        import traceback
        report["error"] = traceback.format_exc()[-3000:]
    finally:
        removed = 0
        for t in tasks:
            for k in (staged_key(t), staged_key(t, "input-0.png"), render_key(t, "manifest.json"),
                      render_key(t, "started.json"), render_key(t, "out-00.png")):
                removed += render_r2.request("DELETE", k)[0] == 204
        for r in runs:  # only if a step failed before deletion
            for k in ("input-image.png", "out-01.png"):
                removed += main.request("DELETE", f"v1/history/{r}/{k}")[0] == 204
        report["cleanup_objects_removed"] = removed
        report["leftover_runs"] = runs
    return report


@app.local_entrypoint()
def main(execute: bool = False):
    if not execute:
        print("Dry run: isolated recorder check (BiRefNet render -> record -> verify -> repeat -> delete; interrupted)")
        return
    source = (ROOT / "models/birefnet/tests/fixtures/source.png").read_bytes()
    graph = json.loads((ROOT / "apps/birefnet-remove-background/workflow.api.json").read_text())
    for k, v in e2e.remote(source, graph).items():
        print("RESULT", k, "=>", v, flush=True)
