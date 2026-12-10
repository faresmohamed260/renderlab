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
"""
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
    __slots__ = ("request", "result", "error", "done")

    def __init__(self, request):
        self.request, self.result, self.error, self.done = request, None, None, False


def run_group(group, items, handle, prepare=None):
    """Process items as one commit group. handle(request) -> result. Sets result/error on each item."""
    try:
        if prepare is not None:
            prepare()
        group.begin()
    except BaseException as exc:
        group.abort()
        for item in items:
            item.error = exc
        return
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
        return
    for item, fn in after:
        if item.error is not None:
            continue  # a failed item publishes nothing
        try:
            fn()
        except Exception as exc:
            item.error = exc


class GroupWriter:
    """One lock for all writer work. Grouped requests: whoever holds the lock takes every waiting one."""

    def __init__(self, process, max_group=16):
        self._lock = threading.Lock()
        self._waiting_lock = threading.Lock()
        self._waiting = []
        self._process = process
        self._max_group = max_group

    @contextmanager
    def exclusive(self):
        with self._lock:
            yield

    def submit(self, request):
        item = Item(request)
        with self._waiting_lock:
            self._waiting.append(item)
        while True:
            with self._lock:
                if not item.done:
                    with self._waiting_lock:
                        batch = self._waiting[:self._max_group]
                        self._waiting = self._waiting[self._max_group:]
                    if batch:
                        try:
                            self._process(batch)
                        except BaseException as exc:
                            for other in batch:
                                if other.error is None and other.result is None:
                                    other.error = exc
                        for other in batch:
                            other.done = True
            if item.done:
                break
        if item.error is not None:
            raise item.error
        return item.result
