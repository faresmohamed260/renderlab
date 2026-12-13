"""PP6 live progress over Supabase Realtime (owner decision 2026-12-13): messages are written in the same transaction
as the state they describe, only on a real change, per image, to the owner's own private topic; a failed send never
affects a render; the app's merge rule ignores late, duplicate and replayed messages. Offline (SQLite stands in for
Postgres; a local table stands in for realtime.messages)."""
import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

import progress_events as pe
from render_queue import RenderQueue, sqlite_transaction

UID = "eaba7d2e-9bf4-4d0e-9377-7cadcda2a293"
OWNER = "supabase:rashyleshocuvpgcooxy:" + UID
OTHER = "supabase:rashyleshocuvpgcooxy:11111111-2222-3333-4444-555555555555"
SQL = (Path(__file__).with_name("perceived-performance-realtime.sql")).read_text(encoding="utf-8")


class Box:
    """Stand-in for realtime.messages: the publisher inserts here inside the queue's own transaction."""

    def __init__(self, fail=False, fail_after_write=False):
        self.fail, self.fail_after_write = fail, fail_after_write

    def __call__(self, db, owner, value):
        if self.fail:
            raise OSError("realtime.send failed")
        topic = pe.topic_for(owner)
        if topic is None:
            return False
        db.execute("INSERT INTO msgs(topic, body) VALUES(?, ?)", (topic, pe.encode(value)))
        if self.fail_after_write:
            raise RuntimeError("failed after writing")
        return True


