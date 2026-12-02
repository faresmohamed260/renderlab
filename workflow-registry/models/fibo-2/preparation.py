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
UNET = "fibo2_edit_turbo_int8_convrot.safetensors"
CLIP = "qwen3vl_4b_int8_convrot.safetensors"
VAE = "flux2-vae.safetensors"
WEIGHTS = (
    ("diffusion_models", UNET, 8408562474),
    ("text_encoders", CLIP, 4858559240),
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
            raise RuntimeError("Gemini is not configured; use manual VGL")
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


def write_vgl(data):
    if not os.environ.get("GEMINI_API_KEY"):
        raise RuntimeError("Gemini is not configured; use manual VGL")
    try:
        child = subprocess.run([sys.executable, str(Path(__file__).with_name("vgl_worker.py"))],
                               input=json.dumps(data), capture_output=True,
                               text=True, timeout=240, check=False)
        result = json.loads(child.stdout)
    except (ValueError, OSError, subprocess.TimeoutExpired):
        raise RuntimeError("Gemini VGL writer failed or timed out") from None
    if child.returncode or not isinstance(result, dict) or "error" in result or not result.get("json_instruction"):
        raise RuntimeError(result.get("error", "Gemini VGL writer failed") if isinstance(result, dict) else "Gemini VGL writer failed")
    return result


def preprocess(inputs):
    return prepare(inputs, write_vgl)


def capabilities():
    return {"manual_vgl": True, "gemini_configured": bool(os.environ.get("GEMINI_API_KEY"))}
