"""Run or retrieve isolated RenderLab qualifications; adapted from Freefield lab/lab_modal.py."""
import argparse
import json
import re
import sys
import uuid
from pathlib import Path
import modal

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "model-infra"))
sys.path.insert(0, str(ROOT / "lab"))
from preparation_contract import qualification_cases
from shards import split_cases


def pull(run_id):
    if not re.fullmatch(r"[a-z0-9-]{1,80}", run_id):
        raise ValueError("Invalid run ID")
    volume = modal.Volume.from_name("renderlab-lab", environment_name="main")
    children = [e.path.strip("/") for e in volume.listdir("/")]
    parts = sorted((name for name in children if re.fullmatch(re.escape(run_id) + r"-s[0-9]+", name)),
                   key=lambda name: int(name.rsplit("-s", 1)[1]))
    parts = parts or [run_id]
    dest = ROOT / "lab" / "results" / run_id
    dest.mkdir(parents=True, exist_ok=True)
    rows, metas = [], []
    for part in parts:
        for entry in volume.iterdir(part, recursive=True):
            if int(entry.type) != 1:
                continue
            rel = Path(entry.path.lstrip("/")).relative_to(part)
            if ".." in rel.parts:
                raise ValueError("Unexpected result path")
            if rel.as_posix() == "results.jsonl":
                rows.extend(json.loads(line) for line in b"".join(volume.read_file(entry.path)).splitlines() if line)
            elif rel.as_posix() == "run.json":
                metas.append(json.loads(b"".join(volume.read_file(entry.path))))
            else:
                target = dest / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("wb") as out:
                    for chunk in volume.read_file(entry.path):
                        out.write(chunk)
    if not metas:
        raise ValueError("No completed run metadata found")
    (dest / "results.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    (dest / "run.json").write_text(json.dumps({"gpu": metas[0].get("gpu"), "cases": len(rows),
        "started": min((m.get("started", "") for m in metas)), "shards": parts}, indent=2), encoding="utf-8")
    from review import main as review
    review([str(dest)])
    print("Review:", dest / "review.html", flush=True)
    return dest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", nargs="+", help="Case IDs, default all")
    parser.add_argument("--shards", type=int, default=1, help="Sequential dependency-aware groups")
    parser.add_argument("--execute", action="store_true", help="Run paid isolated GPU qualification")
    parser.add_argument("--pull", metavar="RUN_ID", help="Retrieve results and render local HTML review (CPU)")
    args = parser.parse_args(argv)
    if args.pull:
        if args.execute or args.only or args.shards != 1:
            parser.error("--pull cannot be combined with run options")
        pull(args.pull)
        return 0
    cases = qualification_cases()
    selected = set(args.only or [c["id"] for c in cases])
    groups = split_cases(cases, selected, args.shards)
    for i, group in enumerate(groups, 1):
        print("Shard", i, ":", ", ".join(c["id"] for c in group), flush=True)
    if not args.execute:
        return 0
    run_id = "qualification-" + uuid.uuid4().hex
    print("RUN_ID=" + run_id, flush=True)
    function = modal.Function.from_name("renderlab-inference", "qualify", environment_name="main")
    results = []
    # Single lab writer: sequential shards avoid concurrent Modal Volume commits.
    for i, group in enumerate(groups, 1):
        part = run_id + ("-s" + str(i) if len(groups) > 1 else "")
        for row in function.remote(part, [c["id"] for c in group]):
            results.append(row)
            print(json.dumps({k: row.get(k) for k in
                ("id", "status", "seconds", "peak_vram_gb", "error", "files")}), flush=True)
    print("Results stored in renderlab-lab/" + run_id, flush=True)
    return 0 if results and all(row["status"] == "ok" for row in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
