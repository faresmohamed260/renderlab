"""P4 reads-only load test against the live API (no GPU, no renders, no writes).

  python tools/load_test.py --tokens TOKENS.json [--thumb-url URL] [--sessions 100] [--seconds 60]

TOKENS.json = {"users": [{"id": ..., "token": ...}, ...]} for disposable test accounts (never the owner's).
Sessions are spread evenly over the accounts. Each session loops: library list (GET /v1/jobs), job status
(GET /v1/jobs/{id} for a job in its list), thumbnail (GET the presigned R2 URL, if given), with a short think time.
Reports p50/p95 end-to-end per measure, p50/p95 server time from the Server-Timing header, and errors.
Stdlib only; tokens are never printed.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict

API = "https://79-72-92-247.sslip.io"
TARGETS = {"library": 0.5, "status": 0.5, "thumbnail": 0.3}  # p95 seconds, owner 2026-12-10


def pct(values, p):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(p / 100 * len(ordered)) - 1)]


def server_ms(header):
    if header and header.startswith("app;dur="):
        try:
            return float(header.split("=", 1)[1])
        except ValueError:
            return None
    return None


class Results:
    def __init__(self):
        self.lock = threading.Lock()
        self.wall = defaultdict(list)
        self.server = defaultdict(list)
        self.errors = defaultdict(int)
        self.error_kinds = defaultdict(int)

    def add(self, name, seconds, srv=None, error=None):
        with self.lock:
            if error:
                self.errors[name] += 1
                self.error_kinds[f"{name}: {error}"] += 1
            else:
                self.wall[name].append(seconds)
                if srv is not None:
                    self.server[name].append(srv / 1000)

    def summary(self):
        rows = []
        for name in ("library", "status", "thumbnail"):
            w, s = self.wall.get(name, []), self.server.get(name, [])
            if not w and not self.errors.get(name):
                continue
            p95 = pct(w, 95)
            rows.append({"measure": name, "requests": len(w) + self.errors.get(name, 0), "errors": self.errors.get(name, 0),
                         "p50": pct(w, 50), "p95": p95, "server_p50": pct(s, 50), "server_p95": pct(s, 95),
                         "target_p95": TARGETS[name], "meets": p95 is not None and p95 < TARGETS[name]})
        return {"rows": rows, "error_kinds": dict(self.error_kinds)}


def fetch(url, token=None, timeout=15):
    headers = {"Authorization": "Bearer " + token} if token else {}
    started = time.perf_counter()
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
        body = r.read()
        return time.perf_counter() - started, r.status, r.headers.get("Server-Timing"), body


def session(token, thumb, stop, results, think):
    job_ids = []
    while time.time() < stop:
        try:
            t, code, st, body = fetch(API + "/v1/jobs?limit=20", token)
            job_ids = [i["id"] for i in json.loads(body).get("items", [])] or job_ids
            results.add("library", t, server_ms(st))
        except Exception as e:  # noqa: BLE001 - every failure is a counted error
            results.add("library", 0, error=type(e).__name__ + (f" {e.code}" if isinstance(e, urllib.error.HTTPError) else ""))
        if job_ids:
            try:
                t, code, st, _ = fetch(API + "/v1/jobs/" + random.choice(job_ids), token)
                results.add("status", t, server_ms(st))
            except Exception as e:  # noqa: BLE001
                results.add("status", 0, error=type(e).__name__ + (f" {e.code}" if isinstance(e, urllib.error.HTTPError) else ""))
        if thumb:
            try:
                t, *_ = fetch(thumb)
                results.add("thumbnail", t)
            except Exception as e:  # noqa: BLE001
                results.add("thumbnail", 0, error=type(e).__name__ + (f" {e.code}" if isinstance(e, urllib.error.HTTPError) else ""))
        time.sleep(random.uniform(*think))


def run(tokens, thumb, sessions, seconds, think=(0.5, 1.5)):
    results = Results()
    stop = time.time() + seconds
    threads = [threading.Thread(target=session, args=(tokens[i % len(tokens)], thumb, stop, results, think), daemon=True)
               for i in range(sessions)]
    for th in threads:
        th.start()
        time.sleep(0.02)  # ramp over ~2 s
    for th in threads:
        th.join(seconds + 30)
    return results.summary()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tokens", required=True)
    ap.add_argument("--thumb-url")
    ap.add_argument("--sessions", type=int, default=100)
    ap.add_argument("--seconds", type=int, default=60)
    a = ap.parse_args()
    tokens = [u["token"] for u in json.load(open(a.tokens, encoding="utf-8"))["users"]]
    thumb = open(a.thumb_url, encoding="utf-8").read().strip() if a.thumb_url else None
    print(json.dumps({"sessions": a.sessions, "seconds": a.seconds, "accounts": len(tokens),
                      **run(tokens, thumb, a.sessions, a.seconds)}, indent=1))


if __name__ == "__main__":
    main()
