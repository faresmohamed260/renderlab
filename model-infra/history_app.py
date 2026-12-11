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

ORACLE = os.environ.get("RENDERLAB_HOST") == "oracle"  # P7: same code on the Oracle host (see oracle_host.py)
if ORACLE:
    from oracle_host import LocalApp, LocalVolume
    app = LocalApp("renderlab-history")
    state = LocalVolume()
else:
    app = modal.App("renderlab-history")
    state = modal.Volume.from_name("renderlab-history-state", create_if_missing=True, environment_name="main")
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


def _image():
    """The Modal container. On the Oracle host the same files are laid out by deploy/oracle/writer_setup.sh."""
    image = (
        modal.Image.from_registry("node:22.12.0-bookworm-slim", add_python="3.12")
        .add_local_file(root / "package.json", "/registry/package.json", copy=True)
        .add_local_file(root / "package-lock.json", "/registry/package-lock.json", copy=True)
        .run_commands("cd /registry && npm ci --omit=dev --no-audit --no-fund")
        .pip_install("Pillow==13.0.0","aiohttp==3.14.5","jsonschema==4.26.0","psycopg[binary]==3.3.9","certifi==2026.11.20")
        .run_commands("pip check")
        .add_local_file(root / "renderlab.ts", "/registry/renderlab.ts")
        .add_local_file(Path(__file__).resolve().parent / "recovery_evidence.py", "/root/recovery_evidence.py")
        .add_local_file(Path(__file__).resolve().parent / "managed_batch.py", "/root/managed_batch.py")
        .add_local_dir(root / "server", "/registry/server")
        .add_local_dir(root / "apps", "/registry/apps")
        .add_local_dir(root / "lite", "/registry/lite")
        .add_local_dir(root / "schema", "/registry/schema")
    )
    for name in ("history_index.py","history_child.py","render_record.py","render_worker.py","render_stage.py","render_queue.py","group_commit.py","queue_db.py","library_index.py","media_derive.py","r2_signing.py","auth_host.py","account_purge.py","creative_execution.py","creative_routing.py","creative_apps.py","creative_templates.py","form_validation.py","model_forms.py","preparation_contract.py"):
        image=image.add_local_file(Path(__file__).resolve().parent/name,"/root/"+name)
    for name in ("model.json","form.json","preparation.py"):
        for source in sorted((root/"models").glob("*/"+name)):
            image=image.add_local_file(source,"/registry/models/"+source.parent.name+"/"+name)
    image=image.add_local_dir(root/"packs","/registry/packs")
    creative_root=root.parent/"apps"/"creative"
    image=image.add_local_file(creative_root/"schema/app.schema.json","/apps/creative/schema/app.schema.json")
    for manifest in sorted([*creative_root.glob("*/app.json"),*creative_root.glob("*/template.json"),creative_root/"schema/template.schema.json"]):
        image=image.add_local_file(manifest,"/apps/creative/"+manifest.parent.name+"/"+manifest.name)
    return image


image = None if ORACLE else _image()


def _prep_url():
    """Prompt writer address: Modal's prepare_workflow, or the Oracle prompt server (private link)."""
    if ORACLE:
        return os.environ["RENDERLAB_PREP_URL"]
    return modal.Function.from_name("renderlab-inference", "prepare_workflow", environment_name="main").get_web_url()


def _legacy_gpu_url():
    """Old single-run GPU path (claims volume). On Oracle it is off unless an address is configured."""
    if ORACLE:
        return os.environ.get("RENDERLAB_GPU_URL", "https://legacy-gpu-disabled.invalid")
    return modal.Cls.from_name("renderlab-inference", "Inference", environment_name="main")().serve.get_web_url()
