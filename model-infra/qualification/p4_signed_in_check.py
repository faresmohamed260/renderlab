"""P4: signed-in render check through the real API (local page, this PC only).

The owner signs in as the QA account on http://127.0.0.1:8773 (the agent never handles the password).
The page submits ONE remove-background job via POST /v1/jobs on the production API and polls it.
This server only forwards those calls (no Origin header, token passed through, never stored or logged).
Journaled before submission; a second submission is refused. Verification and deletion afterwards
are done from the journal (history app_get / app_delete with the same owner and key).

  python qualification/p4_signed_in_check.py --journal <new file>
"""
import argparse
import base64
import json
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

API = "https://faresmohamed260-main--renderlab-api.eu-west.modal.run"
REF = "rashyleshocuvpgcooxy"
QA_USER = "548102c5-fd40-4d8a-9dd2-03bb4fc9b9f6"
OWNER = f"supabase:{REF}:{QA_USER}"
PORT = 8773
ROOT = Path(__file__).resolve().parents[2]
RUNTIME = Path("B:/homelab/renderlab-inference/auth-runtime")

PAGE = """<!doctype html><meta charset=utf-8><title>P4 signed-in check</title>
<style>body{font:15px system-ui;max-width:560px;margin:40px auto;color:#222}input,button{font:inherit;padding:6px 10px;margin:4px 0}
li.pass{color:#16794a}li.fail{color:#b42318}#state{font-weight:600}</style>
<h2>P4 signed-in render check</h2>
<p>Sign in as the <b>QA test account</b>. One background-removal render runs through the real API.</p>
<input id=email type=email placeholder="QA account email" size=40><br>
<input id=pw type=password placeholder="Password" size=40><br>
<button id=go disabled>Sign in and run</button>
<p id=state>Loading…</p><ol id=results></ol>
<script src="/sdk.js"></script><script>
const $=i=>document.getElementById(i);let cfg,client;
function check(l,p){const li=document.createElement("li");li.className=p?"pass":"fail";li.textContent=(p?"PASS · ":"FAIL · ")+l;$("results").append(li);if(!p)throw Error(l)}
async function call(path,token,body){const h={Authorization:"Bearer "+token};if(body)h["Content-Type"]="application/json";
 const r=await fetch(path,{method:body?"POST":"GET",headers:h,body:body?JSON.stringify(body):undefined,cache:"no-store"});return{status:r.status,data:await r.json().catch(()=>null)}}
$("go").onclick=async()=>{$("go").disabled=true;let token;
 try{const s=await client.auth.signInWithPassword({email:$("email").value,password:$("pw").value});$("pw").value="";
  check("Signed in",!s.error&&!!s.data.session);token=s.data.session.access_token;
  const v=await call("/proxy/session",token);check("Signed in as the QA account",v.status===200&&v.data.userId===cfg.user);
  const t0=Date.now();const sub=await call("/proxy/jobs",token,cfg.job);check("Render submitted (HTTP "+sub.status+")",sub.status===202||sub.status===200);
  let st=sub.data;while(["submitted","submission_unknown","running","queued","pending"].includes(st.status)){
   $("state").textContent="Rendering… "+st.status+" · "+Math.round((Date.now()-t0)/1000)+" s";await new Promise(r=>setTimeout(r,3000));
   const r=await call("/proxy/jobs/"+sub.data.id,token);if(r.status!==200&&r.status!==202){$("state").textContent="Status check HTTP "+r.status+", retrying";continue}st=r.data}
  check("Render finished: "+st.status+" in "+Math.round((Date.now()-t0)/1000)+" s",st.status==="succeeded");
  $("state").textContent="Done. You can close this page.";
 }catch(e){$("state").textContent="Stopped: "+e.message}
 finally{if(client)await client.auth.signOut({scope:"local"}).catch(()=>{})}};
(async()=>{cfg=await(await fetch("/config",{cache:"no-store"})).json();
 client=supabase.createClient(cfg.url,cfg.key,{auth:{persistSession:false,autoRefreshToken:false,detectSessionInUrl:false,storageKey:"rl-p4-check"}});
 $("go").disabled=cfg.submitted;$("state").textContent=cfg.submitted?"Already submitted once.":"Ready. Sign in to start."})();
</script>"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True)
    journal = Path(parser.parse_args().journal)
    if journal.exists():
        raise SystemExit("journal exists: never re-run a journaled check")
    import modal
    history = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
    catalog = history.remote({"action": "app_catalog", "owner": OWNER})
    source = ROOT / "workflow-registry/models/birefnet/tests/fixtures/source.png"
    image = {"name": "source.png", "type": "image/png", "data": base64.b64encode(source.read_bytes()).decode()}
    job = {"key": "p4-signed-in-" + uuid.uuid4().hex,
           "request": {"appId": "remove-background", "values": {}, "files": {"image": [image]},
                       "catalogRevision": catalog["catalogRevision"]}}
    report = {"owner": OWNER, "key": job["key"], "started": time.time(), "submitted": False}
    save = lambda: journal.write_text(json.dumps(report, indent=1), encoding="utf-8")
    save()
    key = json.loads((RUNTIME / "qa-config.json").read_text(encoding="utf-8-sig"))["key"]
    if not key.startswith("sb_publishable_"):
        raise SystemExit("publishable key expected")
    sdk = (RUNTIME / "node_modules/@supabase/supabase-js/dist/umd/supabase.js").read_bytes()

    def forward(method, path, auth, body=None):
        req = urllib.request.Request(API + path, data=body, method=method,
                                     headers={"Authorization": auth, **({"Content-Type": "application/json"} if body else {})})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            path = "/proxy/jobs/{id}" if self.path.startswith("/proxy/jobs/") else self.path
            print(f"{self.command} {path} {args[1] if len(args) > 1 else ''}", flush=True)

        def reply(self, status, body, ctype="application/json"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def allowed(self):
            return self.headers.get("Host") == f"127.0.0.1:{PORT}"

        def auth(self):
            a = self.headers.get("Authorization", "")
            return a if re.fullmatch(r"Bearer [A-Za-z0-9._-]{20,4096}", a) else None

        def do_GET(self):
            if not self.allowed():
                return self.reply(403, b"{}")
            if self.path == "/":
                return self.reply(200, PAGE.encode(), "text/html; charset=utf-8")
            if self.path == "/sdk.js":
                return self.reply(200, sdk, "application/javascript")
            if self.path == "/config":
                return self.reply(200, json.dumps({"url": f"https://{REF}.supabase.co", "key": key, "user": QA_USER,
                                                   "job": job, "submitted": report["submitted"]}).encode())
            auth = self.auth()
            if auth and self.path == "/proxy/session":
                return self.reply(*forward("GET", "/v1/session", auth))
            if auth and re.fullmatch(r"/proxy/jobs/[A-Za-z0-9_-]{1,100}", self.path):
                status, body = forward("GET", "/v1/jobs/" + self.path.rsplit("/", 1)[1], auth)
                if status in (200, 202):
                    report["last_status"] = json.loads(body).get("status")
                    report["last_seen"] = time.time()
                    save()
                return self.reply(status, body)
            self.reply(404, b"{}")

        def do_POST(self):
            auth = self.auth()
            if not self.allowed() or not auth or self.path != "/proxy/jobs":
                return self.reply(404, b"{}")
            if report["submitted"]:
                return self.reply(409, b'{"error":"already submitted once"}')
            report["submitted"], report["submitted_at"] = True, time.time()
            save()  # journal before the call: never send twice
            status, body = forward("POST", "/v1/jobs", auth, json.dumps(job).encode())
            report["submit_status"] = status
            try:
                report["job_id"] = json.loads(body).get("id")
            except ValueError:
                pass
            save()
            self.reply(status, body)

    print(f"P4 signed-in check: http://127.0.0.1:{PORT}  (journal {journal})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    sys.exit(main())
