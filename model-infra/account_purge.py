"""A9 part 3b: whole-account history purge and export inventory (runs inside history_action, single writer).

Only existing safe deletion paths are used: ordinary runs through the native `delete` action and shared-batch
children through their parent `batch_delete`. Both refuse unsettled, unacknowledged or unverified runs, so an
ambiguous job is reported as remaining and never forced or resubmitted. Deleted runs keep the existing
content-free tombstone (no values, inputs or outputs) that prevents a deleted action being replayed.
"""
import json
import re
from pathlib import Path

RUN_ID = re.compile(r"\d{8}-\d{9}-[0-9a-f]{4}")
BATCH_ID = re.compile(r"[0-9a-f]{64}")
OWNER = re.compile(r"supabase:[a-z0-9]{20}:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def check_owner(owner):
    if not isinstance(owner, str) or not OWNER.fullmatch(owner):
        raise ValueError("Account owner required")
    return owner


def owner_runs(history_dir, owner):
    """Every run of this owner, without the 300-row list cap. Tombstones are reported as deleted."""
    check_owner(owner)
    runs = []
    root = Path(history_dir) / "runs"
    if not root.is_dir():
        return runs
    for path in sorted(root.iterdir()):
        if not RUN_ID.fullmatch(path.name):
            continue
        try:
            meta = json.loads((path / "meta.json").read_text(encoding="utf-8"))
        except FileNotFoundError:
            continue
        if meta.get("owner") != owner:
            continue
        if meta.get("id") != path.name:
            raise ValueError("Run identity mismatch")
        runs.append({"id": path.name, "deleted": bool(meta.get("deleted")), "status": meta.get("status"),
                     "batch": meta.get("sharedBatch")})
    return runs


def batch_key(history_dir, owner, batch_id):
    if not isinstance(batch_id, str) or not BATCH_ID.fullmatch(batch_id):
        raise ValueError("Invalid shared batch")
    parent = json.loads((Path(history_dir) / "batches" / (batch_id + ".json")).read_text(encoding="utf-8"))
    if parent.get("owner") != owner or parent.get("id") != batch_id:
        raise ValueError("Batch identity mismatch")
    return parent["key"]


def purge_owner(history_dir, owner, delete_run, delete_batch):
    """Delete everything deletable; return what remains so the caller never records a false checkpoint."""
    runs = owner_runs(history_dir, owner)
    deleted, remaining, batches = 0, [], set()
    for run in runs:
        if run["deleted"]:
            continue
        if run["batch"]:
            batches.add(run["batch"])
            continue
        try:
            ok = delete_run(run["id"]) is True
        except Exception as exc:
            ok, reason = False, type(exc).__name__
        else:
            reason = "refused"
        if ok:
            deleted += 1
        else:
            remaining.append({"id": run["id"], "status": run["status"], "reason": reason})
    for batch in sorted(batches):
        try:
            parent = delete_batch(batch_key(history_dir, owner, batch))
            ok = isinstance(parent, dict) and parent.get("status") == "deleted"
            reason = "refused"
        except Exception as exc:
            ok, reason = False, type(exc).__name__
        if ok:
            deleted += 1
        else:
            remaining.append({"batch": batch, "reason": reason})
    # Re-read: the checkpoint is earned only when no live run of this owner is left on the volume.
    left = [r["id"] for r in owner_runs(history_dir, owner) if not r["deleted"]]
    return {"deleted": deleted, "remaining": remaining, "liveRuns": left, "complete": not left and not remaining}


def export_inventory(history_dir, owner):
    """Run IDs to include in an export (deleted tombstones carry no content and are left out)."""
    return [r["id"] for r in owner_runs(history_dir, owner) if not r["deleted"] and r["status"] != "deleting"]
