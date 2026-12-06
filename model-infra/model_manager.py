"""Freefield Pantry and model-list endpoint, MIT b9540bc7; adapted for RenderLab.
A queue-idle guard protects active jobs. Only authenticated gateway routes call these.
"""
import asyncio
from aiohttp import ClientSession, web

class ModelManager:
    """Remembers which models are on the GPU and clears it when an app needs others."""

    def __init__(self, session: ClientSession, url: str):
        self.url = url.rstrip("/")
        self.session = session
        self.models: str | None = None
        self.app: str | None = None
        self.lock = asyncio.Lock()
        self.frees = 0

    async def prepare(self, app: str, models: str) -> dict:
        async with self.lock:
            freed = False
            previous = self.app
            if self.models is not None and models != self.models:
                async with self.session.post(f"{self.url}/free", json={"unload_models": True, "free_memory": True}) as r:
                    r.raise_for_status()
                freed = True
                self.frees += 1
            self.models, self.app = models, app
            return {"freed": freed, "previous": previous, "current": app}

async def models(request: web.Request) -> web.Response:
    """The model files ComfyUI can see, by folder ({"diffusion_models": ["a.safetensors", ...], ...}): clients can determine
    which apps have missing files (a backend that downloaded only some packs). Read from ComfyUI's own /models lists."""
    pantry: ModelManager = request.app["model_manager"]
    out: dict[str, list[str]] = {}
    try:
        async with pantry.session.get(f"{pantry.url}/models") as r:
            folders = await r.json()
        for folder in folders:
            async with pantry.session.get(f"{pantry.url}/models/{folder}") as r:
                if r.status == 200:
                    out[folder] = await r.json()
    except Exception as e:  # ComfyUI may still be starting
        return web.json_response({"error": type(e).__name__}, status=503)
    return web.json_response({"folders": out})

async def prepare(request):
    try:
        body = await request.json()
        app_id, model_key = body["app"], body["models"]
        if not isinstance(app_id, str) or not isinstance(model_key, str) or len(app_id) > 128 or len(model_key) > 16000:
            raise ValueError()
    except (ValueError, KeyError, TypeError):
        return web.json_response({"error": "expected {app, models}"}, status=400)
    pantry = request.app["model_manager"]
    async with request.app["submit_lock"]:
        # Never unload while work is running or queued. This is an optimization,
        # not a scheduler: ComfyUI handles memory when a switch overlaps a job.
        async with pantry.session.get(f"{pantry.url}/queue") as res:
            res.raise_for_status()
            queue = await res.json()
        if queue.get("queue_running") or queue.get("queue_pending"):
            return web.json_response({"freed": False, "skipped": True, "reason": "queue_busy"})
        return web.json_response(await pantry.prepare(app_id, model_key))


async def status(request):
    pantry = request.app["model_manager"]
    async with pantry.session.get(f"{pantry.url}/system_stats") as res:
        res.raise_for_status()
        stats = await res.json()
    return web.json_response({"app": pantry.app, "models": pantry.models, "frees": pantry.frees, "comfyui": stats})
