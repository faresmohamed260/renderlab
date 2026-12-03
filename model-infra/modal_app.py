"""RenderLab inference only. Adapted from Freefield, MIT (see THIRD_PARTY_LICENSE).
Single GPU, single ComfyUI queue; no application backend or external scheduler.
"""
import os
import subprocess
import sys
import time
import threading
from pathlib import Path
from urllib.request import urlopen

import modal
import re

COMFY = "/opt/ComfyUI"
DATA = "/data"
COMFY_REV = "dea870e1a36614b3614c0008a820734d0fecdf4f"
PROXY_VERSION = "0.1.6"
APP = "renderlab-inference"
GPU = os.environ.get("RENDERLAB_GPU", "A10G")
app = modal.App(APP)
models = modal.Volume.from_name("renderlab-models", create_if_missing=True, environment_name="main")
state = modal.Volume.from_name("renderlab-inference-state", create_if_missing=True, environment_name="main")
secret = modal.Secret.from_name("renderlab-inference-auth", environment_name="main")
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
if modal.is_local():
    from pack_runtime import custom_nodes
registry = root.parent / "workflow-registry"
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("git", "ffmpeg", "libgl1", "libglib2.0-0")
    .run_commands(
        f"git clone https://github.com/Comfy-Org/ComfyUI.git {COMFY}",
        f"git -C {COMFY} checkout {COMFY_REV}",
        "pip install torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu128",
        f"pip install -r {COMFY}/requirements.txt",
        "pip check",
    )
    .pip_install(f"comfy-api-proxy=={PROXY_VERSION}", "aiohttp", "huggingface_hub[hf-xet]")
)
# Freefield's pack-driven installation pattern. Pins are validated before shell use.
for repo, revision in (custom_nodes(registry / "packs") if modal.is_local() else {}).items():
    name = repo.rsplit("/", 1)[-1].removesuffix(".git")
    target = f"{COMFY}/custom_nodes/{name}"
    image = image.run_commands(
        f"git clone {repo} {target} && git -C {target} checkout {revision}",
        f"if [ -f {target}/requirements.txt ]; then pip install -r {target}/requirements.txt; fi",
        "pip check",
    )
image = (
    image
    .add_local_file(str(root / "gateway.py"), "/opt/renderlab/gateway.py")
    .add_local_file(str(root / "recovery_evidence.py"), "/opt/renderlab/recovery_evidence.py")
    .add_local_file(str(root / "model_manager.py"), "/opt/renderlab/model_manager.py")
    .add_local_file(str(root / "submission_keys.py"), "/opt/renderlab/submission_keys.py")
    .add_local_file(str(root / "scratch_lifecycle.py"), "/opt/renderlab/scratch_lifecycle.py")
    .add_local_file(str(root / "extra_model_paths.yaml"), f"{COMFY}/extra_model_paths.yaml")
)

def wait_http(url, proc, timeout=600):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Process exited: {proc.returncode}")
        try:
            with urlopen(url, timeout=5) as res:
                if res.status == 200:
                    return
        except OSError:
            pass
        time.sleep(1)
    raise TimeoutError(f"Service not ready: {url}")

# From Freefield's CPU object_info workflow. This is the exact inference image,
# including pinned custom nodes, but has no GPU and no model/state volumes.
cpu_image = (image
    .add_local_dir(str(registry / "tools"), "/opt/renderlab/registry/tools")
    .add_local_dir(str(registry / "apps"), "/opt/renderlab/registry/apps")
    .add_local_dir(str(registry / "lite"), "/opt/renderlab/registry/lite"))

@app.function(image=cpu_image, cpu=4, memory=8192, timeout=1800,
              min_containers=0, max_containers=1)
def object_info():
    """Return node definitions from the pinned ComfyUI image on CPU."""
    import json
    import tempfile
    with tempfile.TemporaryDirectory() as scratch:
        for name in ("input", "output", "user"):
            Path(scratch, name).mkdir()
        proc = subprocess.Popen([sys.executable, f"{COMFY}/main.py", "--cpu",
            "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch",
            "--input-directory", scratch + "/input",
            "--output-directory", scratch + "/output",
            "--user-directory", scratch + "/user"], cwd=COMFY)
        try:
            wait_http("http://127.0.0.1:8188/object_info", proc)
            with urlopen("http://127.0.0.1:8188/object_info", timeout=60) as response:
                return json.load(response)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


@app.function(image=cpu_image, cpu=4, memory=8192, timeout=1800,
              min_containers=0, max_containers=1)
