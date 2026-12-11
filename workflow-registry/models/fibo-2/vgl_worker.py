"""Isolated official Bria VGL SDK worker. JSON over stdin/stdout; no key in arguments."""
import base64
import contextlib
import io
import json
import logging
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent

class ModelTrace(logging.Handler):
    def __init__(self):
        super().__init__()
        self.model = None
    def emit(self, record):
        model = getattr(record, "model", None)
        if record.getMessage() == "LLM call" and isinstance(model, str) and model.startswith("gemini/"):
            self.model = model

def execute(data):
    from PIL import Image
    from bria_vgl.api import create, modify, DEFAULT_LLM
    from bria_vgl.dialects.thales import EditImages, EditImageWithMask, Generate, Inspire
    from bria_vgl.logging import set_logger
    import litellm

    if not os.environ.get("GEMINI_API_KEY"):
        return {"error": "Gemini is not configured in Modal."}
    # Provider errors must never be forwarded raw (they may contain credentials or image data).
    litellm.suppress_debug_info = True
    # Google removed temperature/top_p controls for Gemini 3.5 Flash-Lite.
    # Keep Bria's official prompts, schema, image preparation, seed and fallback.
    from bria_vgl import gateway
    if not getattr(gateway._params, "_renderlab_compatible", False):  # once per process (kept-loaded worker)
        original_params = gateway._params
        def compatible_params(model_name, *args, **kwargs):
            params = original_params(model_name, *args, **kwargs)
            if model_name == "gemini/gemini-3.5-flash-lite":
                params.pop("temperature", None)
                params.pop("top_p", None)
            return params
        compatible_params._renderlab_compatible = True
        gateway._params = compatible_params
    trace = ModelTrace()
    logger = logging.getLogger("renderlab.vgl.model")
    logger.handlers[:] = [trace]
    logger.setLevel(logging.INFO)
    logger.propagate = False
    set_logger(logger)

    def image(value, mode="RGB"):
        with Image.open(io.BytesIO(base64.b64decode(value, validate=True))) as im:
            return im.convert(mode)

    instruction = data["instruction"]
    seed = int(data["seed"])
    images = [image(value) for value in data.get("images", [])]
    started = time.perf_counter()
    if data["mode"] == "edit":
        if data.get("mask"):
            payload = EditImageWithMask(prompt=instruction, image=images[0], mask=image(data["mask"], "L"))
        else:
            payload = EditImages(prompt=instruction, images=images)
        result = modify(payload, seed=seed)
    elif data["mode"] == "generate":
        if data.get("inspiration"):
            payload = Inspire(prompt=instruction or "A new composition inspired by this image.", image=image(data["inspiration"]))
        else:
            payload = Generate(prompt=instruction)
        result = create(payload, seed=seed)
    else:
        raise ValueError("Invalid VGL mode")
    return {"json_instruction": result.model_dump_json(exclude_none=True, indent=2),
            "model": trace.model or DEFAULT_LLM, "sdk_default": DEFAULT_LLM,
            "seconds": round(time.perf_counter() - started, 3)}

def main():
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    output = sys.stdout
    try:
        data = json.load(sys.stdin)
    except Exception as exc:
        data = exc
    output.write(json.dumps(safe_execute(data), ensure_ascii=True))
    output.flush()


def serve():
    """Kept-loaded mode (P7 5a): import the SDK once, then one JSON request per line, one JSON reply per line."""
    os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    output = sys.stdout
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        import litellm, bria_vgl.api, bria_vgl.dialects.thales  # noqa: F401  (preload)
        from PIL import Image  # noqa: F401
    output.write(json.dumps({"ready": True}) + "\n")
    output.flush()
    for line in sys.stdin:
        try:
            data = json.loads(line)
        except Exception as exc:
            data = exc
        output.write(json.dumps(safe_execute(data), ensure_ascii=True) + "\n")
        output.flush()


def safe_execute(data):
    try:
        if isinstance(data, Exception):
            raise data
        # Keep provider diagnostics private; the parent sees only structured safe results.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return execute(data)
    except Exception as exc:
        kind = type(exc).__name__
        messages = {
            "AuthenticationError": "Gemini authentication failed. Check the configured Gemini secret.",
            "RateLimitError": "Gemini API quota or rate limit reached. Try again later.",
            "ContentFilteredError": "Gemini declined the VGL request.",
            "UnusableReplyError": "Gemini did not return valid VGL after the SDK retry.",
            "MaxTokensError": "Gemini VGL response exceeded the SDK output budget.",
            "FileNotFoundError": "Gemini key or SDK file is missing.",
            "ModuleNotFoundError": "The isolated Bria SDK installation is incomplete.",
        }
        causes = []
        current = exc
        for _ in range(5):
            if current is None:
                break
            status = getattr(current, "status_code", None)
            # Classify the error locally; never expose the original message.
            detail = str(current).lower()
            codes = [code for code in ("invalid_argument", "permission_denied", "not_found",
                       "resource_exhausted", "failed_precondition", "unsupportedparams",
                       "response_schema", "response schema", "thinking", "api key",
                       "user location", "billing", "free tier", "model is not found", "seed")
                     if code in detail]
            causes.append({"type": type(current).__name__, "status": status if isinstance(status, int) else None, "flags": codes})
            current = current.__cause__
        return {"error": messages.get(kind, "Gemini VGL request failed (" + kind + "). No fallback to Qwen was used."),
                "diagnostic": causes}

if __name__ == "__main__":
    serve() if sys.argv[1:] == ["--serve"] else main()
