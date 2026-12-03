"""Reclaim a whole Comfy scratch batch only after durable history acknowledgments.
No per-file reference counts, no R2 credentials on GPU, no legacy media deletion.
One worker/one scratch batch. Missing or ambiguous evidence always retains it.
"""
import re
import shutil
import uuid
from pathlib import Path
from submission_keys import atomic_json, load_json

JOB = re.compile(r"[0-9a-fA-F-]{36}")
EPOCH = re.compile(r"[0-9a-f]{32}")

class ScratchBatch:
    def __init__(self, state_root, claims, receipts, read_ack):
        self.root = Path(state_root)
        self.path = self.root / "scratch-v1"
        self.marker = self.root / "scratch-epoch.json"
        self.claims = Path(claims)
        self.receipts = Path(receipts)
        self.read_ack = read_ack

    def current(self):
        value = load_json(self.marker)
        if value is None:
            if self.path.exists():
                raise RuntimeError("Scratch directory without epoch marker; retain for review")
            return None
        epoch = value.get("epoch")
        if not isinstance(epoch, str) or not EPOCH.fullmatch(epoch):
            raise RuntimeError("Invalid scratch epoch")
        return epoch

    def ensure(self):
        epoch = self.current()
        if epoch is None:
            epoch = uuid.uuid4().hex
            atomic_json(self.marker, {"epoch": epoch})
        if load_json(self.marker).get("reclaiming"):
            raise RuntimeError("Interrupted scratch reclamation; retry before starting worker")
        self.path.mkdir(exist_ok=True)
        return epoch

    def reconcile_interrupted(self, worker, commit, prior_exists=False):
        """On a replacement worker, close jobs with no saved output or receipt.

        An old worker can no longer render once Modal starts this replacement.
        Any output, existing acknowledgment, or ambiguous claim leaves the
        batch untouched. The receipt is committed before history may see it.
        """
        marker = load_json(self.marker)
        if marker is None:
            return "no_batch"
        previous = marker.get("worker")
        if marker.get("reclaiming"):
            return "reclaiming"
        replaced = (previous is not None or prior_exists) and previous != worker
        if replaced:
            output = self.path / "output"
            if output.is_symlink() or (output.exists() and any(output.rglob("*"))):
                return "output_retained"
            pending = []
            for path in sorted(self.claims.glob("*.json")):
                claim = load_json(path)
                if not isinstance(claim, dict):
                    return "invalid_claim"
                if claim.get("scratch_epoch") != marker["epoch"]:
                    continue
                if claim.get("phase") == "reserved":
                    return "submission_unresolved"
                if claim.get("phase") != "accepted":
                    continue
                job = claim.get("job_id")
                if not isinstance(job, str) or not JOB.fullmatch(job):
                    return "invalid_claim"
                if load_json(self.receipts / (job + ".json")) is None:
                    if self.read_ack(job) is not None:
                        return "archive_unacknowledged"
                    pending.append(job)
            for job in pending:
                atomic_json(self.receipts / (job + ".json"),
                            {"id": job, "status": "failed", "outputs": [],
                             "error": {"message": "Generation interrupted", "code": "worker_interrupted"}})
            if pending:
                commit()
        # Commit the new worker identity before it can accept submissions.
        if previous != worker:
            atomic_json(self.marker, {**marker, "worker": worker})
            commit()
        return "interrupted_settled" if replaced and pending else "ready"

    def ready(self):
        epoch = self.current()
        if epoch is None:
            return False, "no_batch"
        if load_json(self.marker).get("reclaiming") is True:
            return True, "resume_reclamation"
        for path in sorted(self.claims.glob("*.json")):
            claim = load_json(path)
            if not isinstance(claim, dict):
                return False, "invalid_claim"
            if claim.get("scratch_epoch") != epoch:
                continue
            phase = claim.get("phase")
            if phase == "refused":
                continue
            job = claim.get("job_id")
            if phase != "accepted" or not isinstance(job, str) or not JOB.fullmatch(job):
                return False, "submission_unresolved"
            receipt = load_json(self.receipts / (job + ".json"))
            if not isinstance(receipt, dict) or receipt.get("id") != job or receipt.get("status") not in {"succeeded","failed","canceled"}:
                return False, "job_not_terminal"
            ack = self.read_ack(job)
            if not isinstance(ack, dict) or ack.get("job_id") != job or ack.get("claim") != path.stem or ack.get("epoch") != epoch or ack.get("status") != receipt["status"]:
                return False, "archive_unacknowledged"
            if receipt["status"] == "succeeded":
                if not isinstance(ack.get("outputs"), list) or not ack["outputs"] or any(
                    not isinstance(o, dict) or type(o.get("size_bytes")) is not int or o["size_bytes"] <= 0
                    or not isinstance(o.get("sha256"),str) or not re.fullmatch(r"[0-9a-f]{64}",o["sha256"])
                    for o in ack["outputs"]):
                    return False, "archive_manifest_missing"
            elif receipt.get("outputs"):
                return False, "partial_output_retained"
        return True, "verified"

    def reclaim(self, commit):
        """Only call before Comfy starts or after both child processes stop.
        Commit the verified retirement decision before deletion, then commit
        removal before dropping the epoch marker. Never reuse a partial batch.
        """
        ready, reason = self.ready()
        if not ready:
            return False, reason
        if self.path.is_symlink():
            raise RuntimeError("Unexpected scratch symlink")
        atomic_json(self.marker, {"epoch":self.current(),"reclaiming":True})
        commit()
        if self.path.exists():
            shutil.rmtree(self.path)
        commit()
        self.marker.unlink()
        commit()
        return True, "reclaimed"
