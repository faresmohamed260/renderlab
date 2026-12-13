import json
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path

from library_index import (LIST_LIMIT, LibraryReader, LibraryWriter, MediaLinks, media_redirect, reading_invoke,
                           row_from_projection)

A, B = "20261209-120000000-aaaa", "20261209-130000000-bbbb"


def item(rid, owner="alice", status="succeeded", **view):
    return {"id": rid, "owner": owner, "status": status, "view": {"id": rid, "status": status, **view},
            "objects": {"out-01.png": f"v1/history/{rid}/out-01.png"}}


class FakeTable:
    """Interprets only the fixed SQL in library_index."""
    def __init__(self):
        self.rows = {}
        self.derivs = {}
        self.dims = {}
        self.fail = False

    @contextmanager
    def connect(self):
        if self.fail:
            raise OSError("database down")
        yield self

    def execute(self, sql, params=()):
        self.last = sql
        if sql.startswith("INSERT INTO runs"):
            rid, owner, status, view, objects = params
            self.rows[rid] = {"owner": owner, "status": status, "view": json.loads(view), "objects": json.loads(objects)}
            return self
        if sql.startswith("SELECT r.id, r.view"):
            def out(k, r):
                d = {f + ":" + kind: key for (rid, f, kind), key in self.derivs.items() if rid == k}
                dims = {f + ":" + kind: v for (rid, f, kind), v in self.dims.items() if rid == k}
                return {"id": k, "view": r["view"], "objects": r["objects"], "derivs": d, "dims": dims}
            if "WHERE r.id=%s" in sql:
                rid, owner = params
                r = self.rows.get(rid)
                self.result = [out(rid, r)] if r and r["owner"] == owner and r["status"] != "deleting" else []
                return self
            owner, *rest = params
            before = rest[0] if len(rest) == 2 else None
            limit = rest[-1]
            self.result = [out(k, r) for k, r in sorted(self.rows.items(), reverse=True)
                           if r["owner"] == owner and r["status"] != "deleting" and (before is None or k < before)][:limit]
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
        self.assertIn('"library_reconcile","render_record","render_cancel","app_reserve","render_direct_start","render_fail","render_cancel_reserved"} or', src)
        self.assertIn('if set(request)!={"action"}:raise ValueError("Invalid library envelope")', src)
        self.assertIn('def no_write():raise RuntimeError("Inspection cannot write")', src)
        inspector = src.split("def history_inspect", 1)[0].rsplit("@app.function", 1)[1]
        self.assertNotIn("volumes", inspector)
        self.assertIn("max_containers=4", inspector)
        derive = src.split("def media_derive(", 1)[0].rsplit("@app.function", 1)[1]
        self.assertNotIn("volumes", derive)
        self.assertIn("media_secrets", derive)


class FakeSigner:
    def presign(self, key, expires, filename=None, cache_seconds=None):
        return f"https://r2.test/{key}?exp={expires}&name={filename}"


