"""Offline tests for the A9 part 3b account deletion/export worker (no network, no Modal, no database)."""
import io
import json
import re
import tempfile
import unittest
import zipfile
from pathlib import Path

from account_purge import export_inventory, purge_owner
from account_worker import AccountWorker, R2Exports, sigv4
from auth_boundary import _FIELDS

HERE = Path(__file__).resolve().parent
REF = "rashyleshocuvpgcooxy"
USER = "a9300000-0000-4000-8000-00000000000a"
OTHER = "a9300000-0000-4000-8000-00000000000b"
OWNER = f"supabase:{REF}:{USER}"


class SigV4Tests(unittest.TestCase):
    # Published AWS Signature V4 examples (S3 docs, "examplebucket", 20130524).
    KEY, SECRET = "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"

    def test_header_signed_get_vector(self):
        sig, signed, _ = sigv4("GET", "examplebucket.s3.amazonaws.com", "/test.txt", {},
                               {"Range": "bytes=0-9", "x-amz-content-sha256":
                                "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                                "x-amz-date": "20130524T000000Z"},
                               "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
                               "20130524T000000Z", self.KEY, self.SECRET, "us-east-1")
        self.assertEqual(signed, "host;range;x-amz-content-sha256;x-amz-date")
        self.assertEqual(sig, "f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")

    def test_presigned_get_vector(self):
        query = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256",
                 "X-Amz-Credential": f"{self.KEY}/20130524/us-east-1/s3/aws4_request",
                 "X-Amz-Date": "20130524T000000Z", "X-Amz-Expires": "86400", "X-Amz-SignedHeaders": "host"}
        sig, _, _ = sigv4("GET", "examplebucket.s3.amazonaws.com", "/test.txt", query, {}, "UNSIGNED-PAYLOAD",
                          "20130524T000000Z", self.KEY, self.SECRET, "us-east-1")
        self.assertEqual(sig, "aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404")

    def test_download_link_never_outlives_expiry(self):
        r2 = R2Exports("a" * 32, "key", "secret", "renderlab-media", clock=lambda: 1_000_000)
        ref = f"exports/{USER}/{OTHER}.zip"
        self.assertIn("X-Amz-Expires=3600&", r2.download_url(ref, 1_003_600))
        self.assertIn("X-Amz-Expires=604800&", r2.download_url(ref, 1_000_000 + 30 * 86400))
        with self.assertRaises(ValueError):
            r2.download_url(ref, 999_999)
        for bad in ("exports/../x.zip", f"v1/history/{USER}/{OTHER}.zip", f"exports/{USER}/{OTHER}.tar"):
            with self.assertRaises(ValueError):
                r2.download_url(bad, 1_003_600)


