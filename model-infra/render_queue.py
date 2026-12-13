"""Durable render task records (single-path design, docs/architecture/SINGLE-PATH-RENDER-DESIGN.md).

- One row per image (task), the single source of truth for its lifecycle. Inputs are NOT stored here: a task
  holds an opaque `input_ref` to staged inputs in private object storage (claim-check pattern).
- Commit before submit: the submit function inserts the row (`dispatching`) BEFORE it starts the GPU call,
  then marks it `submitted` with the call ID. A task is never started twice and never re-run.
- GPU scheduling is Modal's (owner decisions 2026-12-12): no budget across pools, no fair order, no waiting
  list here. Each pool's `max_gpus` is passed to Modal as the pool's max_containers.
- The reconciler (history_app.render_reconcile) records tasks whose submit function is gone, from the call
  result and R2 evidence. It never starts a GPU.
- Workers never touch this database.

SQL uses `?` placeholders (sqlite in tests; postgres_jobs._Connection translates to `%s`).
"""
import json
import re
import time
import uuid
from contextlib import contextmanager

PHASES = ("dispatching", "submitted", "rendered", "settled")
# N1 fix (2026-12-13): Modal's hard limit for one GPU call (render_pool_app: timeout=RENDER_TIMEOUT + 300). A GPU that
# accepted a task longer ago than this cannot still hold it, so that task no longer makes its pool "full".
# test_fault_injection checks it equals the render app's own value.
GPU_CALL_LIMIT_SECONDS = 2100
OUTCOMES = ("succeeded", "failed", "interrupted", "canceled")
# PP2 (owner 2026-12-13): first time each lifecycle event was observed, per task, in render_tasks.timeline (JSON,
# epoch seconds from the queue clock). Written inside the transaction that records the event itself (no extra
# database trip), never overwritten. The source of measured ETAs (PP3) and delay notices (PP5).
TIMELINE_EVENTS = ("spawned", "prompt_done", "published", "pool_wait", "gpu_accepted", "rendering",
                   "first_preview", "image_ready", "recorded")
