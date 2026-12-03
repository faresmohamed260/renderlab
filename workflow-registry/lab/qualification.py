"""Shared isolated qualification routine; independent of the selected Modal GPU."""
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

def wait_http(url,proc,timeout=180):
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        if proc.poll() is not None:raise RuntimeError("ComfyUI exited")
        try:
            with urlopen(url,timeout=5) as response:
                if response.status==200:return
        except OSError:pass
        time.sleep(1)
    raise TimeoutError("ComfyUI did not start")

def run_qualification(run_id, only, models, lab_volume, COMFY="/opt/ComfyUI"):
    import json
    sys.path.insert(0, "/opt/renderlab")
    sys.path.insert(0, "/opt/renderlab/lab")
    from core import Lab, in_run_order, models_for_cases
    from pack_runtime import load_pack, inspect_pack
    if not re.fullmatch(r"[a-z0-9-]{1,80}", run_id):
        raise ValueError("Invalid run ID")
    lab_volume.reload()
    dest = Path("/lab", run_id)
    if dest.exists():
        raise ValueError("Run ID already exists")
    from preparation_contract import qualification_cases
    apps_dir = Path("/opt/renderlab/registry/apps")
    cases = qualification_cases()
    if only is not None:
        if not set(only).issubset({c["id"] for c in cases}):
            raise ValueError("Unknown qualification case")
        cases = [c for c in cases if c["id"] in only]
    if not cases:
        raise ValueError("No selected cases")
    # No implicit model downloads. Fail preflight rather than spending time on missing weights.
    models.reload()
    for c in cases:
        manifest = json.loads((apps_dir / c["app"] / "app.json").read_text(encoding="utf-8"))
        pack_name = manifest["pack"] + ("-lite" if c.get("variant") == "lite" else "")
        pack = load_pack("/opt/renderlab/packs", pack_name)
        if not inspect_pack(pack, "/models")["ready"]:
            raise RuntimeError(f"Stage pack {pack_name} before qualification")
    needed = models_for_cases(cases, apps_dir)
    for m in needed:
        if not (Path("/models") / m["dir"] / m["file"].rsplit("/", 1)[-1]).is_file():
            raise RuntimeError("Missing case dependency: " + m["file"])
    import tempfile
    with tempfile.TemporaryDirectory() as scratch:
        work = Path(scratch)
        for n in ("input", "output", "user"):
            (work / n).mkdir()
        log = work / "comfy.log"
        with log.open("w", encoding="utf-8") as stream:
            proc = subprocess.Popen([sys.executable, f"{COMFY}/main.py", "--listen", "127.0.0.1", "--port", "8188",
                "--input-directory", str(work/"input"), "--output-directory", str(work/"output"),
                "--user-directory", str(work/"user")], cwd=COMFY, stdout=stream, stderr=subprocess.STDOUT)
            try:
                wait_http("http://127.0.0.1:8188/system_stats", proc)
                lab = Lab("http://127.0.0.1:8188", work/"input", work/"output", dest,
                    apps_dir=apps_dir, assets_dir=Path("/opt/renderlab/registry/models"),
                    on_case_done=lab_volume.commit, comfy_pid=proc.pid, comfy_log=log)
                results = lab.run_all(in_run_order(cases))
                lab_volume.commit()
                return results
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
