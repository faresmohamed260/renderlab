"""B4 history backup: offline only (no R2)."""
import io
import tarfile
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from history_backup import compare, expired, key_for, newest, pack, restore, Store, PREFIX

NOW = datetime(2026, 12, 11, 17, 5, tzinfo=timezone.utc)


class FakeSigner:
    def __init__(self):
        self.objects = {}

    def request(self, method, key, body=b"", content_type=None, metadata=None, timeout=30):
        if method == "PUT":
            self.objects[key] = body
            return 200, b"", {}
        if method == "GET":
            return (200, self.objects[key], {}) if key in self.objects else (404, b"", {})
        if method == "DELETE":
            self.objects.pop(key, None)
            return 204, b"", {}


class BackupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "history"
        (self.root / "runs").mkdir(parents=True)
        (self.root / "runs" / "a.json").write_text('{"id":"a"}')
        (self.root / "acks").mkdir()
        (self.root / "acks" / "b.json").write_text("{}")
        self.tmp = Path(tmp.name)

    def test_pack_restore_round_trip(self):
        blob = pack(self.root)
        self.assertEqual(compare(blob, self.root)["same"], 2)
        dest = self.tmp / "restored"
        self.assertEqual(restore(blob, dest), 2)
        self.assertEqual((dest / "runs" / "a.json").read_text(), '{"id":"a"}')
        self.assertEqual(compare(pack(dest), self.root)["same"], 2)

    def test_compare_reports_newer_live_files(self):
        blob = pack(self.root)
        (self.root / "runs" / "a.json").write_text('{"id":"a","v":2}')
        (self.root / "runs" / "c.json").write_text("{}")
        r = compare(blob, self.root)
        self.assertEqual((r["same"], r["changed_since"], r["only_live"], r["only_backup"]), (1, 1, 1, 0))

    def test_restore_needs_empty_target(self):
        dest = self.tmp / "busy"
        dest.mkdir()
        (dest / "x").write_text("x")
        with self.assertRaises(ValueError):
            restore(pack(self.root), dest)

    def test_unsafe_members_refused(self):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            info = tarfile.TarInfo("../escape.json")
            info.size = 2
            tar.addfile(info, io.BytesIO(b"{}"))
        with self.assertRaises(ValueError):
            restore(buf.getvalue(), self.tmp / "out")

    def test_retention_only_touches_old_backups(self):
        keys = [key_for(datetime(2026, 11, 1, 0, 0, tzinfo=timezone.utc)),   # 40 days old
                key_for(datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)),   # recent
                PREFIX + "notes.txt", "v1/history/20261101-000000000-abcd/out.png"]
        self.assertEqual(expired(keys, NOW), [keys[0]])
        self.assertEqual(newest(keys), keys[1])
        self.assertEqual(key_for(NOW), "backups/history/20261211-1705.tar.gz")

    def test_backups_cannot_be_signed_as_media(self):
        from r2_signing import Signer
        signer = Signer("a" * 32, "renderlab-media", "k", "s")
        with self.assertRaises(ValueError):
            signer.presign(key_for(NOW))

    def test_store_round_trip(self):
        store = Store(FakeSigner())
        store.put("backups/history/x.tar.gz", b"data")
        self.assertEqual(store.get("backups/history/x.tar.gz"), b"data")
        store.delete("backups/history/x.tar.gz")
        with self.assertRaises(RuntimeError):
            store.get("backups/history/x.tar.gz")


if __name__ == "__main__":
    unittest.main()
