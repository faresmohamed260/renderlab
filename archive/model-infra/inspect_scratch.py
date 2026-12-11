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
    return not any(c.get("App Name",c.get("app_name")) in {"renderlab-inference", "renderlab-history"} for c in active)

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
    quarantines=[]
    if "quarantine" in root_names:
        from scratch_lifecycle import EPOCH
        for item in state.listdir("quarantine"):
            epoch=item.path.rstrip("/").split("/")[-1]
            if not EPOCH.fullmatch(epoch):continue
            metadata=read(state,"quarantine/"+epoch+"/manifest.json")
            if not isinstance(metadata,dict) or metadata.get("state")!="reclaimed":
                quarantines.append({"epoch":epoch,"state":metadata.get("state") if isinstance(metadata,dict) else "unknown",
                                    "reason":metadata.get("reason") if isinstance(metadata,dict) else "missing_manifest",
                                    "auto_reclaim":metadata.get("auto_reclaim") is True if isinstance(metadata,dict) else False})
    if marker is None:
        if "scratch-v1" in root_names:
            return {"status": "retained", "reason": "scratch_without_epoch"}
        return {"status": "no_batch", **({"quarantines":quarantines} if quarantines else {})}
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
                evidence=read(state,"recovery/"+job+".json")
                if evidence is not None:atomic_json(root/"recovery"/(job+".json"),evidence)
            ok, reason = batch.ready()
            if not ok:
                blockers.append({"claim": name, "job": job, "reason": reason})
            local.unlink()
        if not idle():
            raise RuntimeError("Service became active during inspection; discard snapshot")
        return {"status": "retained" if blockers else "eligible_on_next_worker_boot",
                "epoch": epoch, "blockers": blockers,
                "interrupted_reclamation": marker.get("reclaiming") is True,
                **({"quarantines":quarantines} if quarantines else {})}

if __name__ == "__main__":
    print(json.dumps(inspect(), indent=2))