class Live(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.path, self.now, self.box = Path(tmp.name) / "q.db", [1000.0], Box()
        self.break_commit = False

        @contextlib.contextmanager
        def tx():
            with sqlite_transaction(self.path) as db:
                yield db
                if self.break_commit:
                    raise OSError("connection lost before commit")
        self.q = RenderQueue(tx, clock=lambda: self.now[0], publish=self.box)
        self.q.create_schema()
        with sqlite_transaction(self.path) as db:
            db.execute("CREATE TABLE msgs(n INTEGER PRIMARY KEY, topic TEXT, body TEXT)")
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=1, keep_warm_seconds=300)

    def msgs(self, topic=None):
        with sqlite_transaction(self.path) as db:
            rows = db.execute("SELECT topic, body FROM msgs ORDER BY n").fetchall()
        return [json.loads(r["body"]) for r in rows if topic is None or r["topic"] == topic]

    def admit(self, n, owner=OWNER, group=None):
        tid = "%032x" % n
        self.q.admit_direct(task_id=tid, job_id="j" + tid, owner=owner, action_key="k%d" % n, pool="fibo-2",
                            input_ref=tid, group=group)
        self.q.direct_started(tid, "fc")
        return tid

    def test_single_render_sends_each_real_change_once(self):
        t = self.admit(1)
        self.assertEqual(self.msgs(), [])  # admitted and spawned: still "preparing", nothing new to say
        self.now[0] = 1002; self.q.mark(t, "published")
        self.now[0] = 1003; self.q.mark(t, "published")  # repeat: no message
        self.now[0] = 1005; self.q.set_stage(t, "gpu_accepted")
        self.q.set_stage(t, "gpu_accepted")  # repeat: no message
        self.now[0] = 1006; self.q.set_stage(t, "rendering")
        self.now[0] = 1007; self.q.set_progress(t, 1, 28)
        self.q.set_progress(t, 1, 28)  # same step: no message
        self.now[0] = 1008; self.q.set_progress(t, 2, 28)
        self.now[0] = 1020; self.q.mark_rendered(t, "{}")
        self.now[0] = 1022; self.q.settle(t, "succeeded")
        got = self.msgs("renderlab:progress:" + UID)
        self.assertEqual([(m["stage"], m.get("step")) for m in got],
                         [("starting_gpu", None), ("waiting_in_batch", None), ("generating", None),
                          ("generating", 1), ("generating", 2), ("saving", None), ("done", None)])
        self.assertEqual(got[-1]["outcome"], "succeeded")
        self.assertEqual({m["task"] for m in got}, {t})
        self.assertEqual([m["seq"] for m in got], sorted(m["seq"] for m in got))
        self.assertTrue(all(len(json.dumps(m)) < 300 and "prompt" not in json.dumps(m) for m in got))  # small, no user text

    def test_messages_go_only_to_the_owner_topic_and_non_auth_owners_get_none(self):
        a, b = self.admit(1), self.admit(2, owner=OTHER)
        c = self.admit(3, owner="apikey:service")
        for t in (a, b, c):
            self.q.mark(t, "published")
        self.assertEqual([m["task"] for m in self.msgs("renderlab:progress:" + UID)], [a])
        self.assertEqual([m["task"] for m in self.msgs("renderlab:progress:11111111-2222-3333-4444-555555555555")], [b])
        self.assertEqual(len(self.msgs()), 2)

    def test_batch_images_are_independent_messages(self):
        tasks = [self.admit(i, group="g") for i in range(1, 4)]
        for t in tasks:
            self.q.mark(t, "published"); self.q.set_stage(t, "gpu_accepted")
        self.q.set_stage(tasks[0], "rendering")
        self.q.settle(tasks[2], "canceled")
        last = {}
        for m in self.msgs():
            last[m["task"]] = m
        self.assertEqual([last[t]["stage"] for t in tasks], ["generating", "waiting_in_batch", "done"])

    def test_cancel_requested_then_confirmed(self):
        t = self.admit(1); self.q.mark(t, "published")
        self.assertEqual(self.q.request_cancel(t, OWNER), "saved")
        self.assertEqual(self.msgs()[-1]["cancel"], "requested")
        self.assertEqual(self.q.request_cancel(t, OWNER), "repeat")
        n = len(self.msgs())
        self.q.close_unstarted(t)  # canceled before a GPU took it: settled without a render
        self.assertEqual(len(self.msgs()), n + 1)
        self.assertEqual(self.msgs()[-1]["cancel"], "not_applied")  # interrupted, not a confirmed cancel
        u = self.admit(2); self.q.mark(u, "published"); self.q.request_cancel(u, OWNER)
        self.q.settle(u, "canceled")
        self.assertEqual((self.msgs()[-1]["stage"], self.msgs()[-1]["cancel"]), ("done", "confirmed"))
        v = self.admit(3); self.q.request_cancel(v, OWNER); self.q.settle(v, "succeeded")
        self.assertEqual(self.msgs()[-1]["cancel"], "finished_first")

    def test_waiting_count_is_live_and_sent_only_on_change(self):
        busy = self.admit(1, owner=OTHER); self.q.mark(busy, "published"); self.q.set_stage(busy, "gpu_accepted")
        self.now[0] += 1; early = self.admit(2, owner=OTHER); self.q.mark(early, "published")
        self.now[0] += 1; me = self.admit(3); self.q.mark(me, "published")
        mine = lambda: self.msgs("renderlab:progress:" + UID)
        self.assertEqual(mine()[-1], {**mine()[-1], "stage": "waiting_for_gpu", "waiting": {"ahead": 1}})
        w = self.q.refresh_waiting(me, (True, 1))
        self.assertEqual((w, len(mine())), ((True, 1), 1))  # unchanged: no message
        self.q.request_cancel(early, OTHER)
        w = self.q.refresh_waiting(me, w)
        self.assertEqual((w, mine()[-1]["waiting"]), ((True, 0), {"ahead": 0}))
        self.q.settle(busy, "succeeded")
        w = self.q.refresh_waiting(me, w)
        self.assertEqual((w, mine()[-1]["stage"]), ((False, 0), "starting_gpu"))
        self.q.set_stage(me, "gpu_accepted")
        self.assertIsNone(self.q.refresh_waiting(me, w))  # a GPU took it: nothing more to refresh

    def test_a_failed_send_never_affects_the_render(self):
        t = self.admit(1)
        self.box.fail = True
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(self.q.mark(t, "published"))
            self.assertTrue(self.q.set_stage(t, "gpu_accepted"))
        self.assertIn("progress_event_skipped", out.getvalue())
        self.assertIn("gpu_accepted", self.q.timeline(t))  # state committed

    def test_a_send_that_half_failed_is_undone_but_the_state_commits(self):
        t = self.admit(1)
        self.box.fail_after_write = True
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertTrue(self.q.mark(t, "published"))
        self.assertEqual(self.msgs(), [])  # rolled back to the savepoint
        self.assertIn("published", self.q.timeline(t))

    def test_no_message_survives_a_state_write_that_rolled_back(self):
        t = self.admit(1)
        self.break_commit = True
        with self.assertRaises(OSError):
            self.q.set_stage(t, "gpu_accepted")
        self.break_commit = False
        self.assertEqual(self.msgs(), [])
        self.assertNotIn("gpu_accepted", self.q.timeline(t))

    def test_no_publisher_means_no_messages(self):
        q = RenderQueue(lambda: sqlite_transaction(self.path), clock=lambda: self.now[0])
        t = self.admit(1)
        q.mark(t, "published"); q.set_stage(t, "gpu_accepted")
        self.assertEqual(self.msgs(), [])


