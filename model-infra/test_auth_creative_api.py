"""Offline API qualification with the real creative resolver and action/batch
contracts. Identity, inference and archived bytes are synthetic; no cloud calls."""
import base64
import copy
import hashlib
import io
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from unittest.mock import patch
from fastapi.testclient import TestClient
from PIL import Image
from auth_api import create_app
from creative_apps import APP_ROOT, REGISTRY
from creative_execution import AppActions
from managed_batch import BatchStore, owner_key, run_batch
from test_auth_api import A, B, REF, Provider, ORIGIN

LOOPBACK = "http://127.0.0.1:8769"
FILE = "out-01.png"

class CreativeApiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.commits, self.calls, self.dispatches = [], [], []
        self.revoked, self.runs = set(), {}
        self.fail_next = False
        self.actions = AppActions(self.root, self.commit, REGISTRY, APP_ROOT,
                                  terminal_verified=lambda *_: True)
        self.batch = BatchStore(self.root / "batches", self.commit)
        b = io.BytesIO()
        Image.new("RGB", (64, 64), "red").save(b, "PNG")
        self.image = b.getvalue()
        self.client = self.make_client((A, B))
        self.req = {"action": "app_run", "key": "stable-1", "request": {
            "appId": "create-image", "values": {"instruction": "A red cube"}, "files": {}}}

    def commit(self):
        self.commits.append(True)

    def make_client(self, users=()):
        return TestClient(create_app(Provider(), lambda i: i.user_id not in self.revoked,
                          self.invoke, allowed_origins=[LOOPBACK], qualification_users=users),
                          base_url=LOOPBACK)

    def send(self, payload, token="a", client=None):
        return (client or self.client).post("/v1/actions", json=payload,
                   headers={"Authorization": "Bearer " + token})

    def media(self, run, token="a", name=FILE, client=None):
        return (client or self.client).get(f"/v1/media/{run}/{name}",
                   headers={"Authorization": "Bearer " + token})

    def native(self, p):
        if p["action"] == "batch_run":
            return run_batch(p, REGISTRY, self.batch, self.native,
                lambda _: {"model_id": "fibo-2", "workflow_id": "fibo-generate",
                           "values": {"seed": 42, "vgl": "same"}})
        self.assertEqual(p["action"], "run")
        self.dispatches.append(copy.deepcopy(p))
        self.assertTrue(self.commits)
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("interrupted after reservation")
        n = len(self.dispatches)
        rid = f"20261207-010203{n:03d}-abcd"
        out = {"file": FILE, "type": "image", "name": "result.png",
               "size_bytes": len(self.image), "sha256": hashlib.sha256(self.image).hexdigest(),
               "node": "8", "url": f"/api/history/{rid}/files/{FILE}"}
        run = {"id": rid, "owner": p["owner"], "actionHash": owner_key(p["owner"], owner_key(p["owner"], p["key"])),
               "status": "succeeded", "job": f"00000000-0000-0000-0000-{n:012d}",
               "app": p["creative"]["workflowId"], "creative": p["creative"], "outputs": [out],
               "inputs": [], "preview": f"/api/history/{rid}/preview?n=1"}
        path = self.root / "runs" / rid
        path.mkdir(parents=True)
        (path / "meta.json").write_text(json.dumps(run), encoding="utf-8")
        self.runs[rid] = run
        return run

    def invoke(self, p):
        self.calls.append(copy.deepcopy(p))
        if p["action"].startswith("app_"):
            return self.actions.handle(p, self.native)
        if p["action"] == "batch_get":
            return self.batch.get(p["owner"], p["key"])
        if p["action"] == "list":
            return [r for r in self.runs.values() if r["owner"] == p["owner"]]
        run = self.runs.get(p.get("id"))
        if not run or run["owner"] != p["owner"]:
            return None
        if p["action"] == "get":
            return run
        if p["action"] == "file":
            if p["file"] != FILE:
                return None
            return {"data_base64": base64.b64encode(self.image).decode(), "content_type": "image/png"}
        raise AssertionError("unexpected action")

    def test_default_and_unqualified_accounts_cannot_mutate(self):
        for client, token in [(self.make_client(), "a"), (self.make_client((A,)), "b")]:
            self.assertEqual(self.send(self.req, token, client).status_code, 400)
            self.assertEqual(self.send({"action": "app_recover", "key": "stable-1"}, token, client).status_code, 400)
            self.assertEqual(self.media("20261207-010203001-abcd", token, client=client).status_code, 404)
        self.assertFalse(self.calls)
        with self.assertRaises(ValueError):
            create_app(Provider(), lambda _: True, self.invoke, allowed_origins=[ORIGIN],
                       qualification_users=(A,))

    def test_generation_duplicate_media(self):
        r = self.send(self.req)
        self.assertEqual(r.status_code, 200, r.text)
        view = r.json()["result"]
        self.assertEqual(view["status"], "succeeded")
        self.assertEqual(view["route"]["workflowId"], "fibo-generate")
        self.assertEqual(self.dispatches[0]["owner"], f"supabase:{REF}:{A}")
        rid = view["result"]["id"]
        self.assertEqual(view["result"]["outputs"][0]["url"], f"/v1/media/{rid}/{FILE}")
        self.assertIsNone(view["result"]["preview"])
        self.assertEqual(self.send(self.req).json()["result"], view)
        self.assertEqual(len(self.dispatches), 1)
        changed = copy.deepcopy(self.req)
        changed["request"]["values"]["instruction"] = "Different"
        self.assertEqual(self.send(changed).status_code, 502)
        self.assertEqual(len(self.dispatches), 1)
        self.assertEqual(self.send({"action": "app_get", "key": "stable-1"}).json()["result"], view)
        response = self.media(rid)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, self.image)
        self.assertEqual(response.headers["content-type"], "image/png")
        self.assertEqual(response.headers["x-content-type-options"], "nosniff")
        self.assertIn("no-store", response.headers["cache-control"])

    def test_edit_and_batch(self):
        edit = {"action": "app_run", "key": "edit-1", "request": {
            "appId": "edit-image", "values": {"instruction": "Make it blue"},
            "files": {"images": [{"name": "reference.png", "type": "image/png",
                                  "data": base64.b64encode(self.image).decode()}]}}}
        r = self.send(edit)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["result"]["route"]["workflowId"], "fibo-edit-1")
        batch = copy.deepcopy(self.req)
        batch["key"] = "batch-1"
        batch["request"]["batchCount"] = 2
        r = self.send(batch)
        self.assertEqual(r.status_code, 200, r.text)
        view = r.json()["result"]
        self.assertEqual(view["status"], "succeeded")
        self.assertEqual(len(view["result"]["children"]), 2)
        self.assertEqual(len(self.dispatches), 3)
        self.assertEqual(self.send(batch).json()["result"], view)
        self.assertEqual(len(self.dispatches), 3)

    def test_owner_isolation(self):
        rid = self.send(self.req).json()["result"]["result"]["id"]
        for body in [{"action": "app_get", "key": "stable-1"},
                     {"action": "app_recover", "key": "stable-1"}, {"action": "get", "id": rid}]:
            self.assertIsNone(self.send(body, "b").json()["result"])
        self.assertEqual(self.media(rid, "b").status_code, 404)
        self.assertEqual(self.media(rid, "b").json(), self.media(rid, "b", "out-missing.png").json())
        other = self.send(self.req, "b").json()["result"]["result"]["id"]
        self.assertNotEqual(other, rid)
        self.assertEqual(self.media(other, "a").status_code, 404)
        self.assertEqual(self.media(other, "b").status_code, 200)

    def test_revoked_anonymous_forgery_no_invoke(self):
        rid = "20261207-010203001-abcd"
        self.assertEqual(self.client.post("/v1/actions", json=self.req).status_code, 401)
        self.assertEqual(self.client.get(f"/v1/media/{rid}/{FILE}").status_code, 401)
        for invalid in [{**self.req, "owner": B}, {**self.req, "request": {**self.req["request"], "prepared": {}}},
                        {"action": "delete", "id": rid}, {"action": "file", "id": rid, "file": FILE}]:
            self.assertEqual(self.send(invalid).status_code, 400)
        self.revoked.add(A)
        self.assertEqual(self.send(self.req).status_code, 401)
        self.assertEqual(self.media(rid).status_code, 401)
        self.assertFalse(self.calls)

    def test_invalid_route_no_reservation(self):
        req = copy.deepcopy(self.req)
        req["request"]["appId"] = "unknown"
        self.assertEqual(self.send(req).status_code, 502)
        self.assertFalse(self.dispatches)
        self.assertFalse(self.commits)

    def test_uncertain_reservation_never_replays(self):
        self.fail_next = True
        r = self.send(self.req)
        self.assertEqual(r.status_code, 502)
        self.assertIn("inspect the original key", r.json()["error"])
        self.assertNotIn("interrupted", r.text)
        for body in [{"action": "app_get", "key": "stable-1"},
                     {"action": "app_recover", "key": "stable-1"}, self.req]:
            self.assertEqual(self.send(body).json()["result"]["status"], "reserved")
        self.assertEqual(len(self.dispatches), 1)

    def test_media_rejects_invalid_responses_and_paths(self):
        rid = "20261207-010203001-abcd"
        for invalid in [{"data_base64": "not-base64", "content_type": "image/png"},
                        {"data_base64": base64.b64encode(b"<html>").decode(), "content_type": "image/png"},
                        {"data_base64": base64.b64encode(self.image).decode(), "content_type": "text/html"}]:
            c = TestClient(create_app(Provider(), lambda _: True, lambda _: invalid, qualification_users=(A,)))
            self.assertEqual(self.media(rid, client=c).status_code, 502)
        c = TestClient(create_app(Provider(), lambda _: True,
                       lambda _: {"data_base64": base64.b64encode(self.image).decode(), "content_type": "image/png"},
                       qualification_users=(A,)))
        with patch("auth_api.MAX_MEDIA", 8):
            self.assertEqual(self.media(rid, client=c).status_code, 502)
        self.assertEqual(self.media(rid, name="out-01.svg").status_code, 404)
        self.assertEqual(self.media(rid, name="bad.png").status_code, 404)
        self.assertFalse(self.calls)

    def test_parallel_mutation_no_dispatch(self):
        started, release, calls = Event(), Event(), []
        def slow(p):
            calls.append(p)
            started.set()
            if not release.wait(5):
                raise RuntimeError("test timeout")
            return {"status": "succeeded"}
        app = create_app(Provider(), lambda _: True, slow, qualification_users=(A, B))
        with ThreadPoolExecutor(max_workers=1) as pool:
            f = pool.submit(self.send, self.req, "a", TestClient(app))
            try:
                self.assertTrue(started.wait(3))
                self.assertEqual(self.send(self.req, "b", TestClient(app)).status_code, 409)
            finally:
                release.set()
            self.assertEqual(f.result(timeout=6).status_code, 200)
        self.assertEqual(len(calls), 1)

if __name__ == "__main__":
    unittest.main()