class B3Tests(unittest.TestCase):
    def setUp(self):
        self.db = FakeTable()
        self.writer = LibraryWriter({}, "w", connect=self.db.connect)
        self.reader = LibraryReader({}, "r", connect=self.db.connect)
        self.links = MediaLinks(FakeSigner())

    def test_object_keys_validated(self):
        ok = item(A)
        self.assertEqual(row_from_projection(ok)[1][3], {"out-01.png": f"v1/history/{A}/out-01.png"})
        shared = {**ok, "objects": {"input-ref.png": "v1/batches/" + "a" * 64 + "/" + "b" * 64 + "-input-ref.png"}}
        row_from_projection(shared)
        for bad in ({"out-01.png": f"v1/history/{B}/out-01.png"}, {"out-01.png": "v1/history/../x"},
                    {"../x": f"v1/history/{A}/../x"}, {"out-01.png": "v1/batches/" + "a" * 64 + "/" + "b" * 64 + "-out-01.png"}):
            with self.assertRaises(ValueError):
                row_from_projection({**ok, "objects": bad})

    def test_links_prefer_derivatives_and_fall_back_to_original(self):
        view = {"outputs": [{"file": "out-01.png", "url": "/x"}], "inputs": [{"file": "input-a.txt"}]}
        self.writer.apply([item(A, **view)])
        self.db.derivs[(A, "out-01.png", "thumb")] = f"v1/history/{A}/out-01_thumb.webp"
        invoke = reading_invoke(self.reader, lambda p: None, links=self.links)
        out = invoke({"action": "get", "owner": "alice", "id": A})["outputs"][0]
        self.assertIn("out-01_thumb.webp", out["links"]["thumb"])
        self.assertIn(f"v1/history/{A}/out-01.png", out["links"]["preview"])  # no preview yet: original
        self.assertIn("exp=300", out["links"]["original"])
        self.assertNotIn("links", invoke({"action": "get", "owner": "alice", "id": A})["inputs"][0])
        self.assertIsNone(invoke({"action": "get", "owner": "bob", "id": A}))

    def test_PP9_stored_sizes_travel_with_the_item_for_layout_stability(self):
        self.writer.apply([item(A, outputs=[{"file": "out-01.png"}])])
        invoke = reading_invoke(self.reader, lambda p: None, links=self.links)
        self.assertNotIn("sizes", invoke({"action": "get", "owner": "alice", "id": A})["outputs"][0])  # none stored
        self.db.dims[(A, "out-01.png", "thumb")] = [256, 171]
        self.db.dims[(A, "out-01.png", "preview")] = [1280, 853]
        self.db.dims[(A, "out-01.png", "bogus")] = [1, 1]
        out = invoke({"action": "get", "owner": "alice", "id": A})["outputs"][0]
        self.assertEqual(out["sizes"], {"thumb": {"width": 256, "height": 171}, "preview": {"width": 1280, "height": 853}})
        self.db.dims[(A, "out-01.png", "preview")] = [0, "x"]  # never a made-up size
        out = invoke({"action": "get", "owner": "alice", "id": A})["outputs"][0]
        self.assertEqual(out["sizes"], {"thumb": {"width": 256, "height": 171}})

    def test_redirect_owner_scoped(self):
        self.writer.apply([item(A)])
        url = media_redirect(self.reader, self.links)
        self.assertIn("out-01.png", url("alice", A, "out-01.png"))
        self.assertIsNone(url("bob", A, "out-01.png"))
        self.assertIsNone(url("alice", A, "out-02.png"))
        self.assertIsNone(url("alice", A, "out-01.png", "huge"))

    def test_paging_with_cursor_and_fallback(self):
        ids = [f"20261209-1{i:02d}000000-aaaa" for i in range(5)]
        self.writer.apply([item(i) for i in ids])
        invoke = reading_invoke(self.reader, lambda p: None)
        first = invoke({"action": "list", "owner": "alice", "limit": 2})
        self.assertEqual([v["id"] for v in first], ids[::-1][:2])
        nxt = invoke({"action": "list", "owner": "alice", "limit": 2, "before": first[-1]["id"]})
        self.assertEqual([v["id"] for v in nxt], ids[::-1][2:4])
        self.db.fail = True
        seen = []
        fallback = reading_invoke(self.reader, lambda p: seen.append(p) or [{"id": i} for i in ids[::-1]], lambda m: None)
        page = fallback({"action": "list", "owner": "alice", "limit": 2, "before": ids[3]})
        self.assertEqual([v["id"] for v in page], [ids[2], ids[1]])
        self.assertNotIn("before", seen[0])