def validate_workflows():
    """Run the adopted prompt validator in an isolated CPU ComfyUI."""
    import tempfile
    with tempfile.TemporaryDirectory() as scratch:
        for name in ("input", "output", "user"):
            Path(scratch, name).mkdir()
        Path(COMFY, "input").mkdir(exist_ok=True)
        proc = subprocess.Popen([sys.executable, f"{COMFY}/main.py", "--cpu",
            "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch",
            "--input-directory", f"{COMFY}/input",
            "--output-directory", scratch + "/output",
            "--user-directory", scratch + "/user"], cwd=COMFY)
        try:
            wait_http("http://127.0.0.1:8188/object_info", proc)
            result = subprocess.run([sys.executable,
                "/opt/renderlab/registry/tools/comfy_validate.py",
                "--comfy-dir", COMFY, "--placeholders"], capture_output=True,
                text=True, timeout=1200)
            return {"passed": result.returncode == 0,
                    "output": (result.stdout + result.stderr)[-10000:]}
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


@app.cls(image=image, gpu=GPU, cpu=2, memory=16384,
         volumes={"/models": models, DATA: state}, secrets=[secret],
         min_containers=0, max_containers=1, scaledown_window=120,
         timeout=24 * 3600)
@modal.concurrent(max_inputs=64)
class Inference:
    @modal.enter()
    def boot(self):
        import logging
        import asyncio
        import socket
        from aiohttp import web
        sys.path.insert(0, "/opt/renderlab")
        import gateway
        from scratch_lifecycle import ScratchBatch

        self.commit_lock = threading.Lock()
        self.task_id = os.environ["MODAL_TASK_ID"]
        for name in ("receipts", "submission-keys"):
            Path(DATA, name).mkdir(parents=True, exist_ok=True)
        self.history_state = modal.Volume.from_name("renderlab-history-state", environment_name="main")
        self.scratch = ScratchBatch(DATA, gateway.CLAIMS, gateway.RECEIPTS, self.read_archive_ack)
        from submission_keys import load_json
        marker=load_json(self.scratch.marker)
        if marker and marker.get("quarantining"):
            print(f"Scratch quarantine: {self.scratch.quarantine(self.commit_state, marker.get('reason'))}",flush=True)
        self.reclaim_scratch()
        prior_scratch = self.scratch.current() is not None
        self.scratch_epoch = self.scratch.ensure()
        recovery=self.scratch.reconcile_interrupted(self.task_id, self.commit_state, prior_scratch)
        print(f"Scratch recovery: {recovery}", flush=True)
        if recovery in ("output_retained","submission_unresolved","archive_unacknowledged"):
            moved, reason=self.scratch.quarantine(self.commit_state,recovery)
            print(f"Scratch quarantine: {reason}",flush=True)
            if moved:
                self.scratch_epoch=self.scratch.ensure()
                self.scratch.reconcile_interrupted(self.task_id,self.commit_state)
        self.commit_state()
        work = str(self.scratch.path)
        for name in ("input", "output", "user", "proxy"):
            Path(work, name).mkdir(parents=True, exist_ok=True)
        self.comfy = subprocess.Popen(
            [sys.executable, f"{COMFY}/main.py", "--listen", "127.0.0.1", "--port", "8188",
             "--input-directory", f"{work}/input", "--output-directory", f"{work}/output",
             "--user-directory", f"{work}/user", "--preview-method", "auto"],
            cwd=COMFY,
        )
        wait_http("http://127.0.0.1:8188/system_stats", self.comfy)
        self.proxy = subprocess.Popen(
            ["comfy-api-proxy", "--comfyui", "http://127.0.0.1:8188", "--port", "8189",
             "--comfyui-base-dir", work, "--state-dir", f"{work}/proxy"]
        )
        wait_http("http://127.0.0.1:8189/api/v2/health", self.proxy)
        logging.basicConfig(level=logging.INFO)

        def serve_http():
            asyncio.set_event_loop(asyncio.new_event_loop())
            web.run_app(gateway.make_app(self.commit_state, self.spawn_hold, self.scratch_epoch),
                        host="0.0.0.0", port=8000, handle_signals=False)

        threading.Thread(target=serve_http, daemon=True).start()
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", 8000), timeout=1):
                    break
            except OSError:
                time.sleep(0.2)
        else:
            raise RuntimeError("Gateway failed to start")
        self.stopping = threading.Event()
        threading.Thread(target=self.commit_periodically, daemon=True).start()

    def read_archive_ack(self, job_id):
        import json
        try:
            return json.loads(b"".join(self.history_state.read_file("acks/" + job_id + ".json")))
        except FileNotFoundError:
            return None

    def reclaim_scratch(self):
        try:
            reclaimed, reason = self.scratch.reclaim(self.commit_state)
            print(f"Scratch batch: {reason}", flush=True)
            for epoch, outcome in self.scratch.reclaim_quarantined(self.commit_state):
                print(f"Quarantine {epoch}: {outcome}",flush=True)
        except Exception as exc:
            print(f"Scratch retained: {type(exc).__name__}", flush=True)

    @modal.exit()
    def shutdown(self):
        # No incoming requests or active native inputs. Stop local writers.
        if hasattr(self, "stopping"):
            self.stopping.set()
        for proc in (getattr(self, "proxy", None), getattr(self, "comfy", None)):
            if proc is not None and proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        if hasattr(self, "scratch"):
            self.commit_state()
            self.reclaim_scratch()

    def commit_state(self):
        with self.commit_lock:
            state.commit()

    def commit_periodically(self):
        while not self.stopping.wait(20):
            try:
                self.commit_state()
            except Exception as exc:
                print(f"State commit failed: {type(exc).__name__}", flush=True)

    def spawn_hold(self, job_id):
        # Native asynchronous Modal method in the same single-container class pool.
        target = modal.Cls.from_name(APP, "Inference", environment_name="main")()
        call = target.hold.spawn(job_id, self.task_id)
        print(f"Started native job hold {job_id}: {call.object_id}", flush=True)

    @modal.web_server(8000, startup_timeout=900,
                      label="renderlab-inference-serve", requires_proxy_auth=True)
    def serve(self):
        pass

    @modal.method()
    def hold(self, job_id: str, expected_task: str):
        """Hold a native Modal input until completion. Never resubmit a render."""
        import json
        import gateway
        if self.task_id != expected_task:
            print(f"Job {job_id}: original GPU worker disappeared", flush=True)
            return {"status": "lost"}
        started = time.monotonic()
        expired = 0
        failures = 0
        print(f"Native hold active for {job_id} on original GPU", flush=True)
        while time.monotonic() - started < 23 * 3600:
            record = gateway.read_receipt(job_id)
            if record is not None:
                self.commit_state()
                return {"status": record["status"]}
            try:
                with urlopen(f"http://127.0.0.1:8189/api/v2/jobs/{job_id}", timeout=15) as res:
                    record = json.load(res)
                failures = 0
                if record.get("id") == job_id and gateway.record_terminal(record):
                    self.commit_state()
                    print(f"Native hold finished {job_id}: {record['status']} after {time.monotonic()-started:.1f}s", flush=True)
                    return {"status": record["status"]}
                expired = expired + 1 if record.get("status") == "expired" else 0
                if expired >= 4:
                    return {"status": "expired"}
            except (OSError, ValueError):
                failures += 1
                if failures >= 30:
                    raise RuntimeError("Job status unavailable for an extended period")
            time.sleep(2)
        raise TimeoutError("Native hold exceeded maximum render duration")

