"""FMEA F10 live check on the prompt server, no Gemini spend (2026-12-12).

Runs the REAL prompt-writer code (vgl_worker.safe_execute -> Bria SDK -> litellm 1.112, installed versions on the
prompt host) against a local fake Gemini endpoint (GEMINI_API_BASE) that answers with Google's documented error
replies (ai.google.dev/gemini-api/docs/troubleshooting: status code + google.rpc status). A dummy key is used, never
the real one, and the service env file is not loaded, so no request is billed. The resulting safe diagnostic is
mapped by the deployed preparation.prompt_code. Prints one JSON line per case and a summary.

  sudo -u renderlab /opt/renderlab/venv/bin/python fault_check_prompt.py /opt/renderlab/registry/models/fibo-2
"""
import importlib.util
import json
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

CASES = [  # (name, HTTP status, google.rpc status, message, expected code)
    ("invalid_argument", 400, "INVALID_ARGUMENT", "Request contains an invalid argument.", "prompt_rejected"),
    ("api_key_invalid", 400, "INVALID_ARGUMENT", "API key not valid. Please pass a valid API key.", "prompt_setup"),
    ("permission_denied", 403, "PERMISSION_DENIED", "The caller does not have permission.", "prompt_setup"),
    ("model_not_found", 404, "NOT_FOUND", "models/x is not found for API version v1beta.", "prompt_setup"),
    ("rate_limited", 429, "RESOURCE_EXHAUSTED", "Resource has been exhausted (e.g. check quota).", "prompt_busy"),
    ("internal", 500, "INTERNAL", "An internal error has occurred.", "prompt_unavailable"),
    ("overloaded", 503, "UNAVAILABLE", "The model is overloaded. Please try again later.", "prompt_unavailable"),
    ("deadline", 504, "DEADLINE_EXCEEDED", "Deadline exceeded.", "prompt_unavailable"),
]


class Fake(BaseHTTPRequestHandler):
    case = None
    hits = 0

    def do_POST(self):
        Fake.hits += 1
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        _, status, rpc, message, _ = Fake.case
        body = json.dumps({"error": {"code": status, "message": message, "status": rpc}}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def load(folder, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(folder, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main(folder):
    for name in ("GOOGLE_API_KEY", "GEMINI_API_KEY", "VERTEXAI_PROJECT"):
        os.environ.pop(name, None)
    os.environ.update({"GEMINI_API_KEY": "fmea-dummy-not-a-real-key", "LITELLM_LOCAL_MODEL_COST_MAP": "True"})
    sys.path.insert(0, folder)
    worker, prep = load(folder, "vgl_worker"), load(folder, "preparation")
    port = free_port()
    server = HTTPServer(("127.0.0.1", port), Fake)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    request = {"mode": "generate", "instruction": "a red cube on a table", "seed": 1}
    results = []
    for case in CASES:
        Fake.case, Fake.hits = case, 0
        os.environ["GEMINI_API_BASE"] = f"http://127.0.0.1:{port}"
        t0 = time.monotonic()
        out = worker.safe_execute(dict(request))
        seconds = round(time.monotonic() - t0, 2)  # the SDK's own retry chain until it gives up
        code = prep.prompt_code(out) if "error" in out else None
        results.append({"case": case[0], "http": case[1], "fake_hits": Fake.hits, "seconds": seconds, "code": code,
                        "expected": case[4], "ok": code == case[4] and Fake.hits > 0,
                        "diagnostic": out.get("diagnostic")})
    # Network failure: nothing listening at the endpoint.
    os.environ["GEMINI_API_BASE"] = f"http://127.0.0.1:{free_port()}"
    out = worker.safe_execute(dict(request))
    code = prep.prompt_code(out) if "error" in out else None
    results.append({"case": "connection_refused", "http": None, "fake_hits": 0, "code": code,
                    "expected": "prompt_unavailable", "ok": code == "prompt_unavailable", "diagnostic": out.get("diagnostic")})
    server.shutdown()
    for r in results:
        print(json.dumps(r))
    print(json.dumps({"summary": f"{sum(r['ok'] for r in results)}/{len(results)}"}))


if __name__ == "__main__":
    main(sys.argv[1])
