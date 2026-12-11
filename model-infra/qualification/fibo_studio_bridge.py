"""Local test bridge: the owner's Fibo 2.0 Studio page, unchanged, driven by the RenderLab cloud API.

Serves B:/ComfyUI/Fibo-2.0-Local/upstream/studio.html as is (read at start, not copied into this repo) and
answers the calls it makes to its own local server (/local/*) from the real RenderLab API instead of a local
ComfyUI. A small sign-in panel is added to the page: the owner signs in as the QA account (the agent never
handles the password); the page hands the session token to this local process, which keeps it in memory
only (never written or logged) and uses it for every API call.

Wired: Text to Image (prompt, image count 1-4, width, height, seed / random, steps, negative prompt, manual
VGL), live step previews (blur to sharp: the Studio's own preview socket protocol is replayed from the API's
step previews) and each image appearing as soon as it is done. Not wired: Edit, inspiration images,
cancel, history, upscale and background removal (they answer with a clear message).

Every submission is journaled (owner key, job ID) for clean-up with the normal app_delete path.
Local only (127.0.0.1), Host/Origin checked. Qualification tool, not a product UI.

  python qualification/fibo_studio_bridge.py --journal <file>
"""
import argparse
import asyncio
import json
import random
import re
import time
import uuid
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout, WSMsgType, web

API = "https://79-72-92-247.sslip.io"  # P7 H7 (2026-12-11): API on the Oracle host; Modal API stopped
REF = "rashyleshocuvpgcooxy"
QA_USER = "548102c5-fd40-4d8a-9dd2-03bb4fc9b9f6"
OWNER = f"supabase:{REF}:{QA_USER}"
PORT = 7875
STUDIO = Path("B:/ComfyUI/Fibo-2.0-Local/upstream")
RUNTIME = Path("B:/homelab/renderlab-inference/auth-runtime")
PENDING = ("submitted", "submission_unknown", "running", "queued", "pending")
MAX_SEED = 2**31 - 1

PANEL = """<div id=rl-bridge style="position:fixed;right:12px;bottom:12px;z-index:99999;background:#111827;color:#fff;
font:13px system-ui;padding:10px 12px;border-radius:10px;box-shadow:0 6px 24px #0006;max-width:300px">
<b>RenderLab cloud</b> <span id=rl-who style="color:#9ca3af">· not signed in</span>
<div id=rl-form style="margin-top:6px"><input id=rl-email type=email placeholder="QA account email" style="width:100%;margin:2px 0;padding:5px">
<input id=rl-pw type=password placeholder="Password" style="width:100%;margin:2px 0;padding:5px">
<button id=rl-go style="width:100%;padding:6px;margin-top:2px">Sign in</button></div>
<div style="color:#9ca3af;margin-top:4px">Text to Image runs on RenderLab's cloud GPUs. Edit is not wired.</div></div>
<script src="/bridge/sdk.js"></script><script>
(async()=>{const $=i=>document.getElementById(i);const cfg=await(await fetch("/bridge/config")).json();
 const client=supabase.createClient(cfg.url,cfg.key,{auth:{persistSession:false,autoRefreshToken:true,detectSessionInUrl:false,storageKey:"rl-bridge"}});
 async function hand(session){const r=await fetch("/bridge/session",{method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({token:session.access_token})});return r.ok}
 client.auth.onAuthStateChange((event,session)=>{if(event==="TOKEN_REFRESHED"&&session)hand(session)});
 if(cfg.signedIn){$("rl-form").style.display="none";$("rl-who").textContent="· signed in (QA)"}
 $("rl-go").onclick=async()=>{$("rl-go").disabled=true;const s=await client.auth.signInWithPassword({email:$("rl-email").value,password:$("rl-pw").value});
  $("rl-pw").value="";if(s.error||!s.data.session||!(await hand(s.data.session))){$("rl-who").textContent="· sign-in failed (QA account only)";$("rl-go").disabled=false;return}
  $("rl-form").style.display="none";$("rl-who").textContent="· signed in (QA)"}})();
</script>"""


