import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from library_index import LIST_LIMIT, LibraryReader, LibraryWriter, reading_invoke, row_from_projection

A, B = "20261209-120000000-aaaa", "20261209-130000000-bbbb"


def item(rid, owner="alice", status="succeeded", **view):
    return {"id": rid, "owner": owner, "status": status, "view": {"id": rid, "status": status, **view}}


class FakeTable:
    """Interprets only the fixed SQL in library_index."""
    def __init__(self):
        self.rows = {}
        self.fail = False

    @contextmanager
    def connect(self):
        if self.fail:
            raise OSError("database down")
        yield self

    def execute(self, sql, params=()):
        self.last = sql
        if sql.startswith("INSERT"):
            rid, owner, status, view = params
            self.rows[rid] = {"owner": owner, "status": status, "view": json.loads(view)}
            return self
        if sql.startswith("DELETE FROM runs WHERE id="):
            self.rows.pop(params[0], None)
            return self
        if sql.startswith("DELETE FROM runs WHERE NOT"):
            keep = set(params[0])
            self.rows = {k: v for k, v in self.rows.items() if k in keep}
            return self
        if sql == "DELETE FROM runs":
            self.rows = {}
            return self
        if sql.startswith("SELECT view FROM runs WHERE owner="):
            owner, limit = params
            self.result = [{"view": r["view"]} for k, r in sorted(self.rows.items(), reverse=True)
                           if r["owner"] == owner and r["status"] != "deleting"][:limit]
            return self
        if sql.startswith("SELECT view FROM runs WHERE id="):
            rid, owner = params
            r = self.rows.get(rid)
            self.result = [{"view": r["view"]}] if r and r["owner"] == owner and r["status"] != "deleting" else []
            return self
        raise AssertionError("unexpected SQL " + sql)

    def fetchall(self):
        return self.result

    def fetchone(self):
        return self.result[0] if self.result else None


class LibraryIndexTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeTable()
        self.writer = LibraryWriter({}, "w", connect=self.db.connect)
        self.reader = LibraryReader({}, "r", connect=self.db.connect)

    def test_rows_are_validated_and_never_leak_owner_fields(self):
        self.assertEqual(row_from_projection({"id": A, "owner": None}), (A, None))
        for bad in ({"id": "../x", "owner": None}, item(A, owner=""), {**item(A), "view": {"id": B}},
                    {**item(A), "view": {"id": A, "owner": "alice"}}, {**item(A), "view": {"id": A, "actionHash": "x"}}):
            with self.assertRaises(ValueError):
                row_from_projection(bad)

    def test_owner_isolation_order_and_hidden_deleting(self):
        self.writer.apply([item(A), item(B), item("20261209-140000000-cccc", owner="bob"),
                           item("20261209-150000000-dddd", status="deleting")])
        self.assertEqual([v["id"] for v in self.reader.list("alice")], [B, A])
        self.assertEqual([v["id"] for v in self.reader.list("bob")], ["20261209-140000000-cccc"])
        self.assertEqual(self.reader.get("alice", A)["id"], A)
        self.assertIsNone(self.reader.get("bob", A))
        self.assertIsNone(self.reader.get("alice", "20261209-150000000-dddd"))
        self.assertIsNone(self.reader.get("alice", "not-an-id"))

    def test_update_delete_and_full_reconcile(self):
        self.writer.apply([item(A, status="running"), item(B)])
        self.writer.apply([item(A, status="succeeded"), {"id": B, "owner": None}])
        self.assertEqual(self.db.rows[A]["status"], "succeeded")
        self.assertNotIn(B, self.db.rows)
        self.writer.apply([item(B)])
        self.assertEqual(self.writer.replace_all([item(A)]), 1)
        self.assertEqual(list(self.db.rows), [A])
        self.writer.replace_all([])
        self.assertEqual(self.db.rows, {})

    def test_list_limit_matches_history(self):
        self.assertEqual(LIST_LIMIT, 300)

    def test_reads_use_index_and_fall_back_on_failure(self):
        self.writer.apply([item(A)])
        calls, logs = [], []
        invoke = reading_invoke(self.reader, lambda p: calls.append(p) or "writer", logs.append)
        self.assertEqual([v["id"] for v in invoke({"action": "list", "owner": "alice"})], [A])
        self.assertEqual(invoke({"action": "get", "owner": "alice", "id": A})["id"], A)
        self.assertEqual(calls, [])
        self.assertEqual(invoke({"action": "app_run", "owner": "alice", "key": "k"}), "writer")
        self.db.fail = True
        self.assertEqual(invoke({"action": "list", "owner": "alice"}), "writer")
        self.assertEqual([c["action"] for c in calls], ["app_run", "list"])
        self.assertTrue(logs and "OSError" in logs[0] and "alice" not in logs[0])


class OutboxTests(unittest.TestCase):
    """Writer-side outbox: index work recorded before commit, cleared only after rows are written."""
    def setUp(self):
        import history_app
        self.h = history_app
        self.dir = Path(tempfile.mkdtemp())
        self.db = FakeTable()
        self.writer = LibraryWriter({}, "w", connect=self.db.connect)
        self.commits = []

    def test_drain_applies_then_clears_and_survives_failure(self):
        self.h.outbox_add(A, self.dir)
        self.h.outbox_add(B, self.dir)
        with self.assertRaises(ValueError):
            self.h.outbox_add("../evil", self.dir)
        project = lambda ids: [item(i) for i in ids]
        self.db.fail = True
        with self.assertRaises(OSError):
            self.h.library_drain(self.writer, project, lambda: self.commits.append(1), self.dir)
        self.assertEqual(self.h.outbox_ids(self.dir), [A, B])  # nothing lost
        self.db.fail = False
        self.assertEqual(self.h.library_drain(self.writer, project, lambda: self.commits.append(1), self.dir), 2)
        self.assertEqual(self.h.outbox_ids(self.dir), [])
        self.assertEqual(sorted(self.db.rows), [A, B])
        self.assertEqual(self.h.library_drain(self.writer, project, lambda: self.commits.append(1), self.dir), 0)
        self.assertEqual(self.commits, [1])

    def test_reconcile_rebuilds_everything(self):
        self.writer.apply([item(B)])
        self.h.outbox_add(A, self.dir)
        result = self.h.library_reconcile(self.writer, lambda ids: [item(A)] if ids is None else [],
                                          lambda: self.commits.append(1), self.dir)
        self.assertEqual(result, {"runs": 1, "outboxCleared": 1})
        self.assertEqual(list(self.db.rows), [A])

    def test_writer_only_and_inspector_cannot_write(self):
        src = Path(self.h.__file__).read_text(encoding="utf-8")
        self.assertIn('"library_reconcile"} or', src)
        self.assertIn('if set(request)!={"action"}:raise ValueError("Invalid library envelope")', src)
        self.assertIn('def no_write():raise RuntimeError("Inspection cannot write")', src)
        inspector = src.split("def history_inspect", 1)[0].rsplit("@app.function", 1)[1]
        self.assertNotIn("volumes", inspector)
        self.assertIn("max_containers=4", inspector)


class ApiRoutingTests(unittest.TestCase):
    def test_native_actions_cannot_reach_internal_library_actions(self):
        from auth_boundary import _FIELDS
        self.assertNotIn("library_reconcile", _FIELDS)
        self.assertNotIn("library_project", _FIELDS)


if __name__ == "__main__":
    unittest.main()