@app.function(image=image, cpu=2, memory=4096, volumes={"/models": models}, timeout=1800)
def stage_model(repo: str, filename: str, revision: str, folder: str = "checkpoints"):
    """Operator-only model staging. Pin the Hugging Face revision, no automatic packs."""
    from huggingface_hub import hf_hub_download
    from pathlib import PurePosixPath
    import shutil
    allowed = {"checkpoints", "diffusion_models", "text_encoders", "vae", "loras", "upscale_models", "clip_vision", "controlnet", "latent_upscale_models", "model_patches", "geometry_estimation", "background_removal", "frame_interpolation", "audio_encoders", "embeddings", "detection"}
    if folder not in allowed or not filename.endswith(".safetensors") or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Use an explicit revision and safetensors model file in a supported folder")
    target = Path("/models", folder, PurePosixPath(filename).name)
    if target.exists():
        return {"file": str(target), "bytes": target.stat().st_size, "cached": True}
    target.parent.mkdir(parents=True, exist_ok=True)
    src = hf_hub_download(repo_id=repo, filename=filename, revision=revision)
    tmp = target.with_suffix(".partial")
    shutil.copyfile(src, tmp)
    tmp.replace(target)
    models.commit()
    return {"file": str(target), "bytes": target.stat().st_size}

# Shared CPU preparation service. Dependencies and secret bindings are declared
# in checked-in model definitions, never in browser requests.
preparation_secrets = [secret]
preparation_requirements = []
if modal.is_local() or Path("/opt/renderlab/preparation_contract.py").is_file():
    sys.path.insert(0, str(root) if modal.is_local() else "/opt/renderlab")
    from preparation_contract import deployment_dependencies
    preparation_requirements, declared_secrets = deployment_dependencies(registry if modal.is_local() else Path("/opt/renderlab/registry"))
    for declared in declared_secrets:
        if declared["enabled"]:
            preparation_secrets.append(modal.Secret.from_name(declared["name"], environment_name="main",
                                                                required_keys=[declared["key"]]))
