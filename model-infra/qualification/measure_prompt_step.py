"""P0 (prompt model plan): where does the FIBO prompt step's time go? No GPU, no render, no user data.

Runs in a short-lived Modal app (stopped when this script exits) with the same Bria SDK pins and the
same Gemini secret as the production preparation service. For each test prompt it measures:
  - worker start-up: a new Python process importing litellm + bria-vgl (what every request pays today)
  - the production path: preparation.write_vgl (new process + Gemini), wall time vs the SDK's own time
  - every Gemini call inside the SDK: latency, prompt/output tokens, model (retries/fallbacks visible)
Prints JSON only (no prompt output, no secrets).

  MODAL_IMAGE_BUILDER_VERSION=2025.06 modal run qualification/measure_prompt_step.py
"""
import json
import sys
from pathlib import Path

import modal

root = Path(__file__).resolve().parents[1]
registry = root.parent / "workflow-registry"
image = None
if modal.is_local():  # the image is defined locally; inside the container it is already built
    sys.path.insert(0, str(root))
    from preparation_contract import deployment_dependencies
    requirements, _ = deployment_dependencies(registry)
    image = (modal.Image.debian_slim(python_version="3.12").pip_install(*requirements).run_commands("pip check")
             .add_local_dir(str(registry / "models" / "fibo-2"), "/opt/fibo-2", ignore=["**/__pycache__", "tests/**"]))
app = modal.App("renderlab-prompt-measure")
gemini = modal.Secret.from_name("renderlab-gemini", environment_name="main", required_keys=["GEMINI_API_KEY"])

PROMPTS = [
    ("generate", "A small red cube on a white table"),
    ("generate", "A cozy reading nook by a rainy window, warm lamp light, a cat asleep on a knitted blanket"),
    ("generate", "Product photo of a matte black wireless headphone on a concrete pedestal, soft studio light, "
                 "shallow depth of field, subtle reflections, minimal background"),
    ("edit", "Make the background a sunny beach"),
]


@app.function(image=image, secrets=[gemini], cpu=1, memory=2048, timeout=900)
def measure() -> dict:
    import base64
    import importlib.util
    import io
    import subprocess
    import time
    from PIL import Image

    spec = importlib.util.spec_from_file_location("fibo_preparation", "/opt/fibo-2/preparation.py")
    prep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prep)

    def startup():
        t = time.perf_counter()
        subprocess.run([sys.executable, "-c", "import litellm, PIL, bria_vgl.api, bria_vgl.dialects.thales"], check=True)
        return round(time.perf_counter() - t, 2)

    buf = io.BytesIO()
    Image.new("RGB", (1024, 1024), (90, 120, 160)).save(buf, "PNG")
    picture = base64.b64encode(buf.getvalue()).decode()

    # In-process SDK run with every Gemini call recorded.
    import litellm
    from bria_vgl import gateway
    from bria_vgl.api import create, modify
    from bria_vgl.dialects.thales import EditImages, Generate
    calls = []
    original = litellm.completion

    def recorded(*args, **kwargs):
        t = time.perf_counter()
        try:
            r = original(*args, **kwargs)
        except Exception as exc:
            calls.append({"model": kwargs.get("model"), "seconds": round(time.perf_counter() - t, 2), "error": type(exc).__name__})
            raise
        u = getattr(r, "usage", None)
        calls.append({"model": kwargs.get("model"), "seconds": round(time.perf_counter() - t, 2),
                      "prompt_tokens": getattr(u, "prompt_tokens", None),
                      "output_tokens": getattr(u, "completion_tokens", None)})
        return r
    gateway.litellm.completion = recorded

    rows = [{"startup_cold": startup(), "startup_warm": startup()}]
    for i, (mode, text) in enumerate(PROMPTS):
        row = {"mode": mode, "words": len(text.split())}
        data = {"mode": mode, "instruction": text, "seed": 1000 + i, "images": [picture] if mode == "edit" else []}
        t = time.perf_counter()
        try:
            out = prep.write_vgl(data)
            row["production_wall"] = round(time.perf_counter() - t, 2)
            row["production_sdk"] = out["seconds"]
            row["vgl_chars"] = len(out["json_instruction"])
        except Exception as exc:
            row["production_error"] = type(exc).__name__
        calls.clear()
        t = time.perf_counter()
        try:
            if mode == "edit":
                modify(EditImages(prompt=text, images=[Image.open(io.BytesIO(buf.getvalue())).convert("RGB")]), seed=1000 + i)
            else:
                create(Generate(prompt=text), seed=1000 + i)
            row["inprocess_wall"] = round(time.perf_counter() - t, 2)
        except Exception as exc:
            row["inprocess_error"] = type(exc).__name__
        row["gemini_calls"] = list(calls)
        rows.append(row)
    return {"rows": rows}


@app.local_entrypoint()
def main():
    print(json.dumps(measure.remote(), indent=1))