POOL_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,62}")
GPU_TYPES = {"T4", "L4", "A10G", "L40S", "A100-40GB", "A100-80GB", "H100", "H200", "B200"}
# The submit function claims the task, starts its GPU and records the result itself.
# FMEA F5/F24: a task is owned by the writer process that started it (owner_boot = that process's boot ID). The
# reconciler records a task at once when its owner is gone (writer restarted) or gave it up (release_direct).
# DIRECT_OWNED_SECONDS is only the last-resort backstop for a live owner that never finishes.
# FMEA (reconciler retry loop, 2026-12-12): a recording that fails is asked again after 30 s, doubling to at most
# 15 min (the F27 stuck-task alert fires at 15 min, so the owner hears before the cap is reached). It never
# gives up while the cause is unknown: an outcome nobody can confirm is never guessed.
RECORD_BACKOFF_FIRST = 30
RECORD_BACKOFF_MAX = 900
# FMEA X6 crash-loop containment (2026-12-12). A GPU that does not accept its task within the pool's start limit
# (2x the slowest measured start) is a failed start. BREAKER_FAILURES in a row with no successful start pause the
# pool for BREAKER_PAUSE_SECONDS: new renders of that pool fail at once with gpu_unavailable instead of each
# booting a GPU that crash-loops until the start limit. Basis: 0 failed starts in 11 normal cold/warm starts
# (G1), so two in a row means the pool is broken, not slow; a pause of 10 min allows at most one trial start
# (<= one start limit of GPU time, ~$0.05) per 10 min while it stays broken. Each pause emails the owner.
BREAKER_FAILURES = 2
BREAKER_PAUSE_SECONDS = 600
# Half-open: after the pause exactly ONE render may start (the trial). Taking the trial sets paused_until to a
# lease (start limit + the request wait + one reconciler minute: the longest until its start is judged), so no
# second GPU starts meanwhile. Trial accepted -> start_ok closes the breaker; trial failed -> paused again; trial
# never judged (writer died) -> the lease ends and the next render is the trial.
BREAKER_TRIAL_EXTRA_SECONDS = 300 + 60
DIRECT_OWNED_SECONDS = 2700  # > GPU wait for the request (300 s) + render limit (1800 s)
# Lifecycle stage of a task as observed (FMEA lifecycle tracking): claimed -> gpu_accepted -> rendering ->
# recorded. Each comes from evidence (queue claim, the GPU's accepted.json/started.json, the recorder).
STAGES = ("claimed", "gpu_accepted", "rendering", "recorded")

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS render_pools (
        id TEXT PRIMARY KEY, gpu TEXT NOT NULL, max_gpus INTEGER NOT NULL CHECK (max_gpus >= 0),
        keep_warm_seconds INTEGER NOT NULL CHECK (keep_warm_seconds BETWEEN 0 AND 3600),
        render_limit_seconds INTEGER NOT NULL DEFAULT 60 CHECK (render_limit_seconds BETWEEN 30 AND 1800),
        start_limit_seconds INTEGER CHECK (start_limit_seconds BETWEEN 10 AND 1800),
        start_failures INTEGER NOT NULL DEFAULT 0, paused_until REAL)""",
    """CREATE TABLE IF NOT EXISTS render_tasks (
        id TEXT PRIMARY KEY, job_id TEXT NOT NULL UNIQUE, owner TEXT NOT NULL,
        action_key TEXT NOT NULL DEFAULT '',
        pool TEXT NOT NULL REFERENCES render_pools(id), input_ref TEXT NOT NULL,
        phase TEXT NOT NULL, call_id TEXT, outcome TEXT, manifest TEXT,
        created REAL NOT NULL, dispatched REAL, finished REAL,
        gpu_group TEXT, progress_step INTEGER, progress_total INTEGER,
        owner_boot TEXT, stage TEXT, stage_at REAL, error TEXT,
        record_attempts INTEGER NOT NULL DEFAULT 0, record_after REAL, record_note TEXT, timeline TEXT)""",
    # D1 (owner 2026-12-13): the user's cancel decision, saved in the render queue (Supabase Postgres) BEFORE the
    # GPU's R2 stop marker. A row may exist before its task row (a cancel in the first moment). delivered: when the
    # R2 marker was written (the GPU's only signal); superseded: a system stop had already decided the outcome.
    """CREATE TABLE IF NOT EXISTS render_cancels (
        task_id TEXT PRIMARY KEY, owner TEXT NOT NULL, requested REAL NOT NULL, delivered REAL,
        superseded INTEGER NOT NULL DEFAULT 0)""",
)


TASK_ID = re.compile(r"[0-9a-f]{32}")
RECORD_OUTCOMES = ("succeeded", "failed", "interrupted", "lost")  # lost: the recorder decides from R2 evidence


class CallPending(Exception):
    """poll(call_id) raises this while the render call is still running."""


class QueueError(ValueError):
    pass


class RenderQueue:
    def __init__(self, transaction, *, clock=time.time, publish=None):
        """`transaction` is a context manager factory yielding a connection with execute(sql, params).
        publish: PP6 live progress (progress_events.RealtimeSend), called inside the state write's own transaction;
        None = no live messages (tests, tools)."""
        self.transaction = transaction
        self.clock = clock
        self.publish = publish

    def _waiting(self, db, task_id):
        """(pool full, earlier calls still waiting) for a task no GPU has taken yet; None otherwise."""
        me = db.execute("""SELECT pool, created, phase, stage, COALESCE(gpu_group, id) AS g FROM render_tasks
            WHERE id=?""", (task_id,)).fetchone()
        if me is None or me["phase"] not in ("dispatching", "submitted") or me["stage"] != "claimed":
            return None
        p = db.execute("SELECT max_gpus FROM render_pools WHERE id=?", (me["pool"],)).fetchone()
        busy = db.execute("""SELECT count(DISTINCT COALESCE(gpu_group, id)) AS n FROM render_tasks
            WHERE pool=? AND phase='submitted' AND stage IN ('gpu_accepted','rendering') AND stage_at > ?""",
                          (me["pool"], self.clock() - GPU_CALL_LIMIT_SECONDS)).fetchone()
        ahead = db.execute("""SELECT count(DISTINCT COALESCE(t.gpu_group, t.id)) AS n FROM render_tasks t
            WHERE t.pool=? AND t.created<? AND COALESCE(t.gpu_group, t.id)<>? AND t.phase='submitted'
            AND t.stage='claimed' AND t.created>?
            AND NOT EXISTS (SELECT 1 FROM render_cancels c WHERE c.task_id=t.id AND c.superseded=0)""",
                           (me["pool"], me["created"], me["g"], self.clock() - GPU_CALL_LIMIT_SECONDS)).fetchone()
        return (p is not None and int(busy["n"]) >= p["max_gpus"], int(ahead["n"]))

    def _publish(self, db, task_id):
        """PP6: send this image's new live state in the SAME transaction as the state write, so a message never
        describes a state that was rolled back. Isolated by a savepoint: a failed send is undone and logged, and
        the state write commits as usual (live messages are hints; GET /v1/jobs stays authoritative)."""
        if self.publish is None:
            return False
        from progress_events import payload
        db.execute("SAVEPOINT progress_event")
        try:
            row = db.execute("SELECT * FROM render_tasks WHERE id=?", (task_id,)).fetchone()
            sent = False
            if row is not None:
                row = dict(row)
                wait = self._waiting(db, task_id)
                canceled = db.execute("SELECT 1 AS x FROM render_cancels WHERE task_id=? AND superseded=0",
                                      (task_id,)).fetchone() is not None
                sent = self.publish(db, row["owner"], payload(row, canceled=canceled, at=self.clock(),
                                                              pool_full=wait[0] if wait else None,
                                                              ahead=wait[1] if wait else None))
            db.execute("RELEASE SAVEPOINT progress_event")
            return bool(sent)
        except Exception as exc:
            db.execute("ROLLBACK TO SAVEPOINT progress_event")
            db.execute("RELEASE SAVEPOINT progress_event")
            print(json.dumps({"event": "progress_event_skipped", "task": task_id, "error": type(exc).__name__}),
                  flush=True)
            return False

    def refresh_waiting(self, task_id, last=None):
        """PP4: while no GPU has taken this task, the confirmed count of earlier waiting requests changes as other
        renders start, end or are canceled. Re-sends the live state only when (pool full, ahead) changed since
        `last`. Returns the current pair (None once a GPU took the task). The writer's first check (last=None)
        sends once even if nothing changed since the request was published: one possibly repeated message per
        waiting image, instead of a count that could stay stale if it changed in between."""
        with self.transaction() as db:
            now = self._waiting(db, task_id)
            if now is not None and now != last:
                self._publish(db, task_id)
            return now

    def _timeline_add(self, db, task_id, *events, at=None, times=None):
        """Add events not yet in the task's timeline (first observation wins). Inside the caller's transaction.
        times: {event: epoch} for events observed earlier than now."""
        times = dict(times or {})
        events = tuple(events) + tuple(e for e in times if e not in events)
        if any(e not in TIMELINE_EVENTS for e in events):
            raise QueueError("Invalid timeline event")
        row = db.execute("SELECT timeline FROM render_tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return False
        try:
            line = json.loads(row["timeline"]) if row["timeline"] else {}
        except ValueError:
            line = {}
        when = self.clock() if at is None else at
        new = {e: round(times.get(e) or when, 3) for e in events if e not in line}
        if new:
            db.execute("UPDATE render_tasks SET timeline=? WHERE id=?",
                       (json.dumps({**line, **new}, separators=(",", ":")), task_id))
        return bool(new)

    def waiting_calls(self, pool):
        """PP4 D': GPU calls of this pool that Modal holds but no GPU has taken (our durable evidence); compared
        with Modal's own backlog count to detect drift. Never used for a decision."""
        with self.transaction() as db:
            row = db.execute("""SELECT count(DISTINCT COALESCE(gpu_group, id)) AS n FROM render_tasks
                WHERE pool=? AND phase='submitted' AND stage='claimed' AND created>?""",
                             (pool, self.clock() - GPU_CALL_LIMIT_SECONDS)).fetchone()
        return int(row["n"])

    def mark(self, task_id, *events, at=None, times=None):
        """PP2: record lifecycle events that have no state change of their own (prompt written, request
        published, waited for a full pool). Best effort for the caller: a failure here never affects a render."""
        with self.transaction() as db:
            added = self._timeline_add(db, task_id, *events, at=at, times=times)
            if added and "published" in tuple(events) + tuple(times or ()):
                self._publish(db, task_id)  # preparing -> starting_gpu / waiting_for_gpu
            return added

    def timeline(self, task_id):
        with self.transaction() as db:
            row = db.execute("SELECT created, timeline FROM render_tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        try:
            line = json.loads(row["timeline"]) if row["timeline"] else {}
        except ValueError:
            line = {}
        return {"admitted": row["created"], **line}

    def overtaken_by(self, task_id):
        """PP4 option C: at the moment this task's GPU accepted it, how many calls of the same pool submitted
        EARLIER were still waiting (no GPU, not settled, not canceled). >0 means Modal served this one out of submit
        order (open item N3). A measurement only; it never changes any decision."""
        with self.transaction() as db:
            me = db.execute("SELECT pool, created, COALESCE(gpu_group, id) AS g FROM render_tasks WHERE id=?",
                            (task_id,)).fetchone()
            if me is None:
                return None
            row = db.execute("""SELECT count(DISTINCT COALESCE(t.gpu_group, t.id)) AS n FROM render_tasks t
                WHERE t.pool=? AND t.created<? AND COALESCE(t.gpu_group, t.id)<>? AND t.phase='submitted'
                AND t.stage='claimed' AND t.created>?
                AND NOT EXISTS (SELECT 1 FROM render_cancels c WHERE c.task_id=t.id AND c.superseded=0)""",
                             (me["pool"], me["created"], me["g"], self.clock() - GPU_CALL_LIMIT_SECONDS)).fetchone()
        return int(row["n"])

    def create_schema(self):
        with self.transaction() as db:
            for statement in SCHEMA:
                db.execute(statement)

    # ---- settings (owner-changeable without a deploy) ---------------------------------------
    def set_pool(self, pool, *, gpu, max_gpus, keep_warm_seconds, render_limit_seconds=60, start_limit_seconds=None):
        """max_gpus: Modal's max_containers for this pool (one render per container; Modal queues the rest).
        render_limit_seconds: how long one image may render (about 2.5x its slowest measured time); then it fails.
        start_limit_seconds: how long a direct render waits for a GPU to accept it (FMEA F14/F15); None = off
        until measured (live GPU qualification plan)."""
        if start_limit_seconds is not None and (not isinstance(start_limit_seconds, int)
                                                or isinstance(start_limit_seconds, bool)
                                                or not 10 <= start_limit_seconds <= 1800):
            raise QueueError("Invalid pool setting")
        if not isinstance(pool, str) or not POOL_ID.fullmatch(pool) or gpu not in GPU_TYPES:
            raise QueueError("Invalid pool")
        for value, low, high in ((max_gpus, 0, 1000), (keep_warm_seconds, 0, 3600),
                                 (render_limit_seconds, 30, 1800)):
            if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
                raise QueueError("Invalid pool setting")
        with self.transaction() as db:
            if db.execute("SELECT id FROM render_pools WHERE id=?", (pool,)).fetchone():
                db.execute("""UPDATE render_pools SET gpu=?,max_gpus=?,keep_warm_seconds=?,
                    render_limit_seconds=?,start_limit_seconds=? WHERE id=?""",
                           (gpu, max_gpus, keep_warm_seconds, render_limit_seconds, start_limit_seconds, pool))
            else:
                db.execute("""INSERT INTO render_pools(id,gpu,max_gpus,keep_warm_seconds,
                    render_limit_seconds,start_limit_seconds) VALUES(?,?,?,?,?,?)""",
                           (pool, gpu, max_gpus, keep_warm_seconds, render_limit_seconds, start_limit_seconds))

    def has_pool(self, pool):
        """Does this model have a render pool with at least one GPU allowed?"""
        with self.transaction() as db:
            row = db.execute("SELECT max_gpus FROM render_pools WHERE id=?", (pool,)).fetchone()
        return bool(row) and row["max_gpus"] > 0

    def pool(self, pool):
        with self.transaction() as db:
            row = db.execute("SELECT * FROM render_pools WHERE id=?", (pool,)).fetchone()
        return dict(row) if row else None

    def start_failed(self, pool):
        """A GPU of this pool did not start within its start limit. Returns the pause end (or None)."""
        now = self.clock()
        with self.transaction() as db:
            db.execute("UPDATE render_pools SET start_failures=start_failures+1 WHERE id=?", (pool,))
            row = db.execute("SELECT start_failures FROM render_pools WHERE id=?", (pool,)).fetchone()
            if row is None or row["start_failures"] < BREAKER_FAILURES:
                return None
            until = now + BREAKER_PAUSE_SECONDS
            db.execute("UPDATE render_pools SET paused_until=? WHERE id=?", (until, pool))
        return until

    def start_ok(self, pool):
        """A GPU of this pool accepted its task: the pool works; close the breaker."""
        with self.transaction() as db:
            db.execute("""UPDATE render_pools SET start_failures=0, paused_until=NULL
                WHERE id=? AND (start_failures<>0 OR paused_until IS NOT NULL)""", (pool,))

    def breaker(self, pool):
        """'closed' (normal), 'open' (paused) or 'half_open' (the next start is the single trial)."""
        with self.transaction() as db:
            row = db.execute("SELECT start_failures, paused_until FROM render_pools WHERE id=?", (pool,)).fetchone()
        if row is None or (row["start_failures"] or 0) < BREAKER_FAILURES:
            return "closed"
        return "open" if row["paused_until"] is not None and row["paused_until"] > self.clock() else "half_open"

    def take_trial(self, pool, db=None):
        """Half-open: atomically become the single trial start. True for exactly one caller per lease."""
        def take(db):
            row = db.execute("SELECT start_limit_seconds FROM render_pools WHERE id=?", (pool,)).fetchone()
            lease = (row["start_limit_seconds"] or 120) + BREAKER_TRIAL_EXTRA_SECONDS if row else 0
            now = self.clock()
            cur = db.execute("""UPDATE render_pools SET paused_until=? WHERE id=? AND start_failures>=?
                AND (paused_until IS NULL OR paused_until<=?)""", (now + lease, pool, BREAKER_FAILURES, now))
            return cur.rowcount == 1
        if db is not None:
            return take(db)
        with self.transaction() as db:
            return take(db)

    def paused(self, pool):
        """Seconds left in this pool's pause (0 = not paused). After the pause, the next render is the trial:
        one more failed start pauses it again at once (the failure count is kept until a start succeeds)."""
        with self.transaction() as db:
            row = db.execute("SELECT paused_until FROM render_pools WHERE id=?", (pool,)).fetchone()
        if row is None or row["paused_until"] is None:
            return 0
        return max(0.0, row["paused_until"] - self.clock())

    def gpu_activity(self):
        """FMEA X6: what may legitimately hold a GPU container right now. `open` = tasks not settled (each
        may still need its GPU); `last` = the latest time anything happened to any task (this
        host's clock); `keep_warm`/`start` = the longest pool idle window and start limit."""
        with self.transaction() as db:
            row = db.execute("""SELECT SUM(CASE WHEN phase <> 'settled' THEN 1 ELSE 0 END) AS open,
                MAX(created) AS c, MAX(dispatched) AS d, MAX(finished) AS f, MAX(stage_at) AS s
                FROM render_tasks""").fetchone()
            pools = db.execute("""SELECT MAX(keep_warm_seconds) AS warm, MAX(start_limit_seconds) AS start
                FROM render_pools""").fetchone()
        times = [row[k] for k in ("c", "d", "f", "s") if row[k] is not None]
        return {"open": int(row["open"] or 0), "last": max(times) if times else None,
                "keep_warm": int(pools["warm"] or 0), "start": pools["start"]}

    def busy(self):
        """Any task not settled yet (the reconciler may have to record it)?"""
        with self.transaction() as db:
            row = db.execute("""SELECT count(*) AS n FROM render_tasks
                WHERE phase IN ('dispatching','submitted','rendered')""").fetchone()
        return int(row["n"]) > 0

    def pool_full(self, pool):
        """Single-path design, start limit while the pool is full (new risk N1): True when this pool's GPUs are
        all busy by OUR durable evidence, so a newly submitted input may be waiting in Modal's queue for a
        container rather than failing to start. Busy = a batch (gpu_group) with a task submitted and accepted
        by its GPU (accepted.json seen), not settled. Modal's own counts are never used for this (R4).

        N1 fix (2026-12-13): a row counts only while its GPU call can still be running (stage seen within
        GPU_CALL_LIMIT_SECONDS, Modal's own call limit). A row left unsettled by a stuck recorder or a missing
        reconciler no longer keeps the pool "full" forever, which would have paused every start limit behind it."""
        with self.transaction() as db:
            p = db.execute("SELECT max_gpus FROM render_pools WHERE id=?", (pool,)).fetchone()
            row = db.execute("""SELECT count(DISTINCT COALESCE(gpu_group, id)) AS n FROM render_tasks
                WHERE pool=? AND phase='submitted' AND stage IN ('gpu_accepted','rendering') AND stage_at > ?""",
                             (pool, self.clock() - GPU_CALL_LIMIT_SECONDS)).fetchone()
        return p is not None and int(row["n"]) >= p["max_gpus"]

    # ---- submit path ------------------------------------------------------------------------
    def admit_direct(self, *, task_id, job_id, owner, action_key, pool, input_ref, group=None, owner_boot="-"):
        """Record one task, committed before its GPU call starts (commit before submit).

        Returns "direct" (row inserted as `dispatching`) or "exists" (this action already has a task: never
        start it again). No capacity check: Modal schedules the pool's GPUs (owner decisions 2026-12-12).
        group: tasks of one batch, rendered one after another on the same GPU (one call)."""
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
            if not db.execute("SELECT id FROM render_pools WHERE id=?", (pool,)).fetchone():
                raise QueueError("Unknown pool")
            db.execute("""INSERT INTO render_tasks(id,job_id,owner,action_key,pool,input_ref,phase,created,dispatched,
                gpu_group,owner_boot,stage,stage_at) VALUES(?,?,?,?,?,?,'dispatching',?,?,?,?,'claimed',?)""",
                       (task_id, job_id, owner, action_key, pool, input_ref, now, now, group, owner_boot, now))
        return "direct"

    def release_direct(self, task_id):
        """FMEA F24: the owner gives a task up (it could not record it): the reconciler records it on
        its next pass instead of after DIRECT_OWNED_SECONDS. Idempotent."""
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET owner_boot=NULL WHERE id=? AND owner_boot IS NOT NULL
                AND phase IN ('dispatching','submitted','rendered')""", (task_id,))
            return cur.rowcount == 1

    def close_unstarted(self, task_id):
        """A task that provably never rendered (request unpublished, GPU call stopped): settle it interrupted."""
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET phase='settled', outcome='interrupted', finished=?
                WHERE id=? AND phase IN ('dispatching','submitted')""", (self.clock(), task_id))
            if cur.rowcount == 1:
                self._publish(db, task_id)
            return cur.rowcount == 1

    def orphaned_direct(self, boot):
        """FMEA F5: tasks whose owning writer process is gone (another boot ID), still unrecorded."""
        with self.transaction() as db:
            rows = db.execute("""SELECT * FROM render_tasks WHERE owner_boot IS NOT NULL
                AND owner_boot<>? AND phase IN ('dispatching','submitted','rendered')""", (boot,)).fetchall()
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
            if cur.rowcount == 1 and stage != "claimed":
                self._timeline_add(db, task_id, stage)
            if cur.rowcount == 1 and stage != "recorded":  # recorded follows settle, which already sent "done"
                self._publish(db, task_id)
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
                WHERE id=? AND phase='submitted' AND COALESCE(progress_step, 0) < ?""", (step, total, task_id, step))
            if cur.rowcount == 1:
                self._timeline_add(db, task_id, "first_preview")
                self._publish(db, task_id)
            return cur.rowcount == 1

    def direct_started(self, task_id, call_id):
        if not isinstance(call_id, str) or not call_id or len(call_id) > 256:
            raise QueueError("Invalid call ID")
        with self.transaction() as db:
            cur = db.execute("UPDATE render_tasks SET phase='submitted', call_id=? WHERE id=? AND phase='dispatching'",
                             (call_id, task_id))
            if cur.rowcount == 1:
                self._timeline_add(db, task_id, "spawned")
            return cur.rowcount == 1

    # ---- results ----------------------------------------------------------------------------
    def _no_run(self, row, exc, now, close, boot=None):
        """A failed recording. Returns True when the task was closed for good (history provably has no run and
        never will), else schedules the next try (bounded backoff, persisted so a restart does not reset it).

        "No run" is final only when (1) the writer said so twice, at least one backoff (30 s) apart, with every
        history entry readable (an entry still being written raises instead), and (2) nothing can create the run
        any more. Runs are created only by the task's submit function, inside the writer process, and its writer
        calls never outlive it (GroupWriter.submit waits for its item). So (2) holds at once when the task has no
        owner (released by its submit function) or its
        owner is another process (gone); only a live owner needs the DIRECT_OWNED_SECONDS backstop (2026-12-12:
        was always 45 min). Then the task is settled
        failed (`no_history_run`) and `close(row)` stops any GPU still waiting for it; nothing is re-run and its
        temporary objects are removed by the daily orphan sweep (F26)."""
        import json
        no_run = type(exc).__name__ == "NoHistoryRun"
        seen_no_run = (row.get("record_note") or "").startswith("no_history_run")
        attempts = int(row.get("record_attempts") or 0) + 1
        owner = row.get("owner_boot")
        owner_gone = owner is None or (boot is not None and owner != boot)
        closing = (no_run and seen_no_run and close is not None
                   and (owner_gone or row["created"] <= now - DIRECT_OWNED_SECONDS))
        if closing:
            try:
                close(row)
            except Exception as close_exc:  # not proven safe to close: keep it and try again later
                closing, exc = False, close_exc
        if closing:
            with self.transaction() as db:
                db.execute("""UPDATE render_tasks SET phase='settled', outcome='failed', finished=?, record_attempts=?,
                    record_note=?, error=COALESCE(error, ?) WHERE id=? AND phase IN ('dispatching','submitted','rendered')""",
                           (now, attempts, "no_history_run: closed", json.dumps({"error": "not_confirmed",
                                                                                  "stage": "recorded"}), row["id"]))
                self._publish(db, row["id"])
            print(json.dumps({"event": "record_closed_no_run", "task": row["id"], "attempts": attempts}), flush=True)
            return True
        wait = min(RECORD_BACKOFF_FIRST * 2 ** (attempts - 1), RECORD_BACKOFF_MAX)
        after = now + wait
        if no_run:  # first sighting (or still young): look again once the submit function is surely gone
            after = max(after, row["created"] + DIRECT_OWNED_SECONDS) if seen_no_run and not owner_gone else after
        no_run = type(exc).__name__ == "NoHistoryRun"
        note = ("no_history_run" if no_run else "deferred: " + type(exc).__name__)[:120]
        with self.transaction() as db:
            db.execute("UPDATE render_tasks SET record_attempts=?, record_after=?, record_note=? WHERE id=?",
                       (attempts, after, note, row["id"]))
        print(json.dumps({"event": "record_deferred", "task": row["id"], "attempts": attempts,
                          "retry_in": round(after - now, 1), "reason": note}), flush=True)
        return False

    def collect(self, poll, record, boot=None, cause=None, close=None, start_check=None):
        """The reconciler's pass: record tasks whose submit function is gone, from the call result and R2
        evidence. One pass; safe to repeat; never starts a GPU.

        poll(call_id) -> the call's return value, raises CallPending while it runs, or raises
        anything else when the call failed (worker lost). record(row, outcome) -> the outcome the
        history writer settled ("succeeded" / "failed" / "interrupted"); it is idempotent and never
        starts a render. A task is settled only after its run is recorded, so a writer failure just
        means "try again next pass".
        boot: this writer process's boot ID; a task is left to its submit function only while that
        function's process (owner_boot) is this one. cause(exc) -> failure code of a failed render call (or
        None); passed to record as row["cause"]. start_check(row) -> True when a task whose GPU never accepted
        it has passed its start limit (it then writes the abort marker and stops the call).
        """
        now = self.clock()
        with self.transaction() as db:
            rows = db.execute("""SELECT * FROM render_tasks WHERE phase IN ('dispatching','submitted','rendered')
                AND (record_after IS NULL OR record_after <= ?) ORDER BY created, id""", (now,)).fetchall()
        report = {"recorded": [], "pending": [], "deferred": [], "closed": []}
        for row in rows:
            row = dict(row)
            owned = row.get("owner_boot") is not None and (boot is None or row.get("owner_boot") == boot)
            if owned and (row["dispatched"] or row["created"]) > now - DIRECT_OWNED_SECONDS:
                report["pending"].append(row["id"])  # its submit function (alive) records it
                continue
            if row["phase"] == "dispatching" and row["created"] > now - DIRECT_OWNED_SECONDS:
                # No call ID was stored (the writer stopped between commit and claim, and reconcile_boot could
                # not tell whether its request was published). A GPU may still have it: judge it only once any
                # GPU has surely stopped (wait for the request + render limit), from R2 evidence alone.
                report["pending"].append(row["id"])
                continue
            outcome = "lost"
            if row["phase"] == "rendered":
                outcome = "succeeded"
            elif row["phase"] == "submitted":
                try:
                    result = poll(row["call_id"])
                except CallPending:
                    # FMEA F14/F15 for a task whose submit function is gone: a GPU that never accepted the task
                    # within the pool's start limit is stopped (start_check writes the abort marker first, then
                    # looks once more).
                    if not (start_check is not None and row.get("stage") != "gpu_accepted" and start_check(row)):
                        report["pending"].append(row["id"])
                        continue
                    outcome, row["cause"] = "failed", "gpu_unavailable"
                except Exception as exc:
                    outcome = "lost"
                    row["cause"] = cause(exc) if cause is not None else None
                else:
                    status = result.get("status") if isinstance(result, dict) else None
                    outcome = status if status in ("succeeded", "failed", "interrupted", "canceled") else "lost"
                    if outcome == "failed" and isinstance(result.get("error"), str):
                        # G7 (found offline 2026-12-12): a GPU that cannot write to storage cannot leave its
                        # failure.json either; its reason is in the call result. The recorder keeps it.
                        row["cause"] = result["error"][:64]
                    if outcome == "succeeded":
                        import json
                        self.mark_rendered(row["id"], json.dumps(result, separators=(",", ":")))
            try:
                final = record(row, outcome)
                if final not in ("succeeded", "failed", "interrupted", "canceled"):
                    raise ValueError("Unexpected recorded outcome")
            except Exception as exc:
                if type(exc).__name__ == "CallPending":  # the recording itself is still running
                    report["pending"].append(row["id"])
                    continue
                if self._no_run(row, exc, now, close, boot):
                    report["closed"].append(row["id"])
                else:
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

    def call_tasks(self, task_id):
        """R7 / O1: every task that shares this task's GPU call (its batch), with phase, stage and call ID."""
        with self.transaction() as db:
            row = db.execute("SELECT COALESCE(gpu_group, id) AS g FROM render_tasks WHERE id=?", (task_id,)).fetchone()
            if row is None:
                return []
            rows = db.execute("SELECT id, phase, stage, call_id FROM render_tasks WHERE COALESCE(gpu_group, id)=?",
                              (row["g"],)).fetchall()
        return [dict(r) for r in rows]

    # ---- D1: the user's cancel (owner 2026-12-13) --------------------------------------------
    def request_cancel(self, task_id, owner):
        """Save the user's cancel under the queue lock (the same lock the GPU-start claim takes). Returns
        "settled" (the task already finished: nothing saved), "saved" (new) or "repeat" (already saved)."""
        if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
            raise QueueError("Invalid task ID")
        if not isinstance(owner, str) or not 0 < len(owner) <= 256:
            raise QueueError("Invalid owner")
        with self.transaction() as db:
            row = db.execute("SELECT owner, phase FROM render_tasks WHERE id=?", (task_id,)).fetchone()
            if row is not None and row["owner"] != owner:
                raise QueueError("Task owner mismatch")
            if row is not None and row["phase"] == "settled":
                return "settled"
            if db.execute("SELECT task_id FROM render_cancels WHERE task_id=?", (task_id,)).fetchone():
                return "repeat"
            db.execute("INSERT INTO render_cancels(task_id, owner, requested) VALUES(?,?,?)",
                       (task_id, owner, self.clock()))
            if row is not None:
                self._publish(db, task_id)  # PP8: "Canceling…" for this image at once
        return "saved"

    def cancel_delivered(self, task_id):
        """The R2 stop marker now exists (the GPU can see it)."""
        with self.transaction() as db:
            db.execute("UPDATE render_cancels SET delivered=? WHERE task_id=? AND delivered IS NULL",
                       (self.clock(), task_id))

    def cancel_superseded(self, task_id):
        """A system stop marker was there first: that stop decides the outcome, not this cancel."""
        with self.transaction() as db:
            db.execute("UPDATE render_cancels SET superseded=1, delivered=COALESCE(delivered, ?) WHERE task_id=?",
                       (self.clock(), task_id))

    def canceled_tasks(self, task_ids):
        """The tasks among task_ids with a user cancel that decides their outcome (not superseded)."""
        ids = [t for t in task_ids if isinstance(t, str) and TASK_ID.fullmatch(t)]
        if not ids:
            return set()
        with self.transaction() as db:
            rows = db.execute("SELECT task_id FROM render_cancels WHERE superseded=0 AND task_id IN (%s)"
                              % ",".join("?" * len(ids)), tuple(ids)).fetchall()
        return {r["task_id"] for r in rows}

    def undelivered_cancels(self, limit=50):
        """Saved cancels whose R2 marker was not written yet and whose task is not settled (the reconciler
        writes those markers). Oldest first."""
        with self.transaction() as db:
            rows = db.execute("""SELECT c.task_id FROM render_cancels c LEFT JOIN render_tasks t ON t.id=c.task_id
                WHERE c.delivered IS NULL AND c.superseded=0 AND (t.id IS NULL OR t.phase<>'settled')
                ORDER BY c.requested LIMIT ?""", (limit,)).fetchall()
        return [r["task_id"] for r in rows]

    # ---- recorder side ----------------------------------------------------------------------
    def mark_rendered(self, task_id, manifest_json):
        with self.transaction() as db:
            cur = db.execute("UPDATE render_tasks SET phase='rendered', manifest=? WHERE id=? AND phase='submitted'",
                             (manifest_json, task_id))
            if cur.rowcount == 1:
                self._timeline_add(db, task_id, "image_ready")
                self._publish(db, task_id)
            return cur.rowcount == 1

    def settle(self, task_id, outcome):
        if outcome not in OUTCOMES:
            raise QueueError("Invalid outcome")
        with self.transaction() as db:
            cur = db.execute("""UPDATE render_tasks SET phase='settled', outcome=?, finished=?
                WHERE id=? AND phase IN ('dispatching','submitted','rendered')""", (outcome, self.clock(), task_id))
            if cur.rowcount == 1:
                self._publish(db, task_id)
            return cur.rowcount == 1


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
