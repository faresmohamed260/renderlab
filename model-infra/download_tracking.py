"""Durable per-file pack status; adapted from Freefield local_backend.Status (MIT, b9540bc7).

Lives beside weights in the model volume; no GPU, no token values, no scheduler.
"""
import json
import os
import time
import uuid
from pathlib import Path

ROOT = ".renderlab-downloads"


class PackJournal:
    def __init__(self, model_root, pack, commit=lambda: None, clock=time.time):
        self.path = Path(model_root) / ROOT / (pack + ".json")
        self.commit = commit
        self.clock = clock

    def read(self):
        try:
            state = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        if state.get("state") == "running" and self.clock() - state.get("updated_at", 0) > 4 * 3600:
            return {**state, "state": "interrupted"}
        return state

    def write(self, state):
        state["updated_at"] = self.clock()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(self.path.name + "." + uuid.uuid4().hex + ".tmp")
        try:
            with temp.open("w", encoding="utf-8") as stream:
                json.dump(state, stream, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            temp.replace(self.path)
            self.commit()
        finally:
            temp.unlink(missing_ok=True)

    def start(self, inventory):
        files = {m["dir"] + "/" + m["file"].split("/")[-1]:
                 "installed" if m["status"] == "installed" else "queued" for m in inventory["files"]}
        state = {"pack": inventory["pack"], "state": "running", "files": files,
                 "current": None, "failed": {}, "completed": sum(v == "installed" for v in files.values()),
                 "total": len(files)}
        self.write(state)
        return state

    def event(self, state, name, status, reason=None):
        state["files"][name] = status
        state["current"] = name if status == "downloading" else None
        state["completed"] = sum(v == "installed" for v in state["files"].values())
        if reason:
            state["failed"][name] = reason
        elif status == "installed":
            state["failed"].pop(name, None)
        self.write(state)

    def finish(self, state):
        state["state"] = "done" if state["completed"] == state["total"] else "partial"
        state["current"] = None
        self.write(state)

