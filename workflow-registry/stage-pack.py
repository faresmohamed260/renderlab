"""Operator-only download through existing Modal staging function. No GPU."""
import argparse
import json
from pathlib import Path
import modal

p=argparse.ArgumentParser()
p.add_argument("pack")
p.add_argument("--execute",action="store_true",help="Actually download; default is plan only.")
args=p.parse_args()
folder=Path(__file__).resolve().parent/"packs"
if not args.pack or not all(c.isalnum() or c=="-" for c in args.pack):
    raise SystemExit("Invalid pack name")
pack=json.loads((folder/(args.pack+".json")).read_text(encoding="utf-8"))
f=None
if args.execute:
    f=modal.Function.from_name("renderlab-inference","stage_model",environment_name="main")
for m in pack["models"]:
    print(m["dir"],m["file"],m["revision"],flush=True)
    if f:
        result=f.remote(m["repo"],m["file"],m["revision"],m["dir"])
        if result["bytes"] != round(m["gb"]*1e9):
            raise RuntimeError("Model size mismatch")
        print("PASS",result["bytes"],flush=True)
