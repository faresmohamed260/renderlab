"""Durable CPU history service, adapted from Freefield's CPU deployment pattern.
Native Modal API only: trusted operator/server, no public web endpoint.
One writer; keep native invocation alive through archive; synchronous commits.
Verified archive acknowledgments allow the GPU to reclaim an entire scratch batch.
"""
import hashlib
import json
import os
import re
import subprocess
import tempfile
import uuid
from pathlib import Path

import modal

from history_child import run_history_child

# Runs on the Oracle host (oracle_host.py): functions run in-process / on threads, files on local disk.
from oracle_host import LocalApp, LocalVolume  # noqa: E402
app = LocalApp("renderlab-history")
state = LocalVolume()
root = Path(__file__).resolve().parent.parent / "workflow-registry"
_TIMING = {"commits": 0, "commit_s": 0.0}


def _real_commit():
    """Durable volume commit, timed."""
    import time
    t = time.monotonic()
    state.commit()
    _TIMING["commits"] += 1
    _TIMING["commit_s"] += time.monotonic() - t


from group_commit import CommitGroup, GroupWriter, run_group  # noqa: E402
_group = CommitGroup(_real_commit)


def _commit():
    """Every history commit goes through here: real now, or once per group (see group_commit.py)."""
    _group.commit()


def _reload():
    """Inside a group the leader already reloaded once; local uncommitted changes must stay."""
    if not _group.active:
        state.reload()


def _after_commit(row):
    _group.after(lambda: _library_after_commit(row))


image = None  # not a container image: deploy/oracle/writer_setup.sh lays out the files


def _prep_url():
    """Prompt writer address: the Oracle prompt server (private HTTPS link)."""
    return os.environ["RENDERLAB_PREP_URL"]


# Renders run only on the GPU pools (renderlab-render, via the render queue / direct path). The Node child
# still requires a GPU address setting; no GPU is ever called through it (one setup, owner 2026-12-11).
NO_DIRECT_GPU = "https://render-pools.invalid"
# FMEA F5: this writer process. It owns the direct renders it starts (render_tasks.owner_boot); after a restart
# the new process adopts the old process's renders at once (reconcile_boot) instead of waiting for a timeout.
BOOT = uuid.uuid4().hex
BOOT_AT = __import__("time").time()


def reconcile_boot(queue=None, root=Path("/history"), signer=None, dispatch=None):
    """FMEA F3/F5/F28: run once when the writer process starts. Everything the previous process was doing
    in-process is gone (render waiters, reservations being started); nothing is re-run:
      1. its direct renders with a GPU call are released to the dispatcher (recorded from the call and R2
         evidence on the next pass, instead of after DIRECT_OWNED_SECONDS);
      2. its direct tasks that never got a published request are closed and their GPU wait aborted;
      3. app reservations it never turned into a run (older than this boot) are marked failed,
         server_restarted: the step that would have started them no longer exists.
    Returns counts for the log. Safe to repeat."""
    from creative_execution import AppActions
    from queue_db import render_queue
    from render_worker import log_event, staged_key
    queue = queue if queue is not None else render_queue()
    report = {"released": 0, "closed": 0, "reservations_failed": 0, "kept": 0}
    if queue is not None:
        signer = signer or _r2()
        for row in queue.orphaned_direct(BOOT):
            task = row["id"]
            if row["phase"] == "dispatching":
                state_ = _published_state(signer, task)
                if state_ is False:
                    signer.request("PUT", staged_key(task, "abort"), b"{}", "application/json", timeout=60)
                    queue.close_unstarted(task)
                    report["closed"] += 1
                    continue
            queue.release_direct(task)
            report["released"] += 1
    with _writer.exclusive():
        state.reload()
        actions = AppActions(str(root), _commit, "/registry", "/apps/creative")
        folder = Path(root) / "app-actions"
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
            try:
                if path.stat().st_mtime >= BOOT_AT:
                    continue  # reserved by this process: alive
                record = json.loads(path.read_text(encoding="utf-8"))
                if record.get("failure") or record.get("deleted"):
                    continue
                owner, key = record["owner"], record["key"]
                single = record["route"]["batchCount"] == 1
                if (actions._run(owner, key) if single else actions._batch(owner, key)) is not None:
                    report["kept"] += 1
                    continue
                actions.fail_reserved(owner, key, {"error": "server_restarted"})
                report["reservations_failed"] += 1
                log_event("reservation_failed_on_boot", None, path=path.name)
            except Exception as exc:  # one bad record must not stop the rest; it stays as it is
                log_event("reconcile_skipped", None, path=path.name, error=type(exc).__name__)
    log_event("writer_boot_reconciled", None, boot=BOOT, **report)
    if dispatch is not None and (report["released"] or report["closed"]):
        dispatch()
    return report
# Keys come from /etc/renderlab/writer.env (systemd), not from function options.
secrets = queue_secrets = media_secrets = []
PROJECT_REF = "rashyleshocuvpgcooxy"  # not a secret
OUTBOX = Path("/history/library-outbox")
_library_writer = None


def library_writer():
    """LibraryWriter for this container (index rows are a projection; failures never block history)."""
    global _library_writer
    if _library_writer is None:
        from psycopg.conninfo import conninfo_to_dict
        from db_ca import normalize_ca_pem
        from library_index import LibraryWriter, WRITER_ROLE, connection_config
        with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", prefix="renderlab-db-ca-", suffix=".pem",
                                         delete=False) as f:
            f.write(normalize_ca_pem(os.environ["RENDERLAB_LIBRARY_DB_CA_PEM"]))
        dsn = os.environ["RENDERLAB_LIBRARY_DSN"]
        config = connection_config(dsn, PROJECT_REF, conninfo_to_dict(dsn).get("host", ""), f.name,
                                   WRITER_ROLE, "renderlab-library-writer")
        _library_writer = LibraryWriter(config, WRITER_ROLE)
    return _library_writer


def outbox_add(run_id, outbox=OUTBOX):
    """Written before the volume commit, so a committed change always has its index work recorded."""
    from library_index import RUN_ID
    if not RUN_ID.fullmatch(run_id):raise ValueError("Invalid run ID")
    outbox.mkdir(parents=True, exist_ok=True)
    (outbox/run_id).touch()


def outbox_ids(outbox=OUTBOX):
    from library_index import RUN_ID
    return sorted(p.name for p in outbox.iterdir() if RUN_ID.fullmatch(p.name)) if outbox.is_dir() else []


def library_project(ids):
    """Rows from committed meta.json via the same Node History code (ids=None: every run). No GPU, no R2."""
    from history_child import run_history_child  # P4: warm worker (read-only projection, no checkpoints)
    def no_checkpoint():raise RuntimeError("Library projection must not write")
    try:
        return run_history_child({"action":"library_project","ids":ids},{**os.environ,"RENDERLAB_HISTORY_DIR":"/history/runs"},no_checkpoint)
    except RuntimeError as e:
        raise RuntimeError("Library projection failed") from e


def library_drain(writer=None, project=library_project, commit=None, outbox=OUTBOX):
    """Apply pending outbox entries; remove each only after its row is written. Returns count drained."""
    ids = outbox_ids(outbox)
    if not ids:return 0
    (writer or library_writer()).apply(project(ids))
    for rid in ids:(outbox/rid).unlink(missing_ok=True)
    (commit or _commit)()
    return len(ids)


def library_reconcile(writer=None, project=library_project, commit=None, outbox=OUTBOX):
    """Full rebuild from the committed volume; runs on the single writer only."""
    pending = outbox_ids(outbox)
    count = (writer or library_writer()).replace_all(project(None))
    for rid in pending:(outbox/rid).unlink(missing_ok=True)
    (commit or _commit)()
    return {"runs": count, "outboxCleared": len(pending)}


def gateway_key(owner, key):
    return hashlib.sha256(json.dumps([owner,key],ensure_ascii=False,separators=(",",":")).encode()).hexdigest()


def read_claim(owner, key):
    """Read the already committed claim without contacting/waking the GPU."""
    claims = modal.Volume.from_name("renderlab-inference-state", environment_name="main")
    name = hashlib.sha256(gateway_key(owner,key).encode()).hexdigest()
    try:
        claim = json.loads(b"".join(claims.read_file("submission-keys/"+name+".json")))
    except FileNotFoundError:
        return name, None
    return name, claim


def accepted_job(owner, key):
    _, claim = read_claim(owner,key)
    return claim.get("job_id") if claim and claim.get("phase") == "accepted" else None