class Bridge:
    def __init__(self, journal, revision, publishable, sdk):
        self.journal, self.revision, self.publishable, self.sdk = journal, revision, publishable, sdk
        self.report = json.loads(journal.read_text(encoding="utf-8")) if journal.exists() else {"owner": OWNER, "submissions": []}
        self.token = None
        self.jobs = {}
        self.page = (STUDIO / "studio.html").read_text(encoding="utf-8")
        self.page = self.page.replace("</body>", PANEL + "</body>") if "</body>" in self.page else self.page + PANEL
        self.session = None

    def save(self):
        self.journal.write_text(json.dumps(self.report, indent=1), encoding="utf-8")

    async def api(self, method, path, body=None):
        async with self.session.request(method, API + path, json=body,
                                        headers={"Authorization": "Bearer " + (self.token or "")}) as r:
            return r.status, await r.json(content_type=None)

    async def fetch_bytes(self, url):
        async with self.session.get(url) as r:
            return (await r.read()) if r.status == 200 else None

    # ---- the Studio's local endpoints -------------------------------------------------------------
    async def index(self, request):
        return web.Response(text=self.page, content_type="text/html")

    async def health(self, request):
        return web.json_response({"model": "FIBO 2.0 (RenderLab cloud)", "engine": "RenderLab API", "loaded": True,
                                  "idle_timeout_seconds": 0, "gpu_idle": False, "cpu_model_cache": True,
                                  "writer": "Gemini (cloud)", "writer_model": "gemini-3.5-flash-lite",
                                  "vgl_writers": {"qwen": False, "gemini": True}, "upscale_ready": False,
                                  "background_removal_ready": False, "generation_ready": True})

    async def unsupported(self, request):
        return web.json_response({"error": "Not wired to the RenderLab cloud test (Text to Image only)."}, status=400)

    async def history(self, request):
        return web.json_response([])

    async def queue(self, request):
        return web.json_response({"jobs": [{"id": i, "state": j["state"], "cancelling": False,
                                            "completed": self.ready_count(j)} for i, j in self.jobs.items()
                                           if not j["finished"]]}, headers={"Cache-Control": "no-store"})

    async def generate(self, request):
        if not self.token:
            return web.json_response({"error": "Sign in as the QA account first (panel, bottom right)."}, status=401)
        data = await request.json()
        job_id = data.get("job_id")
        if not isinstance(job_id, str) or not re.fullmatch(r"[0-9a-f]{32}", job_id) or job_id in self.jobs:
            return web.json_response({"error": "Invalid or repeated render ID."}, status=400)
        if data.get("inspiration"):
            return web.json_response({"error": "Inspiration images are not wired to the cloud test yet."}, status=400)
        try:
            count = int(data.get("image_count", 1))
            if not 1 <= count <= 4:
                raise ValueError("RenderLab renders 1 to 4 images per batch.")
            seed = random.randint(1, MAX_SEED) if data.get("randomize") else max(1, min(int(float(data.get("seed", 42))), MAX_SEED))
            values = {"seed": seed, "steps": int(float(data.get("steps", 4))),
                      "width": int(float(data.get("width", 1024))), "height": int(float(data.get("height", 1024)))}
            instruction = (data.get("instruction") or "").strip()
            vgl = (data.get("json_instruction") or "").strip()
            if instruction:
                values["instruction"] = instruction
            elif vgl:
                values["vgl_json"] = json.loads(vgl)
            else:
                raise ValueError("Describe the image first.")
            if (data.get("negative_prompt") or "").strip():
                values["negative_prompt"] = data["negative_prompt"].strip()
        except (ValueError, TypeError) as exc:
            return web.json_response({"error": str(exc) or "Invalid settings."}, status=400)
        key = "studio-bridge-" + uuid.uuid4().hex
        body = {"key": key, "request": {"appId": "create-image", "values": values, "files": {},
                                        "catalogRevision": self.revision, **({"batchCount": count} if count > 1 else {})}}
        entry = {"key": key, "count": count, "at": time.time()}
        self.report["submissions"].append(entry)
        self.save()  # journaled before the call
        status, reply = await self.api("POST", "/v1/jobs", body)
        entry["status"], entry["job_id"] = status, (reply or {}).get("id")
        self.save()
        if status not in (200, 202) or not entry["job_id"]:
            return web.json_response({"error": f"RenderLab refused the job (HTTP {status})."}, status=502)
        job = {"api": entry["job_id"], "count": count, "seed": seed, "t0": time.monotonic(), "state": "pending",
               "finished": False, "error": None, "images": [None] * count, "events": [], "changed": asyncio.Event()}
        self.jobs[job_id] = job
        job["task"] = asyncio.create_task(self.follow(job_id, job))
        return web.json_response({"id": job_id, "state": "pending"}, status=202)

    def ready_count(self, job):
        n = 0
        while n < job["count"] and job["images"][n] is not None:
            n += 1
        return n

    def image(self, job_id, job, index):
        return {"image_data": f"/bridge/img/{job_id}/{index}.png", "filename": f"renderlab-{job_id[:8]}-{index + 1}.png",
                "seed": None, "history_id": None, "vgl_writer": "gemini", "vgl_model": "gemini-3.5-flash-lite"}

    async def render_status(self, request):
        job_id = request.match_info["job_id"]
        job = self.jobs.get(job_id)
        if job is None:
            raise web.HTTPNotFound()
        n = self.ready_count(job)
        return web.json_response({"finished": job["finished"], "state": "finished" if job["finished"] else job["state"],
                                  "cancelling": False, "images": [self.image(job_id, job, i) for i in range(n)],
                                  **({"error": job["error"]} if job["error"] else {})}, headers={"Cache-Control": "no-store"})

    async def img(self, request):
        job = self.jobs.get(request.match_info["job_id"])
        i = int(request.match_info["index"])
        data = job["images"][i] if job and i < job["count"] else None
        if not data:
            raise web.HTTPNotFound()
        return web.Response(body=data[0], content_type=data[1])

    async def follow(self, job_id, job):
        """Poll the RenderLab job every 0.4 s: record step frames and final images as they appear."""
        seen = set()
        try:
            while True:
                status, reply = await self.api("GET", "/v1/jobs/" + job["api"])
                if status in (200, 202) and isinstance(reply, dict):
                    if job["state"] == "pending":
                        job["state"] = "running"
                    for p in reply.get("previews") or []:
                        i = p.get("index")
                        if type(i) is not int or not 0 <= i < job["count"] or job["images"][i] is not None:
                            continue
                        if p.get("final"):
                            data = await self.fetch_bytes(p["url"])
                            if data:
                                job["images"][i] = (data, p.get("contentType") or "image/png")
                                job["events"].append(("final", i))
                                print(f"{job_id[:8]} image {i + 1} final at {time.monotonic() - job['t0']:.1f} s", flush=True)
                        elif (i, p["step"]) not in seen:
                            seen.add((i, p["step"]))
                            frame = await self.fetch_bytes(p["url"])
                            if frame:
                                job["events"].append(("step", i, p["step"], p["total"], frame))
                        job["changed"].set()
                    if reply.get("status") not in PENDING:
                        if reply.get("status") != "succeeded":
                            job["error"] = f"RenderLab job {reply.get('status')}."
                        elif self.ready_count(job) < job["count"]:
                            job["error"] = "Some images finished but were not captured by the test bridge."
                        break
                elif status == 401:
                    job["error"] = "Session expired: sign in again."
                    break
                await asyncio.sleep(0.4)
        except Exception as exc:
            job["error"] = "Bridge lost the job: " + type(exc).__name__
        finally:
            job["finished"] = True
            job["changed"].set()
            print(f"{job_id[:8]} finished at {time.monotonic() - job['t0']:.1f} s"
                  + (f" ({job['error']})" if job["error"] else ""), flush=True)

    async def preview(self, request):
        """The Studio's live preview socket, replayed from the API: 'executing'/'progress' events for the
        sampler (node 6) drive its blur-to-sharp, binary frames are ComfyUI preview images (type 1, JPEG),
        'batch_image' adds each finished image of a batch at once."""
        if request.headers.get("Origin") != f"http://127.0.0.1:{PORT}":
            raise web.HTTPForbidden()
        job_id = request.match_info["client_id"]
        ws = web.WebSocketResponse(heartbeat=30)
        await ws.prepare(request)
        for _ in range(50):  # the socket may open just before the job is registered
            if job_id in self.jobs:
                break
            await asyncio.sleep(0.1)
        job = self.jobs.get(job_id)
        if job is None:
            await ws.close()
            return ws
        await ws.send_json({"type": "executing", "data": {"node": "vgl"}})
        cursor, current = 0, None
        while not ws.closed:
            while cursor < len(job["events"]):
                ev = job["events"][cursor]
                cursor += 1
                if ev[0] == "step":
                    _, i, step, total, frame = ev
                    if current != i:
                        current = i
                        await ws.send_json({"type": "executing", "data": {"node": "6"}})
                    await ws.send_json({"type": "progress", "data": {"node": "6", "value": step, "max": total}})
                    await ws.send_bytes((1).to_bytes(4, "big") + (1).to_bytes(4, "big") + frame)
                else:
                    _, i = ev
                    await ws.send_json({"type": "executing", "data": {"node": "8"}})
                    if job["count"] > 1:
                        await ws.send_json({"type": "batch_image", "data": {"index": i, "image": self.image(job_id, job, i)}})
            if job["finished"] and cursor >= len(job["events"]):
                break
            job["changed"].clear()
            try:
                await asyncio.wait_for(job["changed"].wait(), 1)
            except asyncio.TimeoutError:
                pass
        await ws.close()
        return ws

    # ---- sign-in ----------------------------------------------------------------------------------
    async def config(self, request):
        return web.json_response({"url": f"https://{REF}.supabase.co", "key": self.publishable, "signedIn": bool(self.token)})

    async def sdk_js(self, request):
        return web.Response(body=self.sdk, content_type="application/javascript")

    async def take_session(self, request):
        token = (await request.json()).get("token")
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._-]{20,4096}", token):
            raise web.HTTPBadRequest()
        async with self.session.get(API + "/v1/session", headers={"Authorization": "Bearer " + token}) as r:
            who = await r.json(content_type=None) if r.status == 200 else {}
        if who.get("userId") != QA_USER:
            return web.json_response({"error": "QA account only"}, status=403)
        if self.revision is None:  # P7 H7: catalog version from the API (the Modal writer is stopped)
            async with self.session.post(API + "/v1/actions", headers={"Authorization": "Bearer " + token},
                                         json={"action": "app_catalog"}) as r:
                body = await r.json(content_type=None) if r.status == 200 else {}
            revision = (body.get("result") or {}).get("catalogRevision")
            if not isinstance(revision, str):
                return web.json_response({"error": "App catalog unavailable"}, status=502)
            self.revision = revision
        self.token = token  # memory only
        return web.json_response({"ok": True})


