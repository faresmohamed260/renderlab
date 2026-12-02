"""Operator-only model management through deployed Modal functions (no GPU)."""
import argparse
import json
from pathlib import Path
import modal

p=argparse.ArgumentParser()
p.add_argument("pack")
g=p.add_mutually_exclusive_group()
g.add_argument("--status",action="store_true",help="Inspect installed files on CPU.")
g.add_argument("--check-hub",action="store_true",help="Inspect files and probe pinned Hugging Face access on CPU.")
g.add_argument("--execute",action="store_true",help="Download missing files explicitly.")
args=p.parse_args()
folder=Path(__file__).resolve().parent/"packs"
if not args.pack or not all(c.isalnum() or c=="-" for c in args.pack):
    raise SystemExit("Invalid pack name")
pack=json.loads((folder/(args.pack+".json")).read_text(encoding="utf-8"))
if args.status or args.check_hub:
    f=modal.Function.from_name("renderlab-inference","inspect_models",environment_name="main")
    result=f.remote(args.pack,args.check_hub)
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["ready"] else 1)
if args.execute:
    f=modal.Function.from_name("renderlab-inference","download_pack",environment_name="main")
    result=f.remote(args.pack)
    print(json.dumps(result,indent=2))
    if result["fetched"]:
        print("Model volume changed. Recycle the idle inference GPU before using newly staged weights.")
    raise SystemExit(0 if not result["failed"] and result["inventory"]["ready"] else 1)
for m in pack["models"]:
    print(m["dir"],m["file"],m["revision"],flush=True)
