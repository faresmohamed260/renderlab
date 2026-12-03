#!/usr/bin/env python3
"""Measured GPU compatibility, adapted from Freefield lab/review.py --tiers (MIT, b9540bc7).

Only real, isolated lab results are recorded. Unknown GPUs and variants remain unknown.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "lab" / "gpu-compatibility.json"


def add_run(doc, run_id, meta, rows):
    gpu = meta.get("gpu")
    if not isinstance(gpu, str) or not gpu.strip():
        raise ValueError("Run does not identify its GPU")
    entries = doc.setdefault("measurements", {})
    for row in rows:
        if not row.get("app") or not row.get("id"):
            raise ValueError("Malformed lab result")
        key = "|".join((row["app"], row.get("variant", "full"), gpu, row["id"]))
        entries[key] = {"app": row["app"], "variant": row.get("variant", "full"),
                        "gpu": gpu, "case": row["id"], "run": run_id,
                        "status": row["status"], "seconds": row.get("seconds"),
                        "peak_vram_gb": row.get("peak_vram_gb"),
                        "offloaded": row.get("offloaded"),
                        "error": row.get("error"),
                        **({"bound_weights":row["bound_weights"]} if row.get("bound_weights") else {})}
    return doc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", action="append", required=True, help="completed renderlab-lab run ID")
    args = ap.parse_args(argv)
    import modal
    volume = modal.Volume.from_name("renderlab-lab", environment_name="main")
    doc = json.loads(MAP.read_text(encoding="utf-8")) if MAP.exists() else {"version": 1, "measurements": {}}
    for run_id in args.run:
        if not re.fullmatch(r"[a-z0-9-]{1,80}", run_id):
            raise ValueError("Invalid run ID")
        meta = json.loads(b"".join(volume.read_file(run_id + "/run.json")))
        rows = [json.loads(line) for line in b"".join(volume.read_file(run_id + "/results.jsonl")).splitlines() if line]
        add_run(doc, run_id, meta, rows)
    MAP.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"{len(doc['measurements'])} measured case/GPU combinations; unsupported tiers remain unknown")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

