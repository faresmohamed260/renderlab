"""P2 read-only trusted Modal bridge. Never starts an inference job."""
import json
import os
from datetime import datetime, timezone
from pathlib import Path

def main():
    result = dict(status="error", handles=False, files=None, expected=6,
                  checkedAt=datetime.now(timezone.utc).isoformat(),
                  inventory="Not verified", message="Modal connection check failed.")
    try:
        import modal
        os.environ.setdefault("MODAL_PROFILE", "faresmohamed260")
        for app, fn in (("renderlab-history", "history_action"),
                        ("renderlab-inference", "prepare_workflow"),
                        ("renderlab-inference", "inspect_models")):
            modal.Function.from_name(app, fn, environment_name="main").hydrate()
        result["handles"] = True
        result["status"] = "partial"
        packs = Path(__file__).resolve().parents[3] / "workflow-registry" / "packs"
        expected = {}
        by_pack = {}
        for name in ("birefnet", "fibo-2", "fibo-2-lite"):
            by_pack[name]={}
            for item in json.loads((packs / (name + ".json")).read_text(encoding="utf-8"))["models"]:
                key=item["dir"] + "/" + Path(item["file"]).name
                expected[key] = round(item["gb"] * 1_000_000_000)
                by_pack[name][key]=expected[key]
        result["expected"] = len(expected)
        volume = modal.Volume.from_name("renderlab-models", environment_name="main")
        actual = {}
        for folder in sorted({name.split("/")[0] for name in expected}):
            for entry in volume.listdir(folder):
                actual[entry.path.lstrip("/")] = entry.size
        result["files"] = sum(actual.get(p) == n for p, n in expected.items())
        result["packs"]=[{"id":name,"files":sum(actual.get(p)==n for p,n in items.items()),"expected":len(items)} for name,items in by_pack.items()]
        result["status"] = "partial"
        try:
            inventory=modal.Function.from_name("renderlab-inference","inspect_models",environment_name="main")
            # One representative read-only RPC; never download or activate GPU.
            call=inventory.spawn("birefnet")
            answer=call.get(timeout=18)
            result["inventory"]="Reachable" if answer.get("ready") else "Pack not ready"
            if answer.get("ready") and result["files"]==len(expected):
                result["status"]="ready"
            result["message"]="Native handles, checkpoint sizes and representative CPU inventory checked."
        except Exception:
            result["inventory"]="Unavailable"
            result["message"]="Checkpoint sizes checked; CPU inventory RPC did not complete."
    except Exception:
        # No raw SDK exceptions, credentials, account metadata, or file paths in browser payloads.
        if result["handles"]:
            result["message"] = "Native handles resolved; model volume inspection did not complete."
    print(json.dumps(result, ensure_ascii=True))

if __name__ == "__main__":
    main()
