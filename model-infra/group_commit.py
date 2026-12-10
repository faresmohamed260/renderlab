"""P4: group commit for the single history writer.

The writer container now accepts several inputs at once but still does all work one at a time under
one lock. Queued render starts and recordings that are waiting together are handled as one group: one
volume reload, one durable commit for the group, then each item's follow-up steps that must only happen
after a durable commit (queueing the render, deleting temporary render files, library updates).
Every other action runs alone under the same lock, exactly as before.

Safety rules:
- Inside a group, commits are postponed, never skipped. Nothing outside the writer (render queue,
  R2 deletes, library index) hears about a change before the group's commit succeeded.
- Before anything that may contact a GPU (the existing non-queue path), the item calls
  stop_deferring(): everything so far is committed now and the rest of that item commits normally,
  so "reservation is durable before any GPU work" still holds.
- If the group commit fails, every item in the group fails and no follow-up step runs.
- Follow-ups run after the writer lock is released, on ONE background thread in commit order, so the
  next group can start meanwhile. Each caller still waits for its own follow-ups. Exclusive actions wait
  until no follow-ups are pending. A follow-up that must write history takes the lock (writer.locked()).
"""
import queue
import threading
from contextlib import contextmanager


class CommitGroup:
    def __init__(self, real_commit):
        self._real_commit = real_commit
        self.active = False
        self._deferring = False
        self._pending = False
        self._current = None
        self._after = []  # (item, fn)

    def begin(self):
        if self.active:
            raise RuntimeError("Commit groups do not nest")
        self.active, self._pending, self._after, self._current = True, False, [], None

    def start_item(self, item):
        self._current, self._deferring = item, True

    def commit(self):
        if self.active and self._deferring:
            self._pending = True
        else:
            self._pending = False
            self._real_commit()

    def after(self, fn):
        """Run fn after this item's changes are durable (now, if they already are)."""
        if self.active and self._deferring:
            self._after.append((self._current, fn))
        else:
            fn()

    def stop_deferring(self):
        """Commit now; the rest of the current item commits normally (used before any GPU path)."""
        if self.active and self._deferring:
            self._deferring = False
            if self._pending:
                self._pending = False
                self._real_commit()

    def finish(self):
        """Commit the group once. Returns [(item, fn)] follow-ups to run; raises if the commit failed."""
        self._current, self._deferring = None, False
        after, self._after = self._after, []
        try:
            if self._pending:
                self._pending = False
                self._real_commit()
        finally:
            self.active = False
        return after

    def abort(self):
        self.active, self._deferring, self._pending, self._after, self._current = False, False, False, [], None


class Item:
    __slots__ = ("request", "result", "error", "done", "taken", "event")

    def __init__(self, request):
        self.request, self.result, self.error, self.done = request, None, None, False
        self.taken, self.event = False, threading.Event()


def run_followups(after):
    for item, fn in after:
        if item.error is not None:
            continue  # a failed item publishes nothing
        try:
            fn()
        except Exception as exc:
            item.error = exc


def run_group(group, items, handle, prepare=None, collect=False):
    """Process items as one commit group. handle(request) -> result. Sets result/error on each item.
    collect=True: return the follow-ups [(item, fn)] instead of running them (the caller runs them)."""
    try:
        if prepare is not None:
            prepare()
        group.begin()
    except BaseException as exc:
        group.abort()
        for item in items:
            item.error = exc
        return []
    for item in items:
        group.start_item(item)
        try:
            item.result = handle(item.request)
        except Exception as exc:
            item.error = exc
    try:
        after = group.finish()
    except BaseException as exc:  # nothing was published; every caller sees the failure
        for item in items:
            item.error = exc
        return []
    after = [(item, fn) for item, fn in after if item.error is None]
    if collect:
        return after
    run_followups(after)
    return []


class GroupWriter:
    """One lock for all writer work. Grouped requests: whoever holds the lock takes every waiting one.
    process(batch) -> [(item, fn)] follow-ups, run in order on one background thread after the lock is
    released; each item completes only after its own follow-ups."""

    def __init__(self, process, max_group=16):
        self._lock = threading.RLock()
        self._idle = threading.Condition(self._lock)  # signalled when no follow-ups are pending
        self._pending = 0
        self._waiting_lock = threading.Lock()
        self._waiting = []
        self._process = process
        self._max_group = max_group
        self._jobs = queue.Queue()
        threading.Thread(target=self._follow_up_loop, name="writer-follow-ups", daemon=True).start()

    @contextmanager
    def exclusive(self):
        """Run alone, after every pending follow-up finished (same state as before follow-ups moved out)."""
        with self._idle:
            while self._pending:
                self._idle.wait()
            yield

    @contextmanager
    def locked(self):
        """Writer lock only (for a follow-up that must write history). Never waits for follow-ups."""
        with self._lock:
            yield

    def _follow_up_loop(self):
        while True:
            batch, after = self._jobs.get()
            try:
                run_followups(after)
            except BaseException as exc:  # pragma: no cover - run_followups catches Exception
                for item, _ in after:
                    item.error = item.error or exc
            finally:
                with self._idle:
                    self._pending -= 1
                    if not self._pending:
                        self._idle.notify_all()
                for item in batch:
                    item.done = True
                    item.event.set()

    def submit(self, request):
        item = Item(request)
        with self._waiting_lock:
            self._waiting.append(item)
        while not item.taken:
            with self._lock:
                if item.taken:
                    break
                with self._waiting_lock:
                    batch = self._waiting[:self._max_group]
                    self._waiting = self._waiting[self._max_group:]
                for other in batch:
                    other.taken = True
                after = []
                try:
                    after = self._process(batch) or []
                except BaseException as exc:
                    for other in batch:
                        if other.error is None and other.result is None:
                            other.error = exc
                    after = []
                self._pending += 1
                self._jobs.put((batch, after))
        item.event.wait()
        if item.error is not None:
            raise item.error
        return item.result
