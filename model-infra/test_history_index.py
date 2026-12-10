import json, os, tempfile, unittest
from pathlib import Path
from history_index import IdentityIndex


class IdentityIndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name); self.idx = IdentityIndex(self.root)

    def run_dir(self, rid, owner, h):
        d = self.root / "runs" / rid; d.mkdir(parents=True, exist_ok=True)
        (d / "meta.json").write_text(json.dumps({"id": rid, "owner": owner, "actionHash": h}), encoding="utf-8")

    def test_runs_new_deleted_and_half_written(self):
        self.run_dir("20261210-010203001-abcd", "alice", "h1")
        self.assertEqual(self.idx.run_candidates("alice", "h1"), ["20261210-010203001-abcd"])
        self.assertEqual(self.idx.run_candidates("bob", "h1"), [])          # other owner never matches
        self.run_dir("20261210-010203002-abcd", "alice", "h2")              # new run seen without rescan
        self.assertEqual(self.idx.run_candidates("alice", "h2"), ["20261210-010203002-abcd"])
        import shutil; shutil.rmtree(self.root / "runs" / "20261210-010203001-abcd")
        self.assertEqual(self.idx.run_candidates("alice", "h1"), [])         # deleted run dropped
        d = self.root / "runs" / "20261210-010203003-abcd"; d.mkdir()
        (d / "meta.json").write_text("{half", encoding="utf-8")              # half-written: not cached
        self.assertEqual(self.idx.run_candidates("alice", "h3"), [])
        self.run_dir("20261210-010203003-abcd", "alice", "h3")
        self.assertEqual(self.idx.run_candidates("alice", "h3"), ["20261210-010203003-abcd"])

    def test_child_records_rewritten_and_removed(self):
        folder = self.root / "app-actions"; folder.mkdir()
        p = folder / "a.json"
        p.write_text(json.dumps({"owner": "alice", "childKeys": ["c1"]}), encoding="utf-8")
        self.assertEqual(self.idx.child_files("alice", "c1", ("app-actions",), "childKeys"), [p])
        self.assertEqual(self.idx.child_files("bob", "c1", ("app-actions",), "childKeys"), [])
        p.write_text(json.dumps({"owner": "alice", "childKeys": ["c1", "c2", "c3"]}), encoding="utf-8")
        st = p.stat(); os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
        self.assertEqual(self.idx.child_files("alice", "c3", ("app-actions",), "childKeys"), [p])  # rewrite seen
        b = self.root / "batches"; b.mkdir()
        (b / "x.json").write_text(json.dumps({"owner": "alice", "children": [{"key": "k0"}, {"key": "k1"}]}), encoding="utf-8")
        self.assertEqual(len(self.idx.child_files("alice", "k1", ("batches",), "children")), 1)
        p.unlink()
        self.assertEqual(self.idx.child_files("alice", "c1", ("app-actions",), "childKeys"), [])


if __name__ == "__main__":
    unittest.main()
