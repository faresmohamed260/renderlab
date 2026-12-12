"""P4 parallel renders, M1: durable render queue and dispatcher (offline; not wired to users yet).

Design: docs/architecture/P4-PARALLEL-RENDERS.md (owner accepted 2026-12-10, O1-O3).

- The queue (tables below) is the single source of truth. Inputs are NOT stored here: a task holds
  an opaque `input_ref` to staged inputs in private object storage (claim-check pattern).
- One dispatcher at a time (callers run it from a max-1 function and, on Postgres, under an
  advisory lock). It fills free slots only: per pool `max_gpus x renders_per_gpu`, and never more
  GPUs in total than the budget N. Order is fair across owners (fewest running first, then oldest);
  it decides who goes next and limits nobody (owner rule: no quotas).
- Commit before submit: a task is committed as `dispatching` before the render call starts.
  Any failure after that point makes the task `uncertain`; it is NEVER started again automatically.
  Owner decision O3: a task returns to `queued` only when it is certain nothing started
  (`NotStarted`, raised before any external call).
- Workers never touch this database.

SQL uses `?` placeholders (sqlite in tests; postgres_jobs._Connection translates to `%s`).
"""
import math
import re
import time
import uuid
from contextlib import contextmanager

PHASES = ("queued", "dispatching", "submitted", "rendered", "settled", "uncertain", "canceled")
ACTIVE = ("dispatching", "submitted")          # occupying a GPU slot
OUTCOMES = ("succeeded", "failed", "canceled", "interrupted")
POOL_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
GPU_TYPES = {"T4", "L4", "A10G", "L40S", "A100-40GB", "A100-80GB", "H100", "H200", "B200"}
STALE_DISPATCH_SECONDS = 120    # a `dispatching` row older than this belonged to a dead dispatcher
UNCERTAIN_HOLDS_SLOT_SECONDS = 3600  # an uncertain render may still be running; hold its slot this long
# Direct path (owner direction 2026-12-11): the submit function claims the task and starts its GPU itself,
# then records the result itself. The dispatcher leaves such a task alone for this long, then (submit
# function lost) records it from R2 evidence like any other. It never starts a direct task again.
DIRECT_PREFIX = "direct:"
# FMEA F5/F24: a direct task is owned by the writer process that started it (owner_boot = that process's boot
# ID). The dispatcher records a direct task at once when its owner is gone (writer restarted) or gave it up
# (release_direct). DIRECT_OWNED_SECONDS is only the last-resort backstop for a live owner that never finishes.
DIRECT_OWNED_SECONDS = 2700  # > GPU wait for the request (300 s) + render limit (1800 s)
# Lifecycle stage of a task as observed (FMEA lifecycle tracking): claimed -> gpu_accepted -> rendering ->
# recorded. Each comes from evidence (queue claim, the GPU's accepted.json/started.json, the recorder).
STAGES = ("claimed", "gpu_accepted", "rendering", "recorded")

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS render_pools (
        id TEXT PRIMARY KEY, gpu TEXT NOT NULL, max_gpus INTEGER NOT NULL CHECK (max_gpus >= 0),
        renders_per_gpu INTEGER NOT NULL CHECK (renders_per_gpu BETWEEN 1 AND 8),
        keep_warm_seconds INTEGER NOT NULL CHECK (keep_warm_seconds BETWEEN 0 AND 3600),
        render_limit_seconds INTEGER NOT NULL DEFAULT 60 CHECK (render_limit_seconds BETWEEN 30 AND 1800),
        start_limit_seconds INTEGER CHECK (start_limit_seconds BETWEEN 10 AND 1800))""",
    """CREATE TABLE IF NOT EXISTS render_budget (
        id INTEGER PRIMARY KEY CHECK (id = 1), max_gpus INTEGER NOT NULL CHECK (max_gpus >= 0))""",
    """CREATE TABLE IF NOT EXISTS render_tasks (
        id TEXT PRIMARY KEY, job_id TEXT NOT NULL UNIQUE, owner TEXT NOT NULL,
        action_key TEXT NOT NULL DEFAULT '',
        pool TEXT NOT NULL REFERENCES render_pools(id), input_ref TEXT NOT NULL,
        phase TEXT NOT NULL, call_id TEXT, outcome TEXT, manifest TEXT,
        created REAL NOT NULL, dispatched REAL, finished REAL,
        gpu_group TEXT, progress_step INTEGER, progress_total INTEGER,
        owner_boot TEXT, stage TEXT, stage_at REAL, error TEXT)""",
)


TASK_ID = re.compile(r"[0-9a-f]{32}")
RECORD_OUTCOMES = ("succeeded", "failed", "interrupted", "lost")  # lost: the recorder decides from R2 evidence


class CallPending(Exception):
    """poll(call_id) raises this while the render call is still running."""


class NotStarted(Exception):
    """Raised by a spawner ONLY before any external call was made: safe to queue again (O3)."""


class QueueError(ValueError):
    pass


class RenderQueue:
    def __init__(self, transaction, *, clock=time.time):
        """`transaction` is a context manager factory yielding a connection with execute(sql, params)."""
        self.transaction = transaction
        self.clock = clock

    def create_schema(self):
        with self.transaction() as db:
            for statement in SCHEMA:
                db.execute(statement)

    # ---- settings (owner-changeable without a deploy) ---------------------------------------
    def set_budget(self, max_gpus):
        if not isinstance(max_gpus, int) or isinstance(max_gpus, bool) or not 0 <= max_gpus <= 1000:
            raise QueueError("Invalid GPU budget")
        with self.transaction() as db:
            db.execute("DELETE FROM render_budget WHERE id=1")
            db.execute("INSERT INTO render_budget(id,max_gpus) VALUES(1,?)", (max_gpus,))

    def set_pool(self, pool, *, gpu, max_gpus, renders_per_gpu, keep_warm_seconds, render_limit_seconds=60,
                 start_limit_seconds=None):
        """render_limit_seconds: how long one image may render (about 2.5x its slowest measured time); then it fails.
        start_limit_seconds: how long a direct render waits for a GPU to accept it (FMEA F14/F15); None = off
        until measured (live GPU qualification plan)."""
        if start_limit_seconds is not None and (not isinstance(start_limit_seconds, int)
                                                or isinstance(start_limit_seconds, bool)
                                                or not 10 <= start_limit_seconds <= 1800):
            raise QueueError("Invalid pool setting")
        if not isinstance(pool, str) or not POOL_ID.fullmatch(pool) or gpu not in GPU_TYPES:
            raise QueueError("Invalid pool")
        for value, low, high in ((max_gpus, 0, 1000), (renders_per_gpu, 1, 8), (keep_warm_seconds, 0, 3600),
                                 (render_limit_seconds, 30, 1800)):
            if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
                raise QueueError("Invalid pool setting")
        with self.transaction() as db:
            if db.execute("SELECT id FROM render_pools WHERE id=?", (pool,)).fetchone():
                db.execute("""UPDATE render_pools SET gpu=?,max_gpus=?,renders_per_gpu=?,keep_warm_seconds=?,
                    render_limit_seconds=?,start_limit_seconds=? WHERE id=?""",
                           (gpu, max_gpus, renders_per_gpu, keep_warm_seconds, render_limit_seconds,
                            start_limit_seconds, pool))
            else:
                db.execute("""INSERT INTO render_pools(id,gpu,max_gpus,renders_per_gpu,keep_warm_seconds,
                    render_limit_seconds,start_limit_seconds) VALUES(?,?,?,?,?,?,?)""",
                           (pool, gpu, max_gpus, renders_per_gpu, keep_warm_seconds, render_limit_seconds,
                            start_limit_seconds))

    def has_pool(self, pool):
        """Does this model have a render pool with at least one GPU allowed? (else: existing path)"""
        with self.transaction() as db:
            row = db.execute("SELECT max_gpus FROM render_pools WHERE id=?", (pool,)).fetchone()
        return bool(row) and row["max_gpus"] > 0

    def pool(self, pool):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM render_pools WHERE id=?", (pool,)).fetchone()
        return dict(row) if row else None

    def gpu_activity(self):
        """FMEA X6: what may legitimately hold a GPU container right now. `open` = tasks not settled or
        canceled (each may still need its GPU); `last` = the latest time anything happened to any task (this
        host's clock); `keep_warm`/`start` = the longest pool idle window and start limit."""
        with self.transaction() as db:
            row = db.execute("""SELECT SUM(CASE WHEN phase NOT IN ('settled','canceled') THEN 1 ELSE 0 END) AS open,
                MAX(created) AS c, MAX(dispatched) AS d, MAX(finished) AS f, MAX(stage_at) AS s
                FROM render_tasks""").fetchone()
            pools = db.execute("""SELECT MAX(keep_warm_seconds) AS warm, MAX(start_limit_seconds) AS start
                FROM render_pools""").fetchone()
        times = [row[k] for k in ("c", "d", "f", "s") if row[k] is not None]
        return {"open": int(row["open"] or 0), "last": max(times) if times else None,
                "keep_warm": int(pools["warm"] or 0), "start": pools["start"]}

    def busy(self):
        """Any task the dispatcher still has to start, watch or record?"""
        with self.transaction() as db:
            row = db.execute("""SELECT count(*) AS n FROM render_tasks
                WHERE phase IN ('queued','dispatching','submitted','rendered')""").fetchone()
        return int(row["n"]) > 0

    # ---- producer ---------------------------------------------------------------------------
    def enqueue(self, *, job_id, owner, pool, input_ref, task_id=None, action_key=""):
        """Idempotent per job: the same job never gets a second task.

        task_id: the caller's ID when inputs were staged under it first (M4: v1/staged/<task>)."""
        if not all(isinstance(v, str) and v and len(v) <= 256 for v in (job_id, owner, pool, input_ref)):
            raise QueueError("Invalid task")
        if task_id is not None and (not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id)):
            raise QueueError("Invalid task ID")
        if not isinstance(action_key, str) or len(action_key) > 200:
            raise QueueError("Invalid action key")
        with self.transaction() as db:
            old = db.execute("SELECT * FROM render_tasks WHERE job_id=?", (job_id,)).fetchone()
            if old:
                if (old["owner"] != owner or old["pool"] != pool or old["input_ref"] != input_ref
                        or (task_id is not None and old["id"] != task_id) or old["action_key"] != action_key):
                    raise QueueError("Job already queued with different identity")
                return old["id"]
            if not db.execute("SELECT id FROM render_pools WHERE id=?", (pool,)).fetchone():
                raise QueueError("Unknown pool")
            tid = task_id or uuid.uuid4().hex
            db.execute("""INSERT INTO render_tasks(id,job_id,owner,action_key,pool,input_ref,phase,created)
                VALUES(?,?,?,?,?,?,'queued',?)""", (tid, job_id, owner, action_key, pool, input_ref, self.clock()))
            return tid

    # ---- direct path ------------------------------------------------------------------------
    def admit_direct(self, *, task_id, job_id, owner, action_key, pool, input_ref, group=None, owner_boot="-"):
        """Claim a free GPU slot for one task, committed before its GPU call starts (commit before submit).

        Returns "direct" (row inserted as `dispatching`), "exists" (this action already has a task: never
        start it again) or "queue" (pool busy or others waiting: nothing inserted, use the queue).
        Same capacity and budget rules as plan(); never jumps ahead of tasks already waiting.
        group: tasks of one batch rendered one after another on the same GPU. Once the group holds a slot,
        later tasks of it join that slot (no new GPU, so no capacity check and nothing to jump ahead of)."""
        if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
            raise QueueError("Invalid task ID")
        if not all(isinstance(v, str) and v and len(v) <= 256 for v in (job_id, owner, pool, input_ref)) \
                or not isinstance(action_key, str) or not 0 < len(action_key) <= 200 \
                or (group is not None and not (isinstance(group, str) and 0 < len(group) <= 200)):
            raise QueueError("Invalid task")
        now = self.clock()
        with self.transaction() as db:
            if db.execute("SELECT id FROM render_tasks WHERE job_id=? OR id=? OR (owner=? AND action_key=?)",
                          (job_id, task_id, owner, action_key)).fetchone():
                return "exists"
            pools = {p["id"]: p for p in db.execute("SELECT * FROM render_pools").fetchall()}
            joined = group is not None and any(r["gpu_group"] == group and r["pool"] == pool
                                               for r in self._occupying(db, now))
            if joined:
                db.execute("""INSERT INTO render_tasks(id,job_id,owner,action_key,pool,input_ref,phase,created,dispatched,
                    gpu_group,owner_boot,stage,stage_at) VALUES(?,?,?,?,?,?,'dispatching',?,?,?,?,'claimed',?)""",
                           (task_id, job_id, owner, action_key, pool, DIRECT_PREFIX + input_ref, now, now, group,
                            owner_boot, now))
                return "direct"
            if pool not in pools or db.execute("SELECT id FROM render_tasks WHERE pool=? AND phase='queued' LIMIT 1",
                                               (pool,)).fetchone():
                return "queue"
            budget_row = db.execute("SELECT max_gpus FROM render_budget WHERE id=1").fetchone()
            budget = budget_row["max_gpus"] if budget_row else 0
            running = {pid: 0 for pid in pools}
            for row in self._occupying(db, now):
                running[row["pool"]] = running.get(row["pool"], 0) + 1
            running[pool] += 1
            if running[pool] > pools[pool]["max_gpus"] * pools[pool]["renders_per_gpu"]:
                return "queue"
            if sum(math.ceil(n / pools[pid]["renders_per_gpu"]) for pid, n in running.items() if n and pid in pools) > budget:
                return "queue"
            db.execute("""INSERT INTO render_tasks(id,job_id,owner,action_key,pool,input_ref,phase,created,dispatched,
                gpu_group,owner_boot,stage,stage_at) VALUES(?,?,?,?,?,?,'dispatching',?,?,?,?,'claimed',?)""",
                       (task_id, job_id, owner, action_key, pool, DIRECT_PREFIX + input_ref, now, now, group,
                        owner_boot, now))
        return "direct"

    def release_direct(self, task_id):
        """FMEA F24: the owner gives a direct task up (it could not record it): the dispatcher records it on
        its next pass instead of after DIRECT_OWNED_SECONDS. Idempotent."""
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET owner_boot=NULL WHERE id=? AND owner_boot IS NOT NULL
                AND phase IN ('dispatching','submitted','rendered')""", (task_id,))
            return cur.rowcount == 1

    def close_unstarted(self, task_id):
        """A task that provably never rendered (request unpublished, GPU call stopped, or still queued):
        settle it as interrupted so its slot is free and the dispatcher never starts it."""
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET phase='settled', outcome='interrupted', finished=?
                WHERE id=? AND phase IN ('queued','dispatching','submitted')""", (self.clock(), task_id))
            return cur.rowcount == 1

    def orphaned_direct(self, boot):
        """FMEA F5: direct tasks whose owning writer process is gone (another boot ID), still unrecorded."""
        with self.transaction() as db:
            rows = db.execute("""SELECT * FROM render_tasks WHERE input_ref LIKE ? AND owner_boot IS NOT NULL
                AND owner_boot<>? AND phase IN ('dispatching','submitted','rendered')""",
                              (DIRECT_PREFIX + "%", boot)).fetchall()
        return [dict(r) for r in rows]

    def set_stage(self, task_id, stage):
        """Record an observed lifecycle stage (forward only; never after the task is settled)."""
        if stage not in STAGES:
            raise QueueError("Invalid stage")
        rank = STAGES.index(stage)
        lower = [s for s in STAGES[:rank]]
        with self.transaction() as db:
            cur = db.execute(f"""UPDATE render_tasks SET stage=?, stage_at=? WHERE id=?
                AND (stage IS NULL OR stage IN ({",".join("?" * len(lower)) or "''"}))""",
                             (stage, self.clock(), task_id, *lower))
            return cur.rowcount == 1

    def set_error(self, task_id, note_json):
        """Diagnostic failure note for the owner (code + stage; never user text)."""
        if not isinstance(note_json, str) or len(note_json) > 500:
            raise QueueError("Invalid error note")
        with self.transaction() as db:
            db.execute("UPDATE render_tasks SET error=? WHERE id=?", (note_json, task_id))

    def set_progress(self, task_id, step, total):
        """Latest sampling step shown to the user (step previews). Only while the task renders."""
        if type(step) is not int or type(total) is not int or not 0 < step <= total <= 1000:
            raise QueueError("Invalid progress")
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET progress_step=?, progress_total=?
                WHERE id=? AND phase='submitted' AND COALESCE(progress_step, 0) <= ?""", (step, total, task_id, step))
            return cur.rowcount == 1

    def direct_started(self, task_id, call_id):
        if not isinstance(call_id, str) or not call_id or len(call_id) > 256:
            raise QueueError("Invalid call ID")
        with self.transaction() as db:
            cur = db.execute("UPDATE render_tasks SET phase='submitted', call_id=? WHERE id=? AND phase='dispatching'",
                             (call_id, task_id))
            return cur.rowcount == 1

    def direct_to_queue(self, task_id, input_ref):
        """The direct GPU call could not be confirmed and its request was never published (so no GPU can
        render it yet): hand the task to the dispatcher instead. Its request is published later anyway."""
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET phase='queued', input_ref=?, call_id=NULL, dispatched=NULL
                WHERE id=? AND phase IN ('dispatching','submitted')""", (input_ref, task_id))
            return cur.rowcount == 1

    # ---- dispatcher -------------------------------------------------------------------------
    def _occupying(self, db, now):
        """Renders that may be using a GPU slot right now: active tasks, plus recent uncertain ones. Tasks of
        one batch on one GPU (same gpu_group) render one after another, so they hold one slot together."""
        rows = db.execute(f"""SELECT id, owner, pool, gpu_group FROM render_tasks
            WHERE phase IN ({",".join("?" * len(ACTIVE))})
               OR (phase='uncertain' AND COALESCE(dispatched, created) > ?)""",
                          (*ACTIVE, now - UNCERTAIN_HOLDS_SLOT_SECONDS)).fetchall()
        seen, slots = set(), []
        for row in rows:
            group = row["gpu_group"] or row["id"]
            if group not in seen:
                seen.add(group)
                slots.append(row)
        return slots

    def plan(self, db, now):
        """Choose queued tasks to start now. Pure decision inside one transaction."""
        budget_row = db.execute("SELECT max_gpus FROM render_budget WHERE id=1").fetchone()
        budget = budget_row["max_gpus"] if budget_row else 0
        pools = {p["id"]: p for p in db.execute("SELECT * FROM render_pools").fetchall()}
        running = {pid: 0 for pid in pools}
        per_owner = {}
        for row in self._occupying(db, now):
            running[row["pool"]] = running.get(row["pool"], 0) + 1
            per_owner[row["owner"]] = per_owner.get(row["owner"], 0) + 1

        def gpus(pool_id, renders):
            return math.ceil(renders / pools[pool_id]["renders_per_gpu"]) if renders else 0

        queued = db.execute("SELECT id, owner, pool, created FROM render_tasks WHERE phase='queued' "
                            "ORDER BY created, id").fetchall()
        chosen = []
        waiting = [t for t in queued if t["pool"] in pools]
        while waiting:
            # Fair order: owner with the fewest renders in progress first, then the oldest task.
            waiting.sort(key=lambda t: (per_owner.get(t["owner"], 0), t["created"], t["id"]))
            picked = None
            for task in waiting:
                pool = pools[task["pool"]]
                after = running[task["pool"]] + 1
                if after > pool["max_gpus"] * pool["renders_per_gpu"]:
                    continue
                used = sum(gpus(pid, n) for pid, n in running.items()) - gpus(task["pool"], running[task["pool"]])
                if used + gpus(task["pool"], after) > budget:
                    continue
                picked = task
                break
            if picked is None:
                break
            waiting.remove(picked)
            running[picked["pool"]] += 1
            per_owner[picked["owner"]] = per_owner.get(picked["owner"], 0) + 1
            chosen.append(picked["id"])
        return chosen

    def dispatch(self, spawn):
        """One dispatcher pass. `spawn(task_row) -> call_id` starts the render on the task's pool.

        Returns {"started": [...], "requeued": [...], "uncertain": [...]}."""
        now = self.clock()
        with self.transaction() as db:
            # A dead dispatcher may have committed intent without recording a call: never re-run it.
            db.execute("UPDATE render_tasks SET phase='uncertain' WHERE phase='dispatching' AND dispatched < ?",
                       (now - STALE_DISPATCH_SECONDS,))
            chosen = self.plan(db, now)
            for tid in chosen:
                db.execute("UPDATE render_tasks SET phase='dispatching', dispatched=? WHERE id=? AND phase='queued'",
                           (now, tid))
            rows = [db.execute("SELECT * FROM render_tasks WHERE id=?", (tid,)).fetchone() for tid in chosen]
        report = {"started": [], "requeued": [], "uncertain": []}
        for row in rows:  # intent is committed; now the external call
            try:
                call_id = spawn(row)
                if not isinstance(call_id, str) or not call_id or len(call_id) > 256:
                    raise ValueError("Invalid call ID")
            except NotStarted:
                with self.transaction() as db:
                    db.execute("UPDATE render_tasks SET phase='queued', dispatched=NULL "
                               "WHERE id=? AND phase='dispatching'", (row["id"],))
                report["requeued"].append(row["id"])
                continue
            except Exception:
                with self.transaction() as db:
                    db.execute("UPDATE render_tasks SET phase='uncertain' WHERE id=? AND phase='dispatching'",
                               (row["id"],))
                report["uncertain"].append(row["id"])
                continue
            with self.transaction() as db:
                db.execute("UPDATE render_tasks SET phase='submitted', call_id=? WHERE id=? AND phase='dispatching'",
                           (call_id, row["id"]))
            report["started"].append(row["id"])
        return report

    # ---- results ----------------------------------------------------------------------------
    def collect(self, poll, record, boot=None, cause=None):
        """Read finished render calls and record them in history (M4). One pass; safe to repeat.

        poll(call_id) -> the call's return value, raises CallPending while it runs, or raises
        anything else when the call failed (worker lost). record(row, outcome) -> the outcome the
        history writer settled ("succeeded" / "failed" / "interrupted"); it is idempotent and never
        starts a render. A task is settled only after its run is recorded, so a writer failure just
        means "try again next pass". Uncertain tasks are recorded once their slot hold has passed:
        by then a render that did start has finished (worker timeout < hold), so R2 evidence decides.
        boot: this writer process's boot ID; a direct task is left to its submit function only while that
        function's process (owner_boot) is this one. cause(exc) -> failure code of a failed render call (or
        None); passed to record as row["cause"].
        """
        now = self.clock()
        with self.transaction() as db:
            rows = db.execute("""SELECT * FROM render_tasks WHERE phase IN ('submitted','rendered')
                OR (phase='uncertain' AND COALESCE(dispatched, created) <= ?) ORDER BY created, id""",
                              (now - UNCERTAIN_HOLDS_SLOT_SECONDS,)).fetchall()
        report = {"recorded": [], "pending": [], "deferred": []}
        for row in rows:
            row = dict(row)
            owned = row.get("owner_boot") is not None and (boot is None or row.get("owner_boot") == boot)
            if (str(row["input_ref"]).startswith(DIRECT_PREFIX) and row["phase"] in ("submitted", "rendered")
                    and owned and (row["dispatched"] or row["created"]) > now - DIRECT_OWNED_SECONDS):
                report["pending"].append(row["id"])  # its submit function (alive) records it
                continue
            outcome = "lost"
            if row["phase"] == "rendered":
                outcome = "succeeded"
            elif row["phase"] == "submitted":
                try:
                    result = poll(row["call_id"])
                except CallPending:
                    report["pending"].append(row["id"])
                    continue
                except Exception as exc:
                    outcome = "lost"
                    row["cause"] = cause(exc) if cause is not None else None
                else:
                    status = result.get("status") if isinstance(result, dict) else None
                    outcome = status if status in ("succeeded", "failed", "interrupted") else "lost"
                    if outcome == "succeeded":
                        import json
                        self.mark_rendered(row["id"], json.dumps(result, separators=(",", ":")))
            try:
                final = record(row, outcome)
                if final not in ("succeeded", "failed", "interrupted"):
                    raise ValueError("Unexpected recorded outcome")
            except Exception:
                report["deferred"].append(row["id"])
                continue
            self.settle(row["id"], final)
            report["recorded"].append(row["id"])
        return report

    def task_phase(self, task_id):
        with self.transaction() as db:
            row = db.execute("SELECT phase FROM render_tasks WHERE id=?", (task_id,)).fetchone()
        return row["phase"] if row else None

    def task_state(self, owner, action_key):
        """Phase and outcome of the task for one app action (the waiter's poll), or None."""
        with self.transaction() as db:
            row = db.execute("SELECT id, phase, outcome, call_id, stage, stage_at, error FROM render_tasks WHERE owner=? AND action_key=?",
                             (owner, action_key)).fetchone()
        return dict(row) if row else None

    # ---- recorder side ----------------------------------------------------------------------
    def mark_rendered(self, task_id, manifest_json):
        with self.transaction() as db:
            cur = db.execute("UPDATE render_tasks SET phase='rendered', manifest=? WHERE id=? AND phase='submitted'",
                             (manifest_json, task_id))
            return cur.rowcount == 1

    def settle(self, task_id, outcome):
        if outcome not in OUTCOMES:
            raise QueueError("Invalid outcome")
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET phase='settled', outcome=?, finished=?
                WHERE id=? AND phase IN ('submitted','rendered','uncertain')""", (outcome, self.clock(), task_id))
            return cur.rowcount == 1

    def cancel_queued(self, task_id, owner):
        """Only a task that never left the queue can be canceled here; running ones go through the call."""
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET phase='canceled', outcome='canceled', finished=?
                WHERE id=? AND owner=? AND phase='queued'""", (self.clock(), task_id, owner))
            return cur.rowcount == 1

    # ---- status -----------------------------------------------------------------------------
    def position(self, task_id):
        """Tasks ahead in the same pool (queued earlier) and renders running there; counts only."""
        with self.transaction() as db:
            task = db.execute("SELECT pool, created, phase FROM render_tasks WHERE id=?", (task_id,)).fetchone()
            if task is None or task["phase"] != "queued":
                return None
            ahead = db.execute("""SELECT count(*) AS n FROM render_tasks WHERE pool=? AND phase='queued'
                AND (created < ? OR (created = ? AND id < ?))""",
                               (task["pool"], task["created"], task["created"], task_id)).fetchone()["n"]
            running = db.execute(f"""SELECT count(*) AS n FROM render_tasks WHERE pool=?
                AND phase IN ({",".join("?" * len(ACTIVE))})""", (task["pool"], *ACTIVE)).fetchone()["n"]
        return {"ahead": int(ahead), "running": int(running)}


@contextmanager
def sqlite_transaction(path):
    """Test/offline helper with the same semantics as the Postgres adapter."""
    import sqlite3
    db = sqlite3.connect(str(path), timeout=5, isolation_level=None)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.close()