class SigningTests(unittest.TestCase):
    def test_aws_reference_vectors(self):
        from datetime import datetime, timezone
        from r2_signing import Signer
        s = Signer("x", "examplebucket", "AKIAIOSFODNN7EXAMPLE", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
                   host="examplebucket.s3.amazonaws.com", region="us-east-1", path_style=False)
        now = datetime(2013, 5, 24, tzinfo=timezone.utc)
        q = {"X-Amz-Algorithm": "AWS4-HMAC-SHA256", "X-Amz-Credential": "AKIAIOSFODNN7EXAMPLE/20130524/us-east-1/s3/aws4_request",
             "X-Amz-Date": "20130524T000000Z", "X-Amz-Expires": "86400", "X-Amz-SignedHeaders": "host"}
        self.assertEqual(s._sign("GET", "/test.txt", q, {"host": s.host}, "UNSIGNED-PAYLOAD", now)[2],
                         "aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404")
        h = {"host": s.host, "range": "bytes=0-9", "x-amz-date": "20130524T000000Z",
             "x-amz-content-sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
        self.assertEqual(s._sign("GET", "/test.txt", {}, h, h["x-amz-content-sha256"], now)[2],
                         "f0e8bdb87c964420e857bd35b5d6ed310bd44f0170aba48dd91039c6036bdb41")

    def test_presign_limits(self):
        from r2_signing import Signer
        s = Signer("a" * 32, "renderlab-media", "AK", "SK")
        url = s.presign(f"v1/history/{A}/out-01.png", 300, filename="out-01.png", cache_seconds=300)
        self.assertTrue(url.startswith(f"https://{'a' * 32}.r2.cloudflarestorage.com/renderlab-media/v1/history/{A}/out-01.png?"))
        self.assertIn("X-Amz-Expires=300", url)
        self.assertIn("response-cache-control=private", url)
        s.presign(f"v1/history/{A}/out-01_thumb.webp", 300)
        for key in ("v1/history/../secret", "other/x.png", f"v1/history/{A}/meta.json"):
            with self.assertRaises(ValueError):
                s.presign(key, 300)
        with self.assertRaises(ValueError):
            s.presign(f"v1/history/{A}/out-01.png", 3600)


class DeriveTests(unittest.TestCase):
    def png(self, w=2000, h=1000, mode="RGB"):
        import io
        from PIL import Image
        b = io.BytesIO(); Image.new(mode, (w, h), (10, 20, 30, 128) if mode == "RGBA" else (10, 20, 30)).save(b, "PNG")
        return b.getvalue()

    def setup(self, data, status="succeeded"):
        import hashlib
        store = {f"v1/history/{A}/out-01.png": data}
        index = type("I", (), {})()
        state = {"status": status, "have": set(), "rows": []}
        index.run = lambda rid: ({"id": rid, "status": state["status"], "objects": {"out-01.png": f"v1/history/{A}/out-01.png",
                                  "out-02.json": f"v1/history/{A}/out-02.json"}}, state["have"])
        index.alive = lambda rid: state["status"] != "deleting"
        index.record = lambda *a: state["rows"].append(a)
        def request(method, key, body=b"", ctype=None, meta=None):
            if method == "GET":
                return (200, store[key], {"x-amz-meta-sha256": hashlib.sha256(store[key]).hexdigest()}) if key in store else (404, b"", {})
            if method == "PUT":
                store[key] = body; return 200, b"", {}
            if method == "DELETE":
                store.pop(key, None); return 204, b"", {}
        return state, store, index, type("S", (), {"request": staticmethod(request)})

    def test_thumb_and_preview_made_original_untouched(self):
        from media_derive import derive
        data = self.png()
        state, store, index, storage = self.setup(data)
        self.assertEqual(derive(A, index, storage)["made"], 2)
        self.assertEqual(store[f"v1/history/{A}/out-01.png"], data)
        kinds = {r[2]: (r[4], r[5]) for r in state["rows"]}
        self.assertEqual(kinds, {"thumb": (256, 128), "preview": (1280, 640)})
        self.assertTrue(store[f"v1/history/{A}/out-01_thumb.webp"].startswith(b"RIFF"))

    def test_small_original_gets_thumb_only_and_alpha_kept(self):
        import io
        from PIL import Image
        from media_derive import derive
        state, store, index, storage = self.setup(self.png(800, 600, "RGBA"))
        derive(A, index, storage)
        self.assertEqual([r[2] for r in state["rows"]], ["thumb"])
        self.assertEqual(Image.open(io.BytesIO(store[f"v1/history/{A}/out-01_thumb.webp"])).mode, "RGBA")

    def test_deleted_during_derive_leaves_nothing(self):
        from media_derive import derive
        state, store, index, storage = self.setup(self.png())
        index.alive = lambda rid: False
        derive(A, index, storage)
        self.assertEqual(state["rows"], [])
        self.assertEqual(sorted(store), [f"v1/history/{A}/out-01.png"])

    def test_checksum_mismatch_and_not_archived(self):
        from media_derive import derive
        state, store, index, storage = self.setup(self.png())
        real = storage.request
        storage.request = staticmethod(lambda m, k, *a, **kw: (200, b"tampered", {"x-amz-meta-sha256": "0" * 64}) if m == "GET" else real(m, k, *a, **kw))
        self.assertEqual(derive(A, index, storage)["failed"], 1)
        state, store, index, storage = self.setup(self.png())
        store.clear()
        self.assertEqual(derive(A, index, storage)["notReady"], 1)


class ApiRoutingTests(unittest.TestCase):
    def test_native_actions_cannot_reach_internal_library_actions(self):
        from auth_boundary import _FIELDS
        self.assertNotIn("library_reconcile", _FIELDS)
        self.assertNotIn("library_project", _FIELDS)

    def test_list_paging_envelope(self):
        from auth_boundary import BadRequest, Identity, native_request
        ident = Identity.__new__(Identity)
        object.__setattr__(ident, "owner", "alice") if hasattr(Identity, "__dataclass_fields__") else setattr(ident, "owner", "alice")
        self.assertEqual(native_request(ident, {"action": "list", "limit": 50, "before": A})["limit"], 50)
        for bad in ({"limit": 0}, {"limit": 101}, {"limit": "5"}, {"before": "x"}, {"cursor": A}):
            with self.assertRaises(BadRequest):
                native_request(ident, {"action": "list", **bad})
        with self.assertRaises(BadRequest):
            native_request(ident, {"action": "get", "id": A, "limit": 5})


if __name__ == "__main__":
    unittest.main()