def write_run(root, run, owner, status="succeeded", batch=None, deleted=False):
    d = Path(root) / "runs" / run
    d.mkdir(parents=True)
    meta = {"id": run, "owner": owner, "status": status}
    if batch:
        meta["sharedBatch"] = batch
    if deleted:
        meta["deleted"] = True
    (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")


class PurgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        self.batch = "b" * 64
        write_run(self.root, "20261209-000000001-aaaa", OWNER)
        write_run(self.root, "20261209-000000002-aaaa", OWNER, status="running")
        write_run(self.root, "20261209-000000003-aaaa", OWNER, deleted=True)
        write_run(self.root, "20261209-000000004-aaaa", OWNER, batch=self.batch)
        write_run(self.root, "20261209-000000005-aaaa", OWNER, batch=self.batch)
        write_run(self.root, "20261209-000000006-aaaa", f"supabase:{REF}:{OTHER}")
        (Path(self.root) / "batches").mkdir()
        (Path(self.root) / "batches" / (self.batch + ".json")).write_text(
            json.dumps({"id": self.batch, "owner": OWNER, "key": "batch-key"}), encoding="utf-8")
        self.deleted, self.batches = [], []

    def tearDown(self):
        self.tmp.cleanup()

    def delete_run(self, run):
        meta_path = Path(self.root) / "runs" / run / "meta.json"
        meta = json.loads(meta_path.read_text())
        if meta["status"] != "succeeded":
            raise RuntimeError("Resolve outstanding job before deletion")
        meta["deleted"] = True
        meta_path.write_text(json.dumps(meta))
        self.deleted.append(run)
        return True

    def delete_batch(self, key):
        self.batches.append(key)
        for run in ("20261209-000000004-aaaa", "20261209-000000005-aaaa"):
            p = Path(self.root) / "runs" / run / "meta.json"
            p.write_text(json.dumps({**json.loads(p.read_text()), "deleted": True}))
        return {"status": "deleted"}

    def test_unsettled_run_is_reported_never_forced(self):
        result = purge_owner(self.root, OWNER, self.delete_run, self.delete_batch)
        self.assertEqual(self.deleted, ["20261209-000000001-aaaa"])
        self.assertEqual(self.batches, ["batch-key"])
        self.assertFalse(result["complete"])
        self.assertEqual(result["liveRuns"], ["20261209-000000002-aaaa"])
        self.assertEqual(result["remaining"][0]["reason"], "RuntimeError")

    def test_complete_only_when_nothing_live_and_other_owner_untouched(self):
        p = Path(self.root) / "runs" / "20261209-000000002-aaaa" / "meta.json"
        p.write_text(json.dumps({**json.loads(p.read_text()), "status": "succeeded"}))
        result = purge_owner(self.root, OWNER, self.delete_run, self.delete_batch)
        self.assertTrue(result["complete"])
        self.assertNotIn("20261209-000000006-aaaa", self.deleted)
        self.assertNotIn("deleted", json.loads((Path(self.root) / "runs" / "20261209-000000006-aaaa" / "meta.json").read_text()))

    def test_batch_children_only_through_their_parent(self):
        purge_owner(self.root, OWNER, self.delete_run, self.delete_batch)
        self.assertFalse(any(r.endswith(("4-aaaa", "5-aaaa")) for r in self.deleted))

    def test_foreign_batch_parent_refused(self):
        (Path(self.root) / "batches" / (self.batch + ".json")).write_text(
            json.dumps({"id": self.batch, "owner": f"supabase:{REF}:{OTHER}", "key": "k"}))
        result = purge_owner(self.root, OWNER, self.delete_run, self.delete_batch)
        self.assertEqual(self.batches, [])
        self.assertIn({"batch": self.batch, "reason": "ValueError"}, result["remaining"])

    def test_export_inventory_and_owner_format(self):
        self.assertEqual(len(export_inventory(self.root, OWNER)), 4)
        for bad in ("", "supabase:x:y", OWNER + "x", f"supabase:{REF}:{USER.upper()}"):
            with self.assertRaises(ValueError):
                export_inventory(self.root, bad)


class FakeDb:
    def __init__(self):
        self.calls, self.due, self.exports, self.files = [], [USER], [("11111111-1111-4111-8111-111111111111", USER)], []

    def claim_due_deletion(self):
        return self.due.pop() if self.due else None

    def record_step(self, user, step, error=None):
        self.calls.append(("step", step, error))

    def finish(self, user):
        self.calls.append(("finish", user))
        return True

    def export_files(self, user=None):
        return list(self.files) if user else []

    def clear_export(self, export_id):
        self.calls.append(("clear", export_id))

    def claim_export(self):
        return self.exports.pop() if self.exports else None

    def complete_export(self, export_id, ref, size, sha256):
        self.calls.append(("complete", export_id, ref, size, sha256))

    def fail_export(self, export_id, error):
        self.calls.append(("fail", export_id, error))

    def snapshot(self, user):
        return {"format": "renderlab-account-export-v1", "account": {"user_id": user}}


class FakeStore:
    def __init__(self, fail_put=False):
        self.put_calls, self.deleted, self.fail_put = [], [], fail_put

    def put(self, ref, path, size, sha256):
        if self.fail_put:
            raise OSError("network")
        self.put_calls.append((ref, Path(path).read_bytes()))

    def delete(self, ref):
        self.deleted.append(ref)


class FakeAvatars:
    def __init__(self, fail=False):
        self.fail, self.deleted = fail, []

    def delete(self, user):
        if self.fail:
            raise OSError("storage down")
        self.deleted.append(user)

    def download(self, user):
        return (b"\x89PNG", "image/png")


def fake_history(purge_complete=True):
    import base64
    calls = []

    def history(req):
        calls.append(req)
        assert req["owner"] == OWNER
        if req["action"] == "account_purge":
            return {"complete": purge_complete, "liveRuns": [] if purge_complete else ["r"], "remaining": []}
        if req["action"] == "account_runs":
            return ["20261209-000000001-aaaa"]
        if req["action"] == "get":
            return {"id": req["id"], "status": "succeeded", "progress": None,
                    "inputs": [{"file": "input-image.png", "url": "/api/x"}],
                    "outputs": [{"file": "out-9.png", "url": "/api/y"}, {"file": "../evil.png"}]}
        if req["action"] == "file":
            return {"data_base64": base64.b64encode(req["file"].encode()).decode(), "content_type": "image/png"}
        raise AssertionError(req)
    history.calls = calls
    return history


class WorkerTests(unittest.TestCase):
    def worker(self, db=None, history=None, avatars=None, store=None):
        self.db, self.store = db or FakeDb(), store or FakeStore()
        return AccountWorker(self.db, history or fake_history(), avatars or FakeAvatars(), self.store, REF)

    def test_purge_finishes_only_after_every_step(self):
        w = self.worker()
        self.db.files = [("22222222-2222-4222-8222-222222222222", f"exports/{USER}/22222222-2222-4222-8222-222222222222.zip")]
        result = w.purge_once()
        self.assertTrue(result["finished"])
        self.assertEqual([c[1] for c in self.db.calls if c[0] == "step"], ["history", "storage", "exports"])
        self.assertEqual(self.store.deleted, [self.db.files[0][1]])
        self.assertEqual(self.db.calls[-1], ("finish", USER))

    def test_incomplete_history_records_error_and_never_finishes(self):
        w = self.worker(history=fake_history(purge_complete=False))
        result = w.purge_once()
        self.assertFalse(result["finished"])
        self.assertIn(("step", "history", "1 runs need inspection"), self.db.calls)
        self.assertNotIn("finish", [c[0] for c in self.db.calls])

    def test_storage_failure_blocks_finish_and_hides_detail(self):
        w = self.worker(avatars=FakeAvatars(fail=True))
        self.assertFalse(w.purge_once()["finished"])
        self.assertIn(("step", "storage", "OSError"), self.db.calls)

    def test_export_zip_contents(self):
        w = self.worker()
        result = w.export_once()
        self.assertTrue(result["ready"])
        ref, data = self.store.put_calls[0]
        self.assertEqual(ref, f"exports/{USER}/11111111-1111-4111-8111-111111111111.zip")
        z = zipfile.ZipFile(io.BytesIO(data))
        names = set(z.namelist())
        self.assertTrue({"account.json", "README.txt", "profile-photo.png", "history/index.json",
                         "history/20261209-000000001-aaaa/run.json",
                         "history/20261209-000000001-aaaa/input-image.png",
                         "history/20261209-000000001-aaaa/out-9.png"} <= names)
        self.assertFalse(any(".." in n for n in names))
        run = json.loads(z.read("history/20261209-000000001-aaaa/run.json"))
        self.assertNotIn("progress", run)
        self.assertNotIn("url", json.dumps(run))
        complete = [c for c in self.db.calls if c[0] == "complete"][0]
        import hashlib
        self.assertEqual((complete[3], complete[4]), (len(data), hashlib.sha256(data).hexdigest()))

    def test_run_exports_builds_exports_only(self):
        w = self.worker()
        due_before = list(self.db.due)
        result = w.run_exports(max_items=5)
        self.assertEqual(len(result["exports"]), 1)
        self.assertTrue(result["exports"][0]["ready"])
        self.assertEqual(self.db.due, due_before)
        self.assertNotIn("step", [c[0] for c in self.db.calls])

    def test_export_failure_marks_failed(self):
        w = self.worker(store=FakeStore(fail_put=True))
        self.assertFalse(w.export_once()["ready"])
        self.assertIn(("fail", "11111111-1111-4111-8111-111111111111", "OSError"), self.db.calls)

    def test_refused_completion_removes_uploaded_file(self):
        db = FakeDb()
        db.complete_export = lambda *a: (_ for _ in ()).throw(RuntimeError("account being deleted"))
        w = self.worker(db=db)
        self.assertFalse(w.export_once()["ready"])
        self.assertEqual(self.store.deleted, [f"exports/{USER}/11111111-1111-4111-8111-111111111111.zip"])


class BoundaryTests(unittest.TestCase):
    def test_account_actions_not_reachable_from_browser_requests(self):
        self.assertFalse({"account_purge", "account_runs"} & set(_FIELDS))
        api = (HERE / "auth_api.py").read_text(encoding="utf-8")
        self.assertNotIn("account_purge", api)

    def test_history_dispatch_exact_envelope_and_safe_paths(self):
        src = (HERE / "history_app.py").read_text(encoding="utf-8")
        self.assertIn('if set(request)!={"action","owner"}:raise ValueError("Invalid account action envelope")', src)
        self.assertIn('invoke({"action":"delete","owner":owner,"id":rid})', src)
        self.assertIn('invoke({"action":"batch_delete","owner":owner,"key":key})', src)
        self.assertIn('"account_purge.py"', src)

    def test_worker_role_least_privilege(self):
        sql = (HERE / "account-worker.sql").read_text(encoding="utf-8")
        self.assertTrue(sql.isascii())
        self.assertIn("CREATE ROLE renderlab_account_worker NOLOGIN NOINHERIT", sql)
        self.assertNotRegex(sql, r"GRANT (SELECT|INSERT|UPDATE|DELETE|ALL)")
        self.assertNotRegex(sql, r"GRANT[^;]*(request_deletion|cancel_deletion|request_export)[^;]*renderlab_account_worker")
        self.assertIn("NOT EXISTS (SELECT 1 FROM renderlab_private.account_deletions d WHERE d.user_id = e.user_id)", sql)

    def test_app_not_public_and_single_container(self):
        src = (HERE / "account_worker_app.py").read_text(encoding="utf-8")
        self.assertNotRegex(src, r"web_endpoint|asgi_app|fastapi_endpoint|wsgi_app")
        self.assertIn("max_containers=1", src)
        self.assertIn('"psycopg[binary]==3.3.9"', src)

    def test_scheduled_daily_and_drains_queue(self):
        # Owner decision 2026-12-09: one daily pass, not every 15 minutes.
        src = (HERE / "account_worker_app.py").read_text(encoding="utf-8")
        self.assertIn('DAILY_SCHEDULE = "40 2 * * *"', src)
        self.assertIn("schedule=modal.Cron(DAILY_SCHEDULE)", src)
        self.assertNotIn("*/15", src)
        self.assertIn("run(max_items=DAILY_MAX_ITEMS)", src)


if __name__ == "__main__":
    unittest.main()