def interrupted_job(owner, key):
    """Read a definitive replacement-worker receipt without starting the GPU."""
    job = accepted_job(owner, key)
    if not isinstance(job, str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", job):
        return None
    receipts = modal.Volume.from_name("renderlab-inference-state", environment_name="main")
    try:
        receipt = json.loads(b"".join(receipts.read_file("receipts/" + job + ".json")))
    except FileNotFoundError:
        return None
    if (receipt.get("id") == job and receipt.get("status") == "failed"
            and receipt.get("error", {}).get("code") == "worker_interrupted"
            and receipt.get("outputs") == []):
        return job
    return None


def committed_recovery(owner, key, destination, volume=None):
    """Load exact committed output evidence without contacting the GPU."""
    from recovery_evidence import materialize_manifest, JOB
    _, claim = read_claim(owner,key)
    if not claim or claim.get("phase")!="accepted":
        return None
    jid=claim.get("job_id")
    if not isinstance(jid,str) or not JOB.fullmatch(jid):
        return None
    v=volume or modal.Volume.from_name("renderlab-inference-state",environment_name="main")
    def read_json(path):
        return json.loads(b"".join(v.read_file(path)))
    try:
        evidence=read_json("recovery/"+jid+".json")
    except FileNotFoundError:
        return None # Legacy/unrecorded job: existing recovery path remains.
    from recovery_evidence import EPOCH
    epoch=claim.get("scratch_epoch")
    if not isinstance(epoch,str) or not EPOCH.fullmatch(epoch):raise ValueError("Invalid recovery epoch")
    try:
        marker=read_json("scratch-epoch.json")
    except FileNotFoundError:
        marker={}
    if marker.get("epoch")==epoch and not marker.get("reclaiming") and not marker.get("quarantining"):
        prefix="scratch-v1/output/"
    else:
        quarantined=read_json("quarantine/"+epoch+"/manifest.json")
        if quarantined.get("epoch")!=epoch or quarantined.get("state")!="retained":
            raise ValueError("Scratch epoch unavailable")
        prefix="quarantine/"+epoch+"/scratch-v1/output/"
    receipt=read_json("receipts/"+jid+".json")
    return materialize_manifest(evidence,receipt,claim,lambda rel:v.read_file(prefix+rel),destination)


def acknowledge_archive(request, result, directory=Path("/history/acks"), commit=None):
    """Only trusted, committed History results can acknowledge a submission.
    No GPU call; the GPU independently checks its terminal receipt.
    """
    if request["action"] not in {"run","recover"} or not isinstance(result,dict):
        return False
    job = result.get("job")
    status = result.get("status")
    if not isinstance(job,str) or not re.fullmatch(r"[0-9a-fA-F-]{36}",job) or status not in {"succeeded","failed","canceled"}:
        return False
    name, claim = read_claim(request["owner"],request["key"])
    if not claim or claim.get("phase") != "accepted" or claim.get("job_id") != job:
        raise RuntimeError("Archive cannot be acknowledged: accepted claim mismatch")
    outputs = result.get("outputs",[])
    if status == "succeeded":
        if not outputs or any(not isinstance(o.get("size_bytes"),int) or o["size_bytes"]<=0 or
            not re.fullmatch(r"[0-9a-f]{64}",o.get("sha256","")) for o in outputs):
            # Older already-archived runs predate the checksum manifest. They
            # are not members of a managed scratch batch.
            if claim.get("scratch_epoch"):
                raise RuntimeError("Archive checksum manifest missing")
    ack = {"job_id":job,"claim":name,"epoch":claim.get("scratch_epoch"),
        "status":status,"run_id":result["id"],"outputs":outputs}
    write_ack(job, ack, directory, commit)
    return True


def app_terminal_verified(owner,key,entry):
    """Require existing accepted claim and exact committed ack; no GPU wake.
    P4: a render-queue run has no claim; its recorder ack must name the task derived from this action."""
    from creative_execution import verified_terminal,verified_render_ack
    job=entry.get("job")
    if not isinstance(job,str) or not re.fullmatch(r"[0-9a-fA-F-]{36}",job):return False
    try:
        ack=json.loads((Path("/history/acks")/(job+".json")).read_text(encoding="utf-8"))
        if isinstance(ack,dict) and ack.get("source")=="render-queue":
            from render_stage import task_for
            return verified_render_ack(entry,task_for(owner,key),ack)
        name,claim=read_claim(owner,key)
        return verified_terminal(entry,name,claim,ack)
    except (OSError,ValueError,TypeError,KeyError):return False


@app.function(image=image, cpu=1, memory=2048, timeout=8*3600,
    min_containers=1, max_containers=1, scaledown_window=300,  # direct path: always warm (it is on the user's path)
    volumes={"/history":state}, secrets=secrets+queue_secrets)
@modal.concurrent(max_inputs=16)  # P4: inputs wait in-container so queued starts/recordings can group
def history_action(request: dict):
    """Use .spawn() for a long generation. All actions serialize on one CPU writer."""
    if not isinstance(request,dict) or request.get("action") not in {"run","recover","list","get","file","delete","batch_run","batch_get","batch_recover","batch_delete","batch_archive_inspect","app_run","app_run_queued","app_get","app_recover","app_delete","app_catalog","app_validate","account_purge","account_runs","library_reconcile","render_record","render_cancel","app_reserve","render_direct_start","render_fail"} or {"batch_parent","creative"}&set(request):
        raise ValueError("Unknown or internal history action")
    if request["action"] in GROUPED:
        return _writer.submit(request)  # one writer lock either way: never two writers at once
    with _writer.exclusive():
        state.reload()
        if request["action"]=="library_reconcile":
            if set(request)!={"action"}:raise ValueError("Invalid library envelope")
            return library_reconcile()
        _drain()
        return _handle(request)


GROUPED = ("app_run_queued","render_record","render_direct_start","render_fail")


def _drain():
    try:
        library_drain()
    except Exception as exc:  # index lag only; history stays authoritative
        print("library outbox drain deferred: "+type(exc).__name__)


def _process_group(items):
    """Queued starts and recordings waiting together: one reload, one durable commit, then follow-ups."""
    import time
    _TIMING.update(commits=0, commit_s=0.0)
    t0=time.monotonic()
    spent={"reload":0.0,"items":[]}
    def prepare():
        t=time.monotonic()
        state.reload()
        _drain()
        spent["reload"]=round(time.monotonic()-t,2)
    def handle(request):
        t=time.monotonic()
        try:return _handle(request)
        finally:spent["items"].append(round(time.monotonic()-t,2))
    run_group(_group, items, handle, prepare)
    kinds={}
    for item in items:kinds[item.request["action"]]=kinds.get(item.request["action"],0)+1
    print(json.dumps({"writer_group":{"items":len(items),"kinds":kinds,"failed":sum(i.error is not None for i in items),
        "total":round(time.monotonic()-t0,2),"reload":spent["reload"],"item_seconds":spent["items"],
        "commits":_TIMING["commits"],"commit":round(_TIMING["commit_s"],2)}}),flush=True)


_writer = GroupWriter(_process_group, max_group=16)


def _handle(request):
    from creative_execution import AppActions
    actions=AppActions("/history",_commit,"/registry","/apps/creative",lambda owner,key:read_claim(owner,key)[1] is not None,app_terminal_verified,_queue_run,
                       unstarted=_unstarted,settle_unstarted=_settle_unstarted,queue_batch=_queue_batch)
    with tempfile.TemporaryDirectory(prefix="renderlab-recovery-") as directory:
        def invoke(payload):
            if payload["action"]!="render_stage":
                _group.stop_deferring()  # anything but queue staging may reach a GPU: save everything first
            batch=payload["action"] in ("batch_run","batch_get","batch_archive_inspect","batch_recover","batch_delete")
            return _batch_action(payload,directory) if batch else _history_action(payload,directory)
        if request["action"] in ("account_purge","account_runs"):
            # A9 account deletion/export worker only: exact envelope, existing safe delete paths.
            from account_purge import check_owner,purge_owner,export_inventory
            if set(request)!={"action","owner"}:raise ValueError("Invalid account action envelope")
            owner=check_owner(request["owner"])
            if request["action"]=="account_runs":return export_inventory("/history",owner)
            return purge_owner("/history",owner,lambda rid:invoke({"action":"delete","owner":owner,"id":rid}),
                lambda key:invoke({"action":"batch_delete","owner":owner,"key":key}))
        if request["action"]=="render_cancel":
            # P4: only batch_cancel sends this, after verifying the stored route and request hash.
            if set(request)!={"action","owner","key"}:raise ValueError("Invalid render cancel envelope")
            from managed_batch import owner_key
            owner_key(request["owner"],request["key"])
            return cancel_render(request["owner"],request["key"])
        if request["action"]=="render_direct_start":
            return _direct_start(request,actions,invoke)
        if request["action"]=="render_fail":
            return _render_fail(request,actions)
        if request["action"]=="render_record":
            # P4 M4: only the dispatcher sends this, after the render call ended. The task must be the
            # one derived from this owner and action key; outputs are verified against R2 checksums.
            from render_stage import check_record_request
            r=check_record_request(request)
            return record_render(r["owner"],r["key"],r["task"],r["outcome"])
        if request["action"].startswith("app_"):return actions.handle(request,invoke)
        if request["action"] in ("run","batch_run"):
            owner,key=request.get("owner"),request.get("key")
            actions.assert_legacy_available(owner,key)
            if request["action"]=="batch_run" and type(request.get("batch_count"))==int and 2<=request["batch_count"]<=4:
                from managed_batch import child_key
                for i in range(request["batch_count"]):actions.assert_legacy_available(owner,child_key(owner,key,i))
        return invoke(request)


# P1: catalog and form checks need only the image's registry and app files (no volume,
# no writer), so they run on their own small, parallel function and never wait for renders.
@app.function(image=image, cpu=0.5, memory=1024, timeout=60, min_containers=0, max_containers=4, scaledown_window=60)
@modal.concurrent(max_inputs=8)
def history_inspect(request: dict):
    if not isinstance(request,dict) or request.get("action") not in ("app_catalog","app_validate"):
        raise ValueError("Unknown inspection action")
    from creative_execution import AppActions
    def no_write():raise RuntimeError("Inspection cannot write")
    return AppActions("/nonexistent-history",no_write,"/registry","/apps/creative").handle(request,None)


def render_orphans(signer=None, queue=None):
    """FMEA F26: temporary render objects (v1/staged/<task>/, v1/renders/<task>/) whose cleanup never ran or
    failed. A task the queue has settled or canceled is already recorded in history, so its objects are
    removed exactly as the recorder would (render_record.cleanup). Objects with no queue row at all cannot be
    proven unused (a prestage may still be running) and are only counted. Never touches history."""
    from render_record import cleanup
    from render_worker import log_event
    from queue_db import render_queue
    queue = queue if queue is not None else render_queue()
    signer = signer or _r2()
    if queue is None:
        return {"configured": False}
    listed = {}  # task -> every object listed under its render/staged prefixes
    for prefix in ("v1/renders/", "v1/staged/"):
        for key, _ in signer.list_keys(prefix):
            part = key[len(prefix):].split("/", 1)[0]
            if len(part) == 32 and all(c in "0123456789abcdef" for c in part):
                listed.setdefault(part, []).append(key)
    tasks = set(listed)

    def read(object_key):
        status, body, _ = signer.request("GET", object_key, timeout=60)
        if status == 404:
            return None
        if status != 200:
            raise RuntimeError(f"Render archive unavailable ({status})")
        return body

    def delete(object_key):
        status, _, _ = signer.request("DELETE", object_key, timeout=60)
        if status not in (200, 204, 404):
            raise RuntimeError(f"Render cleanup failed ({status})")
    report = {"tasks": len(tasks), "cleaned": 0, "active": 0, "unowned": 0, "failed": 0}
    for task in sorted(tasks):
        phase = queue.task_phase(task)
        if phase in ("settled", "canceled"):
            try:
                cleanup(task, read, delete)
                # Objects no manifest names (outputs uploaded by a GPU that crashed before its manifest): the
                # task is settled, so nothing will ever read them; history keeps its own copies.
                for key in listed[task]:
                    delete(key)
                report["cleaned"] += 1
            except Exception as exc:
                report["failed"] += 1
                log_event("orphan_cleanup_failed", task, error=type(exc).__name__)
        elif phase is None:
            report["unowned"] += 1
        else:
            report["active"] += 1
    log_event("render_orphans", None, **report)
    return report


@app.function(image=image, cpu=0.25, memory=256, timeout=900)
def render_orphans_daily():
    return render_orphans()


# ---- FMEA X6: GPU containers nothing is waiting for ----
RENDER_APP = "renderlab-render"
WATCH_PERIOD_SECONDS = 60      # how often it runs (oracle_host.SCHEDULES)
START_BOUND_SECONDS = 120      # longest measured spawn -> acceptance, x2 (G1: 56.7 s); pools without a limit
WATCH_FILE = Path(os.environ.get("RENDERLAB_GPU_WATCH_FILE", "/var/lib/renderlab/gpu-watch.json"))
WARM_FILE = Path(os.environ.get("RENDERLAB_GPU_WARM_FILE", "/var/lib/renderlab/gpu-warm.json"))
_WATCH = {"first": {}, "primed": False, "suspect": set()}


def _modal_cli(*args, timeout=60):
    import subprocess
    import sys
    exe = Path(sys.executable).with_name("modal")
    out = subprocess.run([str(exe), *args], capture_output=True, text=True, timeout=timeout, check=True)
    return out.stdout


def _render_containers():
    """Modal's own list of running containers of the render app (Container ID only: Modal's list has no
    link to inputs or calls, and its times are never compared with this host's clock, FMEA X4)."""
    rows = json.loads(_modal_cli("container", "list", "--json", "--env", "main") or "[]")
    # Modal 1.7 CLI JSON: [{"container_id", "app_id", "app_name", "start_time"}] (checked live 2026-12-12).
    # An unknown shape is an error (reported and alerted), never an empty list that would look healthy.
    if not isinstance(rows, list) or any(not isinstance(r, dict) or not isinstance(r.get("container_id"), str)
                                         or not isinstance(r.get("app_name"), str) for r in rows):
        raise ValueError("Unexpected Modal container list format")
    return sorted(r["container_id"] for r in rows if r["app_name"] == RENDER_APP)


def _watch_pool_stats(queue, read):
    out = {}
    try:
        with queue.transaction() as db:
            pools = [dict(r) for r in db.execute("SELECT * FROM render_pools ORDER BY id").fetchall()]
    except Exception as exc:
        return {"error": type(exc).__name__}
    for pool in pools:
        stats = read(pool)
        out[pool["id"]] = {"modal": stats, "reading": pool_stats_reading(stats)}
    return out


def _stop_container_gracefully(container_id):
    """Graceful: the container finishes any input it is running, then exits (Modal docs, `modal container
    stop --graceful`). So a render in progress can never be cut off by this."""
    _modal_cli("container", "stop", "--graceful", "--yes", container_id)


def render_gpu_watch(queue=None, list_containers=_render_containers, stop=_stop_container_gracefully,
                     clock=None, report_file=None, warm_file=None, pool_stats=None):
    """FMEA X6: Modal may start a container after its call was cancelled (G5) and a container whose start
    crashes may keep rebooting after the cancel (G4); a plain cancel does not stop a container (Modal docs).
    Every render container is started by a spawn that follows a committed render_tasks row (admit before
    spawn), so a container is explained only while (a) some task is open, or (b) it is within the pool's
    idle window after the last task activity (Modal stops idle containers itself after keep_warm), and it
    was first seen no later than one start limit after that activity.

    Order matters: Modal's list is read FIRST, then the queue. A container in the list was requested
    before the read, so its task row is already visible to the queue read (no race with a new render).
    Containers already running when this process started are judged only by the idle window.
    A container must look unexplained on two passes in a row (>= one period apart) before it is stopped: the
    fallback queue path warms a GPU before its task row exists (_warm_gpus, for at most one prompt-writing
    time, measured <= 24.3 s), and this also absorbs any other short gap.
    Stops are graceful (never cuts a running render) and only for the render app. Never stops the app."""
    import time as _t
    clock = clock or _t.time
    report_file = report_file or WATCH_FILE
    now = clock()
    report = {"t": now, "containers": 0, "open": None, "stopped": [], "errors": []}
    try:
        if queue is None:
            from queue_db import render_queue
            queue = render_queue()
            if queue is None:
                raise RuntimeError("Render queue not configured")
        containers = list_containers()  # FIRST: see the docstring
        act = queue.gpu_activity()
        warm = _last_warm(warm_file)
        if warm is not None:  # a pre-warmed GPU is expected to be used until its request is ready
            act["last"] = max(t for t in (act["last"], warm + DIRECT_WAIT_SECONDS) if t is not None)
    except Exception as exc:
        report["errors"].append(type(exc).__name__)
        _write_watch(report_file, report)
        log_event_safe("gpu_watch_failed", None, error=type(exc).__name__)
        return report
    first = _WATCH["first"]
    for cid in containers:
        first.setdefault(cid, None if not _WATCH["primed"] else now)  # None: running before we started
    for cid in list(first):
        if cid not in containers:
            del first[cid]
    _WATCH["primed"] = True
    report.update(containers=len(containers), open=act["open"], last=act["last"])
    # Modal audit R4: Modal's own counts per pool next to ours (diagnostics only; the stop rule is unchanged).
    report["pools"] = _watch_pool_stats(queue, pool_stats or _pool_stats)
    suspects, _WATCH["suspect"] = _WATCH["suspect"], set()
    if act["open"] == 0:
        start = act["start"] or START_BOUND_SECONDS
        last = act["last"]
        for cid in containers:
            idle_over = last is None or now > last + act["keep_warm"] + start + WATCH_PERIOD_SECONDS
            late = first[cid] is not None and (last is None or first[cid] > last + start + WATCH_PERIOD_SECONDS)
            if not (idle_over or late):
                continue
            if cid not in suspects:  # first sighting: judge again next pass
                _WATCH["suspect"].add(cid)
                continue
            reason = "started_after_last_render" if late else "past_idle_window"
            try:
                stop(cid)
                report["stopped"].append({"container": cid, "reason": reason})
                log_event_safe("gpu_container_stopped", None, container=cid, reason=reason)
            except Exception as exc:
                report["errors"].append(type(exc).__name__)
                log_event_safe("gpu_container_stop_failed", None, container=cid, error=type(exc).__name__)
    _write_watch(report_file, report)
    return report


def _note_warm(at, path=None):
    """FMEA X6 race: a pre-warmed GPU (fallback path) starts before its task row exists, for up to one
    prompt-writing time. The watchdog counts this moment as activity. Best effort: if it cannot be written the
    warm-up still runs, and the watchdog's two-pass rule still gives it one period."""
    try:
        path = Path(path or WARM_FILE)
        tmp = Path(str(path) + ".tmp")
        tmp.write_text(json.dumps({"t": at}), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        log_event_safe("gpu_warm_note_failed", None, error=type(exc).__name__)


# FMEA duplicate GPU allocation (live G6, 2026-12-12): the fallback path sends a `warm` input while the prompt is
# written, then the dispatcher sends the `render` input. On a 1-slot pool the render input arrived while the warm
# container was still booting with its slot taken by the warm input, so Modal started a SECOND GPU for one render
# (2 containers seen live). Each warm-up is recorded (one file per warm-up, created once, never rewritten: the API
# process writes them, the writer's dispatcher reads them), and the dispatcher holds that pool's renders
# (NotStarted = requeued, never uncertain) until the warm calls have finished booting, for at most the pool's
# start limit; then it starts the render as before (its own start limit and the breaker apply).
WARM_CALLS_DIR = Path(os.environ.get("RENDERLAB_GPU_WARM_DIR", "/var/lib/renderlab/gpu-warm.d"))
WARM_SPAWN_GRACE_SECONDS = 10  # note written before the spawn; its call IDs follow within one spawn call


def _note_warm_calls(pool, at, calls, path=None):
    """Record one warm-up (pool, time, call IDs). Best effort: without it the render may get its own GPU."""
    import uuid
    try:
        d = Path(path or WARM_CALLS_DIR)
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"{pool}.{int(at * 1000)}.{uuid.uuid4().hex[:8]}.json"
        tmp = Path(str(f) + ".tmp")
        tmp.write_text(json.dumps({"pool": pool, "t": at, "calls": list(calls)}), encoding="utf-8")
        os.replace(tmp, f)
        return f
    except OSError as exc:
        log_event_safe("gpu_warm_note_failed", None, error=type(exc).__name__)
        return None


def _warm_holds(pool, limit, now, poll, path=None):
    """True while a recent warm-up of this pool is still booting, so a render spawned now would get its own GPU.
    poll(call_id) -> True when that call has finished (any result or error). A Modal transport error propagates
    (the caller requeues: nothing was started). Warm-ups older than `limit` never hold (start limit = the
    longest a healthy start takes); files older than an hour are removed."""
    d = Path(path or WARM_CALLS_DIR)
    try:
        files = sorted(d.glob("*.json"))
    except OSError:
        return False
    hold = False
    for f in files:
        try:
            note = json.loads(f.read_text(encoding="utf-8"))
            age = now - float(note["t"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if age > 3600:
            try:
                f.unlink()
            except OSError:
                pass
            continue
        if note.get("pool") != pool or age > limit or hold:
            continue
        calls = note.get("calls") or []
        if not calls:
            hold = age <= WARM_SPAWN_GRACE_SECONDS  # spawn still in progress
        elif not all(poll(c) for c in calls):
            hold = True
    return hold


def _publish_gate(queue, row, signer=None, now=None):
    """FMEA F8 (found offline 2026-12-12): a direct task whose GPU spawn failed goes to the queue BEFORE its
    request is published (the writer publishes after the prompt is written and the run recorded). A GPU started
    then finds no request and fails `render_error`. So the dispatcher starts a task only once its request is
    published (R2 is strongly consistent: a 404 is final); before that it is requeued (NotStarted).
    Nobody will publish it when its owning process is gone (owner_boot is another boot, or none: queue tasks are
    published before they are queued) or after DIRECT_OWNED_SECONDS: then it is closed unstarted (interrupted)
    and no GPU is used. A storage error requeues (nothing started)."""
    import time
    from render_queue import NotStarted, DIRECT_OWNED_SECONDS
    from render_worker import staged_key
    row = dict(row)  # a database row inside RenderQueue.dispatch
    try:
        status = (signer or _r2()).request("HEAD", staged_key(row["id"]), timeout=30)[0]
    except Exception as exc:
        raise NotStarted("publish check: " + type(exc).__name__) from None
    if status == 200:
        return
    if status != 404:
        raise NotStarted(f"publish check: HTTP {status}")
    owner = row.get("owner_boot")
    gone = owner is None or owner != BOOT or (now or queue.clock()) - row["created"] > DIRECT_OWNED_SECONDS
    if gone and queue.close_unstarted(row["id"]):
        log_event_safe("queue_task_closed_unpublished", row["id"])
    raise NotStarted("request not published yet")


def _dispatch_spawn(queue, Render):
    """The dispatcher's spawn(row): holds a render while this pool's warm-up still boots (see WARM_CALLS_DIR)."""
    import time
    from render_queue import NotStarted

    def warm_done(call_id):
        try:
            modal.FunctionCall.from_id(call_id).get(timeout=0)
        except TimeoutError as exc:
            return type(exc) is not TimeoutError  # FunctionTimeoutError etc.: the call has ended
        except Exception as exc:
            if _transport_error(exc):
                raise
        return True

    def spawn(row):
        pool = queue.pool(row["pool"])
        _publish_gate(queue, row)
        try:
            if _warm_holds(row["pool"], pool.get("start_limit_seconds") or START_BOUND_SECONDS, time.time(),
                           warm_done):
                raise NotStarted("warm-up still booting")
        except NotStarted:
            raise
        except Exception as exc:  # cannot reach Modal to check: nothing started, try again next pass
            raise NotStarted(type(exc).__name__) from None
        return _pool_worker(Render, pool).render.spawn(row["id"], limit=_render_limit(pool)).object_id

    return spawn


def _last_warm(path=None):
    try:
        value = json.loads(Path(path or WARM_FILE).read_text(encoding="utf-8"))["t"]
        return float(value)
    except (OSError, ValueError, KeyError, TypeError):
        return None


WATCH_KEEP_SECONDS = 86400  # stops stay in the report this long (the alert job's render-event window is also 24 h)


def _write_watch(path, report):
    """Read by the P2 alert job (owner email). Atomic replace; a failure here is only logged.
    FMEA X6 lost signal (live 2026-12-12): the report is rewritten every 60 s and the alert job reads it every
    2 min, so a stop listed in one report only was overwritten before any alert saw it. Stops are therefore
    kept for WATCH_KEEP_SECONDS (each with its time); the alert job sends one email per container id."""
    now = report.get("t") or 0
    fresh = [{**s, "t": now} for s in report.get("stopped") or []]
    try:
        old = json.loads(Path(path).read_text(encoding="utf-8")).get("stopped") or []
    except (OSError, ValueError, AttributeError):
        old = []
    new = {s.get("container") for s in fresh}
    kept = [s for s in old if isinstance(s, dict) and isinstance(s.get("t"), (int, float))
            and now - s["t"] <= WATCH_KEEP_SECONDS and s.get("container") not in new]
    try:
        tmp = Path(str(path) + ".tmp")
        tmp.write_text(json.dumps({**report, "stopped": kept + fresh}), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as exc:
        log_event_safe("gpu_watch_report_failed", None, error=type(exc).__name__)


@app.function(image=image, cpu=0.25, memory=256, timeout=120)
def render_gpu_watch_every():
    return render_gpu_watch()


# P1: daily full rebuild of the library index on the single writer (normal updates happen per change).
@app.function(image=image, cpu=0.25, memory=256, timeout=900, schedule=modal.Cron("10 3 * * *"))
def library_reconcile_daily():
    return history_action.remote({"action":"library_reconcile"})


_media = None


def media_parts():
    """(MediaIndex, R2 signer) for this container."""
    global _media
    if _media is None:
        from psycopg.conninfo import conninfo_to_dict
        from db_ca import normalize_ca_pem
        from library_index import connection_config
        from media_derive import MEDIA_ROLE, MediaIndex
        from r2_signing import Signer
        with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", prefix="renderlab-db-ca-", suffix=".pem",
                                         delete=False) as f:
            f.write(normalize_ca_pem(os.environ["RENDERLAB_MEDIA_DB_CA_PEM"]))
        dsn = os.environ["RENDERLAB_MEDIA_DSN"]
        config = connection_config(dsn, PROJECT_REF, conninfo_to_dict(dsn).get("host", ""), f.name,
                                   MEDIA_ROLE, "renderlab-media-derive")
        env = os.environ
        _media = (MediaIndex(config, MEDIA_ROLE, pool_size=2),
                  Signer(env["R2_ACCOUNT_ID"], env["R2_BUCKET_NAME"], env["R2_ACCESS_KEY_ID"], env["R2_SECRET_ACCESS_KEY"]))
    return _media


# B3: thumbnails/previews in parallel, never on the single writer. No volume, no GPU.
@app.function(image=image, secrets=media_secrets, cpu=1, memory=2048, timeout=600,
              min_containers=0, max_containers=2, scaledown_window=60)  # P4: 2 x pool 2 = 4 DB connections
@modal.concurrent(max_inputs=2)
def media_derive(run_id: str):
    from media_derive import derive
    index, storage = media_parts()
    return derive(run_id, index, storage)


# B3: daily catch-up (missed spawns, not-yet-archived files, backfill) at 03:40 UTC.
@app.function(image=image, secrets=media_secrets, cpu=0.25, memory=512, timeout=1800,
              schedule=modal.Cron("40 3 * * *"))
def media_derive_sweep(limit: int = 500):
    index, _ = media_parts()
    ids = index.missing(limit)
    results = list(media_derive.map(ids, return_exceptions=True))
    failed = sum(isinstance(r, Exception) for r in results)
    return {"runs": len(ids), "made": sum(r.get("made", 0) for r in results if isinstance(r, dict)), "errors": failed}


def batch_canceled(owner,key):
    from managed_batch import owner_key
    marker="batch-cancel/"+owner_key(owner,key)+".json"
    try:
        value=json.loads(b"".join(state.read_file(marker)))
    except FileNotFoundError:
        return False
    if value!={"owner":owner,"key":key}:raise ValueError("Cancellation marker mismatch")
    return True

# Independent, short control-plane call. Writes only the immutable cancellation
# marker through the Volume API, never a run/parent or archive acknowledgment.
@app.function(image=image,cpu=0.25,memory=256,timeout=110,max_containers=1,scaledown_window=5)
def batch_cancel(owner:str,key:str,request_hash:str|None=None):
    import io
    from managed_batch import owner_key
    pid=owner_key(owner,key)
    if request_hash is not None:
        record=json.loads(b"".join(state.read_file("app-actions/"+pid+".json")))
        from creative_execution import verified_cancel_route
        route=verified_cancel_route(record,owner,key,request_hash)
        if route["batchCount"]<=1:
            # P4: a single render still waiting in the render queue can be canceled; anything else cannot.
            queued=history_action.remote({"action":"render_cancel","owner":owner,"key":key})
            if isinstance(queued,dict):
                return queued
            return {"requested":False,"confirmed":False,"reason":"Single-image cancellation not supported"}
    parent=json.loads(b"".join(state.read_file("batches/"+pid+".json")))
    if parent.get("owner")!=owner or parent.get("key")!=key or parent.get("id")!=pid:
        raise ValueError("Batch identity mismatch")
    if request_hash is not None and parent.get("creative")!=route:
        raise ValueError("Creative batch route mismatch")
    if parent["status"]!="running":
        return {"requested":False,"confirmed":False,"reason":"Batch already settled or requires recovery"}
    if not batch_canceled(owner,key):
        try:
            with state.batch_upload() as upload:
                upload.put_file(io.BytesIO(json.dumps({"owner":owner,"key":key},separators=(",",":")).encode()),"batch-cancel/"+pid+".json")
        except FileExistsError:
            if not batch_canceled(owner,key):raise
    if not batch_canceled(owner,key):raise RuntimeError("Cancellation not committed")
    if parent.get("queue"):
        # P4: the marker stops a batch still being staged; children already waiting in the render
        # queue are canceled now; renders that already started finish normally.
        canceled=0
        for child in parent["children"]:
            if child["status"]=="dispatching":
                out=history_action.remote({"action":"render_cancel","owner":owner,"key":child["key"]})
                canceled+=bool(isinstance(out,dict) and out.get("requested"))
        return {"requested":True,"confirmed":False,
                "reason":f"Batch stop committed; {canceled} queued render(s) canceled; started renders will finish"}
    return {"requested":True,"confirmed":False,"reason":"Batch stop committed; already admitted child may settle"}
def _batch_action(request, recovery_directory):
    from managed_batch import BatchStore, run_batch, recover_batch, delete_batch, owner_key
    owner,key=request.get("owner"),request.get("key")
    owner_key(owner,key)
    _reload()
    store=BatchStore(Path("/history/batches"),_commit)
    def invoke(payload):
        return _history_action(payload,recovery_directory)
    def verify(owner,child):
        rid=child["runId"]
        if not re.fullmatch(r"\d{8}-\d{9}-[0-9a-f]{4}",rid):return False
        _reload()
        meta=json.loads((Path("/history/runs")/rid/"meta.json").read_text(encoding="utf-8"))
        if meta.get("id")!=rid or meta.get("owner")!=owner or meta.get("actionHash")!=gateway_key(owner,gateway_key(owner,child["key"])):
            return False
        if child.get("creative")!=meta.get("creative"):return False
        if meta.get("deleted") and not meta.get("outputs") and not meta.get("inputs"):return "deleted"
        if meta.get("status") not in {child["status"],"deleting"} or meta.get("job")!=child["jobId"]:return False
        job=child["jobId"]
        if job and re.fullmatch(r"[0-9a-fA-F-]{36}",job):
            try:ack=json.loads((Path("/history/acks")/(job+".json")).read_text(encoding="utf-8"))
            except FileNotFoundError:ack=None
            if isinstance(ack,dict) and ack.get("source")=="render-queue":
                # P4 queue child: its recorder ack must name the task derived from this child key.
                return ack.get("run_id")==rid and app_terminal_verified(owner,child["key"],{**meta,"status":child["status"]})
        name,claim=read_claim(owner,child["key"])
        if not job:return child["status"] in {"failed","canceled"} and (not claim or claim.get("phase")=="refused")
        if not re.fullmatch(r"[0-9a-fA-F-]{36}",job) or not claim or claim.get("phase")!="accepted" or claim.get("job_id")!=job:return False
        ack=json.loads((Path("/history/acks")/(job+".json")).read_text(encoding="utf-8"))
        if ack.get("run_id")!=rid or ack.get("job_id")!=job or ack.get("claim")!=name or ack.get("epoch")!=claim.get("scratch_epoch") or ack.get("status")!=child["status"]:return False
        fields=("file","type","name","node","size_bytes","sha256")
        def manifest(outputs):return [{k:o.get(k) for k in fields} for o in outputs]
        return manifest(ack.get("outputs",[]))==manifest(meta.get("outputs",[]))
    def prepare(payload):
        return invoke({**payload,"action":"batch_prepare","owner":owner,"key":key})
    def remove_shared(parent_id,owner):
        if invoke({"action":"batch_shared_delete","owner":owner,"batch_parent":parent_id}) is not True:raise RuntimeError("Shared archive deletion unconfirmed")
    if request["action"]=="batch_run":return run_batch(request,Path("/registry"),store,invoke,prepare,batch_canceled)
    if request["action"]=="batch_get":return store.get(owner,key)
    if request["action"]=="batch_archive_inspect":
        parent=store.get(owner,key)
        if not parent:raise ValueError("Unknown batch")
        return invoke({"action":"batch_shared_inspect","owner":owner,"batch_parent":parent["id"],"runs":[c["runId"] for c in parent["children"] if c["runId"]]})
    if request["action"]=="batch_recover":return recover_batch(owner,key,store,invoke)
    if request["action"]=="batch_delete":return delete_batch(owner,key,store,invoke,verify,remove_shared)
    raise ValueError("Unknown batch action")  # never fall through to deletion

def _history_action(request, recovery_directory):
    if not isinstance(request, dict) or request.get("action") not in {"run","recover","list","get","file","delete","batch_prepare","batch_shared_delete","batch_shared_inspect","render_stage"}:
        raise ValueError("Unknown history action")
    request = dict(request)
    for field in ("job_id","interrupted_job","canceled_job","committed_job","recovery_blocked","unstarted"):
        request.pop(field,None)
    owner = request.get("owner")
    if not isinstance(owner,str) or not owner.strip() or len(owner)>200:
        raise ValueError("Trusted owner required")
    if request["action"] == "recover":
        key = request.get("key")
        if not isinstance(key,str) or not 1<=len(key)<=200:
            raise ValueError("Stable action key required")
        request["job_id"] = accepted_job(owner,key)
        request["interrupted_job"] = interrupted_job(owner,key)
        if request["job_id"] and not request["interrupted_job"]:
            try:
                request["committed_job"]=committed_recovery(owner,key,recovery_directory)
            except (OSError,ValueError,TypeError,KeyError,AttributeError):
                # Existing evidence is inconsistent or unavailable: preserve the
                # run, do not substitute a guessed file or start another render.
                request["recovery_blocked"]=True
    _reload()
    env = {**os.environ,"RENDERLAB_GPU_URL":NO_DIRECT_GPU,"RENDERLAB_PREP_URL":_prep_url(),
        "RENDERLAB_HISTORY_DIR":"/history/runs"}
    # The small stdin/stdout checkpoint protocol keeps commit-before-submit and
    # commit-before-success explicit, rather than relying on a periodic flush.
    result = run_history_child(request, env, _commit, _library_before_commit, _after_commit)
    acknowledge_archive(request,result)
    return result


def _library_before_commit(row):
    if row:
        outbox_add(row["id"])


def _library_after_commit(row):
    if not row:
        return
    try:
        library_writer().apply([row])
        (OUTBOX/row["id"]).unlink(missing_ok=True)  # committed with the next checkpoint or drain
        if row.get("status")=="succeeded":
            media_derive.spawn(row["id"])  # B3: thumbnails off the writer; idempotent
    except Exception as exc:
        print("library index update deferred: "+type(exc).__name__)


def write_ack(job, ack, directory=Path("/history/acks"), commit=None):
    """Atomic, durable archive acknowledgment file (same format path as acknowledge_archive)."""
    directory.mkdir(parents=True,exist_ok=True)
    path = directory/(job+".json")
    tmp = directory/(job+"."+uuid.uuid4().hex+".tmp")
    try:
        with tmp.open("w",encoding="utf-8") as f:
            json.dump(ack,f,separators=(",",":"))
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
        (commit or _commit)()
    finally:
        tmp.unlink(missing_ok=True)


def _r2():
    from r2_signing import Signer
    e = os.environ
    return Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_ACCESS_KEY_ID"], e["R2_SECRET_ACCESS_KEY"])


def _queue_run(owner, key, payload, route, invoke, staged=None, direct=False):
    """P4 M4: stage one app run and queue it (render_stage.queue_run). False: use the existing path."""
    from queue_db import render_queue
    from render_stage import queue_run
    queue = render_queue()
    if queue is None:
        return False
    signer = _r2()

    def put(object_key, data, ctype):
        from render_worker import StorageError  # FMEA F12: named as storage, not a generic error
        try:
            status, _, _ = signer.request("PUT", object_key, data, ctype, timeout=120)
        except OSError as exc:
            raise StorageError(f"Staging write failed ({type(exc).__name__})") from exc
        if status != 200:
            raise StorageError(f"Staging write failed ({status})")
    return queue_run(owner, key, payload, route, invoke, queue, put, staged, settle_failed=_settle_failed(owner, key),
                     defer=_group.after, direct=direct)


def _direct_start(request, actions, invoke):
    """Direct path, in the writer: record the reserved single run (inputs archived, status "starting") and,
    once that is durable, publish its request to the GPU already waiting for it (direct=True) or queue it
    for the dispatcher (direct=False: pool was busy). Repeatable: an existing run is returned unchanged."""
    from creative_routing import resolve
    from managed_batch import digest
    if not isinstance(request, dict) or set(request) != {"action", "owner", "key", "request", "staged", "direct"}:
        raise ValueError("Invalid direct start envelope")
    owner, key, staged, direct = request["owner"], request["key"], request["staged"], request["direct"]
    record = actions.record(owner, key)
    if record is None or record["route"]["requestHash"] != digest(request["request"]):
        raise ValueError("Direct start needs this action's reservation")
    count = record["route"]["batchCount"]
    if not ((count == 1 and type(direct) is bool) or (count > 1 and isinstance(direct, list) and len(direct) == count
                                                       and all(type(d) is bool for d in direct))):
        raise ValueError("Invalid direct start envelope")
    if staged is not None and not (isinstance(staged, dict) and set(staged) == {"prepared", "inputs"}
                                   and isinstance(staged["prepared"], dict) and isinstance(staged["inputs"], list)):
        raise ValueError("Invalid staged render")
    if staged is not None and count > 1 and staged["inputs"] != []:
        raise ValueError("Invalid staged batch")
    if (actions._run(owner, key) if count == 1 else actions._batch(owner, key)) is None:
        resolved = resolve(request["request"], app_root=Path("/apps/creative"), registry=Path("/registry"))
        route = record["route"]
        payload = {**resolved["modelRequest"], "creative": route}
        started = (_queue_run(owner, key, payload, route, invoke, staged, direct=direct) if count == 1 else
                   _queue_batch(owner, key, payload, route, invoke, staged, direct=direct))
        if not started:
            raise RuntimeError("Render pool unavailable for a direct run")
        if count > 1 and isinstance(started, dict) and any(c.get("status") == "skipped" for c in started["children"]):
            # FMEA F11b: the batch ended before its children were published (e.g. its preparation failed).
            # Raise so the direct path stops the waiting GPU and closes the unpublished tasks now, instead
            # of the GPU idling DIRECT_WAIT and the recorder retrying tasks that have no run.
            raise RuntimeError("Batch ended before its renders were published")
    return actions._result(record)


def _render_fail(request, actions):
    """FMEA F7-F12: the direct path failed before its GPU had the request. Settle what exists as failed with
    the observed reason: a reservation with no run yet is marked failed; a run whose request was never
    published (R2 404, strongly consistent) is settled interrupted with the reason. A published request is
    left alone (its GPU renders it and the recorder decides). Repeatable; never starts or re-runs anything."""
    from managed_batch import child_key
    from render_stage import task_for
    from render_worker import read_failure, staged_key
    if not isinstance(request, dict) or set(request) != {"action", "owner", "key", "failure"}:
        raise ValueError("Invalid render fail envelope")
    owner, key = request["owner"], request["key"]
    note = read_failure(json.dumps(request["failure"]))
    if note is None:
        raise ValueError("Invalid failure note")
    record = actions.record(owner, key)
    if record is None:
        raise ValueError("Render fail needs this action's reservation")
    count = record["route"]["batchCount"]
    if (actions._run(owner, key) if count == 1 else actions._batch(owner, key)) is None:
        actions.fail_reserved(owner, key, note)
        return actions._result(actions.record(owner, key))
    signer = _r2()
    for k in ([key] if count == 1 else [child_key(owner, key, i) for i in range(count)]):
        task = task_for(owner, k)
        if signer.request("HEAD", staged_key(task), timeout=30)[0] != 404:
            continue  # published (or unknown): never cut a render off
        signer.request("PUT", staged_key(task, "abort"), b"{}", "application/json", timeout=60)
        try:
            _settle_failed(owner, key)(task, note)
        except Exception as exc:  # e.g. no run for this child yet; the job shows the rest as not confirmed
            print(json.dumps({"event": "render_fail_child_skipped", "task": task, "error": type(exc).__name__}),
                  flush=True)
    return actions._result(record)


def _settle_failed(owner, key):
    def settle_failed(task, failure=None):
        # Trusted recorder path (invoke strips trusted fields by design). Settles without any GPU contact.
        from render_record import child_request
        env = {**os.environ, "RENDERLAB_GPU_URL": NO_DIRECT_GPU,
               "RENDERLAB_PREP_URL": "https://render-pools.invalid", "RENDERLAB_HISTORY_DIR": "/history/runs"}
        result = run_history_child(child_request(owner, key, task, "interrupted", failure=failure), env, _commit,
                                   _library_before_commit, _after_commit)
        _settle_batch_child(owner, key, result)
    return settle_failed


def _queue_batch(owner, key, payload, route, invoke, staged=None, direct=None):
    """P4: a creative batch on the render queue (managed_batch.queue_batch). False: use the existing path."""
    from managed_batch import BatchStore, queue_batch
    from queue_db import render_queue
    from render_stage import queue_run
    queue = render_queue()
    pool = route.get("modelId")
    if queue is None or not isinstance(pool, str):
        return False
    try:
        if not queue.has_pool(pool):
            return False
    except Exception as exc:  # nothing recorded yet: the existing path is safe
        _log("queue_unavailable_batch_path", exc, owner, key)
        return False
    signer = _r2()

    def put(object_key, data, ctype):
        from render_worker import StorageError  # FMEA F12: named as storage, not a generic error
        try:
            status, _, _ = signer.request("PUT", object_key, data, ctype, timeout=120)
        except OSError as exc:
            raise StorageError(f"Staging write failed ({type(exc).__name__})") from exc
        if status != 200:
            raise StorageError(f"Staging write failed ({status})")

    from managed_batch import child_key
    index = {child_key(owner, key, i): i for i in range(route["batchCount"])}

    def stage_child(child):
        ckey = child["key"]
        if not queue_run(owner, ckey, child, {"modelId": pool, "batchCount": 1}, invoke, queue, put, None,
                         settle_failed=_settle_failed(owner, ckey), defer=_group.after,
                         direct=bool(direct and direct[index[ckey]])):
            raise RuntimeError("Render pool unavailable for batch child")

    def prepare(p):  # CPU preparation only (no GPU); straight to the history child, like run_batch
        if staged is not None:  # done by the waiter, outside the writer; still checked by queue_batch
            return staged["prepared"]
        return _history_action({**p, "action": "batch_prepare", "owner": owner, "key": key}, None)
    parent = queue_batch({**payload, "owner": owner, "key": key}, Path("/registry"),
                         BatchStore(Path("/history/batches"), _commit), stage_child, prepare, batch_canceled)
    return parent if isinstance(parent, dict) else True


def _settle_batch_child(owner, key, result):
    """P4: a recorded queue-batch child updates its parent in the same writer turn (best effort: a parent
    left behind is brought up to date by app_recover from the same history)."""
    if not isinstance(result, dict) or not result.get("sharedBatch"):
        return
    from managed_batch import BatchStore, settle_child
    try:
        settle_child(BatchStore(Path("/history/batches"), _commit), owner, result["sharedBatch"], key, result)
    except Exception as exc:
        _log("batch_parent_update_deferred", exc, owner, key)


def _prestage(owner, key, app_request, direct=False):
    """Runs in the render waiter (no history volume): prepare + stage inputs in parallel with other users."""
    from creative_routing import resolve
    from queue_db import render_queue
    from render_stage import prestage
    queue = render_queue()
    if queue is None:
        return None
    resolved = resolve(app_request, app_root=Path("/apps/creative"), registry=Path("/registry"))
    from creative_execution import ROUTE_FIELDS
    from managed_batch import digest
    full_route = {k: resolved[k] for k in ROUTE_FIELDS}
    full_route["requestHash"] = digest(app_request)
    from managed_batch import child_key
    first_key = child_key(owner, key, 0) if full_route["batchCount"] > 1 else key
    if not direct and isinstance(full_route.get("modelId"), str) and queue.has_pool(full_route["modelId"]) \
            and queue.task_state(owner, first_key) is None:  # a repeat of a queued/finished action never warms
        _warm_gpus(queue, full_route["modelId"], full_route["batchCount"])
    if full_route["batchCount"] > 1:
        from render_stage import prestage_batch
        prep_url = _prep_url()

        def run_batch_prepare(request):
            def no_write():
                raise RuntimeError("Preparation cannot write history")
            with tempfile.TemporaryDirectory(prefix="renderlab-prepare-") as scratch:
                env = {**os.environ, "RENDERLAB_GPU_URL": NO_DIRECT_GPU,
                       "RENDERLAB_PREP_URL": prep_url, "RENDERLAB_HISTORY_DIR": scratch}
                return run_history_child(request, env, no_write)
        return prestage_batch(owner, key, full_route, resolved["modelRequest"], queue, run_batch_prepare, Path("/registry"),
                              direct=direct)
    signer = _r2()
    prep_url = _prep_url()

    def put(object_key, data, ctype):
        from render_worker import StorageError  # FMEA F12: named as storage, not a generic error
        try:
            status, _, _ = signer.request("PUT", object_key, data, ctype, timeout=120)
        except OSError as exc:
            raise StorageError(f"Staging write failed ({type(exc).__name__})") from exc
        if status != 200:
            raise StorageError(f"Staging write failed ({status})")

    def head(object_key):
        return signer.request("HEAD", object_key, timeout=30)[0]

    def run_prepare(request):
        def no_write():
            raise RuntimeError("Preparation cannot write history")
        with tempfile.TemporaryDirectory(prefix="renderlab-prepare-") as scratch:
            env = {**os.environ, "RENDERLAB_GPU_URL": NO_DIRECT_GPU,
                   "RENDERLAB_PREP_URL": prep_url, "RENDERLAB_HISTORY_DIR": scratch}
            return run_history_child(request, env, no_write)
    return prestage(owner, key, full_route, resolved["modelRequest"], queue, run_prepare, put, head, direct=direct)


def _unstarted(owner, key, run):
    """P4: proof that a job-less run never reached a GPU (gateway claim + render queue + age)."""
    import time
    from creative_execution import unstarted_evidence
    _, claim = read_claim(owner, key)
    phase = None
    from queue_db import render_queue
    queue = render_queue()
    if queue is not None:
        row = queue.task_state(owner, key)
        phase = row["phase"] if row else None
    return unstarted_evidence(run, claim, phase, time.time())


def _settle_unstarted(owner, key):
    # Trusted path only (callers' "unstarted" is stripped). No GPU contact.
    env = {**os.environ, "RENDERLAB_GPU_URL": NO_DIRECT_GPU,
           "RENDERLAB_PREP_URL": "https://render-pools.invalid", "RENDERLAB_HISTORY_DIR": "/history/runs"}
    return run_history_child({"action": "recover", "owner": owner, "key": key, "unstarted": True}, env, _commit,
                             _library_before_commit, _after_commit)


def cancel_render(owner, key):
    """P4: cancel a single render that is still waiting in the render queue. A render that already
    left the queue is never stopped (it finishes normally). None: this action is not a queued render.
    Repeatable: if the queue row is canceled but history was not recorded yet, this records it."""
    from queue_db import render_queue
    from render_stage import cancel_queued_render
    queue = render_queue()
    if queue is None:
        return None
    return cancel_queued_render(owner, key, queue, lambda task: record_render(owner, key, task, "canceled"))


@app.function(image=image, cpu=0.25, memory=512, timeout=120, secrets=secrets, max_containers=4)
def render_cleanup(task: str):
    """P4: remove a recorded render's temporary R2 objects (staged inputs, render outputs) off the history
    writer. Spawned only after the run's ack is durable. Best effort and repeatable; R2 only, no history."""
    from r2_signing import Signer
    from render_record import cleanup
    from render_worker import check_task
    check_task(task)
    e = os.environ
    signer = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_ACCESS_KEY_ID"], e["R2_SECRET_ACCESS_KEY"])

    def read(object_key):
        status, body, _ = signer.request("GET", object_key, timeout=60)
        if status == 404:
            return None
        if status != 200:
            raise RuntimeError(f"Render archive unavailable ({status})")
        return body

    def delete(object_key):
        status, _, _ = signer.request("DELETE", object_key, timeout=60)
        if status not in (200, 204, 404):
            raise RuntimeError(f"Render cleanup failed ({status})")
    import time
    t = time.monotonic()
    n = cleanup(task, read, delete)
    print(json.dumps({"render_cleanup_seconds": round(time.monotonic() - t, 2), "objects": n}), flush=True)
    return n


def _cleanup_handoff(task):
    import time
    t = time.monotonic()
    render_cleanup.spawn(task)
    print(json.dumps({"render_cleanup_handoff_seconds": round(time.monotonic() - t, 2)}), flush=True)


def record_render(owner, key, task, outcome):
    """P4 recorder step on the single history writer. Reached only through history_action
    "render_record" (task checked against owner and key). No GPU contact."""
    from r2_signing import Signer
    from render_record import record
    e = os.environ
    signer = Signer(e["R2_ACCOUNT_ID"], e["R2_BUCKET_NAME"], e["R2_ACCESS_KEY_ID"], e["R2_SECRET_ACCESS_KEY"])

    import time
    spent = {"r2_read": 0.0, "history_child": 0.0}
    started = time.monotonic()

    def read(object_key):
        t = time.monotonic()
        try:
            return _read(object_key)
        finally:
            spent["r2_read"] += time.monotonic() - t

    def child(request):
        t = time.monotonic()
        try:
            return run_history_child(request, env, _commit, _library_before_commit, _after_commit)
        finally:
            spent["history_child"] += time.monotonic() - t

    def _read(object_key):
        status, body, _ = signer.request("GET", object_key, timeout=60)
        if status == 404:
            return None
        if status != 200:
            raise RuntimeError(f"Render archive unavailable ({status})")
        return body

    _reload()
    # The recorder never contacts a GPU: the writer only needs syntactically valid origins.
    env = {**e, "RENDERLAB_GPU_URL": NO_DIRECT_GPU, "RENDERLAB_PREP_URL": "https://render-pools.invalid",
           "RENDERLAB_HISTORY_DIR": "/history/runs"}
    with tempfile.TemporaryDirectory(prefix="renderlab-record-") as scratch:
        def delete(object_key):
            status, _, _ = signer.request("DELETE", object_key, timeout=60)
            if status not in (200, 204, 404):
                raise RuntimeError(f"Render cleanup failed ({status})")
        try:
            result = record(owner, key, task, outcome, read, child, write_ack, scratch,
                            recorded=lambda job: (Path("/history/acks") / (job + ".json")).is_file(),
                            delete_object=delete, defer=_group.after, cleanup_later=_cleanup_handoff)
            _settle_batch_child(owner, key, result)
            return result
        finally:
            print(json.dumps({"render_record_seconds": {**{k: round(v, 2) for k, v in spent.items()},
                                                        "total": round(time.monotonic() - started, 2)}}), flush=True)


@app.function(image=image,cpu=0.25,memory=512,timeout=60,scaledown_window=5)
def history_security_versions():
    import importlib.metadata as metadata
    import sys
    return {"python":sys.version.split()[0],"Pillow":metadata.version("Pillow"),
            "aiohttp":next((d.version for d in metadata.distributions() if d.metadata["Name"].lower()=="aiohttp"),None)}


# ---- P4 M4: render queue waiter and dispatcher (no volume: they never write history themselves) ----
TERMINAL_APP = {"succeeded", "failed", "canceled", "deleted", "deleting", "partial"}


@app.function(image=image, cpu=1, memory=4096, timeout=8*3600, min_containers=1, max_containers=6,
    scaledown_window=300, secrets=secrets[:3]+queue_secrets)
@modal.concurrent(max_inputs=40)
def render_wait(request: dict):
    """The API spawns this instead of history_action for a canary owner's single app run, and polls it
    exactly like before: it returns the same app_get shape once the run is recorded. It holds no state:
    if it is lost, the run still finishes and app_get/app_recover read the same history."""
    import time
    from queue_db import render_queue
    if not isinstance(request, dict) or request.get("action") != "app_run" or set(request) != {"action", "owner", "key", "request"}:
        raise ValueError("Invalid render wait envelope")
    _check_request(request["request"], request["owner"], request["key"])  # FMEA F0: before anything is reserved, prepared or started
    direct = _render_direct(request)
    if direct is not None:
        return direct
    staged = None
    t0 = time.monotonic()
    try:  # parallel part: preparation + input upload, off the single writer
        staged = _prestage(request["owner"], request["key"], request["request"])
    except Exception as exc:  # the writer stages instead; nothing was recorded or queued here
        _log("prestage_skipped", exc, request["owner"], request["key"])
    t1 = time.monotonic()
    first = history_action.remote({**request, "action": "app_run_queued", **({"staged": staged} if staged else {})})
    print(json.dumps({"render_wait_seconds": {"prestage": round(t1 - t0, 2), "writer": round(time.monotonic() - t1, 2),
                      "prestaged": staged is not None}}), flush=True)
    if not isinstance(first, dict) or first.get("status") in TERMINAL_APP:
        return first
    queue = render_queue()
    owner, key = request["owner"], request["key"]
    try:
        render_dispatch.spawn()  # start now instead of waiting for the minute schedule
    except Exception as exc:
        _log("dispatch_kick_deferred", exc, owner, key)
    count = (first.get("route") or {}).get("batchCount")
    if type(count) is int and count > 1:
        return _wait_batch(owner, key, count, queue)
    return _follow_single(owner, key, queue)


def _check_request(app_request, owner=None, key=None, app_root=Path("/apps/creative"), registry=Path("/registry")):
    """FMEA F0: the API rejects invalid requests at submit with the same validator; this is the writer's
    own check at its trust boundary (a stale API, or an app that changed in between). The catalog is built
    first, so a broken checked-in manifest stays a server error and is never reported as the user's fault.
    Cached (creative_apps.catalog): ~10 ms on Oracle."""
    from creative_apps import catalog
    from creative_routing import resolve
    from render_worker import RequestRejected
    catalog(app_root, registry)
    try:
        resolve(app_request, app_root=app_root, registry=registry)
    except ValueError as exc:
        _log("request_rejected", exc, owner, key)
        raise RequestRejected(str(exc)) from None


DIRECT_WAIT_SECONDS = 300  # the GPU waits this long for the request (prompt + record), then stops unused


def _render_direct(request):
    """Owner direction 2026-12-11: input -> GPU -> output. One function drives the whole run (one image, or
    a batch on ONE GPU, images one after another, each delivered as soon as it is done):

      reserve (writer, before any preparation) -> claim GPU slots and start the GPUs now -> write the prompt
      while they start -> writer records the run(s) and, once durable, publishes each request -> the
      waiting GPUs render -> each image is recorded as soon as its GPU returns -> return.
      No dispatcher hop, no polling for GPU results, no second recorder.

    None (before anything was reserved): use the existing path. After the reservation it never falls back:
    it returns the run's view or raises (the API then shows "needs recovery"; nothing is ever re-run).
    Images that find no free GPU slot go to the queue and the dispatcher, exactly as before."""
    import time
    from concurrent.futures import ThreadPoolExecutor
    from creative_execution import ROUTE_FIELDS
    from creative_routing import resolve
    from managed_batch import child_key
    from queue_db import render_queue
    from render_record import job_id
    from render_stage import task_for
    from render_worker import staged_key, log_event, classify
    owner, key, app_request = request["owner"], request["key"], request["request"]
    try:
        queue = render_queue()
        if queue is None:
            return None
        resolved = resolve(app_request, app_root=Path("/apps/creative"), registry=Path("/registry"))
        route = {k: resolved[k] for k in ROUTE_FIELDS}
        pool, count = route.get("modelId"), route["batchCount"]
        keys = [key] if count == 1 else [child_key(owner, key, i) for i in range(count)]
        if not isinstance(pool, str) or not queue.has_pool(pool) or any(queue.task_state(owner, k) is not None
                                                                           for k in keys):
            return None
        # FMEA X6 crash-loop breaker: a paused pool starts no GPU. A NEW action fails at once (below, outside
        # this try); a repeat of an existing action still gets its own result.
        breaker = queue.breaker(pool)
        if breaker == "half_open":  # the single trial start is the dispatcher's (one at a time, no warm-up)
            return None
        paused = breaker == "open" and history_action.remote(
            {"action": "app_get", "owner": owner, "key": key}) is None
        if not paused:
            t0 = time.monotonic()
            reserving = True
            reserved = history_action.remote({"action": "app_reserve", "owner": owner, "key": key,
                                              "request": app_request})
    except Exception as exc:  # nothing reserved by us: the existing path decides
        _log("direct_path_skipped", exc, owner, key)
        return _reserve_failed(owner, key, exc) if "reserving" in locals() else None
    if paused:
        from render_worker import GpuPaused
        log_event("gpu_pool_paused_refused", None, pool=pool)
        raise GpuPaused("GPU start paused for this model")
    if not isinstance(reserved, dict) or reserved.get("new") is not True:
        return None  # an existing action: the existing path returns or follows it, never re-runs it
    reserved_s = time.monotonic() - t0
    tasks = [task_for(owner, k) for k in keys]
    calls = [None] * count
    signer = _r2()
    group = task_for(owner, key)  # one GPU slot for the whole batch
    step = {"stage": "starting"}  # the step in progress: a failure names it (FMEA X2)

    def abort(task):
        return signer.request("PUT", staged_key(task, "abort"), b"{}", "application/json", timeout=60)[0] == 200

    def claim():  # runs alongside prompt writing; nothing can render before the writer publishes a request
        admitted = []
        for i, (k, task) in enumerate(zip(keys, tasks)):
            mode = queue.admit_direct(task_id=task, job_id=job_id(task), owner=owner, action_key=k, pool=pool,
                                      input_ref=task, group=group, owner_boot=BOOT)
            if mode == "exists":
                raise RuntimeError("Task exists for a new reservation")
            if mode == "direct":
                admitted.append(i)
        if not admitted:
            return time.monotonic()
        try:
            Render = modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
            settings = queue.pool(pool)
            call = (_pool_worker(Render, settings).direct_batch
                    .spawn([tasks[i] for i in admitted], limit=_render_limit(settings)).object_id)
            for i in admitted:
                calls[i] = call
                if not queue.direct_started(tasks[i], call):
                    raise RuntimeError("Direct task claim lost")
        except Exception as exc:
            # Not published yet, so no GPU can render them: stop the waiting call, then let the dispatcher run them.
            log_event("direct_gpu_deferred", group, error=type(exc).__name__)
            for i in admitted:
                if not abort(tasks[i]):
                    raise RuntimeError("Direct GPU start unconfirmed")
                _cancel_call(calls[i], _slots(queue, pool))
                queue.direct_to_queue(tasks[i], tasks[i])
                calls[i] = None
        return time.monotonic()

    staged = None
    try:
        with ThreadPoolExecutor(max_workers=1) as claimer:
            claimed = claimer.submit(claim)
            step["stage"] = "prompt"
            try:  # prompt writing while the GPUs start
                staged = _prestage(owner, key, app_request, direct=True)
            except Exception as exc:
                if _definite(exc):  # the prompt server or storage said why: fail now, never write it twice
                    raise
                log_event("direct_prestage_skipped", group, error=type(exc).__name__)  # the writer prepares
            t2 = time.monotonic()
            step["stage"] = "starting"
            t1 = claimed.result()  # a claim failure stops here, before anything is published
        direct = [c is not None for c in calls]
        step["stage"] = "saving"
        history_action.remote({"action": "render_direct_start", "owner": owner, "key": key, "request": app_request,
                               "staged": staged, "direct": direct[0] if count == 1 else direct})
    except Exception as exc:
        # FMEA F7-F12: settle with the step's own reason. Only images whose request was never published are
        # stopped and failed (no GPU can render them); a published one renders and is delivered as usual.
        note = classify(exc, step["stage"])
        log_event("direct_failed_before_gpu", group, stage=step["stage"], code=note["error"],
                  error=type(exc).__name__)
        direct = [False] * count
        for task in tasks:
            _diagnose(queue, task, {**note, "stage": step["stage"]})
        for i, task in enumerate(tasks):
            published = _published_state(signer, task)
            if published is True and calls[i] is not None:
                direct[i] = True  # its GPU has the request: follow it below
                continue
            if published is None:  # cannot tell (storage down): leave it to the dispatcher, never cut it off
                _release(queue, task)
                continue
            try:
                abort(task)
            except Exception as abort_exc:  # the GPU stops at its own wait limit (DIRECT_WAIT 300 s)
                log_event("abort_write_failed", task, error=type(abort_exc).__name__)
            _cancel_call(calls[i], _slots(queue, pool))
            _close_unstarted(queue, task)
        failed = history_action.remote({"action": "render_fail", "owner": owner, "key": key, "failure": note})
        if not any(direct):
            return failed
        t1 = t2 = time.monotonic()
    t3 = time.monotonic()
    if not all(direct):
        try:
            render_dispatch.spawn()  # images without a free slot: the queue takes them now
        except Exception as exc:  # the minute schedule starts them instead
            log_event("dispatch_kick_deferred", group, error=type(exc).__name__)
    limit = (queue.pool(pool) or {}).get("start_limit_seconds")
    slots = _slots(queue, pool)

    def finish(i):
        task, k = tasks[i], keys[i]
        try:
            result, cause = _deliver(signer, queue, task, calls[i], DIRECT_WAIT_SECONDS + 1900, start_limit=limit,
                                     slots=slots)
            gpu_s = time.monotonic() - t3
            status = result.get("status") if isinstance(result, dict) else None
            outcome = status if status in ("succeeded", "failed", "interrupted") else "lost"
            if status == "not_started":
                # FMEA F13: the GPU was ready but the request never reached it. Say so; never "GPU stopped".
                cause = cause or "not_published"
                outcome = "interrupted"
            from render_worker import FAILURE_CODES
            if cause is None and status == "failed" and result.get("error") in FAILURE_CODES:
                cause = result["error"]  # G7: a GPU that cannot write to storage reports its reason only here
            if cause is not None:
                _note_failure(signer, task, cause, queue)
            if outcome == "succeeded":
                queue.mark_rendered(task, json.dumps(result, separators=(",", ":")))
            for attempt in range(3):
                try:
                    run = history_action.remote({"action": "render_record", "owner": owner, "key": k, "task": task,
                                                 "outcome": outcome})
                    queue.settle(task, _record_outcome(run, outcome))
                    queue.set_stage(task, "recorded")
                    return {"gpu": round(gpu_s, 2), "recorded": round(time.monotonic() - t3, 2), "outcome": outcome}
                except Exception as exc:
                    log_event("direct_record_retry", task, attempt=attempt, error=type(exc).__name__)
                    time.sleep(1 + attempt)
        except Exception as exc:
            log_event("direct_finish_failed", task, error=type(exc).__name__)
        # FMEA F24: hand the task to the dispatcher now (it records from R2 evidence), not after 45 minutes.
        _release(queue, task)
        return {"released": True}

    with ThreadPoolExecutor(max_workers=count) as pool_exec:
        done = list(pool_exec.map(finish, [i for i in range(count) if direct[i]]))
    t4 = time.monotonic()
    released = any(d.get("released") for d in done)
    view = _wait_batch(owner, key, count, queue) if count > 1 else (
        _follow_single(owner, key, queue) if not direct[0] or released else
        history_action.remote({"action": "app_get", "owner": owner, "key": key}))
    print(json.dumps({"render_direct_seconds": {"images": count, "direct": sum(direct), "reserve": round(reserved_s, 2),
                      "gpu_start": round(t1 - t0 - reserved_s, 2), "prompt": round(t2 - t0 - reserved_s, 2),
                      "record_start": round(t3 - t2, 2), "per_image": done, "all_recorded": round(t4 - t0, 2),
                      "total": round(time.monotonic() - t0, 2)}}), flush=True)
    return view


def _published_state(signer, task):
    """True/False: is this task's request published (R2 strongly consistent: a 404 is final)? None: unknown."""
    from render_worker import staged_key
    try:
        status = signer.request("HEAD", staged_key(task), timeout=30)[0]
    except Exception:
        return None
    return True if status == 200 else False if status == 404 else None


def _release(queue, task):
    try:
        queue.release_direct(task)
    except Exception as exc:  # the dispatcher still takes it after DIRECT_OWNED_SECONDS (backstop)
        print(json.dumps({"event": "direct_release_failed", "task": task, "error": type(exc).__name__}), flush=True)


def _close_unstarted(queue, task):
    """A task whose request was never published and whose GPU call was stopped: free its slot now."""
    try:
        queue.close_unstarted(task)
    except Exception as exc:  # the dispatcher records it later from R2 evidence
        print(json.dumps({"event": "close_unstarted_failed", "task": task, "error": type(exc).__name__}), flush=True)
        _release(queue, task)


def _definite(exc):
    """A failure whose cause the failing service itself reported (prompt server code, storage status)."""
    from render_worker import classify
    note = classify(exc, "prompt")
    return note["error"] not in ("internal_error", "database_unavailable")


def _log(event, exc, owner=None, key=None, task=None):
    """FMEA X1: one structured JSON event carrying the render's correlation ID (the task ID, derived from
    owner + key exactly as the queue, R2 and the GPU derive it), never a free-text line."""
    from render_worker import log_event
    if task is None and owner is not None and key is not None:
        try:
            from render_stage import task_for
            task = task_for(owner, key)
        except Exception:
            task = None
    log_event(event, task, error=type(exc).__name__)


def _reserve_failed(owner, key, exc):
    """FMEA F7: app_reserve raised. The writer call is synchronous, so when it raises the writer has finished:
    either nothing was saved (None: the existing path decides, as before) or the reservation was saved and the
    error came after it (then no path would ever run it and the job would wait for its backstop). That
    reservation is ours: the job store sends one app_run per owner+key, and recovery never runs app_run.
    It is failed now with the observed reason; nothing is re-run."""
    from render_worker import classify, log_event
    try:
        view = history_action.remote({"action": "app_get", "owner": owner, "key": key})
    except Exception as get_exc:  # the writer cannot answer either: the existing path (and the job's check) decide
        log_event("reserve_state_unknown", None, error=type(get_exc).__name__)
        return None
    if not isinstance(view, dict) or view.get("status") != "reserved":
        return None
    note = classify(exc, "saving")
    log_event("reserve_failed_after_save", None, code=note["error"], error=type(exc).__name__)
    return history_action.remote({"action": "render_fail", "owner": owner, "key": key, "failure": note})


def _slots(queue, pool):
    try:
        return (queue.pool(pool) or {}).get("renders_per_gpu")
    except Exception:
        return None


def _cancel_call(call_id, slots=None):
    """Stop a GPU call that will never get a request (Modal cancel terminates the input without retrying:
    probe 2026-12-12). Best effort: the GPU also stops itself at DIRECT_WAIT.

    FMEA X6: a plain cancel leaves the container running (Modal docs: terminate_containers defaults to
    False), and G4/G5 saw containers start or keep booting after it. With one render per GPU the container
    serves only this call, so it is terminated with the input. With more (BiRefNet: 2) it is NOT: Modal would
    reschedule the other render, which would then lose its claim and fail; the watchdog
    (render_gpu_watch) stops such a container gracefully once it is idle. A cancel is never taken as proof
    that execution stopped."""
    if call_id is None:
        return
    terminate = slots == 1
    log_event_safe("gpu_cancel", call_id, terminate=terminate)
    try:
        modal.FunctionCall.from_id(call_id).cancel(terminate_containers=terminate)
    except Exception as exc:
        print(json.dumps({"event": "gpu_cancel_failed", "call": call_id, "error": type(exc).__name__}), flush=True)


def log_event_safe(event, call_id, **fields):
    print(json.dumps({"event": event, "call": call_id, **fields}), flush=True)


def _note_failure(signer, task, code, queue=None, stage="rendering"):
    """Leave the failure reason for the recorder unless the GPU already left one (its reason wins). Create-only,
    so a GPU note written at the same moment is never overwritten. FMEA X2: also kept on the task row
    (owner diagnostics: code and step only)."""
    from render_worker import render_key, failure_note
    key = render_key(task, "failure.json")
    note = failure_note(code, stage=stage)
    try:
        signer.request("PUT", key, json.dumps(note).encode(), "application/json", timeout=60, create_only=True)
    except Exception as exc:  # no note: the recorder reports the outcome it has
        print(json.dumps({"event": "failure_note_skipped", "task": task, "error": type(exc).__name__}), flush=True)
    _diagnose(queue, task, {"error": code, "stage": stage})


def _diagnose(queue, task, note):
    """FMEA X2: the observed cause and the step it happened at, on the render_tasks row. Best effort."""
    if queue is None:
        return
    try:
        queue.set_error(task, json.dumps({k: v for k, v in note.items() if k in ("error", "stage", "node_type")},
                                         separators=(",", ":")))
    except Exception as exc:
        print(json.dumps({"event": "diagnosis_skipped", "task": task, "error": type(exc).__name__}), flush=True)


def _transport_error(exc):
    """FMEA F22: an error reaching Modal (network, gRPC, Modal API) says nothing about the render itself.
    Only a real call result (value, raised exception, FunctionTimeoutError, InternalFailure, RemoteError,
    OutputExpiredError) decides. Evidence: modal/_utils/function_utils.py _process_result (SDK 1.7.0)."""
    if isinstance(exc, OSError):  # includes builtin ConnectionError
        return True
    transport = tuple(getattr(modal.exception, n) for n in ("ConnectionError", "ServiceError", "InternalError",
                                                            "ClientClosed") if hasattr(modal.exception, n))
    if isinstance(exc, transport):
        return True
    try:
        import grpclib
        return isinstance(exc, grpclib.GRPCError) and not isinstance(exc, modal.exception.Error)
    except ImportError:
        return False


def call_failure(exc):
    """Failure code of a render call that ended with an exception, from Modal's own result status (SDK 1.7.0
    _process_result; probe 2026-12-12). None: the outcome itself is unknown (R2 evidence decides)."""
    if isinstance(exc, modal.exception.FunctionTimeoutError):
        return "timed_out"  # Modal's per-call limit (backstop) stopped it
    if isinstance(exc, modal.exception.OutputExpiredError):
        return None
    if isinstance(exc, modal.exception.FunctionCallError):
        return "internal_error"  # our worker code raised (it is built never to): a bug, at the render step
    if isinstance(exc, (modal.exception.InternalFailure, modal.exception.RemoteError)):
        return "gpu_stopped"  # Modal reports the input's container failed or was terminated
    if isinstance(exc, modal.exception.Error):
        return None  # a Modal client/API error says nothing about the render itself
    return "internal_error"  # a worker exception re-raised here (pickled): a bug, at the render step


def _deliver(signer, queue, task, call_id, timeout, start_limit=None, slots=None):
    """One image of a direct call (a batch renders its images one after another on one GPU): returns
    (result, cause) as soon as ITS manifest is in R2, without waiting for the rest of the batch. Meanwhile
    records the observed stage (GPU accepted, rendering) and passes the GPU's step progress to the queue.
    result None: no result; cause: the failure code when the call's own status shows it, else None.

    start_limit (seconds, per pool; None = off): FMEA F14/F15. Modal cannot tell a queued input from a
    running one, and a container that fails at start crash-loops with the call PENDING forever (probe
    2026-12-12). With no accepted.json by then, the GPU never started: stop the call, report gpu_unavailable."""
    import time
    from render_worker import render_key, staged_key, log_event
    call = modal.FunctionCall.from_id(call_id)
    began = time.monotonic()
    deadline, shown, stage = began + timeout, 0, "claimed"
    while time.monotonic() < deadline:
        try:
            status, body = signer.request("GET", render_key(task, "manifest.json"), timeout=30)[:2]
            if status == 200:
                return json.loads(body), None
            if stage == "claimed" and signer.request("HEAD", render_key(task, "accepted.json"), timeout=30)[0] == 200:
                stage = "gpu_accepted"
                queue.set_stage(task, stage)
                log_event("gpu_accepted", task, seconds=round(time.monotonic() - began, 2),
                          boot=_accepted_boot(signer, task))
                _start_ok(queue, task)
            if stage == "gpu_accepted" and signer.request("HEAD", render_key(task, "started.json"), timeout=30)[0] == 200:
                stage = "rendering"
                queue.set_stage(task, stage)
            status, body = signer.request("GET", render_key(task, "progress.json"), timeout=30)[:2]
            if status == 200:
                p = json.loads(body)
                if type(p.get("step")) is int and p["step"] > shown:
                    queue.set_progress(task, p["step"], p["total"])
                    shown = p["step"]
            if stage == "claimed" and start_limit and time.monotonic() - began > start_limit:
                # Abort first (a GPU that starts now finds it and stops), then look once more.
                signer.request("PUT", staged_key(task, "abort"), b"{}", "application/json", timeout=60)
                if signer.request("HEAD", render_key(task, "accepted.json"), timeout=30)[0] != 200:
                    _cancel_call(call_id, slots)
                    _log_start_limit(task, _pool_of(queue, task), round(time.monotonic() - began, 2), "direct")
                    _start_failed(queue, task)
                    return None, "gpu_unavailable"
                stage = "gpu_accepted"  # it started at the last moment: it renders or reports not_started
                queue.set_stage(task, stage)
        except Exception as exc:  # a brief R2/database problem: keep waiting, the call still decides
            log_event("delivery_check_deferred", task, error=type(exc).__name__)
        try:
            results = call.get(timeout=0)
        except TimeoutError as exc:
            if type(exc) is not TimeoutError:  # FunctionTimeoutError / OutputExpiredError: a real result
                log_event("gpu_call_failed", task, error=type(exc).__name__)
                return None, call_failure(exc)
            time.sleep(0.4)
            continue
        except Exception as exc:
            if _transport_error(exc):  # cannot reach Modal: keep waiting, R2 evidence still decides
                log_event("gpu_poll_unreachable", task, error=type(exc).__name__)
                time.sleep(1)
                continue
            log_event("gpu_call_failed", task, error=type(exc).__name__)
            return None, call_failure(exc)
        results = results if isinstance(results, list) else [results]
        return next((r for r in results if isinstance(r, dict) and r.get("task") == task), None), None
    log_event("delivery_backstop", task, seconds=round(time.monotonic() - began, 2))
    return None, None


def _pool_of(queue, task):
    try:
        name = _task_pool(queue, task)
        return queue.pool(name) if name else None
    except Exception:
        return None


def _task_pool(queue, task):
    with queue.transaction() as db:
        row = db.execute("SELECT pool FROM render_tasks WHERE id=?", (task,)).fetchone()
    return row["pool"] if row else None


def _start_ok(queue, task):
    try:
        pool = _task_pool(queue, task)
        if pool:
            queue.start_ok(pool)
    except Exception as exc:  # bookkeeping only; the render goes on
        log_event_safe("gpu_breaker_update_failed", None, task=task, error=type(exc).__name__)


def _start_failed(queue, task):
    """A failed start counts toward the pool's crash-loop breaker; a pause is logged (and emailed by alerts)."""
    try:
        pool = _task_pool(queue, task)
        until = queue.start_failed(pool) if pool else None
        if until is not None:
            log_event_safe("gpu_pool_paused", None, pool=pool, until=round(until, 1))
    except Exception as exc:
        log_event_safe("gpu_breaker_update_failed", None, task=task, error=type(exc).__name__)


def _start_check(signer, queue, row, now=None):
    """Queue path start limit (FMEA F14/F15, X6): True when the task's GPU did not accept it within the pool's
    start limit; the stop marker is written FIRST (the queue-path render checks it after accepting, so a GPU
    that accepts now stops), then accepted.json is read once more, then the call is stopped. Not the direct
    path's "abort" marker: F8 writes that for a task it then hands to this queue to be rendered."""
    import time
    from render_worker import render_key, staged_key, log_event
    pool = queue.pool(row["pool"]) or {}
    limit = pool.get("start_limit_seconds")
    started = row.get("dispatched") or row["created"]
    if not limit or (now or time.time()) - started < limit:
        return False
    if signer.request("HEAD", render_key(row["id"], "accepted.json"), timeout=30)[0] == 200:
        queue.set_stage(row["id"], "gpu_accepted")
        _start_ok(queue, row["id"])
        return False
    if signer.request("PUT", staged_key(row["id"], "stop"), b"{}", "application/json", timeout=60)[0] != 200:
        return False  # cannot make it safe now: next pass
    if signer.request("HEAD", render_key(row["id"], "accepted.json"), timeout=30)[0] == 200:
        queue.set_stage(row["id"], "gpu_accepted")  # accepted at the last moment: it sees the abort and stops
        return False
    _cancel_call(row["call_id"], pool.get("renders_per_gpu"))
    _log_start_limit(row["id"], pool, round((now or time.time()) - started, 1), "queue")
    _start_failed(queue, row["id"])
    return True


# FMEA (retry audit, 2026-12-12): a waiter follows its task until the queue settles it. Every path settles within
# the uncertain hold (3,600 s) + the no-run window (2,700 s) + one backoff cap (900 s); past that the queue is
# broken and the waiter stops following (one read of history; the F27 alert has already fired).
FOLLOW_BACKSTOP_SECONDS = 3600 + 2700 + 900 + 300


def owner_key_hash(owner, key):
    import hashlib
    return hashlib.sha256(json.dumps([owner, key]).encode()).hexdigest()[:16]


def _follow_single(owner, key, queue):
    """Follow one queued single run until history has its final state (existing path loop)."""
    import time
    missing_since = time.monotonic()
    follower = _Follower(queue)
    backstop = time.monotonic() + FOLLOW_BACKSTOP_SECONDS
    while True:
        time.sleep(1)
        if time.monotonic() > backstop:  # the queue stopped settling it: answer from history, never re-run
            log_event_safe("render_wait_backstop", None, owner_key=owner_key_hash(owner, key))
            return history_action.remote({"action": "app_get", "owner": owner, "key": key})
        try:
            state_row = queue.task_state(owner, key)
        except Exception as exc:  # a brief database problem must not fail a run that is still rendering
            _log("render_wait_queue_read_deferred", exc, owner, key)
            continue
        follower.follow(owner, key, state_row)
        if state_row is None:
            # Existing path (no pool) or staging stopped before the task was queued: history decides.
            if time.monotonic() - missing_since > 120:
                return history_action.remote({"action": "app_recover", "owner": owner, "key": key})
            continue
        if state_row["phase"] == "canceled":
            view = history_action.remote({"action": "app_get", "owner": owner, "key": key})
            if isinstance(view, dict) and view.get("status") in TERMINAL_APP:
                return view
            # Canceled in the queue but not yet recorded (cancel cut off): finish recording it.
            history_action.remote({"action": "render_cancel", "owner": owner, "key": key})
            return history_action.remote({"action": "app_get", "owner": owner, "key": key})
        if state_row["phase"] == "settled":
            return history_action.remote({"action": "app_get", "owner": owner, "key": key})


class _Follower:
    """P4 fix 4: record a render the moment its GPU call returns, instead of waiting for the dispatcher's
    next pass. Same steps as the dispatcher (render_queue.collect + record): mark rendered, record in
    history through the writer (idempotent: an existing ack returns the final run), settle. Only clear
    results are handled here; anything else (call lost, error, odd result) is left to the dispatcher."""

    def __init__(self, queue):
        self.queue, self.started = queue, set()

    def follow(self, owner, key, row):
        if not row or row.get("phase") != "submitted" or not row.get("call_id") or row["id"] in self.started:
            return
        import threading
        self.started.add(row["id"])
        threading.Thread(target=self._record, args=(owner, key, row["id"], row["call_id"]), daemon=True).start()

    def _record(self, owner, key, task, call_id):
        import time
        t0 = time.monotonic()
        try:
            result = modal.FunctionCall.from_id(call_id).get(timeout=1800)
            status = result.get("status") if isinstance(result, dict) else None
            if status not in ("succeeded", "failed", "interrupted"):
                return
            t1 = time.monotonic()
            if status == "succeeded":
                self.queue.mark_rendered(task, json.dumps(result, separators=(",", ":")))
            run = history_action.remote({"action": "render_record", "owner": owner, "key": key, "task": task,
                                         "outcome": status})
            final = _record_outcome(run, status)
            if final in ("succeeded", "failed", "interrupted"):
                self.queue.settle(task, final)
            print(json.dumps({"render_follow_seconds": {"render_wait": round(t1 - t0, 2),
                              "record": round(time.monotonic() - t1, 2), "outcome": final}}), flush=True)
        except Exception as exc:  # the dispatcher records it on its next pass
            _log("render_follow_deferred", exc, task=task)


def _wait_batch(owner, key, count, queue):
    """P4: a queued batch is done when none of its children is still in the render queue."""
    import time
    from managed_batch import child_key
    keys = [child_key(owner, key, i) for i in range(count)]
    follower = _Follower(queue)
    first = True
    backstop = time.monotonic() + FOLLOW_BACKSTOP_SECONDS
    while True:
        if not first:  # direct path: everything may already be recorded
            time.sleep(1)
        first = False
        if time.monotonic() > backstop:  # the queue stopped settling it: answer from history, never re-run
            log_event_safe("render_wait_backstop", None, owner_key=owner_key_hash(owner, key))
            return history_action.remote({"action": "app_get", "owner": owner, "key": key})
        try:
            rows = {k: queue.task_state(owner, k) for k in keys}
        except Exception as exc:  # a brief database problem must not fail a batch that is still rendering
            _log("render_wait_queue_read_deferred", exc, owner, key)
            continue
        for k, r in rows.items():
            follower.follow(owner, k, r)
        if any(r is not None and r["phase"] not in ("settled", "canceled") for r in rows.values()):
            continue
        view = history_action.remote({"action": "app_get", "owner": owner, "key": key})
        if isinstance(view, dict) and view.get("status") in TERMINAL_APP:
            return view
        for k, r in rows.items():  # a cancel cut off before recording: finish recording it
            if r is not None and r["phase"] == "canceled":
                history_action.remote({"action": "render_cancel", "owner": owner, "key": k})
        return history_action.remote({"action": "app_recover", "owner": owner, "key": key})


def _pool_worker(Render, pool):
    """The one place a pool's GPU options are set: renders and warm-ups must match exactly, or a warmed
    GPU would not receive the render."""
    n = pool["renders_per_gpu"]
    cls = (Render.with_options(gpu=pool["gpu"], scaledown_window=pool["keep_warm_seconds"])
           .with_concurrency(max_inputs=n))
    # Modal audit R2: only what changes the boot is a parameter (each value is its own pool + snapshots); the
    # per-image limit travels with each call (_render_limit).
    return cls(pool=pool["id"], slots=n)


def _render_limit(pool):
    """Seconds one image of this pool may render, passed with every render call (Modal audit R2)."""
    return int(pool.get("render_limit_seconds") or 60)


# ---- Modal audit R4: Modal's own live counts for a pool (diagnostics only, never a decision) ----
POOL_STATS_FIELDS = ("backlog", "num_total_runners", "num_running_inputs", "input_headroom")


def _pool_stats(pool, Render=None):
    """Modal's live counts for one pool (Function.get_current_stats, SDK 1.7.0 _functions.py:2282): inputs
    waiting, containers, inputs running, free input slots. Each parameter set is its own pool (Modal docs
    /guide/scale), so the counts are read on the same bound instance renders use (_pool_worker). Best effort:
    {"error": name} when Modal cannot be asked. Confirmed facts only; see pool_stats_reading for the reading."""
    try:
        Render = Render or modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
        st = _pool_worker(Render, pool).render.get_current_stats()
        return {k: int(getattr(st, k)) for k in POOL_STATS_FIELDS}
    except Exception as exc:
        return {"error": type(exc).__name__}


def pool_stats_reading(stats):
    """What Modal's counts suggest, kept apart from the counts themselves (owner: confirmed vs inferred).
    An INFERENCE, never used to decide anything: the counts are a snapshot and may lag (probe 2026-12-12: backlog
    still 1 and the call still PENDING 45 s after cancel). Per-pool attribution is confirmed (probe E2)."""
    if not isinstance(stats, dict) or "error" in stats or not all(k in stats for k in POOL_STATS_FIELDS):
        return "unknown"
    if stats["num_total_runners"] == 0:
        # No container at that moment: not yet given one, OR Modal pausing a failing start (probe 2026-12-12: a
        # start-timeout loop showed 0 containers during its backoff gap). Never read as "no GPU capacity".
        return "no_container"
    if stats["num_running_inputs"] == 0:
        return "container_not_ready"  # container(s) exist but run nothing: booting, or failing to start
    if stats["backlog"] > 0 and stats["input_headroom"] == 0:
        return "pool_full"  # every slot busy, inputs waiting behind them
    return "running"


def _log_start_limit(task, pool, seconds, path):
    """The start limit fired: log Modal's counts (confirmed) next to the reading (inferred), FMEA X2."""
    from render_worker import log_event
    stats = _pool_stats(pool) if isinstance(pool, dict) and pool.get("id") else {"error": "NoPool"}
    log_event("gpu_start_limit", task, seconds=seconds, path=path, pool_stats=stats,
              pool_stats_reading=pool_stats_reading(stats))


def _accepted_boot(signer, task):
    """R3: the GPU's own record of how its container started (fresh / snapshot_created / restored / unknown),
    read once when the task is accepted. Best effort: None if it cannot be read."""
    from render_worker import render_key
    try:
        status, body = signer.request("GET", render_key(task, "accepted.json"), timeout=30)[:2]
        if status == 200:
            boot = json.loads(body).get("boot")
            return boot if boot in ("fresh", "snapshot_created", "restored", "unknown") else None
    except Exception:
        pass
    return None


def _warm_gpus(queue, pool_id, images):
    """P4 fix 1: start GPUs while the prompt is written (one per image up to the pool's GPU limit).
    Best effort: a failure here only means the render starts its GPU itself, as before."""
    import time
    t0 = time.monotonic()
    try:
        if queue.breaker(pool_id) != "closed":  # crash-loop breaker: no extra GPU starts until a trial works
            print(json.dumps({"render_warm_skipped": {"pool": pool_id, "reason": "breaker"}}), flush=True)
            return
        pool = queue.pool(pool_id)
        gpus = -(-images // pool["renders_per_gpu"])
        n = max(1, min(gpus, pool["max_gpus"]))
        Render = modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
        worker = _pool_worker(Render, pool)
        at = time.time()
        _note_warm(at)  # before the spawn: the watchdog must never see the container first
        note = _note_warm_calls(pool_id, at, [])  # before the spawn: the dispatcher holds this pool's renders
        calls = [worker.warm.spawn().object_id for _ in range(n)]
        if note is not None:
            _note_warm_calls(pool_id, at, calls)
            try:
                note.unlink()
            except OSError:
                pass
        print(json.dumps({"render_warm": {"pool": pool_id, "gpus": n, "seconds": round(time.monotonic() - t0, 2)}}),
              flush=True)
    except Exception as exc:
        _log("render_warm_skipped", exc)


def _record_outcome(result, outcome):
    status = result.get("status") if isinstance(result, dict) else None
    if status == "succeeded":
        return "succeeded"
    if status in ("failed", "canceled"):
        return "failed" if outcome == "failed" else "interrupted"
    raise RuntimeError("Recorder result not terminal")


@app.function(image=image, cpu=0.25, memory=512, timeout=600, min_containers=0, max_containers=1,
    scaledown_window=5, secrets=queue_secrets, schedule=modal.Period(minutes=1))
def render_dispatch():
    """One dispatcher at a time (max_containers=1 plus the queue's advisory lock). Each pass records
    finished calls, then starts queued tasks within the GPU budget. Exits when there is nothing to do;
    the waiter kicks it on new work and the schedule catches anything left (e.g. uncertain tasks)."""
    import time
    from queue_db import render_queue
    from render_queue import CallPending, NotStarted
    queue = render_queue()
    if queue is None:
        return {"configured": False}
    if not queue.busy():
        return {"idle": True}  # the minute schedule costs one short query when nothing is queued
    Render = modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
    Render.hydrate()  # fails here, before any task is marked dispatching

    def poll(call_id):
        try:
            return modal.FunctionCall.from_id(call_id).get(timeout=0)
        except (TimeoutError, modal.exception.TimeoutError) as exc:
            if type(exc) in (TimeoutError, modal.exception.TimeoutError):
                raise CallPending() from None
            raise  # expired output or execution timeout: lost, R2 evidence decides
        except Exception as exc:
            if _transport_error(exc):  # FMEA F22: Modal unreachable is not a render outcome
                raise CallPending() from None
            raise

    spawn = _dispatch_spawn(queue, Render)

    recording = {}  # task -> (outcome, FunctionCall): recordings run on the writer without blocking starts

    def record(row, outcome):
        """Start the recording (once per dispatcher container) and report it only when it has finished.
        Until then the task stays as it is and is looked at again next pass. If this container is lost,
        the next one simply asks again: recording is idempotent (an existing ack returns the final run)."""
        task = row["id"]
        if task not in recording:
            from render_worker import FAILURE_CODES
            if row.get("cause") in FAILURE_CODES:  # the call's own failure (FMEA: never "GPU stopped" by default)
                _note_failure(_r2(), task, row["cause"], queue)
            recording[task] = (outcome, history_action.spawn({"action": "render_record", "owner": row["owner"],
                                                              "key": row["action_key"], "task": task, "outcome": outcome}))
            raise CallPending()
        first, call = recording[task]
        try:
            result = call.get(timeout=0)
        except (TimeoutError, modal.exception.TimeoutError) as exc:
            if type(exc) in (TimeoutError, modal.exception.TimeoutError):
                raise CallPending() from None
            del recording[task]
            raise
        except Exception:
            del recording[task]  # failed recording: asked again next pass
            raise
        del recording[task]
        return _record_outcome(result, first)

    def close(row):
        """A task history will never have a run for (render_queue._no_run): make sure no GPU renders it later.
        The abort marker stops a GPU still waiting for its request; a call is cancelled (terminated only on
        1-slot pools). Raises if the marker cannot be written, so the task is not closed yet."""
        from render_worker import staged_key
        if _r2().request("PUT", staged_key(row["id"], "abort"), b"{}", "application/json", timeout=60)[0] != 200:
            raise RuntimeError("Abort marker not written")
        if row.get("call_id"):
            _cancel_call(row["call_id"], _slots(queue, row["pool"]))

    totals = {"recorded": 0, "started": 0, "uncertain": 0, "deferred": 0, "closed": 0}
    deadline = time.monotonic() + 540
    while time.monotonic() < deadline:
        started = queue.dispatch(spawn)  # start first: free slots never wait on recording
        collected = queue.collect(poll, record, boot=BOOT, cause=call_failure, close=close,
                                  start_check=lambda row: _start_check(_r2(), queue, row))
        for name, values in (("recorded", collected["recorded"]), ("deferred", collected["deferred"]),
                             ("closed", collected["closed"]),
                             ("started", started["started"]), ("uncertain", started["uncertain"])):
            totals[name] += len(values)
        if not queue.busy():
            break
        time.sleep(2)
    print("render dispatch: " + json.dumps(totals), flush=True)
    return totals
