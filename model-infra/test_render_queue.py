"""Offline tests for the P4 render queue and dispatcher (render_queue.py)."""
import tempfile
import unittest
from pathlib import Path

from render_queue import (CallPending, NotStarted, QueueError, RenderQueue, sqlite_transaction,
                          STALE_DISPATCH_SECONDS, UNCERTAIN_HOLDS_SLOT_SECONDS)


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        self.t += 0.001
        return self.t


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        path = Path(self.dir.name) / "q.db"
        self.clock = Clock()
        self.q = RenderQueue(lambda: sqlite_transaction(path), clock=self.clock)
        self.q.create_schema()
        self.q.set_budget(4)
        # Owner decisions D4/D10: FIBO 1 render per GPU, BiRefNet 2.
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, renders_per_gpu=1, keep_warm_seconds=300)
        self.q.set_pool("birefnet", gpu="A10G", max_gpus=4, renders_per_gpu=2, keep_warm_seconds=300)
        self.calls = []

    def tearDown(self):
        self.dir.cleanup()

    def spawn(self, row):
        self.calls.append(row["id"])
        return "fc-" + row["id"]

    def add(self, n, owner, pool):
        return [self.q.enqueue(job_id=f"{owner}-{pool}-{i}-{self.clock()}", owner=owner, pool=pool,
                               input_ref="staged/" + str(i)) for i in range(n)]

    def phases(self):
        with self.q.transaction() as db:
            return {r["id"]: r["phase"] for r in db.execute("SELECT id, phase FROM render_tasks")}

    def test_never_more_gpus_than_budget(self):
        self.add(10, "a", "fibo-2")
        report = self.q.dispatch(self.spawn)
        self.assertEqual(len(report["started"]), 4)
        self.assertEqual(self.q.dispatch(self.spawn)["started"], [])  # all 4 GPUs busy

    def test_small_model_packs_two_per_gpu(self):
        self.add(10, "a", "birefnet")
        self.assertEqual(len(self.q.dispatch(self.spawn)["started"]), 8)  # 4 GPUs x 2

    def test_mixed_pools_share_budget(self):
        self.add(3, "a", "fibo-2")
        self.add(5, "b", "birefnet")
        started = self.q.dispatch(self.spawn)["started"]
        ph = self.phases()
        with self.q.transaction() as db:
            pools = {r["id"]: r["pool"] for r in db.execute("SELECT id, pool FROM render_tasks")}
        fibo = sum(1 for t in started if pools[t] == "fibo-2")
        bire = sum(1 for t in started if pools[t] == "birefnet")
        self.assertLessEqual(fibo + (bire + 1) // 2, 4)
        self.assertGreater(fibo, 0)
        self.assertGreater(bire, 0)
        self.assertEqual(sum(1 for p in ph.values() if p == "submitted"), len(started))

    def test_pool_render_limit(self):
        self.assertEqual(self.q.pool("fibo-2")["render_limit_seconds"], 60)  # default: ~2.5x the slowest measured render
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, renders_per_gpu=1, keep_warm_seconds=300,
                        render_limit_seconds=120)
        self.assertEqual(self.q.pool("fibo-2")["render_limit_seconds"], 120)
        for bad in (10, 4000, "60"):
            with self.assertRaises(Exception):
                self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, renders_per_gpu=1, keep_warm_seconds=300,
                                render_limit_seconds=bad)

    def test_pool_cap(self):
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=1, renders_per_gpu=1, keep_warm_seconds=300)
        self.add(5, "a", "fibo-2")
        self.assertEqual(len(self.q.dispatch(self.spawn)["started"]), 1)

    def test_budget_is_a_setting(self):
        self.add(10, "a", "fibo-2")
        self.q.dispatch(self.spawn)
        self.q.set_budget(6)
        self.assertEqual(self.q.dispatch(self.spawn)["started"], [])  # pool cap 4 still applies
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=6, renders_per_gpu=1, keep_warm_seconds=300)
        self.assertEqual(len(self.q.dispatch(self.spawn)["started"]), 2)

    def test_fair_order_across_owners_without_limits(self):
        heavy = self.add(6, "heavy", "fibo-2")
        light = self.add(1, "light", "fibo-2")
        started = self.q.dispatch(self.spawn)["started"]
        self.assertIn(light[0], started)  # one late job is not stuck behind six
        # Nobody is limited: once others are served, the heavy user's remaining jobs all run.
        for tid in started:
            self.q.settle(tid, "succeeded")
        self.q.dispatch(self.spawn)
        for tid in self.calls[4:]:
            self.q.settle(tid, "succeeded")
        self.q.dispatch(self.spawn)
        self.assertTrue(all(self.phases()[t] in ("submitted", "settled") for t in heavy))

    def test_commit_before_submit_and_never_replay(self):
        self.add(1, "a", "fibo-2")

        def broken(row):
            # Is the intent already committed when the external call happens?
            self.assertEqual(self.phases()[row["id"]], "dispatching")
            raise RuntimeError("network")
        report = self.q.dispatch(broken)
        self.assertEqual(len(report["uncertain"]), 1)
        self.assertEqual(self.q.dispatch(self.spawn)["started"], [])
        self.assertEqual(self.calls, [])  # never started again

    def test_retry_only_when_certainly_not_started(self):
        tid = self.add(1, "a", "fibo-2")[0]

        def refused(row):
            raise NotStarted()
        self.assertEqual(self.q.dispatch(refused)["requeued"], [tid])
        self.assertEqual(self.phases()[tid], "queued")
        self.assertEqual(self.q.dispatch(self.spawn)["started"], [tid])

    def test_dead_dispatcher_intent_becomes_uncertain(self):
        tid = self.add(1, "a", "fibo-2")[0]
        with self.q.transaction() as db:
            db.execute("UPDATE render_tasks SET phase='dispatching', dispatched=? WHERE id=?", (self.clock(), tid))
        self.clock.t += STALE_DISPATCH_SECONDS + 1
        self.q.dispatch(self.spawn)
        self.assertEqual(self.phases()[tid], "uncertain")
        self.assertEqual(self.calls, [])

    def test_uncertain_holds_its_slot_for_a_while(self):
        self.add(4, "a", "fibo-2")
        self.q.dispatch(lambda row: (_ for _ in ()).throw(RuntimeError("x")))  # 4 uncertain
        self.add(1, "b", "fibo-2")
        self.assertEqual(self.q.dispatch(self.spawn)["started"], [])  # may still be rendering

    def test_enqueue_is_idempotent_per_job(self):
        a = self.q.enqueue(job_id="j1", owner="a", pool="fibo-2", input_ref="r")
        self.assertEqual(a, self.q.enqueue(job_id="j1", owner="a", pool="fibo-2", input_ref="r"))
        with self.assertRaises(QueueError):
            self.q.enqueue(job_id="j1", owner="b", pool="fibo-2", input_ref="r")
        with self.assertRaises(QueueError):
            self.q.enqueue(job_id="j2", owner="a", pool="unknown", input_ref="r")

    def test_cancel_and_settle_rules(self):
        tid = self.add(1, "a", "fibo-2")[0]
        self.assertFalse(self.q.cancel_queued(tid, "someone-else"))
        self.assertTrue(self.q.cancel_queued(tid, "a"))
        self.assertEqual(self.q.dispatch(self.spawn)["started"], [])
        run = self.add(1, "a", "fibo-2")[0]
        self.q.dispatch(self.spawn)
        self.assertFalse(self.q.cancel_queued(run, "a"))  # running: cancel goes through the call
        self.assertTrue(self.q.mark_rendered(run, '{"outputs":[]}'))
        self.assertTrue(self.q.settle(run, "succeeded"))
        self.assertFalse(self.q.settle(run, "failed"))  # final stays final
        with self.assertRaises(QueueError):
            self.q.settle(run, "maybe")

    def test_caller_task_id_and_action_key(self):
        tid = "ab" * 16
        self.assertEqual(self.q.enqueue(job_id="run-1", owner="a", pool="fibo-2", input_ref=tid, task_id=tid,
                                        action_key="k1"), tid)
        self.assertEqual(self.q.task_state("a", "k1"), {"id": tid, "phase": "queued", "outcome": None, "call_id": None,
                                                            "stage": None, "stage_at": None, "error": None})
        self.assertIsNone(self.q.task_state("b", "k1"))
        with self.assertRaises(QueueError):  # same run, different key: never a second identity
            self.q.enqueue(job_id="run-1", owner="a", pool="fibo-2", input_ref=tid, task_id=tid, action_key="k2")
        with self.assertRaises(QueueError):
            self.q.enqueue(job_id="run-2", owner="a", pool="fibo-2", input_ref="x", task_id="../x")

    def test_collect_records_then_settles(self):
        ids = self.add(4, "a", "birefnet")
        self.q.dispatch(self.spawn)
        results = {"fc-" + ids[0]: {"status": "succeeded", "outputs": []},
                   "fc-" + ids[1]: {"status": "interrupted"},
                   "fc-" + ids[2]: RuntimeError("container lost")}
        recorded = []

        def poll(call):
            value = results.get(call, CallPending())
            if isinstance(value, Exception):
                raise value
            return value

        def record(row, outcome):
            recorded.append((row["id"], outcome))
            return "interrupted" if outcome == "lost" else outcome
        report = self.q.collect(poll, record)
        self.assertEqual(report["pending"], [ids[3]])
        self.assertEqual(recorded, [(ids[0], "succeeded"), (ids[1], "interrupted"), (ids[2], "lost")])
        phases = self.phases()
        self.assertEqual([phases[i] for i in ids], ["settled", "settled", "settled", "submitted"])
        self.assertEqual(self.q.collect(poll, record)["recorded"], [])  # settled tasks are never recorded twice

    def test_collect_keeps_task_when_writer_fails(self):
        tid = self.add(1, "a", "fibo-2")[0]
        self.q.dispatch(self.spawn)
        poll = lambda call: {"status": "succeeded"}
        self.assertEqual(self.q.collect(poll, lambda row, o: (_ for _ in ()).throw(RuntimeError("writer")))["deferred"], [tid])
        self.assertEqual(self.phases()[tid], "rendered")  # manifest kept; next pass records it
        self.assertEqual(self.q.collect(poll, lambda row, o: o)["recorded"], [])  # backoff: not before 30 s
        self.clock.t += 31
        self.assertEqual(self.q.collect(poll, lambda row, o: o)["recorded"], [tid])
        self.assertEqual(self.phases()[tid], "settled")

    def test_uncertain_recorded_only_after_hold(self):
        tid = self.add(1, "a", "fibo-2")[0]
        self.q.dispatch(lambda row: (_ for _ in ()).throw(RuntimeError("x")))
        seen = []
        record = lambda row, o: seen.append(o) or "interrupted"
        self.assertEqual(self.q.collect(lambda c: {}, record)["recorded"], [])
        self.clock.t += UNCERTAIN_HOLDS_SLOT_SECONDS + 1
        self.assertEqual(self.q.collect(lambda c: {}, record)["recorded"], [tid])
        self.assertEqual(seen, ["lost"])  # R2 evidence decides; never started again

    def test_position(self):
        ids = self.add(6, "a", "fibo-2")
        self.q.dispatch(self.spawn)
        self.assertEqual(self.q.position(ids[5]), {"ahead": 1, "running": 4})
        self.assertIsNone(self.q.position(ids[0]))

    def admit(self, key, owner="a", pool="fibo-2", group=None):
        task = ("%032x" % abs(hash((owner, key))))[-32:]
        return task, self.q.admit_direct(task_id=task, job_id="job-" + task, owner=owner, action_key=key,
                                         pool=pool, input_ref=task, group=group)

    def test_batch_on_one_gpu_holds_one_slot(self):
        modes = [self.admit(f"b{i}", group="g1")[1] for i in range(3)]
        self.assertEqual(modes, ["direct"] * 3)
        modes = [self.admit(f"k{i}")[1] for i in range(4)]
        self.assertEqual(modes, ["direct"] * 3 + ["queue"])   # the batch used 1 of the pool's 4 GPUs
        self.add(1, "b", "fibo-2")                            # others waiting: a held group may still finish
        self.assertEqual(self.admit("b3", group="g1")[1], "direct")
        self.assertEqual(self.admit("c0", group="g2")[1], "queue")  # a new group never jumps ahead

    def test_progress_only_moves_forward_while_rendering(self):
        task, _ = self.admit("k1")
        self.assertFalse(self.q.set_progress(task, 1, 4))     # not rendering yet (dispatching)
        self.q.direct_started(task, "fc-1")
        self.assertTrue(self.q.set_progress(task, 2, 4))
        self.assertFalse(self.q.set_progress(task, 1, 4))     # never backwards
        with self.assertRaises(QueueError):
            self.q.set_progress(task, 5, 4)

    def test_direct_claims_a_slot_before_the_gpu_call(self):
        task, mode = self.admit("k1")
        self.assertEqual(mode, "direct")
        self.assertEqual(self.phases()[task], "dispatching")  # committed before the GPU call
        self.assertTrue(self.q.direct_started(task, "fc-1"))
        self.assertFalse(self.q.direct_started(task, "fc-2"))  # claimed once
        self.assertEqual(self.admit("k1")[1], "exists")       # the same action never starts again
        self.assertEqual(self.q.task_state("a", "k1")["phase"], "submitted")

    def test_direct_respects_capacity_budget_and_waiting_tasks(self):
        modes = [self.admit(f"k{i}")[1] for i in range(5)]
        self.assertEqual(modes, ["direct"] * 4 + ["queue"])   # pool max 4 GPUs
        with self.q.transaction() as db:
            self.assertEqual(db.execute("SELECT count(*) AS n FROM render_tasks").fetchone()["n"], 4)
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=8, renders_per_gpu=1, keep_warm_seconds=300)
        self.assertEqual(self.admit("k9")[1], "queue")        # budget 4 GPUs in total
        self.q.set_budget(8)
        self.add(1, "b", "fibo-2")                            # someone is waiting: never jump ahead
        self.assertEqual(self.admit("k10")[1], "queue")

    def test_direct_falls_back_to_queue_only_before_publishing(self):
        task, _ = self.admit("k1")
        self.assertTrue(self.q.direct_to_queue(task, task))
        self.assertEqual(self.phases()[task], "queued")
        self.assertEqual(self.q.dispatch(self.spawn)["started"], [task])  # dispatcher takes it from here

    def test_collect_leaves_direct_tasks_to_their_submit_function(self):
        import render_queue as rq
        task, _ = self.admit("k1")
        self.q.direct_started(task, "fc-1")
        record = lambda row, outcome: "succeeded"
        poll = lambda call: {"status": "succeeded"}
        self.assertEqual(self.q.collect(poll, record)["recorded"], [])
        self.clock.t += rq.DIRECT_OWNED_SECONDS + 1  # submit function lost: the dispatcher records it
        self.assertEqual(self.q.collect(poll, record)["recorded"], [task])

    def test_settings_validated(self):
        with self.assertRaises(QueueError):
            self.q.set_pool("FIBO!", gpu="A10G", max_gpus=1, renders_per_gpu=1, keep_warm_seconds=0)
        with self.assertRaises(QueueError):
            self.q.set_pool("fibo-2", gpu="TPU", max_gpus=1, renders_per_gpu=1, keep_warm_seconds=0)
        with self.assertRaises(QueueError):
            self.q.set_budget(-1)


