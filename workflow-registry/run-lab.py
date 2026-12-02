"""Run the adopted Freefield laboratory on demand. Explicit execution only."""
import argparse
import json
import uuid
import sys
import modal
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument("--only",nargs="+",help="Choose case IDs; default: all cases.")
p.add_argument("--execute",action="store_true",help="Actually run paid GPU qualification.")
args=p.parse_args()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "model-infra"))
from preparation_contract import qualification_cases
cases=qualification_cases()
if args.only and not set(args.only).issubset({c["id"] for c in cases}):
    raise SystemExit("Unknown qualification case")
for c in cases:
    if not args.only or c["id"] in args.only:
        print(c["id"],c["app"],flush=True)
if not args.execute:
    raise SystemExit(0)
run_id="qualification-"+uuid.uuid4().hex
print("RUN_ID="+run_id,flush=True)
f=modal.Function.from_name("renderlab-inference","qualify",environment_name="main")
results=f.remote(run_id,args.only)
for r in results:
    print(json.dumps({k:r.get(k) for k in ("id","status","seconds","peak_vram_gb","error","files")}),flush=True)
print("Results stored in Modal volume renderlab-lab/"+run_id,flush=True)
raise SystemExit(0 if all(r["status"]=="ok" for r in results) else 1)
