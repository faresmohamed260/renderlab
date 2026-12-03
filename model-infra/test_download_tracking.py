"""Durable pack status survives a restarted CPU worker without an automatic download."""
import tempfile
import unittest
from download_tracking import PackJournal


class JournalTests(unittest.TestCase):
    def test_progress_and_interruption(self):
        with tempfile.TemporaryDirectory() as root:
            now = [100.]
            commits = []
            journal = PackJournal(root, "sample", lambda: commits.append(True), lambda: now[0])
            inventory = {"pack": "sample", "files": [
                {"dir": "vae", "file": "present.safetensors", "status": "installed"},
                {"dir": "vae", "file": "missing.safetensors", "status": "missing"}]}
            state = journal.start(inventory)
            self.assertEqual(state["completed"], 1)
            journal.event(state, "vae/missing.safetensors", "downloading")
            self.assertEqual(PackJournal(root, "sample", clock=lambda: now[0]).read()["current"],
                             "vae/missing.safetensors")
            now[0] += 4 * 3600 + 1
            self.assertEqual(journal.read()["state"], "interrupted")
            journal.event(state, "vae/missing.safetensors", "installed")
            journal.finish(state)
            self.assertEqual(journal.read()["state"], "done")
            self.assertEqual(journal.read()["completed"], 2)
            self.assertGreaterEqual(len(commits), 4)


if __name__ == "__main__":
    unittest.main()