if __name__ == "__main__":
    unittest.main()


class NoHistoryRun(Exception):
    """Same name as render_record.NoHistoryRun (the queue matches the type name across the writer boundary)."""


class RecordRetryFaults(unittest.TestCase):
    """FMEA (dispatcher retry loop, 2026-12-12): F11b showed tasks re-recorded ~60/min forever when history had
    no run. Now: persisted bounded backoff; 'no run' closes the task only when proven final."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        path = Path(self.dir.name) / "q.db"
        self.clock = Clock()
        self.q = RenderQueue(lambda: sqlite_transaction(path), clock=self.clock)
        self.q.create_schema()
        self.q.set_budget(4)
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, renders_per_gpu=1, keep_warm_seconds=300)
        self.tid = self.q.enqueue(job_id="j-1", owner="o", pool="fibo-2", input_ref="staged/1")
        self.q.dispatch(lambda row: "fc-1")
        self.poll = lambda call: {"status": "failed"}
        self.closed = []

    def tearDown(self):
        self.dir.cleanup()

    def row(self):
        with self.q.transaction() as db:
            return dict(db.execute("SELECT * FROM render_tasks WHERE id=?", (self.tid,)).fetchone())

    def collect(self, exc, boot=None):
        def record(row, outcome):
            raise exc
        return self.q.collect(self.poll, record, boot=boot, close=lambda row: self.closed.append(row["id"]))

    def own(self, boot):
        with self.q.transaction() as db:
            db.execute("UPDATE render_tasks SET owner_boot=? WHERE id=?", (boot, self.tid))

    def test_transient_failure_backs_off_doubling_to_the_cap_and_never_closes(self):
        waits, tries = [], 0
        for _ in range(12):
            report = self.collect(RuntimeError("writer down"))
            if report["deferred"]:
                tries += 1
                r = self.row()
                waits.append(round(r["record_after"] - self.clock.t))
                self.clock.t = r["record_after"] + 0.01
        self.assertEqual(waits[:6], [30, 60, 120, 240, 480, 900])
        self.assertTrue(all(w == 900 for w in waits[5:]))
        self.assertEqual(self.closed, [])  # an unknown cause never ends the task
        self.assertEqual(self.row()["phase"], "submitted")
        self.assertEqual(self.row()["record_attempts"], tries)
        self.assertEqual(self.row()["record_note"], "deferred: RuntimeError")

    def test_task_is_not_asked_again_before_its_time(self):
        self.collect(RuntimeError("x"))
        calls = []
        self.q.collect(self.poll, lambda row, o: calls.append(1) or "failed")
        self.assertEqual(calls, [])  # skipped: record_after in the future
        self.clock.t += 31
        self.assertEqual(self.q.collect(self.poll, lambda row, o: "failed")["recorded"], [self.tid])

    def test_backoff_survives_a_restart(self):
        self.collect(RuntimeError("x"))
        self.collect  # a new queue object (new dispatcher process) reads the same row
        q2 = RenderQueue(self.q.transaction, clock=self.clock)
        self.assertEqual(q2.collect(self.poll, lambda row, o: "failed")["recorded"], [])

    def test_recording_in_progress_is_pending_not_a_failure(self):
        report = self.collect(CallPending())
        self.assertEqual(report["pending"], [self.tid])
        self.assertEqual(self.row()["record_attempts"], 0)

    def test_no_run_with_no_owner_closes_on_the_second_sighting_30_s_later(self):
        """State-aware (2026-12-12): a queue task's run exists before it is queued and a released task's submit
        function is done, so nothing can create the run any more: two sightings 30 s apart are enough."""
        self.collect(NoHistoryRun())
        self.assertEqual(round(self.row()["record_after"] - self.clock.t), 30)
        self.clock.t = self.row()["record_after"] + 0.01
        r = self.collect(NoHistoryRun())
        self.assertEqual((r["closed"], self.closed), ([self.tid], [self.tid]))

    def test_no_run_whose_owner_process_is_gone_closes_on_the_second_sighting(self):
        self.own("old-boot")
        self.collect(NoHistoryRun(), boot="new-boot")
        self.clock.t = self.row()["record_after"] + 0.01
        self.assertEqual(self.collect(NoHistoryRun(), boot="new-boot")["closed"], [self.tid])

    def test_no_run_closes_only_when_seen_twice_and_the_submit_window_is_over(self):
        """A LIVE owner (same process) may still create the run: the 45 min backstop applies."""
        self.own("live")
        r = self.collect(NoHistoryRun(), boot="live")
        self.assertEqual(r["deferred"], [self.tid]); self.assertEqual(self.closed, [])
        self.assertEqual(self.row()["record_note"], "no_history_run")
        # Second sighting while young: still not closed; next look after the submit window.
        self.clock.t = self.row()["record_after"] + 0.01
        self.assertEqual(self.collect(NoHistoryRun(), boot="live")["deferred"], [self.tid])
        self.assertGreaterEqual(self.row()["record_after"], self.row()["created"] + 2700)
        self.assertEqual(self.closed, [])
        self.clock.t = self.row()["record_after"] + 0.01
        r = self.collect(NoHistoryRun(), boot="live")
        self.assertEqual(r["closed"], [self.tid]); self.assertEqual(self.closed, [self.tid])
        row = self.row()
        self.assertEqual((row["phase"], row["outcome"], row["record_note"]), ("settled", "failed", "no_history_run: closed"))
        self.assertEqual(self.q.collect(self.poll, lambda row, o: "failed")["recorded"], [])  # never again

    def test_no_run_after_a_transient_error_needs_a_fresh_second_sighting(self):
        self.own("live")
        self.collect(NoHistoryRun())
        self.clock.t = self.row()["record_after"] + 3000
        self.collect(RuntimeError("blip"))  # history unreadable this time: the no-run evidence is reset
        self.clock.t = self.row()["record_after"] + 0.01
        self.assertEqual(self.collect(NoHistoryRun())["deferred"], [self.tid])
        self.assertEqual(self.closed, [])

    def test_close_failure_keeps_the_task(self):
        self.collect(NoHistoryRun())
        self.clock.t = self.row()["created"] + 2701
        def bad_close(row):
            raise RuntimeError("R2 down")
        r = self.q.collect(self.poll, lambda row, o: (_ for _ in ()).throw(NoHistoryRun()), close=bad_close)
        self.assertEqual(r["deferred"], [self.tid])
        self.assertEqual(self.row()["phase"], "submitted")
        self.assertEqual(self.row()["record_note"], "deferred: RuntimeError")

    def test_no_run_without_a_close_callback_never_closes(self):
        self.collect(NoHistoryRun())
        self.clock.t = self.row()["created"] + 9000
        r = self.q.collect(self.poll, lambda row, o: (_ for _ in ()).throw(NoHistoryRun()))
        self.assertEqual(r["closed"], [])
