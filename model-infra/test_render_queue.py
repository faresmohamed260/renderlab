"""Offline tests for the render task records (render_queue.py, single-path design 2026-12-12)."""
import tempfile
import unittest
from pathlib import Path

import render_queue as rq
from render_queue import CallPending, QueueError, RenderQueue, sqlite_transaction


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
        # Owner decision 2026-12-12: one render per container for every model; max_gpus = Modal max_containers.
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300)
        self.q.set_pool("birefnet", gpu="A10G", max_gpus=2, keep_warm_seconds=300)

    def tearDown(self):
        self.dir.cleanup()

    def phases(self):
        with self.q.transaction() as db:
            return {r["id"]: r["phase"] for r in db.execute("SELECT id, phase FROM render_tasks")}

    def admit(self, key, owner="a", pool="fibo-2", group=None, boot="-"):
        task = ("%032x" % abs(hash((owner, key))))[-32:]
        return task, self.q.admit_direct(task_id=task, job_id="job-" + task, owner=owner, action_key=key,
                                         pool=pool, input_ref=task, group=group, owner_boot=boot)

    def submitted(self, key, owner="a", pool="fibo-2", group=None, release=True):
        task, mode = self.admit(key, owner, pool, group)
        self.assertEqual(mode, "direct")
        self.assertTrue(self.q.direct_started(task, "fc-" + task))
        if release:  # its submit function gave it up: the reconciler records it
            self.assertTrue(self.q.release_direct(task))
        return task

    def test_no_capacity_check_modal_schedules_the_gpus(self):
        """Owner decisions 3-5: no budget across pools, no pool cap, no fair order here. More tasks than the
        pool's max_gpus are all recorded at once; Modal queues the extra inputs."""
        modes = [self.admit(f"k{i}")[1] for i in range(7)] + [self.admit(f"b{i}", pool="birefnet")[1]
                                                              for i in range(5)]
        self.assertEqual(modes, ["direct"] * 12)
        self.assertEqual(set(self.phases().values()), {"dispatching"})

    def test_removed_mechanisms_are_gone(self):
        for name in ("enqueue", "dispatch", "plan", "set_budget", "direct_to_queue", "cancel_queued", "position",
                     "_occupying"):
            self.assertFalse(hasattr(self.q, name), name)
        for name in ("NotStarted", "STALE_DISPATCH_SECONDS", "UNCERTAIN_HOLDS_SLOT_SECONDS", "DIRECT_PREFIX"):
            self.assertFalse(hasattr(rq, name), name)
        self.assertEqual(rq.PHASES, ("dispatching", "submitted", "rendered", "settled"))
        with self.q.transaction() as db:
            tables = {r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            columns = {r["name"] for r in db.execute("PRAGMA table_info(render_pools)")}
        self.assertNotIn("render_budget", tables)
        self.assertNotIn("renders_per_gpu", columns)

    def test_commit_before_submit_and_claimed_once(self):
        task, mode = self.admit("k1")
        self.assertEqual(mode, "direct")
        self.assertEqual(self.phases()[task], "dispatching")  # committed before the GPU call
        self.assertTrue(self.q.direct_started(task, "fc-1"))
        self.assertFalse(self.q.direct_started(task, "fc-2"))  # claimed once
        self.assertEqual(self.admit("k1")[1], "exists")       # the same action never starts again
        self.assertEqual(self.q.task_state("a", "k1")["phase"], "submitted")

    def test_unknown_pool_and_bad_task_rejected(self):
        with self.assertRaises(QueueError):
            self.admit("k1", pool="nope")
        with self.assertRaises(QueueError):
            self.q.admit_direct(task_id="x", job_id="j", owner="a", action_key="k", pool="fibo-2", input_ref="x")
        self.assertEqual(self.phases(), {})

    def test_pool_full_counts_gpus_that_accepted_by_our_evidence(self):
        """New risk N1: the start-limit clock pauses while the pool is full. Full = max_gpus distinct GPU calls
        (a batch is one) whose GPU accepted a task (accepted.json seen) and that are not settled."""
        a = self.submitted("a", pool="birefnet", release=False)
        self.assertFalse(self.q.pool_full("birefnet"))        # submitted, not accepted: may be stuck, not busy
        self.q.set_stage(a, "gpu_accepted")
        self.assertFalse(self.q.pool_full("birefnet"))        # 1 of 2
        b1 = self.submitted("b1", pool="birefnet", group="g", release=False)
        b2 = self.submitted("b2", pool="birefnet", group="g", release=False)
        self.q.set_stage(b1, "rendering")
        self.q.set_stage(b2, "gpu_accepted")
        self.assertTrue(self.q.pool_full("birefnet"))         # 2 GPUs: one single + one batch (counted once)
        self.assertFalse(self.q.pool_full("fibo-2"))          # per pool
        self.assertTrue(self.q.settle(a, "succeeded"))
        self.assertFalse(self.q.pool_full("birefnet"))        # a settled task frees its GPU (idle-warm = free)
        self.assertFalse(self.q.pool_full("missing"))

    def test_N1_stale_busy_rows_no_longer_keep_the_pool_full(self):
        """N1 investigation (2026-12-13): a row its recorder never settled (stuck writer, reconciler down) used to
        count as a busy GPU forever, pausing every start limit in that pool. A GPU that accepted longer ago than
        Modal's own call limit cannot still hold it, so it no longer counts."""
        from render_queue import GPU_CALL_LIMIT_SECONDS
        a = self.submitted("a", pool="birefnet", release=False)
        b = self.submitted("b", pool="birefnet", release=False)
        self.q.set_stage(a, "rendering")
        self.q.set_stage(b, "rendering")
        self.assertTrue(self.q.pool_full("birefnet"))
        self.clock.t += GPU_CALL_LIMIT_SECONDS - 5
        self.assertTrue(self.q.pool_full("birefnet"))   # still inside Modal's call limit: may still render
        self.clock.t += 10
        self.assertFalse(self.q.pool_full("birefnet"))  # past it: those GPUs cannot hold the tasks any more

    def test_call_tasks_lists_the_whole_batch(self):
        t1 = self.submitted("x1", group="g2", release=False)
        t2 = self.submitted("x2", group="g2", release=False)
        single = self.submitted("y", release=False)
        self.assertEqual(sorted(r["id"] for r in self.q.call_tasks(t1)), sorted([t1, t2]))
        self.assertEqual([r["id"] for r in self.q.call_tasks(single)], [single])
        self.assertEqual(self.q.call_tasks("0" * 32), [])

    def test_canceled_outcome_settles(self):
        t = self.submitted("c", release=False)
        self.assertTrue(self.q.settle(t, "canceled"))

    def test_pool_render_limit(self):
        self.assertEqual(self.q.pool("fibo-2")["render_limit_seconds"], 60)  # default: ~2.5x the slowest measured render
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300, render_limit_seconds=120)
        self.assertEqual(self.q.pool("fibo-2")["render_limit_seconds"], 120)
        for bad in (10, 4000, "60"):
            with self.assertRaises(Exception):
                self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300, render_limit_seconds=bad)

    def test_collect_records_then_settles(self):
        ids = [self.submitted(f"k{i}", pool="birefnet") for i in range(4)]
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
        self.assertEqual(sorted(recorded), sorted([(ids[0], "succeeded"), (ids[1], "interrupted"), (ids[2], "lost")]))
        phases = self.phases()
        self.assertEqual([phases[i] for i in ids], ["settled", "settled", "settled", "submitted"])
        self.assertEqual(self.q.collect(poll, record)["recorded"], [])  # settled tasks are never recorded twice

    def test_stale_dispatching_task_is_judged_from_evidence_only_after_any_gpu_stopped(self):
        """Gap found in the single-path review: the writer stopped between commit and claim, and reconcile_boot
        could not tell whether the request was published (storage down), so it released the task with no call
        ID. The reconciler waits until any GPU has surely stopped, then records it as lost (the R2 manifest
        decides succeeded/interrupted). It never polls a call and never starts one."""
        task, _ = self.admit("k1")
        self.assertTrue(self.q.release_direct(task))
        seen = []
        never_poll = lambda c: self.fail("no call to poll")
        report = self.q.collect(never_poll, lambda row, o: seen.append(o) or "interrupted")
        self.assertEqual((report["pending"], seen), ([task], []))
        self.clock.t += rq.DIRECT_OWNED_SECONDS + 1
        report = self.q.collect(never_poll, lambda row, o: seen.append(o) or "interrupted")
        self.assertEqual((report["recorded"], seen), ([task], ["lost"]))
        self.assertEqual(self.q.task_state("a", "k1")["phase"], "settled")

    def test_collect_keeps_task_when_writer_fails(self):
        tid = self.submitted("k1")
        poll = lambda call: {"status": "succeeded"}
        self.assertEqual(self.q.collect(poll, lambda row, o: (_ for _ in ()).throw(RuntimeError("writer")))["deferred"], [tid])
        self.assertEqual(self.phases()[tid], "rendered")  # manifest kept; next pass records it
        self.assertEqual(self.q.collect(poll, lambda row, o: o)["recorded"], [])  # backoff: not before 30 s
        self.clock.t += 31
        self.assertEqual(self.q.collect(poll, lambda row, o: o)["recorded"], [tid])
        self.assertEqual(self.phases()[tid], "settled")

    def test_collect_leaves_owned_tasks_to_their_submit_function(self):
        task = self.submitted("k1", release=False)
        record = lambda row, outcome: "succeeded"
        poll = lambda call: {"status": "succeeded"}
        self.assertEqual(self.q.collect(poll, record)["recorded"], [])
        self.clock.t += rq.DIRECT_OWNED_SECONDS + 1  # submit function lost: the reconciler records it
        self.assertEqual(self.q.collect(poll, record)["recorded"], [task])

    def test_start_check_applies_to_unowned_pending_tasks(self):
        task = self.submitted("k1")
        seen = []
        report = self.q.collect(lambda c: (_ for _ in ()).throw(CallPending()), lambda row, o: seen.append(o) or "failed",
                                start_check=lambda row: True)
        self.assertEqual(report["recorded"], [task])
        self.assertEqual(seen, ["failed"])  # recorded as gpu_unavailable by the recorder (cause on the row)

    def test_progress_only_moves_forward_while_rendering(self):
        task, _ = self.admit("k1")
        self.assertFalse(self.q.set_progress(task, 1, 4))     # not rendering yet (dispatching)
        self.q.direct_started(task, "fc-1")
        self.assertTrue(self.q.set_progress(task, 2, 4))
        self.assertFalse(self.q.set_progress(task, 1, 4))     # never backwards
        with self.assertRaises(QueueError):
            self.q.set_progress(task, 5, 4)

    def test_busy_and_close_unstarted(self):
        self.assertFalse(self.q.busy())
        task, _ = self.admit("k1")
        self.assertTrue(self.q.busy())
        self.assertTrue(self.q.close_unstarted(task))
        self.assertFalse(self.q.close_unstarted(task))
        self.assertEqual(self.q.task_state("a", "k1")["outcome"], "interrupted")
        self.assertFalse(self.q.busy())

    def test_settings_validated(self):
        with self.assertRaises(QueueError):
            self.q.set_pool("FIBO!", gpu="A10G", max_gpus=1, keep_warm_seconds=0)
        with self.assertRaises(QueueError):
            self.q.set_pool("fibo-2", gpu="TPU", max_gpus=1, keep_warm_seconds=0)
        with self.assertRaises(TypeError):  # renders per GPU is no longer a setting (always 1)
            self.q.set_pool("fibo-2", gpu="A10G", max_gpus=1, renders_per_gpu=2, keep_warm_seconds=0)


