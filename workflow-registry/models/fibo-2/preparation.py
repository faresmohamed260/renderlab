"""FIBO 2.0 API workflow preparation, adapted from the existing local Studio.

The caller uploads returned PNGs via Comfy API Proxy, then submits the returned
workflow with a unique Idempotency-Key. No GPU is needed to prepare a workflow.
"""
import base64
import binascii
import io
import json
import re
import uuid
import os
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageOps

REPO = "Comfy-Org/Fibo-2.0"
REVISION = "4742d4bec410034142c8e65559e5f00c6f29eccb"
UNET = "fibo2_edit_turbo_bf16.safetensors"
CLIP = "qwen3vl_4b_bf16.safetensors"
VAE = "flux2-vae.safetensors"
WEIGHTS = (
    ("diffusion_models", UNET, 16452934194),
    ("text_encoders", CLIP, 8875719384),
    ("vae", VAE, 336211292),
)
MAX_IMAGE_BYTES = 24 * 1024 * 1024
MAX_PIXELS = 16 * 1024 * 1024

def registry_id(count):
    return "fibo-generate" if count == 0 else f"fibo-edit-{count}"


def decode(value, mode="RGB"):
    if not isinstance(value, str) or len(value) > MAX_IMAGE_BYTES * 4 // 3 + 4:
        raise ValueError("Invalid image or image too large")
    try:
        raw = base64.b64decode(value, validate=True)
        if len(raw) > MAX_IMAGE_BYTES:
            raise ValueError("Image too large")
        with Image.open(io.BytesIO(raw)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Image exceeds 16 megapixels")
            if image.format not in ("PNG", "JPEG", "WEBP"):
                raise ValueError("Use PNG, JPEG, or WebP images")
            return ImageOps.exif_transpose(image).convert(mode)
    except (binascii.Error, OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Invalid image bytes") from exc

def encode(image):
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")

def text(data, key, limit=16000):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f"Invalid {key}")
    return value.strip()

def prepare(data, writer=None):
    """Build a workflow and required input assets. A manual VGL never calls Gemini."""
    if not isinstance(data, dict):
        raise ValueError("Expected an object")
    mode = data.get("mode")
    if mode not in ("generate", "edit"):
        raise ValueError("Mode must be generate or edit")
    seed = data.get("seed", 42)
    steps = data.get("steps", 4)
    if type(seed) is not int or not 1 <= seed <= 2**31 - 1:
        raise ValueError("Seed must be a positive 32-bit integer")
    if type(steps) is not int or not 1 <= steps <= 8:
        raise ValueError("Steps must be 1–8")
    instruction = text(data, "instruction")
    negative = text(data, "negative_prompt", 4000)
    manual = data.get("vgl_json")
    if manual is not None:
        if isinstance(manual, str):
            if len(manual) > 100000:
                raise ValueError("VGL too long")
            manual = json.loads(manual)
        if not isinstance(manual, dict) or not manual:
            raise ValueError("VGL must be a nonempty object")
    ref_data = data.get("images", [])
    if not isinstance(ref_data, list) or len(ref_data) > 4:
        raise ValueError("At most four references")
    if mode == "edit" and not ref_data:
        raise ValueError("Edit requires a source")
    if mode == "generate" and ref_data:
        raise ValueError("Use inspiration for generation")
    images = [decode(x) for x in ref_data]
    mask = None
    inspiration = None
    size = None
    if data.get("mask") is not None:
        if mode != "edit" or len(images) != 1:
            raise ValueError("Mask requires exactly one edit reference")
        mask = decode(data["mask"], "L").point(lambda x: 255 if x > 8 else 0)
        mask = mask.resize(images[0].size, Image.Resampling.NEAREST) if mask.getbbox() else None
    if data.get("inspiration") is not None:
        if mode != "generate":
            raise ValueError("Inspiration is for generation")
        inspiration = decode(data["inspiration"])
    if mode == "generate":
        size = (data.get("width", 1024), data.get("height", 1024))
        if any(type(x) is not int or x < 256 or x > 1536 or x % 16 for x in size) or size[0]*size[1] > 1536*1024:
            raise ValueError("Invalid generation dimensions")
    source = "manual"
    model = None
    seconds = 0
    if manual is None:
        if not instruction and not (mode == "generate" and inspiration is not None):
            raise ValueError("Instruction or manual VGL required")
        if data.get("vgl_writer", "gemini") != "gemini":
            raise ValueError("Only Gemini and manual VGL are enabled")
        if writer is None:
            raise PromptError("Gemini is not configured; use manual VGL", "prompt_setup")
        written = writer({"mode": mode, "instruction": instruction, "seed": seed,
                          "images": [encode(x) for x in images],
                          "mask": encode(mask) if mask is not None else None,
                          "inspiration": encode(inspiration) if inspiration is not None else None})
        manual = json.loads(written["json_instruction"])
        source, model, seconds = "gemini", written["model"], written["seconds"]
    if mask is not None:
        images = [Image.composite(Image.new("RGB", images[0].size, (128,)*3), images[0], mask)]
    prefix = "fibo-" + uuid.uuid4().hex
    names = [f"{prefix}-{i}.png" for i in range(1, len(images)+1)]
    uploads = [{"input_id": f"image_{i}", "file_path": name, "content_type": "image/png", "data_base64": encode(image)}
               for i, (name, image) in enumerate(zip(names, images), 1)]
    caption = json.dumps(manual, ensure_ascii=False, indent=2)
    values = {"vgl": caption, "seed": seed, "steps": steps, "prefix": prefix,
              "negative_prompt": negative, "cfg": 2.0 if negative else 1.0}
    if size:
        values.update(width=size[0], height=size[1])
    return {"workflow_id": registry_id(len(images)), "values": values, "uploads": uploads,
            "metadata": {"vgl_json": manual, "vgl_writer": source, "vgl_model": model,
                         "vgl_seconds": seconds, "seed": seed, "steps": steps}}


class _KeptWorker:
    """One long-lived vgl_worker.py --serve child (P7 5a): same isolation as the one-shot child, without paying
    Python + SDK start-up on every prompt. One JSON line in, one JSON line out; respawned if it dies or times out."""

    def __init__(self):
        import queue, threading
        self._queue_mod, self._threading = queue, threading
        self.proc = None
        self.lines = None

    def _start(self):
        self.proc = subprocess.Popen([sys.executable, str(Path(__file__).with_name("vgl_worker.py")), "--serve"],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     text=True, bufsize=1)
        self.lines = self._queue_mod.Queue()
        proc, lines = self.proc, self.lines

        def pump():
            for line in proc.stdout:
                lines.put(line)
            lines.put(None)
        self._threading.Thread(target=pump, daemon=True).start()
        if self._read(120) != {"ready": True}:
            self.stop()
            raise PromptError("Gemini VGL writer failed to start", "prompt_unavailable")

    def _read(self, timeout):
        try:
            line = self.lines.get(timeout=timeout)
        except self._queue_mod.Empty:
            return None
        return json.loads(line) if line else None

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
        self.proc = None

    def call(self, data, timeout=240):
        if self.proc is None or self.proc.poll() is not None:
            self._start()
        try:
            self.proc.stdin.write(json.dumps(data) + "\n")
            self.proc.stdin.flush()
            result = self._read(timeout)
        except (OSError, ValueError):
            result = None
        if result is None:
            self.stop()
            raise PromptError("Gemini VGL writer failed or timed out", "prompt_unavailable")
        return result


_POOL = None


def _pool():
    """RENDERLAB_VGL_KEPT=N keeps N writers loaded (Oracle prompt server); unset = one-shot child per prompt."""
    global _POOL
    if _POOL is None:
        import queue
        count = int(os.environ.get("RENDERLAB_VGL_KEPT", "0") or 0)
        if count <= 0:
            return None
        _POOL = queue.Queue()
        for _ in range(min(count, 8)):
            _POOL.put(_KeptWorker())
    return _POOL


def warm():
    pool = _pool()
    if pool is None or not os.environ.get("GEMINI_API_KEY"):
        return
    workers = [pool.get() for _ in range(pool.qsize())]
    try:
        for w in workers:
            w._start()
    finally:
        for w in workers:
            pool.put(w)


class PromptError(RuntimeError):
    """Gemini/prompt-writer failure with its observed cause (FMEA F10): code is one of the prompt_* codes."""

    def __init__(self, message, code):
        super().__init__(message)
        self.code = code


def prompt_code(result):
    """Prompt failure code from the VGL worker's safe diagnostic (exception types, HTTP statuses, flags)."""
    causes = result.get("diagnostic") if isinstance(result, dict) else None
    causes = causes if isinstance(causes, list) else []
    kinds = {c.get("type") for c in causes if isinstance(c, dict)}
    statuses = {c.get("status") for c in causes if isinstance(c, dict)}
    flags = {f for c in causes if isinstance(c, dict) for f in (c.get("flags") or [])}
    if "RateLimitError" in kinds or 429 in statuses or "resource_exhausted" in flags:
        return "prompt_busy"
    if kinds & {"AuthenticationError", "PermissionDeniedError", "NotFoundError", "ModuleNotFoundError",
                "FileNotFoundError"} or statuses & {401, 403, 404} or flags & {"permission_denied", "api key",
                                                                              "billing", "model is not found"}:
        return "prompt_setup"
    if kinds & {"Timeout", "APIConnectionError", "ServiceUnavailableError", "InternalServerError"} \
            or statuses & {500, 502, 503, 504}:
        return "prompt_unavailable"
    if kinds & {"ContentFilteredError", "UnusableReplyError", "MaxTokensError", "BadRequestError"} \
            or 400 in statuses or "invalid_argument" in flags:
        return "prompt_rejected"
    return "prompt_failed"


def _fail(result):
    message = result.get("error", "Gemini VGL writer failed") if isinstance(result, dict) else "Gemini VGL writer failed"
    raise PromptError(message, prompt_code(result))


def write_vgl(data):
    if not os.environ.get("GEMINI_API_KEY"):
        raise PromptError("Gemini is not configured; use manual VGL", "prompt_setup")
    pool = _pool()
    if pool is not None:
        worker = pool.get()
        try:
            result = worker.call(data)
        finally:
            pool.put(worker)
        if not isinstance(result, dict) or "error" in result or not result.get("json_instruction"):
            _fail(result)
        return result
    try:
        child = subprocess.run([sys.executable, str(Path(__file__).with_name("vgl_worker.py"))],
                               input=json.dumps(data), capture_output=True,
                               text=True, timeout=240, check=False)
        result = json.loads(child.stdout)
    except subprocess.TimeoutExpired:
        raise PromptError("Gemini VGL writer timed out", "prompt_timeout") from None
    except (ValueError, OSError):
        raise PromptError("Gemini VGL writer failed", "prompt_unavailable") from None
    if child.returncode or not isinstance(result, dict) or "error" in result or not result.get("json_instruction"):
        _fail(result)
    return result


def preprocess(inputs):
    return prepare(inputs, write_vgl)


def capabilities():
    return {"manual_vgl": True, "gemini_configured": bool(os.environ.get("GEMINI_API_KEY"))}
