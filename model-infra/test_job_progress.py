import os
import tempfile
import unittest

from job_progress import HISTORY_VOLUME, INFERENCE_VOLUME, Progress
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


class NoTasks:
    """Render queue with no rows for this action (reserved, not admitted yet)."""
    def __init__(self):
        self.asked = []

    def tasks(self, owner, keys):
        self.asked.append(keys)
        return {}


def app_record(reader, route=ROUTE, owner=OWNER, key=KEY, mtime=1000):
    reader.put(HISTORY_VOLUME, "app-actions/" + owner_key(owner, key) + ".json",
               {"owner": owner, "key": key, "route": route}, mtime)


class ProgressStages(unittest.TestCase):
    """PP1: stages come from the render queue (test_perceived.py covers every stage on real SQL). Here: the
    writer-record part and the guarantees around it."""
    def setUp(self):
        self.reader, self.tasks = FakeReader(), NoTasks()
        self.progress = Progress(self.reader, tasks=self.tasks)

    def test_received_until_the_writer_reserves(self):
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual((v["stage"], v["eta"], v["slow"], v["batch"]), ("received", None, None, None))
        self.assertTrue(v["stageSince"].startswith("1970-01-01T00:15:00"))
        self.assertEqual(self.tasks.asked, [])

    def test_reserved_but_not_admitted_is_preparing_since_the_reservation(self):
        app_record(self.reader)
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual(v["stage"], "preparing")
        self.assertTrue(v["stageSince"].startswith("1970-01-01T00:16:40"))
        self.assertNotIn("typicalSeconds", v)  # the old-path guesses are gone (finding G2)

    def test_PP6_each_image_names_its_task_and_the_private_live_topic(self):
        from render_stage import task_for
        app_record(self.reader, route={**ROUTE, "batchCount": 2})
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual([i["task"] for i in v["batch"]["images"]],
                         [task_for(OWNER, child_key(OWNER, KEY, i)) for i in range(2)])
        self.assertEqual(v["live"], {"topic": "renderlab:progress:eaba7d2e-9bf4-4d0e-9377-7cadcda2a293",
                                     "event": "progress"})
        app_record(self.reader, owner="apikey:x")
        self.assertIsNone(self.progress("apikey:x", KEY, 900)["live"])  # no Supabase user: GET only

    def test_no_modal_volume_read(self):
        app_record(self.reader)
        self.progress(OWNER, KEY, 900)
        self.assertFalse(any(v == INFERENCE_VOLUME for v, _ in self.reader.files))
        self.assertEqual(self.reader.reads, 1)

    def test_route_cached_after_first_read(self):
        app_record(self.reader)
        self.progress(OWNER, KEY, 900)
        before = self.reader.reads
        self.progress(OWNER, KEY, 900)
        self.assertEqual(self.reader.reads - before, 0)

    def test_identity_mismatch_refused(self):
        self.reader.put(HISTORY_VOLUME, "app-actions/" + owner_key(OWNER, KEY) + ".json",
                        {"owner": "someone-else", "key": KEY, "route": ROUTE}, 1000)
        with self.assertRaises(ValueError):
            self.progress(OWNER, KEY, 900)

    def test_batch_before_admission_lists_every_image(self):
        app_record(self.reader, route={**ROUTE, "batchCount": 3})
        v = self.progress(OWNER, KEY, 900)
        self.assertEqual((v["stage"], v["batch"]["done"], v["batch"]["total"]), ("preparing", 0, 3))
        self.assertEqual([i["index"] for i in v["batch"]["images"]], [0, 1, 2])
        self.assertEqual(len(self.tasks.asked[0]), 3)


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
        self.assertEqual((v["status"], v["progress"]), ("running", {"stage": "generating"}))
        self.assertEqual(calls, [(OWNER, KEY)])
        self.assertEqual(len(self.transport.spawned), 1)

    def test_progress_failure_never_breaks_status_or_resubmits(self):
        jid = self.store.submit(self.payload)["id"]
        def broken(*_):
            raise RuntimeError("volume unavailable")
        self.store.progress = broken
        v = self.store.status(OWNER, jid)
        self.assertEqual(v["status"], "running")
        self.assertNotIn("progress", v)
        self.assertEqual(len(self.transport.spawned), 1)

    def test_no_progress_without_reader_or_in_lists(self):
        jid = self.store.submit(self.payload)["id"]
        self.assertNotIn("progress", self.store.status(OWNER, jid))
        self.store.progress = lambda *_: {"stage": "generating"}
        self.assertNotIn("progress", self.store.list_jobs(OWNER)["items"][0])


if __name__ == "__main__":
    unittest.main()