class NoHistoryRun(Exception):
    """Same name as render_record.NoHistoryRun (the queue matches the type name across the writer boundary)."""


class RecordRetryFaults(unittest.TestCase):
    """FMEA (reconciler retry loop, 2026-12-12): F11b showed tasks re-recorded ~60/min forever when history had
    no run. Now: persisted bounded backoff; 'no run' closes the task only when proven final."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        path = Path(self.dir.name) / "q.db"
        self.clock = Clock()
        self.q = RenderQueue(lambda: sqlite_transaction(path), clock=self.clock)
        self.q.create_schema()
        self.q.set_pool("fibo-2", gpu="A10G", max_gpus=4, keep_warm_seconds=300)
        self.tid = "1" * 32
        self.q.admit_direct(task_id=self.tid, job_id="j-1", owner="o", action_key="k-1", pool="fibo-2",
                            input_ref=self.tid)
        self.q.direct_started(self.tid, "fc-1")
        self.q.release_direct(self.tid)  # unowned (as a task whose submit function gave it up)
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

    def test_live_owner_task_is_judged_only_after_its_window_then_needs_two_sightings(self):
        """A LIVE owner (same process) may still create the run: the reconciler does not look at its task before
        DIRECT_OWNED_SECONDS (45 min backstop); after that, two 'no run' sightings 30 s apart close it."""
        self.own("live")
        self.assertEqual(self.collect(NoHistoryRun(), boot="live")["pending"], [self.tid])
        self.clock.t = self.row()["created"] + rq.DIRECT_OWNED_SECONDS + 1
        r = self.collect(NoHistoryRun(), boot="live")
        self.assertEqual(r["deferred"], [self.tid]); self.assertEqual(self.closed, [])
        self.assertEqual(self.row()["record_note"], "no_history_run")
        self.clock.t = self.row()["record_after"] + 0.01
        r = self.collect(NoHistoryRun(), boot="live")
        self.assertEqual(r["closed"], [self.tid]); self.assertEqual(self.closed, [self.tid])
        row = self.row()
        self.assertEqual((row["phase"], row["outcome"], row["record_note"]), ("settled", "failed", "no_history_run: closed"))
        self.assertEqual(self.q.collect(self.poll, lambda row, o: "failed")["recorded"], [])  # never again

    def test_no_run_after_a_transient_error_needs_a_fresh_second_sighting(self):
        self.own("live")
        self.clock.t += rq.DIRECT_OWNED_SECONDS + 1  # past the live owner's window: the reconciler looks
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


if __name__ == "__main__":
    unittest.main()
