"""P4 fix 2: a tiny private render per pool, run before the GPU memory snapshot, so restored GPUs
already hold the model (no ~9 s load on the first real render).

Fixed placeholder prompt, 256x256, 1 step, lite weights (the default variant). No user data, no R2,
output deleted right after. A failure only means the first real render loads the model itself.
"""
import json

_FIBO_PROMPT = json.dumps({"short_description": "A red cube on a white background."})

WARMUP = {
    "fibo-2": {
        "1": {"class_type": "UNETLoader",
              "inputs": {"unet_name": "fibo2_edit_turbo_int8_convrot.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader",
              "inputs": {"clip_name": "qwen3vl_4b_int8_convrot.safetensors", "type": "fibo2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae.safetensors"}},
        "5": {"class_type": "TextEncodeFibo2",
              "inputs": {"clip": ["2", 0], "vae": ["3", 0], "prompt": _FIBO_PROMPT, "negative_prompt": "",
                         "width": 256, "height": 256, "batch_size": 1}},
        "6": {"class_type": "KSampler",
              "inputs": {"model": ["1", 0], "seed": 42, "steps": 1, "cfg": 1.0, "sampler_name": "euler",
                         "scheduler": "simple", "positive": ["5", 0], "negative": ["5", 1],
                         "latent_image": ["5", 2], "denoise": 1.0}},
        "7": {"class_type": "VAEDecode", "inputs": {"samples": ["6", 0], "vae": ["3", 0]}},
        "8": {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": "warmup"}},
    },
}


def warmup_graph(pool):
    return WARMUP.get(pool)
