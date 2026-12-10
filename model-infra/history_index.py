"""Identity cache for the history writer (P4 speed fix 3).

Before: every app action opened every saved run, batch parent and app action record (once per action
key; a batch of 3 is 4 keys), so a new render cost ~1,300 file reads and grew with history.

Now one scan per container, then only new or changed files are read. The cache only narrows the search:
every match is read again from disk and checked by the caller, so a stale entry can never produce a wrong
answer (a missed new file is impossible: the directory listing is read on every lookup).
  * runs/<id>/meta.json: a run's owner and actionHash never change, so the cache is keyed by run id.
  * batches/*.json, app-actions/*.json: keyed by file name plus size and modification time (a rewritten
    or replaced file is read again).
"""
import json
import os
import re
import threading
from pathlib import Path

RUN = re.compile(r"\d{8}-\d{9}-[0-9a-f]{4}")
_lock = threading.Lock()
_caches = {}


def _read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):  # missing or half-written: not cached, read again next time
        return None


class IdentityIndex:
    def __init__(self, root):
        self.root = Path(root)
        self.runs = {}      # run id -> (owner, actionHash)
        self.children = {}  # (folder, name) -> ((size, mtime_ns), owner, frozenset(child keys))
        self.lock = threading.Lock()  # concurrent requests in one container share the index

    def run_candidates(self, owner, action_hash):
        """Run ids that may hold this (owner, actionHash); the caller re-reads and checks each one."""
        with self.lock:
            return self._run_candidates(owner, action_hash)

    def _run_candidates(self, owner, action_hash):
        folder = self.root / "runs"
        try:
            names = {n for n in os.listdir(folder) if RUN.fullmatch(n)}
        except FileNotFoundError:
            names = set()
        for gone in set(self.runs) - names:
            del self.runs[gone]
        for name in names - set(self.runs):
            entry = _read(folder / name / "meta.json")
            if isinstance(entry, dict):  # unreadable or half-written: not cached, read again next time
                self.runs[name] = (entry.get("owner"), entry.get("actionHash"))
        return sorted(n for n, (o, h) in self.runs.items() if o == owner and h == action_hash)

    def child_files(self, owner, key, folders, field):
        """Paths in folders whose records list (owner, key) among their children; caller re-checks."""
        with self.lock:
            return self._child_files(owner, key, folders, field)

    def _child_files(self, owner, key, folders, field):
        found = []
        for folder in folders:
            directory = self.root / folder
            try:
                entries = list(os.scandir(directory))
            except FileNotFoundError:
                continue
            seen = set()
            for item in entries:
                if not item.name.endswith(".json"):
                    continue
                seen.add((folder, item.name))
                try:
                    st = item.stat()
                except FileNotFoundError:
                    continue
                stamp = (st.st_size, st.st_mtime_ns)
                cached = self.children.get((folder, item.name))
                if cached is None or cached[0] != stamp:
                    value = _read(item.path)
                    if not isinstance(value, dict):
                        self.children.pop((folder, item.name), None)
                        continue
                    keys = value.get(field) or []
                    if field == "children":
                        keys = [c.get("key") for c in keys if isinstance(c, dict)]
                    cached = (stamp, value.get("owner"), frozenset(k for k in keys if isinstance(k, str)))
                    self.children[(folder, item.name)] = cached
                if cached[1] == owner and key in cached[2]:
                    found.append(Path(item.path))
            for gone in [k for k in self.children if k[0] == folder and k not in seen]:
                del self.children[gone]
        return found


def index_for(root):
    """One index per history root per process (the writer container is reused between requests)."""
    root = str(Path(root))
    with _lock:
        if root not in _caches:
            _caches[root] = IdentityIndex(root)
        return _caches[root]
