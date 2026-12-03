#!/usr/bin/env python3
"""Read-only RenderLab preflight, adapted from Freefield tools/doctor.py (MIT, b9540bc7).

Local checks never start Modal containers. --remote checks deployed CPU inventory;
it reads no secret values and does not start the GPU.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "workflow-registry"
PACKS = REGISTRY / "packs"


def command(args, cwd=ROOT, timeout=45):
    try:
        return subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout).returncode
    except (OSError, subprocess.TimeoutExpired):
        return 127


def check_pack(name):
    path = PACKS / (name + ".json")
    if not path.is_file():
        return "unknown pack"
    try:
        pack = json.loads(path.read_text(encoding="utf-8"))
        models = pack["models"]
        if not models:
            return "empty model list"
        for item in models:
            if not re.fullmatch(r"[0-9a-f]{40}", item.get("revision", "")):
                return "model revision is not pinned"
            if not item.get("repo") or not item.get("file") or not item.get("dir"):
                return "incomplete model declaration"
    except (ValueError, KeyError, TypeError):
        return "invalid pack"
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pack", action="append", help="check named pack (default: all)")
    parser.add_argument("--remote", action="store_true", help="check deployed CPU inventory; no GPU")
    args = parser.parse_args(argv)
    failures = 0

    def report(label, good, remedy):
        nonlocal failures
        print(("OK " if good else "FAIL ") + label)
        if not good:
            failures += 1
            print("    " + remedy)

    code = command(["node", "--version"])
    report("Node >=22.6", code == 0 and (REGISTRY / "node_modules" / "@comfyorg" / "sdk").exists(),
           "Install Node >=22.6 and run npm ci in workflow-registry.")
    report("Registry validation", command(["npm.cmd" if os.name == "nt" else "npm", "run", "validate"],
                                          cwd=REGISTRY) == 0,
           "Run npm run validate in workflow-registry and fix the reported workflow errors.")
    packs = args.pack or sorted(p.stem for p in PACKS.glob("*.json") if p.name != "index.json")
    for name in packs:
        error = check_pack(name)
        report("Pack " + name, error is None, error or "Inspect the pack.")
    report("Modal CLI", command([sys.executable, "-m", "modal", "--version"]) == 0,
           "Install the Modal CLI in this Python environment.")
    if args.remote:
        if not os.environ.get("MODAL_PROFILE"):
            print("INFO MODAL_PROFILE is unset; Modal will use its active profile.")
        for name in packs:
            code = command([sys.executable, str(REGISTRY / "stage-pack.py"), name, "--status"],
                           timeout=180)
            report("CPU inventory " + name, code == 0,
                   "Check the intended Modal profile and run stage-pack.py " + name + " --status.")
    print(f"{failures} blocking problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

