#!/usr/bin/env python3
"""Fetch exact pinned ComfyUI nodes and check RenderLab graphs (CPU only).

Adapted from Freefield infra/modal_app.py::object_info and tools/ci_comfyui.sh
(MIT, b9540bc7). --ci checks the committed snapshot without Modal access.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "tools" / "object_info.json"


def check_nodes(info):
    problems = []
    if not isinstance(info, dict) or not info:
        return ["Node definitions are empty or invalid"]
    for app in sorted((ROOT / "apps").glob("*/app.json")):
        manifest = json.loads(app.read_text(encoding="utf-8"))
        graph = app.parent / manifest.get("workflow", "workflow.api.json")
        if not graph.exists():
            problems.append(f"{app.parent.name}: workflow missing")
            continue
        for node_id, node in json.loads(graph.read_text(encoding="utf-8")).items():
            kind = node["class_type"]
            if kind not in info:
                problems.append(f"{app.parent.name}/{node_id}: missing node {kind}")
                continue
            declared = info[kind].get("input", {})
            fields = set(declared.get("required", {})) | set(declared.get("optional", {})) | set(declared.get("hidden", {}))
            for name in node.get("inputs", {}):
                if name in fields:
                    continue
                base, dot, child = name.partition(".")
                spec = (declared.get("required", {}).get(base) or
                        declared.get("optional", {}).get(base))
                dynamic = (dot and isinstance(spec, list) and spec[0] == "COMFY_AUTOGROW_V3"
                           and child in spec[1].get("template", {}).get("names", []))
                if not dynamic:
                    problems.append(f"{app.parent.name}/{node_id}: unknown {kind}.{name}")
    return problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--ci", action="store_true", help="check committed snapshot locally")
    group.add_argument("--save", action="store_true", help="update snapshot from deployed CPU image")
    group.add_argument("--remote-validate", action="store_true", help="queue and cancel placeholders on isolated CPU")
    args = parser.parse_args(argv)
    if args.ci:
        info = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    else:
        # The tool app is not deployed: start it for this one call (CPU only).
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model-infra"))
        import modal_app
        function = modal_app.validate_workflows if args.remote_validate else modal_app.object_info
        with modal_app.app.run(environment_name="main"):
            result = function.remote()
        if args.remote_validate:
            print(result["output"])
            return 0 if result["passed"] else 1
        info = result if isinstance(result, dict) else json.loads(result)
    issues = check_nodes(info)
    print(f"{len(info)} node definitions, {len(issues)} graph problems")
    for item in issues:
        print("FAIL " + item)
    if issues:
        return 1
    if args.save:
        # Commit only definitions used by the registry. The remote extractor
        # sees all installed nodes; a new graph requires a fresh snapshot.
        used = set()
        for app in (ROOT / "apps").glob("*/app.json"):
            manifest = json.loads(app.read_text(encoding="utf-8"))
            graph = app.parent / manifest.get("workflow", "workflow.api.json")
            if graph.exists():
                used.update(n["class_type"] for n in json.loads(graph.read_text(encoding="utf-8")).values())
        selected = {name: info[name] for name in sorted(used)}
        SNAPSHOT.write_text(json.dumps(selected, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Saved {len(selected)} used node definitions to {SNAPSHOT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