preparation_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("fastapi", *preparation_requirements)
    .add_local_file(str(root / "preparation_contract.py"), "/opt/renderlab/preparation_contract.py")
    .add_local_file(str(root / "preparation_api.py"), "/opt/renderlab/preparation_api.py")
    .add_local_dir(str(registry / "apps"), "/opt/renderlab/registry/apps")
    .add_local_dir(str(registry / "models"), "/opt/renderlab/registry/models", ignore=["**/__pycache__"])
)

@app.function(image=preparation_image, cpu=0.5, memory=2048, secrets=preparation_secrets,
              min_containers=0, max_containers=2, scaledown_window=15, timeout=300)
@modal.asgi_app(label="renderlab-prepare", requires_proxy_auth=True)
def prepare_workflow():
    sys.path.insert(0, "/opt/renderlab")
    from preparation_api import make_app
    return make_app()

# Operator-only model management. No web endpoint or GPU is needed.
# Optional gated repo credential: provision renderlab-huggingface (HF_TOKEN) explicitly.
hf_secrets = []
if os.environ.get("RENDERLAB_ENABLE_HF") == "1":
    hf_secrets = [modal.Secret.from_name("renderlab-huggingface", environment_name="main", required_keys=["HF_TOKEN"])]
pack_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("huggingface_hub[hf-xet]")
    .add_local_file(str(root / "pack_runtime.py"), "/opt/renderlab/pack_runtime.py")
    .add_local_file(str(root / "download_tracking.py"), "/opt/renderlab/download_tracking.py")
    .add_local_file(str(root / "huggingface_access.py"), "/opt/renderlab/huggingface_access.py")
    .add_local_dir(str(registry / "packs"), "/opt/renderlab/packs")
)

@app.function(image=pack_image, volumes={"/models": models}, secrets=hf_secrets,
              cpu=0.5, memory=512, min_containers=0, max_containers=1, scaledown_window=10, timeout=180)
def inspect_models(pack: str, check_hub: bool = False):
    sys.path.insert(0, "/opt/renderlab")
    from pack_runtime import load_pack, inspect_pack
    from download_tracking import PackJournal
    models.reload()
    result = inspect_pack(load_pack("/opt/renderlab/packs", pack), "/models", check_hub, os.environ.get("HF_TOKEN"))
    result["progress"] = PackJournal("/models", pack).read()
    return result

@app.function(image=pack_image, volumes={"/models": models}, secrets=hf_secrets,
              cpu=2, memory=4096, min_containers=0, max_containers=1, scaledown_window=10, timeout=4*3600)
def download_pack(pack: str):
    sys.path.insert(0, "/opt/renderlab")
    from pack_runtime import load_pack, ensure_models, inspect_pack
    from download_tracking import PackJournal
    models.reload()
    selected = load_pack("/opt/renderlab/packs", pack)
    journal = PackJournal("/models", pack, models.commit)
    status = journal.start(inspect_pack(selected, "/models"))
    result = ensure_models(selected, "/models", os.environ.get("HF_TOKEN"), models.commit,
                           lambda *args: journal.event(status, *args))
    journal.finish(status)
    result["progress"] = journal.read()
    return result

# Isolated, operator-invoked Freefield lab, not another web service.
# Separate output volume prevents qualification runs from touching customer media.
lab_volume = modal.Volume.from_name("renderlab-lab", create_if_missing=True, environment_name="main")
lab_image = (
    image
    .add_local_dir(str(registry / "apps"), "/opt/renderlab/registry/apps")
    .add_local_dir(str(registry / "models"), "/opt/renderlab/registry/models", ignore=["**/__pycache__"])
    .add_local_file(str(root / "preparation_contract.py"), "/opt/renderlab/preparation_contract.py")
    .add_local_dir(str(registry / "packs"), "/opt/renderlab/packs")
    .add_local_dir(str(registry / "lab"), "/opt/renderlab/lab", ignore=["results"])
    .add_local_file(str(root / "pack_runtime.py"), "/opt/renderlab/pack_runtime.py")
)

@app.function(image=lab_image, gpu=GPU, cpu=2, memory=16384,
              volumes={"/models": models, "/lab": lab_volume},
              min_containers=0, max_containers=1, scaledown_window=10, timeout=3*3600)
def qualify(run_id: str, only: list[str] | None = None):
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
