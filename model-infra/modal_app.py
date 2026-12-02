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

COMFY = "/opt/ComfyUI"
DATA = "/data"
COMFY_REV = "e3bee7ffcb7d6547ed0bcd15221792f3b8646b17"
PROXY_VERSION = "0.1.6"
APP = "renderlab-inference"
GPU = os.environ.get("RENDERLAB_GPU", "A10G")
app = modal.App(APP)
models = modal.Volume.from_name("renderlab-models", create_if_missing=True, environment_name="main")
state = modal.Volume.from_name("renderlab-inference-state", create_if_missing=True, environment_name="main")
secret = modal.Secret.from_name("renderlab-inference-auth", environment_name="main")
root = Path(__file__).resolve().parent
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
    .add_local_file(str(root / "gateway.py"), "/opt/renderlab/gateway.py")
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

def commit_periodically():
    while True:
        time.sleep(20)
        try:
            state.commit()
        except Exception as exc:
            print(f"State commit failed: {type(exc).__name__}", flush=True)

@app.function(image=image, gpu=GPU, cpu=2, memory=16384,
              volumes={"/models": models, DATA: state}, secrets=[secret],
              min_containers=0, max_containers=1, scaledown_window=120,
              timeout=24 * 3600)
@modal.concurrent(max_inputs=32)
@modal.web_server(8000, startup_timeout=900, requires_proxy_auth=True)
def serve():
    # Persistent files, but ComfyUI's in-flight queue is process-local.
    for name in ("input", "output", "user", "proxy"):
        Path(DATA, name).mkdir(parents=True, exist_ok=True)
    comfy = subprocess.Popen(
        [sys.executable, f"{COMFY}/main.py", "--listen", "127.0.0.1", "--port", "8188",
         "--input-directory", f"{DATA}/input", "--output-directory", f"{DATA}/output",
         "--user-directory", f"{DATA}/user", "--preview-method", "auto"],
        cwd=COMFY,
    )
    wait_http("http://127.0.0.1:8188/system_stats", comfy)
    proxy = subprocess.Popen(
        ["comfy-api-proxy", "--comfyui", "http://127.0.0.1:8188", "--port", "8189",
         "--comfyui-base-dir", DATA, "--state-dir", f"{DATA}/proxy"]
    )
    wait_http("http://127.0.0.1:8189/api/v2/health", proxy)
    threading.Thread(target=commit_periodically, daemon=True).start()
    subprocess.Popen([sys.executable, "/opt/renderlab/gateway.py"])

@app.function(image=image, cpu=2, memory=4096, volumes={"/models": models}, timeout=1800)
def stage_model(repo: str, filename: str, revision: str, folder: str = "checkpoints"):
    """Operator-only model staging. Pin the Hugging Face revision, no automatic packs."""
    from huggingface_hub import hf_hub_download
    from pathlib import PurePosixPath
    import shutil
    allowed = {"checkpoints", "diffusion_models", "text_encoders", "vae", "loras",
               "upscale_models", "clip_vision", "controlnet"}
    if folder not in allowed or not filename.endswith(".safetensors") or not revision or revision == "main":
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
