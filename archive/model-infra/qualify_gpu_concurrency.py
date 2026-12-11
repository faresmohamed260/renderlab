"""P4 (owner 2026-12-10, D9): one A10G, one render at a time vs two at once.

Opt-in measurement only. Isolated like qualify_isolated_gpu.py: deployed lab image and real
model files (read-only), local temporary state, no production state, secrets or endpoints.
Two separate ComfyUI processes share one GPU; each job gets distinct inputs so ComfyUI's
cache never skips work. Reports wall times, throughput gain and peak GPU memory.
"""
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.request import Request, urlopen

import modal

if modal.is_local():
    from modal_app import lab_image, models, GPU, COMFY
else:
    lab_image = modal.Image.debian_slim(python_version="3.12")
    models = modal.Volume.from_name("renderlab-models", environment_name="main")
    GPU = "A10G"
    COMFY = "/opt/ComfyUI"

app = modal.App("renderlab-p4-gpu-concurrency")
PORTS = (8188, 8190)


def wait_http(url, proc, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError("ComfyUI exited")
        try:
            with urlopen(url, timeout=5) as r:
                if r.status == 200:
                    return
        except OSError:
            pass
        time.sleep(1)
    raise TimeoutError("ComfyUI did not start")


@app.function(image=lab_image, gpu=GPU, cpu=4, memory=32768, volumes={"/models": models},
              timeout=1800, max_containers=1)
def measure():
    from PIL import Image
    root = Path("/opt/renderlab/registry")
    fibo = json.loads((root / "apps/fibo-generate/workflow.api.json").read_text())
    fibo["5"]["inputs"].update(prompt=json.dumps({"short_description": "A red cube on a white background."}),
                               width=512, height=512)
    fibo["6"]["inputs"]["steps"] = 8
    bire = json.loads((root / "apps/birefnet-remove-background/workflow.api.json").read_text())
    source = root / "models/birefnet/tests/fixtures/source.png"

    peak = {"mem": 0, "util": 0}
    stop = threading.Event()

    def sample():
        while not stop.is_set():
            try:
                out = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used,utilization.gpu",
                                               "--format=csv,noheader,nounits"], text=True).split(",")
                peak["mem"] = max(peak["mem"], int(out[0])); peak["util"] = max(peak["util"], int(out[1]))
            except Exception:
                pass
            time.sleep(0.5)

    counter = {"n": 0}

    def graph(kind, inputs_dir):
        counter["n"] += 1
        n = counter["n"]
        if kind == "fibo":
            g = json.loads(json.dumps(fibo))
            g["6"]["inputs"]["seed"] = 1000 + n
            g["8"]["inputs"]["filename_prefix"] = f"fibo-{n}"
            return g
        name = f"source-{n}.png"
        with Image.open(source) as im:  # one changed pixel: new input, so no cached result
            im = im.convert("RGB"); im.putpixel((0, 0), (n % 256, 0, 0)); im.save(inputs_dir / name)
        g = json.loads(json.dumps(bire))
        g["1"]["inputs"]["image"] = name
        g["6"]["inputs"]["filename_prefix"] = f"bire-{n}"
        return g

    def submit(port, g):
        body = json.dumps({"prompt": g, "client_id": uuid.uuid4().hex}).encode()
        with urlopen(Request(f"http://127.0.0.1:{port}/prompt", data=body,
                             headers={"Content-Type": "application/json"}), timeout=30) as r:
            return json.load(r)["prompt_id"]

    def done(port, pid, timeout=600):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with urlopen(f"http://127.0.0.1:{port}/history/{pid}", timeout=10) as r:
                h = json.load(r).get(pid)
            if h and h.get("status", {}).get("completed"):
                return "ok"
            if h and h.get("status", {}).get("status_str") == "error":
                return "error"
            time.sleep(0.2)
        return "timeout"

    def run(jobs):
        """jobs: list of (port, kind). All submitted at once; returns wall seconds and outcomes."""
        peak.update(mem=0, util=0)
        t = time.monotonic()
        ids = [(port, submit(port, graph(kind, dirs[port] / "input"))) for port, kind in jobs]
        results = [done(port, pid) for port, pid in ids]
        return round(time.monotonic() - t, 2), results, peak["mem"], peak["util"]

    models.reload()
    tmp = Path(tempfile.mkdtemp(prefix="renderlab-p4-"))
    dirs, procs = {}, []
    threading.Thread(target=sample, daemon=True).start()
    report = {}
    try:
        for port in PORTS:
            d = tmp / str(port); dirs[port] = d
            for sub in ("input", "output", "user"):
                (d / sub).mkdir(parents=True)
            procs.append(subprocess.Popen([sys.executable, COMFY + "/main.py", "--listen", "127.0.0.1",
                "--port", str(port), "--input-directory", str(d / "input"), "--output-directory",
                str(d / "output"), "--user-directory", str(d / "user"), "--disable-auto-launch"], cwd=COMFY,
                stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT))
        for port, proc in zip(PORTS, procs):
            wait_http(f"http://127.0.0.1:{port}/system_stats", proc, 300)
        a, b = PORTS
        for kind in ("bire", "fibo"):
            report[kind + " warm-up (load model) A"] = run([(a, kind)])
            report[kind + " warm-up (load model) B"] = run([(b, kind)])
            report[kind + " 1 alone"] = run([(a, kind)])
            report[kind + " 1 alone (again)"] = run([(a, kind)])
            report[kind + " 2 queued on one ComfyUI"] = run([(a, kind), (a, kind)])
            report[kind + " 2 at once (two ComfyUI)"] = run([(a, kind), (b, kind)])
        report["mixed fibo+bire queued on one ComfyUI"] = run([(a, "fibo"), (a, "bire")])
        report["mixed fibo+bire at once (two ComfyUI)"] = run([(a, "fibo"), (b, "bire")])
        report["gpu"] = subprocess.check_output(["nvidia-smi", "--query-gpu=name,memory.total",
                                                 "--format=csv,noheader"], text=True).strip()
    finally:
        stop.set()
        for proc in procs:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill(); proc.wait()
        shutil.rmtree(tmp, ignore_errors=True)
    return report


@app.local_entrypoint()
def main(execute: bool = False):
    if not execute:
        print("Dry run: BiRefNet and FIBO, 1 alone vs 2 queued vs 2 at once on one A10G (isolated)")
        return
    for name, value in measure.remote().items():
        print("RESULT", name, "=>", value)
