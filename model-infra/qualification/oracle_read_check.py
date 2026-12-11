"""P7 5b: signed-in READ-ONLY check of the Oracle API against the Modal API (local page, this PC only).

The owner signs in as the QA account on http://127.0.0.1:8775 (the agent never handles the password).
The page calls session, job list and app catalog on BOTH APIs through this forwarder and compares
answers and times. No job is submitted, nothing is rendered or deleted. Token passed through, never
stored or logged. Results (no token, no job contents) go to --report.

  python qualification/oracle_read_check.py --report <file>
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APIS = {"oracle": "https://79-72-92-247.sslip.io",
        "modal": "https://faresmohamed260-main--renderlab-api.eu-west.modal.run"}
REF = "rashyleshocuvpgcooxy"
QA_USER = "548102c5-fd40-4d8a-9dd2-03bb4fc9b9f6"
PORT = 8775
RUNTIME = Path("B:/homelab/renderlab-inference/auth-runtime")
CALLS = {"session": ("GET", "/v1/session", None),
         "jobs": ("GET", "/v1/jobs?limit=5", None),
         "catalog": ("POST", "/v1/actions", {"action": "app_catalog"})}

PAGE = """<!doctype html><meta charset=utf-8><title>P7 Oracle API check</title>
<style>body{font:15px system-ui;max-width:640px;margin:40px auto;color:#222}input,button{font:inherit;padding:6px 10px;margin:4px 0}
li.pass{color:#16794a}li.fail{color:#b42318}#state{font-weight:600}td,th{padding:3px 10px;text-align:left}</style>
<h2>Oracle API check (read only)</h2>
<p>Sign in as the <b>QA test account</b>. Nothing is rendered, submitted or deleted.</p>
<input id=email type=email placeholder="QA account email" size=40><br>
<input id=pw type=password placeholder="Password" size=40><br>
<button id=go disabled>Sign in and check</button>
<p id=state>Loading…</p><ol id=results></ol><table id=times></table>
<script src="/sdk.js"></script><script>
const $=i=>document.getElementById(i);let cfg,client;
function check(l,p){const li=document.createElement("li");li.className=p?"pass":"fail";li.textContent=(p?"PASS · ":"FAIL · ")+l;$("results").append(li);return p}
$("go").onclick=async()=>{$("go").disabled=true;let token;
 try{const s=await client.auth.signInWithPassword({email:$("email").value,password:$("pw").value});$("pw").value="";
  if(!check("Signed in",!s.error&&!!s.data.session))return;token=s.data.session.access_token;
  $("state").textContent="Checking…";
  const r=await(await fetch("/run",{method:"POST",headers:{Authorization:"Bearer "+token},cache:"no-store"})).json();
  for(const c of r.checks)check(c.label,c.pass);
  $("times").innerHTML="<tr><th>call</th><th>Oracle ms</th><th>Modal ms</th></tr>"+Object.keys(r.ms.oracle).map(k=>`<tr><td>${k}</td><td>${r.ms.oracle[k].join(" / ")}</td><td>${r.ms.modal[k].join(" / ")}</td></tr>`).join("");
  $("state").textContent="Done. You can close this page.";
 }catch(e){$("state").textContent="Stopped: "+e.message}
 finally{if(client)await client.auth.signOut({scope:"local"}).catch(()=>{})}};
(async()=>{cfg=await(await fetch("/config",{cache:"no-store"})).json();
 client=supabase.createClient(cfg.url,cfg.key,{auth:{persistSession:false,autoRefreshToken:false,detectSessionInUrl:false,storageKey:"rl-p7-check"}});
 $("go").disabled=false;$("state").textContent="Ready. Sign in to start."})();
</script>"""


def call(api, name, auth):
    method, path, body = CALLS[name]
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(APIS[api] + path, data=data, method=method,
                                 headers={"Authorization": auth, **({"Content-Type": "application/json"} if data else {})})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    ms = round((time.perf_counter() - t) * 1000)
    try:
        return status, json.loads(raw), ms
    except ValueError:
        return status, None, ms


def run(auth):
    out, ms, checks = {}, {"oracle": {}, "modal": {}}, []
    for api in APIS:
        for name in CALLS:
            times = []
            for _ in range(3):  # first call may include a cold start
                status, body, t = call(api, name, auth)
                times.append(t)
            out[(api, name)] = (status, body)
            ms[api][name] = times
    for name in CALLS:
        (so, bo), (sm, bm) = out[("oracle", name)], out[("modal", name)]
        checks.append({"label": f"{name}: Oracle HTTP {so}, Modal HTTP {sm}", "pass": so == sm == 200})
    who = out[("oracle", "session")][1] or {}
    checks.append({"label": "Oracle sees the QA account", "pass": who.get("userId") == QA_USER})
    jo, jm = (out[(a, "jobs")][1] or {} for a in APIS)
    ids = lambda j: [x.get("id") for x in j.get("jobs", j.get("items", []))] if isinstance(j, dict) else None
    checks.append({"label": f"Same job list on both ({len(ids(jo) or [])} jobs)", "pass": ids(jo) == ids(jm) and ids(jo) is not None})
    co, cm = (out[(a, "catalog")][1] or {} for a in APIS)
    rev = lambda c: (c.get("result") or {}).get("catalogRevision")
    checks.append({"label": "Same app catalog revision on both", "pass": rev(co) is not None and rev(co) == rev(cm)})
    return {"checks": checks, "ms": ms}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", required=True)
    report = Path(parser.parse_args().report)
    key = json.loads((RUNTIME / "qa-config.json").read_text(encoding="utf-8-sig"))["key"]
    if not key.startswith("sb_publishable_"):
        raise SystemExit("publishable key expected")
    sdk = (RUNTIME / "node_modules/@supabase/supabase-js/dist/umd/supabase.js").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            print(f"{self.command} {self.path} {args[1] if len(args) > 1 else ''}", flush=True)

        def reply(self, status, body, ctype="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def allowed(self):
            return self.headers.get("Host") == f"127.0.0.1:{PORT}"

        def do_GET(self):
            if not self.allowed():
                return self.reply(403, b"{}")
            if self.path == "/":
                return self.reply(200, PAGE.encode(), "text/html; charset=utf-8")
            if self.path == "/sdk.js":
                return self.reply(200, sdk, "application/javascript")
            if self.path == "/config":
                return self.reply(200, json.dumps({"url": f"https://{REF}.supabase.co", "key": key}).encode())
            self.reply(404, b"{}")

        def do_POST(self):
            a = self.headers.get("Authorization", "")
            if not self.allowed() or self.path != "/run" or not re.fullmatch(r"Bearer [A-Za-z0-9._-]{20,4096}", a):
                return self.reply(404, b"{}")
            result = run(a)
            report.write_text(json.dumps({"at": time.time(), **result}, indent=1), encoding="utf-8")
            self.reply(200, json.dumps(result).encode())

    print(f"P7 Oracle read check: http://127.0.0.1:{PORT}  (report {report})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    sys.exit(main())
