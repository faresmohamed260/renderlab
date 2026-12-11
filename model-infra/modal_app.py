"""The ComfyUI GPU image (used by the render pools, render_pool_app.py) and operator-only model-file tools.
Adapted from Freefield, MIT (see THIRD_PARTY_LICENSE). Not deployed: run a tool when needed, e.g.
  modal run model-infra/modal_app.py::download_pack --pack <id>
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
    .pip_install(f"comfy-api-proxy=={PROXY_VERSION}", "aiohttp==3.14.5", "Pillow==13.0.0", "huggingface_hub[hf-xet]")
)
# The same pinned installer is used by production and isolated qualification.
base_image = image

def install_custom_nodes(base, packs):
    from pack_runtime import custom_node_specs
    for repo, (revision,subdir) in custom_node_specs(packs).items():
        name = repo.rsplit("/", 1)[-1].removesuffix(".git")
        target = f"{COMFY}/custom_nodes/{name}"
        if subdir:
            source=f"/opt/renderlab-upstream/{name}"
            base=base.run_commands(f"git clone {repo} {source} && git -C {source} checkout {revision}",f"pip install {source}",f"ln -s {source}/{subdir} {target}","pip check")
            continue
        base = base.run_commands(
            f"git clone {repo} {target} && git -C {target} checkout {revision}",
            f"if [ -f {target}/requirements.txt ]; then pip install -r {target}/requirements.txt; fi",
            "pip check",
        )
    return base

if modal.is_local():
    image = install_custom_nodes(base_image, registry / "packs")
    image = image.run_commands("pip install aiohttp==3.14.5 Pillow==13.0.0","pip check","python -c \"import PIL,aiohttp; assert PIL.__version__ == '13.0.0' and aiohttp.__version__ == '3.14.5'\"")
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

# Operator-only model management. No web endpoint or GPU is needed.
# The authorized HF credential is provisioned in this workspace. Modal dependency
# declarations must be identical during deployment and remote module import.
# Bind only the operator CPU functions; never expose HF_TOKEN to inference.
hf_secrets = [modal.Secret.from_name("renderlab-huggingface", environment_name="main", required_keys=["HF_TOKEN"])]
pack_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("huggingface_hub[hf-xet]", "aiohttp==3.14.5")
    .run_commands("pip check")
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

# Operator-only diagnostics, no GPU or secrets needed.
@app.function(image=pack_image,cpu=0.25,memory=512,timeout=120,scaledown_window=5)
def pack_security_versions():
    import importlib.metadata as metadata
    import sys
    return {"python":sys.version.split()[0],"aiohttp":metadata.version("aiohttp"),
            "Pillow":next((d.version for d in metadata.distributions() if d.metadata["Name"].lower()=="pillow"),None)}