@web.middleware
async def local_only(request, handler):
    if request.host != f"127.0.0.1:{PORT}" or request.headers.get("Origin") not in (None, f"http://127.0.0.1:{PORT}"):
        return web.json_response({"error": "Open the bridge at its local address."}, status=403)
    return await handler(request)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--journal", required=True)
    journal = Path(parser.parse_args().journal)
    revision = None  # read through the API at sign-in (take_session)
    publishable = json.loads((RUNTIME / "qa-config.json").read_text(encoding="utf-8-sig"))["key"]
    if not publishable.startswith("sb_publishable_"):
        raise SystemExit("publishable key expected")
    sdk = (RUNTIME / "node_modules/@supabase/supabase-js/dist/umd/supabase.js").read_bytes()
    bridge = Bridge(journal, revision, publishable, sdk)
    bridge.save()

    async def start(app):
        bridge.session = ClientSession(timeout=ClientTimeout(total=60))

    async def stop(app):
        await bridge.session.close()

    app = web.Application(middlewares=[local_only], client_max_size=2 * 1024 * 1024)
    app.on_startup.append(start)
    app.on_cleanup.append(stop)
    app.add_routes([
        web.get("/", bridge.index), web.get("/health", bridge.health),
        web.get("/bria_logo.png", lambda r: web.FileResponse(STUDIO / "bria_logo.png")),
        web.static("/example_images", STUDIO / "example_images"),
        web.post("/local/generate", bridge.generate), web.post("/local/edit", bridge.unsupported),
        web.get(r"/local/render/{job_id:[0-9a-f]{32}}", bridge.render_status),
        web.get("/local/queue", bridge.queue), web.get("/local/history", bridge.history),
        web.get(r"/local/preview/{client_id:[0-9a-f]{32}}", bridge.preview),
        web.post("/local/cancel/{job_id}", bridge.unsupported), web.post("/local/upscale/prepare", bridge.unsupported),
        web.post("/local/upscale", bridge.unsupported), web.post("/local/background-removal", bridge.unsupported),
        web.post("/local/vgl", bridge.unsupported), web.post("/gradio_api/upload", bridge.unsupported),
        web.get(r"/bridge/img/{job_id:[0-9a-f]{32}}/{index:\d}.png", bridge.img),
        web.get("/bridge/config", bridge.config), web.get("/bridge/sdk.js", bridge.sdk_js),
        web.post("/bridge/session", bridge.take_session),
    ])
    print(f"Fibo Studio -> RenderLab bridge: http://127.0.0.1:{PORT}  (journal {journal})", flush=True)
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