class Rules(unittest.TestCase):
    def test_topic_only_for_supabase_auth_users(self):
        self.assertEqual(pe.topic_for(OWNER), "renderlab:progress:" + UID)
        for bad in ("apikey:x", "", None, OWNER + "x", "supabase:ref:not-a-uuid", "supabase:REF:" + UID,
                    "supabase:ref:" + UID + ":extra", "supabase:ref:" + UID.upper()):
            self.assertIsNone(pe.topic_for(bad))

    def test_payload_size_is_bounded(self):
        with self.assertRaises(ValueError):
            pe.encode({"x": "a" * 2000})

    def test_merge_follows_the_lifecycle_not_clocks(self):
        m = lambda stage, seq, **k: {"v": 1, "task": "t", "stage": stage, "seq": seq, **k}
        s = pe.merge(None, m("starting_gpu", 5))
        s = pe.merge(s, m("generating", 9, step=3))
        self.assertEqual(pe.merge(s, m("starting_gpu", 99)), s)          # late or replayed: ignored
        self.assertEqual(pe.merge(s, m("generating", 8, step=2)), s)     # older step: ignored
        self.assertEqual(pe.merge(s, dict(s)), s)                        # duplicate: no change
        s2 = pe.merge(s, m("generating", 10, step=4))
        self.assertEqual(s2["step"], 4)
        w = pe.merge(m("waiting_for_gpu", 1, waiting={"ahead": 2}), m("waiting_for_gpu", 2, waiting={"ahead": 1}))
        self.assertEqual(w["waiting"], {"ahead": 1})                     # same stage: newer count wins
        self.assertEqual(pe.merge(m("waiting_for_gpu", 3), m("starting_gpu", 4))["stage"], "starting_gpu")
        done = pe.merge(s2, m("done", 20, outcome="succeeded"))
        self.assertEqual(pe.merge(done, m("generating", 30, step=9)), done)  # final
        self.assertEqual(pe.merge(s2, {"v": 2, "stage": "done"}), s2)    # unknown version ignored
        c = pe.merge(s2, m("generating", 11, step=4, cancel="requested"))
        self.assertEqual(c["cancel"], "requested")

    def test_live_path_never_submits_work(self):
        src = Path(pe.__file__).read_text(encoding="utf-8")
        for word in ("spawn", "remote(", "submit", "requests.", "urlopen"):
            self.assertNotIn(word, src)  # read-only hints: reconnecting can never create a generation


class Migration(unittest.TestCase):
    def test_function_is_locked_down(self):
        self.assertRegex(SQL, r"SECURITY DEFINER\s+SET search_path = ''")
        self.assertIn("REVOKE ALL ON FUNCTION renderlab_jobs.publish_progress(text, jsonb) FROM PUBLIC, anon, authenticated", SQL)
        self.assertIn("GRANT EXECUTE ON FUNCTION renderlab_jobs.publish_progress(text, jsonb) TO renderlab_render_queue", SQL)
        self.assertIn("realtime.send(p_payload, 'progress', 'renderlab:progress:' || m[1], true)", SQL)
        self.assertIn("length(p_payload::text) > 1000", SQL)
        self.assertEqual(pe.MAX_PAYLOAD, 1000)

    def test_policy_is_read_only_and_owner_scoped(self):
        self.assertIn("FOR SELECT TO authenticated", SQL)
        self.assertIn("realtime.messages.extension = 'broadcast'", SQL)
        self.assertIn("(SELECT realtime.topic()) = 'renderlab:progress:' || (SELECT auth.uid())::text", SQL)
        self.assertNotRegex(SQL, r"FOR (INSERT|ALL|UPDATE|DELETE)")
        self.assertNotRegex(SQL, r"(?i)alter\s+publication")  # no table exposed (no Postgres Changes)

    def test_owner_pattern_matches_python(self):
        sql_pattern = re.search(r"'\^supabase:(.*?)\$'", SQL).group(1)
        self.assertEqual("supabase:" + sql_pattern, pe.OWNER.pattern)


if __name__ == "__main__":
    unittest.main()
