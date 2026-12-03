"""Read committed scratch-control metadata without starting inference or mutating Modal volumes."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
import modal
from scratch_lifecycle import ScratchBatch
from submission_keys import atomic_json

def idle():
    active = json.loads(subprocess.check_output(
        [sys.executable, "-m", "modal", "container", "list", "--json"], encoding="utf-8"))
    return not any(c.get("App Name") in {"renderlab-inference", "renderlab-history"} for c in active)

def read(volume, path):
    try:
        return json.loads(b"".join(volume.read_file(path)))
    except FileNotFoundError:
        return None

def inspect():
    if not idle():
        raise RuntimeError("Wait for inference and history to be idle before inspecting committed scratch")
    state = modal.Volume.from_name("renderlab-inference-state", environment_name="main")
    history = modal.Volume.from_name("renderlab-history-state", environment_name="main")
    marker = read(state, "scratch-epoch.json")
    root_names = {e.path.rstrip("/").split("/")[-1] for e in state.listdir("/")}
    if marker is None:
        if "scratch-v1" in root_names:
            return {"status": "retained", "reason": "scratch_without_epoch"}
        return {"status": "no_batch"}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        atomic_json(root / "scratch-epoch.json", marker)
        claims = root / "claims"
        receipts = root / "receipts"
        claims.mkdir()
        receipts.mkdir()
        blockers = []
        # Snapshot metadata only; never download media, user data or model weights.
        batch = ScratchBatch(root, claims, receipts, lambda job: read(history, "acks/" + job + ".json"))
        epoch = batch.current()
        for entry in state.listdir("submission-keys"):
            name = entry.path.rstrip("/").split("/")[-1]
            if not name.endswith(".json"):
                continue
            claim = read(state, "submission-keys/" + name)
            if not isinstance(claim, dict):
                blockers.append({"claim": name, "reason": "invalid_claim"})
                continue
            if claim.get("scratch_epoch") != epoch:
                continue
            local = claims / name
            atomic_json(local, claim)
            job = claim.get("job_id")
            from scratch_lifecycle import JOB
            if isinstance(job, str) and JOB.fullmatch(job):
                receipt = read(state, "receipts/" + job + ".json")
                if receipt is not None:
                    atomic_json(receipts / (job + ".json"), receipt)
            ok, reason = batch.ready()
            if not ok:
                blockers.append({"claim": name, "job": job, "reason": reason})
            local.unlink()
        if not idle():
            raise RuntimeError("Service became active during inspection; discard snapshot")
        return {"status": "retained" if blockers else "eligible_on_next_worker_boot",
                "epoch": epoch, "blockers": blockers,
                "interrupted_reclamation": marker.get("reclaiming") is True}

if __name__ == "__main__":
    print(json.dumps(inspect(), indent=2))
