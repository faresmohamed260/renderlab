"""Stage 2 (direct path): finished images shown while history records them. Offline."""
import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from async_jobs import JobStore
from auth_api import create_app
from library_index import _PREVIEW_SQL, render_previews
from managed_batch import child_key
from test_async_jobs import Transport, REQ, native, OWNER, A, B, LOOP
from test_auth_api import Provider

T0, T1 = "a" * 32, "b" * 32


def manifest(task, n=1, status="succeeded"):
    return json.dumps({"version": 1, "task": task, "status": status, "outputs": [
        {"key": f"v1/renders/{task}/out-{i:02d}.png", "contentType": "image/png", "size": 10, "sha256": "c" * 64,
         "node": "9", "name": f"x{i}.png"} for i in range(n)]})


class Signer:
    def presign(self, key, expires, *, filename=None, cache_seconds=None, check_key=True):
        assert check_key is False and filename == key.rsplit("/", 1)[1]
        return "https://r2.invalid/" + key + "?sig"


class Reader:
    def __init__(self, rows):
        self.rows, self.queries = rows, []

    @contextmanager
    def statement(self):
        reader = self

        class Db:
            def execute(self, sql, params):
                reader.queries.append((sql, params))
                owner, keys = params
                return type("R", (), {"fetchall": lambda _: [r for r in reader.rows
                                                             if r["owner"] == owner and r["action_key"] in keys]})()
        yield Db()


class PreviewTests(unittest.TestCase):
    def test_single_image_link_from_render_storage(self):
        reader = Reader([{"id": T0, "owner": "alice", "action_key": "k", "phase": "rendered", "manifest": manifest(T0)}])
        out = render_previews(reader, Signer(), "alice", "k")
        self.assertEqual([(p["index"], p["url"]) for p in out], [(0, f"https://r2.invalid/v1/renders/{T0}/out-00.png?sig")])
        self.assertIn("phase='rendered'", _PREVIEW_SQL)  # only finished GPU work, never a queued task

    def test_batch_children_indexed_and_scoped_to_owner(self):
        rows = [{"id": T0, "owner": "alice", "action_key": child_key("alice", "k", 2), "phase": "rendered", "manifest": manifest(T0)},
                {"id": T1, "owner": "bob", "action_key": child_key("alice", "k", 0), "phase": "rendered", "manifest": manifest(T1)}]
        out = render_previews(Reader(rows), Signer(), "alice", "k")
        self.assertEqual([p["index"] for p in out], [2])  # bob's row never shows

    def test_step_preview_while_rendering_then_final_image(self):
        rows = [{"id": T0, "owner": "alice", "action_key": child_key("alice", "k", 0), "phase": "rendered",
                 "manifest": manifest(T0)},
                {"id": T1, "owner": "alice", "action_key": child_key("alice", "k", 1), "phase": "submitted",
                 "manifest": None, "progress_step": 2, "progress_total": 4}]
        out = render_previews(Reader(rows), Signer(), "alice", "k")
        self.assertEqual([(p["index"], p["final"]) for p in out], [(0, True), (1, False)])
        self.assertEqual((out[1]["step"], out[1]["total"]), (2, 4))
        self.assertEqual(out[1]["url"], f"https://r2.invalid/v1/renders/{T1}/preview.jpg?sig")

    def test_outputs_outside_the_task_or_unfinished_are_dropped(self):
        bad = json.loads(manifest(T0))
        bad["outputs"][0]["key"] = f"v1/renders/{T1}/out-00.png"
        rows = [{"id": T0, "owner": "alice", "action_key": "k", "phase": "rendered", "manifest": json.dumps(bad)},
                {"id": T1, "owner": "alice", "action_key": child_key("alice", "k", 0), "phase": "rendered", "manifest": manifest(T1, status="failed")},
                {"id": T1, "owner": "alice", "action_key": child_key("alice", "k", 1), "phase": "rendered", "manifest": "{not json"}]
        self.assertEqual(render_previews(Reader(rows), Signer(), "alice", "k"), [])


class JobStatusTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.transport = Transport()
        self.store = JobStore(Path(d.name) / "jobs.db", self.transport, clock=lambda: 1000)
        self.calls = []

        def previews(owner, key):
            self.calls.append((owner, key))
            return [{"index": 0, "url": "https://r2.invalid/x?sig"}]
        self.client = TestClient(create_app(Provider(), lambda i: True, lambda _: None, allowed_origins=[LOOP],
                                            qualification_users=(A, B), job_store=self.store,
                                            render_previews=previews), base_url=LOOP)
        self.h = {"Authorization": "Bearer a"}

    def test_previews_while_running_then_normal_result(self):
        jid = self.client.post("/v1/jobs", json=REQ, headers=self.h).json()["id"]
        running = self.client.get("/v1/jobs/" + jid, headers=self.h)
        self.assertEqual(running.status_code, 202)
        self.assertEqual(running.json()["previews"], [{"index": 0, "url": "https://r2.invalid/x?sig"}])
        self.assertEqual(self.calls, [(OWNER, REQ["key"])])  # owner from the session, key from the receipt
        self.transport.results["fc-private-1"] = native()
        done = self.client.get("/v1/jobs/" + jid, headers=self.h).json()
        self.assertEqual(done["status"], "succeeded")
        self.assertNotIn("previews", done)  # history has it now: normal links

    def test_preview_failure_never_breaks_status(self):
        jid = self.client.post("/v1/jobs", json=REQ, headers=self.h).json()["id"]
        broken = TestClient(create_app(Provider(), lambda i: True, lambda _: None, allowed_origins=[LOOP],
                                       qualification_users=(A, B), job_store=self.store,
                                       render_previews=lambda o, k: 1 / 0), base_url=LOOP)
        r = broken.get("/v1/jobs/" + jid, headers=self.h)
        self.assertEqual((r.status_code, r.json()["status"]), (202, "submitted"))
        self.assertNotIn("previews", r.json())


if __name__ == "__main__":
    unittest.main()