secrets = [
    modal.Secret.from_name("renderlab-r2", environment_name="main",
        required_keys=["R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET_NAME"]),
    modal.Secret.from_name("renderlab-inference-auth", environment_name="main",
        required_keys=["RENDERLAB_INFERENCE_TOKEN"]),
    modal.Secret.from_name("renderlab-history-edge", environment_name="main",
        required_keys=["MODAL_KEY", "MODAL_SECRET"]),
    # P1 library index: login for role renderlab_library_writer (agent-generated, DPAPI copy only).
    modal.Secret.from_name("renderlab-library-db", environment_name="main",
        required_keys=["RENDERLAB_LIBRARY_DSN", "RENDERLAB_LIBRARY_DB_CA_PEM"]),
]
# P4 M4: login for role renderlab_render_queue (render tables only; agent-generated, DPAPI copy only).
queue_secrets = [modal.Secret.from_name("renderlab-render-queue", environment_name="main",
        required_keys=["RENDERLAB_QUEUE_DSN", "RENDERLAB_QUEUE_DB_CA_PEM"])]
media_secrets = [secrets[0],
    # B3 media derivatives: login for role renderlab_media_writer (agent-generated, DPAPI copy only).
    modal.Secret.from_name("renderlab-media-db", environment_name="main",
        required_keys=["RENDERLAB_MEDIA_DSN", "RENDERLAB_MEDIA_DB_CA_PEM"])]
PROJECT_REF = "rashyleshocuvpgcooxy"  # not a secret
OUTBOX = Path("/history/library-outbox")
_library_writer = None


def library_writer():
    """LibraryWriter for this container (index rows are a projection; failures never block history)."""
    global _library_writer
    if _library_writer is None:
        from psycopg.conninfo import conninfo_to_dict
        from auth_host import normalize_ca_pem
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
    if not isinstance(request,dict) or request.get("action") not in {"run","recover","list","get","file","delete","batch_run","batch_get","batch_recover","batch_delete","batch_archive_inspect","app_run","app_run_queued","app_get","app_recover","app_delete","app_catalog","app_validate","account_purge","account_runs","library_reconcile","render_record","render_cancel","app_reserve","render_direct_start"} or {"batch_parent","creative"}&set(request):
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


