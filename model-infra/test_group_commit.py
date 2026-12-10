import threading
import time
import unittest

from group_commit import CommitGroup, GroupWriter, run_group


class Log:
    def __init__(self):
        self.events = []

    def commit(self):
        self.events.append("commit")


class CommitGroupTest(unittest.TestCase):
    def test_outside_a_group_commits_and_follow_ups_run_now(self):
        log = Log(); g = CommitGroup(log.commit)
        g.commit(); g.after(lambda: log.events.append("after"))
        self.assertEqual(log.events, ["commit", "after"])

    def test_group_commits_once_and_follow_ups_only_after_it(self):
        log = Log(); g = CommitGroup(log.commit)

        def handle(request):
            g.commit(); g.commit()
            g.after(lambda: log.events.append("publish " + request))
            return request
        from group_commit import Item
        items = [Item(r) for r in ("a", "b", "c")]
        run_group(g, items, handle)
        self.assertEqual(log.events, ["commit", "publish a", "publish b", "publish c"])
        self.assertEqual([i.result for i in items], ["a", "b", "c"])
        self.assertFalse(g.active)

    def test_gpu_path_saves_everything_first_then_commits_normally(self):
        log = Log(); g = CommitGroup(log.commit)
        from group_commit import Item

        def handle(request):
            g.commit()  # reservation
            if request == "gpu":
                g.stop_deferring()
                log.events.append("gpu submit")
                g.commit()
                g.after(lambda: log.events.append("library"))
            return request
        run_group(g, [Item("q"), Item("gpu"), Item("q2")], handle)
        # q's and the gpu reservation are durable before the GPU; q2 is grouped again
        self.assertEqual(log.events, ["commit", "gpu submit", "commit", "library", "commit"])

    def test_failed_item_publishes_nothing_others_still_do(self):
        log = Log(); g = CommitGroup(log.commit)
        from group_commit import Item

        def handle(request):
            g.commit(); g.after(lambda: log.events.append("publish " + request))
            if request == "bad":
                raise ValueError("bad")
            return request
        items = [Item("ok"), Item("bad")]
        run_group(g, items, handle)
        self.assertEqual(log.events, ["commit", "publish ok"])
        self.assertIsInstance(items[1].error, ValueError)

    def test_commit_failure_fails_every_item_and_publishes_nothing(self):
        events = []

        def broken():
            raise OSError("volume")
        g = CommitGroup(broken)
        from group_commit import Item

        def handle(request):
            g.commit(); g.after(lambda: events.append("publish"))
            return request
        items = [Item("a"), Item("b")]
        run_group(g, items, handle)
        self.assertEqual(events, [])
        self.assertTrue(all(isinstance(i.error, OSError) for i in items))
        self.assertFalse(g.active)

    def test_failed_follow_up_is_that_items_error_only(self):
        log = Log(); g = CommitGroup(log.commit)
        from group_commit import Item

        def handle(request):
            g.commit()
            def publish():
                if request == "x":
                    raise RuntimeError("queue")
                log.events.append("publish " + request)
            g.after(publish)
            return request
        items = [Item("x"), Item("y")]
        run_group(g, items, handle)
        self.assertIsInstance(items[0].error, RuntimeError)
        self.assertEqual(items[1].result, "y"); self.assertIsNone(items[1].error)
        self.assertEqual(log.events, ["commit", "publish y"])


class GroupWriterTest(unittest.TestCase):
    def test_waiting_requests_are_grouped_and_work_never_overlaps(self):
        groups, active, overlap = [], [0], [False]
        gate = threading.Event()

        def process(items):
            active[0] += 1
            overlap[0] |= active[0] > 1
            if not groups:
                gate.wait(2)  # first group holds the lock while the others arrive
            groups.append([i.request for i in items])
            for i in items:
                i.result = i.request * 2
            active[0] -= 1
        w = GroupWriter(process)
        results = {}
        threads = [threading.Thread(target=lambda n=n: results.__setitem__(n, w.submit(n))) for n in range(6)]
        threads[0].start(); time.sleep(0.1)
        for t in threads[1:]:
            t.start()
        time.sleep(0.2); gate.set()
        for t in threads:
            t.join(5)
        self.assertEqual(results, {n: n * 2 for n in range(6)})
        self.assertFalse(overlap[0])
        self.assertEqual(groups[0], [0])
        self.assertEqual(sorted(groups[1]), [1, 2, 3, 4, 5])

    def test_exclusive_work_waits_for_the_lock(self):
        w = GroupWriter(lambda items: None)
        order = []
        with w.exclusive():
            t = threading.Thread(target=lambda: (w.submit("x"), order.append("grouped")))
            t.start(); time.sleep(0.1); order.append("exclusive done")
        t.join(2)
        self.assertEqual(order, ["exclusive done", "grouped"])

    def test_errors_reach_the_caller(self):
        def process(items):
            for i in items:
                i.error = ValueError("nope")
        with self.assertRaises(ValueError):
            GroupWriter(process).submit("a")



class FollowUpsOffTheLockTest(unittest.TestCase):
    def make(self, follow_up):
        def process(items):
            for item in items:
                item.result = item.request
            return [(item, (lambda r=item.request: follow_up(r))) for item in items]
        return GroupWriter(process)

    def test_lock_is_free_while_follow_ups_run_and_caller_waits_for_its_own(self):
        release, running, order = threading.Event(), threading.Event(), []
        def follow_up(r):
            order.append(("start", r))
            if r == "a":
                running.set()
                self.assertTrue(release.wait(5))
            order.append(("end", r))
        w = self.make(follow_up)
        done = {}
        t = threading.Thread(target=lambda: done.setdefault("a", w.submit("a")))
        t.start()
        self.assertTrue(running.wait(5))
        self.assertTrue(w._lock.acquire(timeout=1))  # writer lock is free during a's follow-up
        w._lock.release()
        self.assertNotIn("a", done)                  # but a's caller still waits for it
        u = threading.Thread(target=lambda: done.setdefault("b", w.submit("b")))
        u.start()
        time.sleep(0.2)
        self.assertNotIn(("start", "b"), order)      # one follow-up thread: commit order kept
        release.set()
        t.join(5); u.join(5)
        self.assertEqual(done, {"a": "a", "b": "b"})
        self.assertEqual(order, [("start", "a"), ("end", "a"), ("start", "b"), ("end", "b")])

    def test_exclusive_waits_until_follow_ups_finish(self):
        release, running, seen = threading.Event(), threading.Event(), []
        def follow_up(r):
            running.set()
            self.assertTrue(release.wait(5))
            seen.append("follow-up")
        w = self.make(follow_up)
        t = threading.Thread(target=lambda: w.submit("a"))
        t.start()
        self.assertTrue(running.wait(5))
        def exclusive():
            with w.exclusive():
                seen.append("exclusive")
        e = threading.Thread(target=exclusive)
        e.start()
        time.sleep(0.2)
        self.assertEqual(seen, [])
        release.set()
        t.join(5); e.join(5)
        self.assertEqual(seen, ["follow-up", "exclusive"])

    def test_follow_up_can_take_the_lock_to_write_and_errors_reach_its_caller(self):
        w = None
        def follow_up(r):
            with w.locked():   # e.g. settle a run that could not be queued
                pass
            if r == "bad":
                raise RuntimeError("queue down")
        w = self.make(follow_up)
        self.assertEqual(w.submit("ok"), "ok")
        with self.assertRaises(RuntimeError):
            w.submit("bad")
        with w.exclusive():
            pass               # nothing left pending


if __name__ == "__main__":
    unittest.main()
