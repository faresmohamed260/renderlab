"""Opt-in live Modal Volume qualification, using an ephemeral isolated CPU mount.
Never mounts production scratch/history, never launches inference or deletes user data.
"""
import argparse
import hashlib
import json
import sys
import uuid
from pathlib import Path
import modal

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute:
        print("Dry run: isolated ephemeral Modal volume, no production volumes, CPU only.")
        return
    if sys.version_info[:2] != (3, 12):
        raise SystemExit("Use local Python 3.12 with Modal installed, matching the serialized worker image.")
    with modal.Volume.ephemeral(environment_name="main") as volume:
        app = modal.App("renderlab-isolated-scratch-qualification")
        image = (modal.Image.debian_slim(python_version="3.12")
                 .add_local_file(ROOT / "scratch_lifecycle.py", "/opt/qualification/scratch_lifecycle.py", copy=True)
                 .add_local_file(ROOT / "submission_keys.py", "/opt/qualification/submission_keys.py", copy=True))
        @app.function(image=image, serialized=True, volumes={"/isolated": volume},
                      cpu=1, memory=512, timeout=120, single_use_containers=True)
        def check(stage, epoch=None):
            import sys
            sys.path.insert(0, "/opt/qualification")
            from scratch_lifecycle import ScratchBatch
            from submission_keys import atomic_json, load_json
            from pathlib import Path
            import hashlib
            import uuid
            root = Path("/isolated")
            claims = root / "submission-keys"
            receipts = root / "receipts"
            acks = root / "acks"
            recovery = root / "recovery"
            for directory in (claims, receipts, acks, recovery):
                directory.mkdir(exist_ok=True)
            def read_ack(job):
                return load_json(acks / (job + ".json"))
            batch = ScratchBatch(root, claims, receipts, read_ack)
            source = b"isolated synthetic input"
            result = b"isolated synthetic output"
            digest = hashlib.sha256(result).hexdigest()
            if stage == "interrupt":
                assert batch.current() is None
                epoch = batch.ensure()
                atomic_json(batch.marker, {"epoch": epoch, "worker": "previous-test-worker"})
                atomic_json(claims / "reserved.json", {"scratch_epoch": epoch, "phase": "reserved"})
                for name, data in (("input/source.bin", source), ("output/result.bin", result), ("proxy/state.bin", b"proxy state")):
                    f = batch.path / name
                    f.parent.mkdir(parents=True, exist_ok=True)
                    f.write_bytes(data)
                volume.commit()
                assert batch.reconcile_interrupted("replacement-test-worker", volume.commit, prior_exists=True) == "output_retained"
                calls = 0
                def interrupt_after_move():
                    nonlocal calls
                    calls += 1
                    volume.commit()
                    if calls == 2:
                        raise RuntimeError("injected after committed relocation")
                try:
                    batch.quarantine(interrupt_after_move, "output_retained")
                except RuntimeError as e:
                    assert str(e) == "injected after committed relocation"
                else:
                    raise AssertionError("injected interruption not observed")
                assert load_json(batch.marker)["quarantining"]
                assert not batch.path.exists()
                return {"epoch": epoch, "committed_move": True, "sha256": digest}
            if stage == "resume":
                assert batch.current() == epoch
                assert batch.reconcile_interrupted("fresh-test-worker", volume.commit, prior_exists=True) == "resume_quarantine"
                assert batch.quarantine(volume.commit, "output_retained") == (True, "quarantined")
                dest = root / "quarantine" / epoch / "scratch-v1"
                assert (dest / "input/source.bin").read_bytes() == source
                assert (dest / "output/result.bin").read_bytes() == result
                assert (dest / "proxy/state.bin").read_bytes() == b"proxy state"
                assert batch.reclaim_quarantined(volume.commit) == [(epoch, "operator_review_required")]
                new = batch.ensure()
                assert new != epoch and batch.ready()[0]
                volume.commit()
                return {"epoch": epoch, "new_epoch": new, "preserved": True, "review_only": True}
            if stage == "verify":
                assert batch.current() != epoch
                dest = root / "quarantine" / epoch / "scratch-v1"
                assert (dest / "input/source.bin").read_bytes() == source
                assert hashlib.sha256((dest / "output/result.bin").read_bytes()).hexdigest() == digest
                assert (dest / "proxy/state.bin").read_bytes() == b"proxy state"
                assert load_json(dest.parent / "manifest.json")["state"] == "retained"
                assert batch.reclaim_quarantined(volume.commit) == [(epoch, "operator_review_required")]
                return {"epoch": epoch, "fresh_mount_verified": True, "sha256": digest, "preserved": True}
            raise ValueError("Unknown qualification stage")
        with app.run(environment_name="main"):
            first = check.remote("interrupt")
            print(json.dumps(first), flush=True)
            second = check.remote("resume", first["epoch"])
            print(json.dumps(second), flush=True)
            third = check.remote("verify", first["epoch"])
            print(json.dumps(third), flush=True)
            assert third["sha256"] == first["sha256"]
    print("PASS live isolated Modal scratch relocation, interrupted commit resume and fresh mount verification; no production mount.", flush=True)

if __name__ == "__main__":
    main()