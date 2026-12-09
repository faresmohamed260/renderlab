import os
import tempfile
import unittest

from job_progress import (HISTORY_VOLUME, INFERENCE_VOLUME, COLD_MODEL_LOAD, PREPARING, SAVING, Progress,
                          _claim_name, typical)
from managed_batch import child_key, owner_key
from async_jobs import JobStore, Pending

OWNER = "supabase:rashyleshocuvpgcooxy:eaba7d2e-9bf4-4d0e-9377-7cadcda2a293"
KEY = "progress-key"
ROUTE = {"appId": "create-image", "workflowId": "fibo-generate", "variant": "lite", "batchCount": 1}


class FakeReader:
    def __init__(self):
        self.files = {}  # (volume, path) -> (value, mtime)
        self.reads = 0

    def put(self, volume, path, value, mtime):
        self.files[(volume, path)] = (value, mtime)

    def json(self, volume, path):
        self.reads += 1
        hit = self.files.get((volume, path))
        return hit[0] if hit else None

    def mtime(self, volume, path):
        hit = self.files.get((volume, path))
        return hit[1] if hit else None


def app_record(reader, route=ROUTE, owner=OWNER, key=KEY, mtime=1000):
    reader.put(HISTORY_VOLUME, "app-actions/" + owner_key(owner, key) + ".json",
               {"owner": owner, "key": key, "route": route}, mtime)


def claim(reader, key=KEY, phase="accepted", job="11111111-1111-1111-1111-111111111111", mtime=1050):
    reader.put(INFERENCE_VOLUME, "submission-keys/" + _claim_name(OWNER, key) + ".json",
               {"phase": phase, "job_id": job} if phase == "accepted" else {"phase": phase}, mtime)
    return job


class ProgressStages(unittest.TestCase):
    def setUp(self):
        self.reader = FakeReader()
        self.progress = Progress(self.reader)

    def test_queued_until_history_starts(self):
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual(v["stage"], "queued")
        self.assertIsNone(v["typicalSeconds"])
        self.assertTrue(v["stageSince"].startswith("1970-01-01T00:15:00"))

    def test_preparing_then_generating_then_saving(self):
        app_record(self.reader)
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual((v["stage"], v["typicalSeconds"]), ("preparing", PREPARING))
        claim(self.reader, phase="reserved")
        self.assertEqual(self.progress(OWNER, KEY, 900)["stage"], "preparing")
        job = claim(self.reader)
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual((v["stage"], v["typicalSeconds"]), ("generating", 14 + COLD_MODEL_LOAD))
        self.assertTrue(v["stageSince"].startswith("1970-01-01T00:17:30"))
        self.reader.put(INFERENCE_VOLUME, "receipts/" + job + ".json", {"status": "succeeded"}, 1100)
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual((v["stage"], v["typicalSeconds"], v["batch"]), ("saving", SAVING, None))

    def test_unmeasured_workflow_has_no_usual_time(self):
        app_record(self.reader, route={**ROUTE, "workflowId": "unmeasured"})
        claim(self.reader)
        self.assertIsNone(self.progress(OWNER, KEY, 900)["typicalSeconds"])

    def test_route_cached_after_first_read(self):
        app_record(self.reader)
        self.progress(OWNER, KEY, 900)
        before = self.reader.reads
        self.progress(OWNER, KEY, 900)
        self.assertEqual(self.reader.reads - before, 1)  # only the claim is re-read

    def test_identity_mismatch_refused(self):
        self.reader.put(HISTORY_VOLUME, "app-actions/" + owner_key(OWNER, KEY) + ".json",
                        {"owner": "someone-else", "key": KEY, "route": ROUTE}, 1000)
        with self.assertRaises(ValueError):
            self.progress(OWNER, KEY, 900)

    def test_batch_counts_and_current_child_stage(self):
        app_record(self.reader, route={**ROUTE, "batchCount": 3})
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual((v["stage"], v["batch"]), ("preparing", {"done": 0, "total": 3}))
        self.reader.put(HISTORY_VOLUME, "batches/" + owner_key(OWNER, KEY) + ".json",
                        {"children": [{"status": "succeeded"}, {"status": "dispatching"}, {"status": "planned"}]}, 1000)
        claim(self.reader, key=child_key(OWNER, KEY, 1))
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual((v["stage"], v["batch"]), ("generating", {"done": 1, "total": 3}))
        self.reader.put(HISTORY_VOLUME, "batches/" + owner_key(OWNER, KEY) + ".json",
                        {"children": [{"status": "succeeded"}, {"status": "succeeded"}, {"status": "skipped"}]}, 1000)
        self.assertEqual(self.progress(OWNER, KEY, 900)["stage"], "saving")

    def test_typical_table(self):
        self.assertEqual(typical("queued", ROUTE), None)
        self.assertEqual(typical("generating", {"workflowId": "fibo-edit-4", "variant": "lite"}), 38 + COLD_MODEL_LOAD)


class RealReaderMissingFiles(unittest.TestCase):
    def test_listdir_not_found_means_missing(self):
        import modal
        from job_progress import VolumeReader
        class Volume:
            def listdir(self, path):
                raise modal.exception.NotFoundError("No such file")
            def read_file(self, path):
                raise FileNotFoundError(path)
        reader = VolumeReader.__new__(VolumeReader)
        reader._volumes = {HISTORY_VOLUME: Volume(), INFERENCE_VOLUME: Volume()}
        self.assertIsNone(reader.mtime(INFERENCE_VOLUME, "receipts/x.json"))
        self.assertIsNone(reader.json(INFERENCE_VOLUME, "receipts/x.json"))


class Transport:
    def __init__(self):
        self.spawned = []

    def spawn(self, payload):
        self.spawned.append(payload)
        return "fc-test"

    def poll(self, receipt):
        raise Pending()


class StoreIntegration(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.transport = Transport()
        self.store = JobStore(os.path.join(self.dir.name, "jobs.sqlite3"), self.transport)
        self.payload = {"action": "app_run", "owner": OWNER, "key": KEY, "request": {"appId": "create-image"}}

    def tearDown(self):
        self.dir.cleanup()

    def test_submitted_status_carries_progress(self):
        jid = self.store.submit(self.payload)["id"]
        calls = []
        self.store.progress = lambda owner, key, created: calls.append((owner, key)) or {"stage": "generating"}
        v = self.store.status(OWNER, jid)
        self.assertEqual((v["status"], v["progress"]), ("submitted", {"stage": "generating"}))
        self.assertEqual(calls, [(OWNER, KEY)])
        self.assertEqual(len(self.transport.spawned), 1)

    def test_progress_failure_never_breaks_status_or_resubmits(self):
        jid = self.store.submit(self.payload)["id"]
        def broken(*_):
            raise RuntimeError("volume unavailable")
        self.store.progress = broken
        v = self.store.status(OWNER, jid)
        self.assertEqual(v["status"], "submitted")
        self.assertNotIn("progress", v)
        self.assertEqual(len(self.transport.spawned), 1)

    def test_no_progress_without_reader_or_in_lists(self):
        jid = self.store.submit(self.payload)["id"]
        self.assertNotIn("progress", self.store.status(OWNER, jid))
        self.store.progress = lambda *_: {"stage": "generating"}
        self.assertNotIn("progress", self.store.list_jobs(OWNER)["items"][0])


if __name__ == "__main__":
    unittest.main()