GROUPED = ("app_run_queued","render_record","render_direct_start")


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
        from auth_host import normalize_ca_pem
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
    env = {**os.environ,"RENDERLAB_GPU_URL":_legacy_gpu_url(),"RENDERLAB_PREP_URL":_prep_url(),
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
        status, _, _ = signer.request("PUT", object_key, data, ctype, timeout=120)
        if status != 200:
            raise RuntimeError(f"Staging write failed ({status})")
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
    return actions._result(record)


def _settle_failed(owner, key):
    def settle_failed(task):
        # Trusted recorder path (invoke strips trusted fields by design). Settles without any GPU contact.
        from render_record import child_request
        env = {**os.environ, "RENDERLAB_GPU_URL": "https://render-pools.invalid",
               "RENDERLAB_PREP_URL": "https://render-pools.invalid", "RENDERLAB_HISTORY_DIR": "/history/runs"}
        result = run_history_child(child_request(owner, key, task, "interrupted"), env, _commit,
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
        print("render queue unavailable, existing batch path: " + type(exc).__name__, flush=True)
        return False
    signer = _r2()

    def put(object_key, data, ctype):
        status, _, _ = signer.request("PUT", object_key, data, ctype, timeout=120)
        if status != 200:
            raise RuntimeError(f"Staging write failed ({status})")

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
    queue_batch({**payload, "owner": owner, "key": key}, Path("/registry"), BatchStore(Path("/history/batches"), _commit),
                stage_child, prepare, batch_canceled)
    return True


def _settle_batch_child(owner, key, result):
    """P4: a recorded queue-batch child updates its parent in the same writer turn (best effort: a parent
    left behind is brought up to date by app_recover from the same history)."""
    if not isinstance(result, dict) or not result.get("sharedBatch"):
        return
    from managed_batch import BatchStore, settle_child
    try:
        settle_child(BatchStore(Path("/history/batches"), _commit), owner, result["sharedBatch"], key, result)
    except Exception as exc:
        print("batch parent update deferred: " + type(exc).__name__, flush=True)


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
                env = {**os.environ, "RENDERLAB_GPU_URL": "https://render-pools.invalid",
                       "RENDERLAB_PREP_URL": prep_url, "RENDERLAB_HISTORY_DIR": scratch}
                return run_history_child(request, env, no_write)
        return prestage_batch(owner, key, full_route, resolved["modelRequest"], queue, run_batch_prepare, Path("/registry"),
                              direct=direct)
    signer = _r2()
    prep_url = _prep_url()

    def put(object_key, data, ctype):
        status, _, _ = signer.request("PUT", object_key, data, ctype, timeout=120)
        if status != 200:
            raise RuntimeError(f"Staging write failed ({status})")

    def head(object_key):
        return signer.request("HEAD", object_key, timeout=30)[0]

    def run_prepare(request):
        def no_write():
            raise RuntimeError("Preparation cannot write history")
        with tempfile.TemporaryDirectory(prefix="renderlab-prepare-") as scratch:
            env = {**os.environ, "RENDERLAB_GPU_URL": "https://render-pools.invalid",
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
    env = {**os.environ, "RENDERLAB_GPU_URL": "https://render-pools.invalid",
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
    env = {**e, "RENDERLAB_GPU_URL": "https://render-pools.invalid", "RENDERLAB_PREP_URL": "https://render-pools.invalid",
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
    direct = _render_direct(request)
    if direct is not None:
        return direct
    staged = None
    t0 = time.monotonic()
    try:  # parallel part: preparation + input upload, off the single writer
        staged = _prestage(request["owner"], request["key"], request["request"])
    except Exception as exc:  # the writer stages instead; nothing was recorded or queued here
        print("prestage skipped: " + type(exc).__name__, flush=True)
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
        print("dispatch kick deferred: " + type(exc).__name__)
    count = (first.get("route") or {}).get("batchCount")
    if type(count) is int and count > 1:
        return _wait_batch(owner, key, count, queue)
    return _follow_single(owner, key, queue)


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
    from render_worker import staged_key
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
        t0 = time.monotonic()
        reserved = history_action.remote({"action": "app_reserve", "owner": owner, "key": key, "request": app_request})
    except Exception as exc:  # nothing reserved by us: the existing path decides
        print("direct path skipped: " + type(exc).__name__, flush=True)
        return None
    if not isinstance(reserved, dict) or reserved.get("new") is not True:
        return None  # an existing action: the existing path returns or follows it, never re-runs it
    reserved_s = time.monotonic() - t0
    tasks = [task_for(owner, k) for k in keys]
    calls = [None] * count
    signer = _r2()

    def abort(task):
        return signer.request("PUT", staged_key(task, "abort"), b"{}", "application/json", timeout=60)[0] == 200

    group = task_for(owner, key)  # one GPU slot for the whole batch

    def claim():  # runs alongside prompt writing; nothing can render before the writer publishes a request
        admitted = []
        for i, (k, task) in enumerate(zip(keys, tasks)):
            mode = queue.admit_direct(task_id=task, job_id=job_id(task), owner=owner, action_key=k, pool=pool,
                                      input_ref=task, group=group)
            if mode == "exists":
                raise RuntimeError("Task exists for a new reservation")
            if mode == "direct":
                admitted.append(i)
        if not admitted:
            return time.monotonic()
        try:
            Render = modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
            call = _pool_worker(Render, queue.pool(pool)).direct_batch.spawn([tasks[i] for i in admitted]).object_id
            for i in admitted:
                if not queue.direct_started(tasks[i], call):
                    raise RuntimeError("Direct task claim lost")
                calls[i] = call
        except Exception as exc:
            # Not published yet, so no GPU can render them: stop the waiting call, then let the dispatcher run them.
            print("direct GPU start deferred to queue: " + type(exc).__name__, flush=True)
            for i in admitted:
                if not abort(tasks[i]):
                    raise RuntimeError("Direct GPU start unconfirmed")
                queue.direct_to_queue(tasks[i], tasks[i])
                calls[i] = None
        return time.monotonic()

    staged = None
    with ThreadPoolExecutor(max_workers=1) as claimer:
        claimed = claimer.submit(claim)
        try:  # prompt writing while the GPUs start
            staged = _prestage(owner, key, app_request, direct=True)
        except Exception as exc:  # the writer prepares instead
            print("direct prestage skipped: " + type(exc).__name__, flush=True)
        t2 = time.monotonic()
        t1 = claimed.result()  # a claim failure stops here, before anything is published
    direct = [c is not None for c in calls]
    start = {"action": "render_direct_start", "owner": owner, "key": key, "request": app_request,
             "staged": staged, "direct": direct[0] if count == 1 else direct}
    try:
        history_action.remote(start)
    except Exception as exc:
        print("direct start failed: " + type(exc).__name__, flush=True)
        if not any(direct):
            raise
        for task, call in zip(tasks, calls):  # GPUs must not wait for requests that may never come
            if call is not None:
                try:
                    abort(task)
                except Exception:
                    pass
    t3 = time.monotonic()
    if not all(direct):
        render_dispatch.spawn()  # images without a free slot: the queue takes them now

    def finish(i):
        task, k = tasks[i], keys[i]
        result = _deliver(signer, queue, task, calls[i], DIRECT_WAIT_SECONDS + 1900)
        gpu_s = time.monotonic() - t3
        status = result.get("status") if isinstance(result, dict) else None
        outcome = status if status in ("succeeded", "failed", "interrupted") else "lost"
        if outcome == "succeeded":
            queue.mark_rendered(task, json.dumps(result, separators=(",", ":")))
        for attempt in range(3):
            try:
                run = history_action.remote({"action": "render_record", "owner": owner, "key": k, "task": task,
                                             "outcome": outcome})
                queue.settle(task, _record_outcome(run, outcome))
                break
            except Exception as exc:  # after DIRECT_OWNED_SECONDS the dispatcher records it from R2 evidence
                print("direct record deferred: " + type(exc).__name__, flush=True)
                time.sleep(1 + attempt)
        return {"gpu": round(gpu_s, 2), "recorded": round(time.monotonic() - t3, 2), "outcome": outcome}

    with ThreadPoolExecutor(max_workers=count) as pool_exec:
        done = list(pool_exec.map(finish, [i for i in range(count) if direct[i]]))
    t4 = time.monotonic()
    view = _wait_batch(owner, key, count, queue) if count > 1 else (
        _follow_single(owner, key, queue) if not direct[0] else
        history_action.remote({"action": "app_get", "owner": owner, "key": key}))
    print(json.dumps({"render_direct_seconds": {"images": count, "direct": sum(direct), "reserve": round(reserved_s, 2),
                      "gpu_start": round(t1 - t0 - reserved_s, 2), "prompt": round(t2 - t0 - reserved_s, 2),
                      "record_start": round(t3 - t2, 2), "per_image": done, "all_recorded": round(t4 - t0, 2),
                      "total": round(time.monotonic() - t0, 2)}}), flush=True)
    return view


def _deliver(signer, queue, task, call_id, timeout):
    """One image of a direct call (a batch renders its images one after another on one GPU): returns its
    result as soon as ITS manifest is in R2, without waiting for the rest of the batch. Meanwhile passes the
    GPU's step progress to the queue (the API shows the latest step preview). None: call lost (R2 evidence
    decides when recording)."""
    import time
    from render_worker import render_key
    call = modal.FunctionCall.from_id(call_id)
    deadline, shown = time.monotonic() + timeout, 0
    while time.monotonic() < deadline:
        try:
            status, body = signer.request("GET", render_key(task, "manifest.json"), timeout=30)[:2]
            if status == 200:
                return json.loads(body)
            status, body = signer.request("GET", render_key(task, "progress.json"), timeout=30)[:2]
            if status == 200:
                p = json.loads(body)
                if type(p.get("step")) is int and p["step"] > shown:
                    queue.set_progress(task, p["step"], p["total"])
                    shown = p["step"]
        except Exception as exc:  # a brief R2/database problem: keep waiting, the call still decides
            print("direct delivery check deferred: " + type(exc).__name__, flush=True)
        try:
            results = call.get(timeout=0)
        except TimeoutError:
            time.sleep(0.4)
            continue
        except Exception as exc:
            print("direct GPU result lost: " + type(exc).__name__, flush=True)
            return None
        results = results if isinstance(results, list) else [results]
        return next((r for r in results if isinstance(r, dict) and r.get("task") == task), None)
    return None


def _follow_single(owner, key, queue):
    """Follow one queued single run until history has its final state (existing path loop)."""
    import time
    missing_since = time.monotonic()
    follower = _Follower(queue)
    while True:
        time.sleep(1)
        try:
            state_row = queue.task_state(owner, key)
        except Exception as exc:  # a brief database problem must not fail a run that is still rendering
            print("render wait: queue read deferred: " + type(exc).__name__, flush=True)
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
            print("render follow deferred: " + type(exc).__name__, flush=True)


def _wait_batch(owner, key, count, queue):
    """P4: a queued batch is done when none of its children is still in the render queue."""
    import time
    from managed_batch import child_key
    keys = [child_key(owner, key, i) for i in range(count)]
    follower = _Follower(queue)
    first = True
    while True:
        if not first:  # direct path: everything may already be recorded
            time.sleep(1)
        first = False
        try:
            rows = {k: queue.task_state(owner, k) for k in keys}
        except Exception as exc:  # a brief database problem must not fail a batch that is still rendering
            print("render wait: queue read deferred: " + type(exc).__name__, flush=True)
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
    return cls(pool=pool["id"], slots=n)


def _warm_gpus(queue, pool_id, images):
    """P4 fix 1: start GPUs while the prompt is written (one per image up to the pool's GPU limit).
    Best effort: a failure here only means the render starts its GPU itself, as before."""
    import time
    t0 = time.monotonic()
    try:
        pool = queue.pool(pool_id)
        gpus = -(-images // pool["renders_per_gpu"])
        n = max(1, min(gpus, pool["max_gpus"]))
        Render = modal.Cls.from_name("renderlab-render", "Render", environment_name="main")
        worker = _pool_worker(Render, pool)
        for _ in range(n):
            worker.warm.spawn()
        print(json.dumps({"render_warm": {"pool": pool_id, "gpus": n, "seconds": round(time.monotonic() - t0, 2)}}),
              flush=True)
    except Exception as exc:
        print("render warm skipped: " + type(exc).__name__, flush=True)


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
    from render_queue import CallPending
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

    def spawn(row):
        return _pool_worker(Render, queue.pool(row["pool"])).render.spawn(row["id"]).object_id

    recording = {}  # task -> (outcome, FunctionCall): recordings run on the writer without blocking starts

    def record(row, outcome):
        """Start the recording (once per dispatcher container) and report it only when it has finished.
        Until then the task stays as it is and is looked at again next pass. If this container is lost,
        the next one simply asks again: recording is idempotent (an existing ack returns the final run)."""
        task = row["id"]
        if task not in recording:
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

    totals = {"recorded": 0, "started": 0, "uncertain": 0, "deferred": 0}
    deadline = time.monotonic() + 540
    while time.monotonic() < deadline:
        started = queue.dispatch(spawn)  # start first: free slots never wait on recording
        collected = queue.collect(poll, record)
        for name, values in (("recorded", collected["recorded"]), ("deferred", collected["deferred"]),
                             ("started", started["started"]), ("uncertain", started["uncertain"])):
            totals[name] += len(values)
        if not queue.busy():
            break
        time.sleep(2)
    print("render dispatch: " + json.dumps(totals), flush=True)
    return totals
