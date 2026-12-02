"""Build packs with Freefield's unmodified catalog.py and preserve pinned revisions."""
import json
from pathlib import Path
from tools.catalog import build_packs, load_apps, ROOT

def main():
    packs = build_packs(load_apps())
    pins = json.loads((ROOT / "model-revisions.json").read_text(encoding="utf-8"))
    folder = ROOT / "packs"
    folder.mkdir(exist_ok=True)
    for name, pack in packs.items():
        for model in pack["models"]:
            revision = pins.get(model["repo"])
            if not revision or len(revision) != 40 or any(c not in "0123456789abcdef" for c in revision):
                raise ValueError(f"Missing pinned revision for {model['repo']}")
            model["revision"] = revision
        (folder / f"{name}.json").write_text(json.dumps(pack, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
        print(name, len(pack["models"]), "files", pack["download_gb"], "GB")
if __name__ == "__main__":
    main()
