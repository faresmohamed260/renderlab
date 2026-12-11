"""P4 hands-on test page (local only, this PC): generate through the real API and watch it live.

The owner signs in as the QA account on http://127.0.0.1:8774 (the agent never handles the password).
Each Generate sends ONE job (POST /v1/jobs, new key) and polls it every 0.5 s, showing for every image:
the step previews (blur to sharp, `previews` with final=false), the final image (final=true) and the
time each appeared. This server only forwards those calls (no Origin header; the token is passed through,
never stored or logged). Every submission is journaled (owner key + job ID) for later clean-up with the
normal app_delete path. Not a product UI: a qualification tool (see docs/architecture/DIRECT-RENDER-PATH.md).

  python qualification/p4_test_page.py --journal <file>
"""
import argparse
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
PORT = 8774
RUNTIME = Path("B:/homelab/renderlab-inference/auth-runtime")

PAGE = """<!doctype html><meta charset=utf-8><title>RenderLab test page</title>
<style>
body{font:15px system-ui;margin:24px auto;max-width:1100px;color:#1f2937;background:#f8fafc}
h2{margin:0 0 4px}.muted{color:#6b7280;font-size:13px}
.box{background:#fff;border:1px solid #e5e7eb;border-radius:10px;padding:14px;margin:12px 0}
input,textarea,select,button{font:inherit;padding:7px 10px;border:1px solid #d1d5db;border-radius:7px}
textarea{width:100%;box-sizing:border-box;height:64px}button{background:#111827;color:#fff;cursor:pointer}
button:disabled{opacity:.4;cursor:default}#state{font-weight:600}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.card{background:#fff;border:1px solid #e5e7eb;border-radius:10px;overflow:hidden}
.frame{aspect-ratio:1;background:#e5e7eb;display:flex;align-items:center;justify-content:center;overflow:hidden}
.frame img{width:100%;height:100%;object-fit:cover;transition:filter .6s ease}
.meta{padding:8px 10px;font-size:13px}.tag{display:inline-block;padding:1px 7px;border-radius:9px;font-size:12px}
.wait{background:#f3f4f6}.step{background:#fef3c7;color:#92400e}.done{background:#dcfce7;color:#166534}.fail{background:#fee2e2;color:#991b1b}
.tl{font:12px ui-monospace,monospace;color:#374151;white-space:pre-wrap}
</style>
<h2>RenderLab test page</h2><div class=muted>Local only · real API · QA account · step previews are low-detail frames, blurred by step</div>
<div class=box id=login><input id=email type=email placeholder="QA account email" size=32>
<input id=pw type=password placeholder="Password" size=22> <button id=signin disabled>Sign in</button> <span id=who class=muted></span></div>
<div class=box><textarea id=prompt placeholder="Describe the image">A cozy reading nook by a rainy window, warm lamp light</textarea>
<div style="margin-top:8px">Images <select id=count><option>1</option><option>2</option><option selected>3</option><option>4</option></select>
<button id=go disabled>Generate</button> <span id=state class=muted>Loading…</span></div></div>
<div class=grid id=cards></div>
<div class=box><b>Timeline</b> <span class=muted>(seconds after pressing Generate)</span><div class=tl id=tl></div></div>
<script src="/sdk.js"></script><script>
const $=i=>document.getElementById(i);let cfg,client,token=null,busy=false;
async function call(path,body){const h={Authorization:"Bearer "+token};if(body)h["Content-Type"]="application/json";
 const r=await fetch(path,{method:body?"POST":"GET",headers:h,body:body?JSON.stringify(body):undefined,cache:"no-store"});
 return{status:r.status,data:await r.json().catch(()=>null)}}
function log(t0,msg){$("tl").textContent+=((Date.now()-t0)/1000).toFixed(1).padStart(6)+" s  "+msg+"\\n"}
function card(i){let c=$("c"+i);if(c)return c;c=document.createElement("div");c.className="card";c.id="c"+i;
 c.innerHTML='<div class=frame><span class=muted>waiting</span></div><div class=meta><span class="tag wait">waiting</span> image '+(i+1)+' <span class=muted></span></div>';
 $("cards").append(c);return c}
function show(c,url,blur,tag,cls,note){const f=c.querySelector(".frame");let img=f.querySelector("img");
 if(!img){f.innerHTML="";img=document.createElement("img");f.append(img)}
 const next=new Image();next.onload=()=>{img.src=next.src;img.style.filter=blur?`blur(${blur}px)`:"none"};next.src=url;
 const t=c.querySelector(".tag");t.className="tag "+cls;t.textContent=tag;c.querySelector(".meta .muted").textContent=note}
$("signin").onclick=async()=>{$("signin").disabled=true;
 const s=await client.auth.signInWithPassword({email:$("email").value,password:$("pw").value});$("pw").value="";
 if(s.error||!s.data.session){$("who").textContent="Sign-in failed";$("signin").disabled=false;return}
 token=s.data.session.access_token;const v=await call("/proxy/session");
 if(v.status!==200||v.data.userId!==cfg.user){$("who").textContent="Not the QA account: signed out";token=null;await client.auth.signOut({scope:"local"});$("signin").disabled=false;return}
 $("who").textContent="Signed in as the QA account";$("go").disabled=false;$("state").textContent="Ready."};
$("go").onclick=async()=>{if(busy||!token)return;busy=true;$("go").disabled=true;$("cards").innerHTML="";$("tl").textContent="";
 const n=+$("count").value,t0=Date.now(),seen={},finals={};for(let i=0;i<n;i++)card(i);
 try{const sub=await call("/proxy/jobs",{prompt:$("prompt").value,count:n});
  if(sub.status!==202&&sub.status!==200)throw Error("submit HTTP "+sub.status+" "+JSON.stringify(sub.data));
  log(t0,"submitted (job "+sub.data.id+")");let st=sub.data;
  while(true){const r=await call("/proxy/jobs/"+sub.data.id);
   if(r.status===401){const s=await client.auth.refreshSession();token=s.data.session&&s.data.session.access_token;continue}
   if(r.status===200||r.status===202){st=r.data;
    for(const p of (st.previews||[])){const c=card(p.index),secs=((Date.now()-t0)/1000).toFixed(1);
     if(p.final){if(!finals[p.index]){finals[p.index]=1;show(c,p.url,0,"done","done",secs+" s");log(t0,"image "+(p.index+1)+" final")}}
     else if(!finals[p.index]&&seen[p.index]!==p.step){seen[p.index]=p.step;
      show(c,p.url,Math.round(14*(1-p.step/p.total)),"step "+p.step+"/"+p.total,"step",secs+" s");log(t0,"image "+(p.index+1)+" step "+p.step+"/"+p.total)}}
    if(!["submitted","submission_unknown","running","queued","pending"].includes(st.status))break}
   $("state").textContent="Working… "+((Date.now()-t0)/1000).toFixed(0)+" s";await new Promise(r=>setTimeout(r,500))}
  log(t0,"job "+st.status);$("state").textContent="Job "+st.status+" in "+((Date.now()-t0)/1000).toFixed(1)+" s";
  if(st.status!=="succeeded")for(let i=0;i<n;i++)if(!finals[i]){const t=card(i).querySelector(".tag");t.className="tag fail";t.textContent=st.status}
 }catch(e){$("state").textContent="Stopped: "+e.message}finally{busy=false;$("go").disabled=!token}};
(async()=>{cfg=await(await fetch("/config",{cache:"no-store"})).json();
 client=supabase.createClient(cfg.url,cfg.key,{auth:{persistSession:false,autoRefreshToken:false,detectSessionInUrl:false,storageKey:"rl-test-page"}});
 $("signin").disabled=false;$("state").textContent="Sign in first."})();
</script>"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True)
    journal = Path(parser.parse_args().journal)
    report = json.loads(journal.read_text(encoding="utf-8")) if journal.exists() else {"owner": OWNER, "submissions": []}
    save = lambda: journal.write_text(json.dumps(report, indent=1), encoding="utf-8")
    save()
    import modal
    history = modal.Function.from_name("renderlab-history", "history_action", environment_name="main")
    revision = history.remote({"action": "app_catalog", "owner": OWNER})["catalogRevision"]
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
            if not self.path.startswith("/proxy/jobs/"):  # status polls are too frequent to print
                print(f"{self.command} {self.path} {args[1] if len(args) > 1 else ''}", flush=True)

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
                return self.reply(200, json.dumps({"url": f"https://{REF}.supabase.co", "key": key, "user": QA_USER}).encode())
            auth = self.auth()
            if auth and self.path == "/proxy/session":
                return self.reply(*forward("GET", "/v1/session", auth))
            if auth and re.fullmatch(r"/proxy/jobs/[A-Za-z0-9_-]{1,100}", self.path):
                return self.reply(*forward("GET", "/v1/jobs/" + self.path.rsplit("/", 1)[1], auth))
            self.reply(404, b"{}")

        def do_POST(self):
            auth = self.auth()
            if not self.allowed() or not auth or self.path != "/proxy/jobs":
                return self.reply(404, b"{}")
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 20000)))
                prompt, count = body["prompt"], body["count"]
                if not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 2000 or count not in (1, 2, 3, 4):
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                return self.reply(400, b'{"error":"prompt (1-2000 chars) and count 1-4 required"}')
            job = {"key": "p4-test-page-" + uuid.uuid4().hex,
                   "request": {"appId": "create-image", "values": {"instruction": prompt.strip()}, "files": {},
                               "catalogRevision": revision, **({"batchCount": count} if count > 1 else {})}}
            entry = {"key": job["key"], "count": count, "at": time.time()}
            report["submissions"].append(entry)
            save()  # journaled before the call (clean-up uses the key)
            status, raw = forward("POST", "/v1/jobs", auth, json.dumps(job).encode())
            entry["status"] = status
            try:
                entry["job_id"] = json.loads(raw).get("id")
            except ValueError:
                pass
            save()
            self.reply(status, raw)

    print(f"RenderLab test page: http://127.0.0.1:{PORT}  (journal {journal})", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()


if __name__ == "__main__":
    sys.exit(main())
