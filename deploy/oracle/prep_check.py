"""P7 5a check, run as root on renderlab-api: call the kept-loaded prompt writer over the private link.
No GPU, no user data. Prints timings and sizes only (never the token or the written VGL).
  sudo /opt/renderlab/venv/bin/python prep_check.py [rounds]
"""
import base64, io, json, re, sys, time
import httpx
from PIL import Image

URL = "https://10.0.0.208:8080"  # private HTTPS (prompt_tls.sh), CA in /etc/renderlab/prep-ca.crt
token = next(re.match(r'RENDERLAB_INFERENCE_TOKEN="(.*)"$', l).group(1)
             for l in open("/etc/renderlab/writer.env") if l.startswith("RENDERLAB_INFERENCE_TOKEN="))
H = {"Authorization": "Bearer " + token}
PROMPTS = [  # same as model-infra/qualification/measure_prompt_step.py (P0)
    ("generate", "A small red cube on a white table"),
    ("generate", "A cozy reading nook by a rainy window, warm lamp light, a cat asleep on a knitted blanket"),
    ("generate", "Product photo of a matte black wireless headphone on a concrete pedestal, soft studio light, "
                 "shallow depth of field, subtle reflections, minimal background"),
    ("edit", "Make the background a sunny beach"),
]
buf = io.BytesIO(); Image.new("RGB", (1024, 1024), (90, 120, 160)).save(buf, "PNG")
picture = base64.b64encode(buf.getvalue()).decode()

with httpx.Client(timeout=300, verify="/etc/renderlab/prep-ca.crt") as c:
    print("unauthenticated:", c.get(URL + "/health").status_code)
    r = c.get(URL + "/health", headers=H); print("health:", r.status_code, r.json().get("gpu_required"))
    t = time.perf_counter()
    r = c.post(URL + "/prepare", headers=H, json={"model_id": "fibo-2", "inputs": {
        "mode": "generate", "seed": 7, "vgl_json": {"short_description": "test"}}})
    print(f"manual VGL: {r.status_code} {time.perf_counter()-t:.2f}s writer={r.json().get('metadata', {}).get('vgl_writer')}")
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    for n in range(rounds):
        for i, (mode, text) in enumerate(PROMPTS):
            inputs = {"mode": mode, "instruction": text, "seed": 1000 + i, "images": [picture] if mode == "edit" else []}
            t = time.perf_counter()
            r = c.post(URL + "/prepare", headers=H, json={"model_id": "fibo-2", "inputs": inputs})
            wall = time.perf_counter() - t
            body = r.json()
            m = body.get("metadata", {})
            print(f"round {n+1} {mode:8s} {len(text.split()):2d} words: HTTP {r.status_code} wall {wall:5.2f}s "
                  f"gemini {m.get('vgl_seconds')}s model={m.get('vgl_model')} vgl_chars={len(json.dumps(m.get('vgl_json') or {}))}"
                  + ("" if r.status_code == 200 else f" error={body.get('error')}"))
