"""Durable, opt-in local qualification transport for the existing Modal writer.

SQLite is a receipt journal, not an inference queue. Only the trusted native
writer executes, deduplicates, verifies and recovers creative actions.
"""
import json
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from managed_batch import digest

JOB_ID = re.compile(r"[0-9a-f]{32}")
# Renders are bounded per image (render pools, 30-60 s) and by Modal's call limit; a call still running
# after 10 minutes has gone wrong. The server then checks it itself (auto-recover, never a re-run).
POLL_UNCERTAIN_AFTER = 600
AUTO = "auto-"  # operation key prefix of the server's own recovery check (at most one every AUTO_EVERY s)
AUTO_EVERY = 15
RESOLVE_SECONDS = 60  # how long the server keeps checking an unknown outcome before reporting failed

# Owner 2026-12-11: a plain API. The user sees queued / running / succeeded / failed / canceled (plus
# partial and deleted for batches and deletions) and, on failure, a code with a fixed message. The codes and
# messages are the FMEA table in render_worker.py (one table for the GPU worker, writer and API).
from render_worker import FAILURE_MESSAGES as FAILURES, STAGES, RequestRejected, GpuPaused
NODE_TYPE = re.compile(r"[A-Za-z0-9_ .:+-]{1,64}")
# Native states in which the render is known to be progressing (a GPU or the recorder still has it): the job
# stays "running" while the server checks; "not_confirmed" is only for an outcome nobody can see.
IN_PROGRESS = frozenset({"running", "queued", "archive_pending"})
# Last-resort backstop for a job reported in progress forever: longer than any path's own limit (the direct
# path's DIRECT_OWNED_SECONDS, 2700 s). Reaching it is a bug; the job then says not_confirmed.
IN_PROGRESS_BACKSTOP = 2700


def failure_of(value):
    """Reason of a failed native result, as stored: {"code", "node"?, "stage"?}. Never stores free text."""
    result = value.get("result") if isinstance(value, dict) else None
    err = result.get("error") if isinstance(result, dict) else None
    code = err.get("code") if isinstance(err, dict) else None
    note = {"code": code if code in FAILURES else "failed"}
    node = err.get("class_type") if isinstance(err, dict) else None
    if note["code"] == "render_error" and isinstance(node, str) and NODE_TYPE.fullmatch(node):
        note["node"] = node
    stage = err.get("stage") if isinstance(err, dict) else None
    if note["code"] == "internal_error" and stage in STAGES:
        note["stage"] = stage
    return json.dumps(note, separators=(",", ":"))


def cancel_view(stored, status):
    """D1 (owner 2026-12-13): requested vs confirmed. "requested": the stop is saved, the render has not settled
    yet. "confirmed": it settled as canceled (or as partial, finished images kept). "finished_first": every
    image finished before the stop reached it. "not_applied": it ended another way (failed, deleted)."""
    if not stored:
        return None
    try:
        value = json.loads(stored)
        images = value.get("images")
    except (ValueError, AttributeError):
        return None
    if status in ("queued", "running"):
        state = "requested"
    elif status in ("canceled", "partial"):
        state = "confirmed"
    elif status == "succeeded":
        state = "finished_first"
    else:
        state = "not_applied"
    return {"state": state, "images": images if isinstance(images, list) else None}


def public_error(stored):
    try:
        note = json.loads(stored) if stored else {}
    except ValueError:
        note = {}
    code = note.get("code") if note.get("code") in FAILURES else "failed"
    node = note.get("node")
    if code == "render_error" and isinstance(node, str) and NODE_TYPE.fullmatch(node):
        return {"code": code, "message": f"The render failed at step {node}. Try again or change the settings."}
    if code == "internal_error" and note.get("stage") in STAGES:
        return {"code": code, "stage": note["stage"],
                "message": f"Something went wrong on our side while {STAGES[note['stage']]}. Try again."}
    return {"code": code, "message": FAILURES[code]}


def unreachable(exc):
    """FMEA F4/F6: the writer could not be reached at all (no connection was made), so nothing was sent:
    httpx ConnectError, a missing socket file or a refused connection. Read/timeout errors do NOT qualify
    (the request may have been delivered)."""
    if isinstance(exc, (FileNotFoundError, ConnectionRefusedError)):
        return True
    return type(exc).__name__ == "ConnectError" and type(exc).__module__.startswith("httpx")


def transport_failure(exc):
    """Any failure to talk to the writer (connection, read, timeout): says nothing about the job itself."""
    if unreachable(exc) or isinstance(exc, (ConnectionError, TimeoutError)) and not isinstance(exc, Pending):
        return True
    return any(c.__name__ == "TransportError" and c.__module__.startswith("httpx") for c in type(exc).__mro__)
RUN_ID = re.compile(r"\d{8}-\d{9}-[0-9a-f]{4}")
TERMINAL = frozenset({"succeeded", "failed", "canceled", "deleted", "partial"})
NATIVE_STATES = TERMINAL | {"reserved", "running", "queued", "archive_pending",
                           "recoverable", "partial", "lost", "expired",
                           "uncertain", "deleting", "skipped"}

class JobConflict(ValueError):
    pass

class JobMissing(ValueError):
    pass

class Pending(Exception):
    """Only a confirmed nonblocking provider poll timeout."""

class ModalTransport:
    def __init__(self, function):
        self.function = function

    def spawn(self, payload):
        return self.function().spawn(payload).object_id

    local_poll = None  # P7 Oracle host: receipts "local-…" belong to the Oracle job writer

    def poll(self, receipt):
        if isinstance(receipt, str) and receipt.startswith("local-"):
            if self.local_poll is None:
                raise RuntimeError("Receipt from the Oracle writer, not reachable from this host")
            try:
                return self.local_poll(receipt)
            except TimeoutError as exc:
                if type(exc) is TimeoutError:
                    raise Pending() from None
                raise
        import modal
        try:
            return modal.FunctionCall.from_id(receipt).get(timeout=0)
        except (TimeoutError, modal.exception.TimeoutError) as exc:
            # Expired outputs and execution timeouts subclass TimeoutError.
            # Neither is evidence that an output is merely pending.
            if type(exc) in (TimeoutError, modal.exception.TimeoutError):
                raise Pending() from None
            raise

class RoutingTransport(ModalTransport):
    """Every app run (single image or batch, any account) goes to the render waiter: the direct GPU-pool
    path, which returns the same result shape. Everything else goes to the job writer. Polling is by
    call ID, so both mix freely. (One setup, owner 2026-12-11: no canary list, no old GPU path.)"""

    def __init__(self, function, waiter):
        super().__init__(function)
        self.waiter = waiter

    def spawn(self, payload):
        if isinstance(payload, dict) and payload.get("action") == "app_run":
            return self.waiter().spawn(payload).object_id
        return super().spawn(payload)

class JobStore:
    """One durable filesystem, one trusted native writer; no input/token storage."""

    def __init__(self, path, transport, *, clock=time.time):
        self.path = Path(path)
        if not self.path.is_absolute():
            raise ValueError("Absolute private job database path required")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.transport = transport
        self.clock = clock
        with self.transaction() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, action_key TEXT NOT NULL,
                fingerprint TEXT NOT NULL, created REAL NOT NULL,
                UNIQUE(owner,action_key))""")
            db.execute("""CREATE TABLE IF NOT EXISTS attempts (
                seq INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL REFERENCES jobs(id),
                operation TEXT NOT NULL, operation_key TEXT NOT NULL,
                phase TEXT NOT NULL, receipt TEXT, native_status TEXT,
                run_ids TEXT NOT NULL DEFAULT '[]', created REAL NOT NULL, error TEXT,
                UNIQUE(job_id,operation,operation_key))""")
            if "error" not in {r[1] for r in db.execute("PRAGMA table_info(attempts)").fetchall()}:
                db.execute("ALTER TABLE attempts ADD COLUMN error TEXT")
            if "cancel" not in {r[1] for r in db.execute("PRAGMA table_info(jobs)").fetchall()}:
                db.execute("ALTER TABLE jobs ADD COLUMN cancel TEXT")  # D1: the user's stop request

    @contextmanager
    def read_transaction(self):
        """Reads; stores that support lock-free snapshots override this (P4)."""
        with self.transaction() as db:
            yield db

    @contextmanager
    def read_statement(self):
        """P4 (Oracle): for exactly ONE read statement, which is consistent on its own, so stores can skip
        the snapshot BEGIN/COMMIT round trips. Multi-statement reads must use read_transaction."""
        with self.read_transaction() as db:
            yield db

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(str(self.path), timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _job(self, db, owner, jid):
        if not isinstance(jid, str) or not JOB_ID.fullmatch(jid):
            raise JobMissing()
        row = db.execute("SELECT * FROM jobs WHERE owner=? AND id=?",
                         (owner,jid)).fetchone()
        if row is None:
            raise JobMissing()
        return row

    def _latest(self, db, jid):
        return db.execute("SELECT * FROM attempts WHERE job_id=? ORDER BY seq DESC LIMIT 1",
                          (jid,)).fetchone()

    def _job_latest(self, db, owner, jid):
        """The owner's job and its latest attempt in ONE statement (same result as _job + _latest)."""
        if not isinstance(jid, str) or not JOB_ID.fullmatch(jid):
            raise JobMissing()
        row = db.execute("""SELECT j.id AS jj_id, j.owner AS jj_owner, j.action_key AS jj_action_key,
                j.fingerprint AS jj_fingerprint, j.created AS jj_created, j.cancel AS jj_cancel, a.*
            FROM jobs j LEFT JOIN attempts a ON a.seq=(SELECT MAX(b.seq) FROM attempts b WHERE b.job_id=j.id)
            WHERE j.owner=? AND j.id=?""", (owner, jid)).fetchone()
        if row is None:
            raise JobMissing()
        row = {k: row[k] for k in row.keys()}
        job = {k[3:]: row.pop(k) for k in [k for k in row if k.startswith("jj_")]}
        if row.get("seq") is None:
            raise RuntimeError("Incomplete receipt journal")
        return job, row

    def _insert(self, db, jid, operation, key):
        return db.execute("""INSERT INTO attempts(job_id,operation,operation_key,phase,created)
            VALUES(?,?,?,'dispatching',?) RETURNING seq""",(jid,operation,key,self.clock())).fetchone()["seq"]

    # Optional read-only stage reader (job_progress.Progress); never affects the receipt.
    progress = None

    # P4 phase 7: optional callable returning how many renders wait in the writer queue (Modal backlog).
    queue_backlog = None
    QUEUE_WINDOW = 2 * 3600       # ignore receipts older than this (never polled to completion)
    QUEUE_JOB_SECONDS = 75        # typical whole render (measured 45-90 s; runbook progress stages)

    def queue_ahead(self, created):
        """Renders submitted before this one that are not finished yet (all owners; a count only)."""
        with self.read_transaction() as db:
            row = db.execute("""SELECT count(*) AS n FROM attempts WHERE operation='run' AND phase='submitted'
                AND created<? AND created>?""", (created, created - self.QUEUE_WINDOW)).fetchone()
        ahead = int(row["n"])
        if self.queue_backlog is not None:
            try:
                ahead = min(ahead, int(self.queue_backlog()))
            except Exception:
                pass
        return {"ahead": ahead, "estimatedWaitSeconds": ahead * self.QUEUE_JOB_SECONDS}

    def _with_progress(self, job, attempt):
        value = self.view(job, attempt)
        if self.progress is not None and attempt["operation"] == "run":
            try:
                value["progress"] = self.progress(job["owner"], job["action_key"], attempt["created"])
                if value["progress"].get("stage") == "queued":
                    value["progress"]["queue"] = self.queue_ahead(attempt["created"])
            except Exception:
                pass  # Progress is a hint; the durable receipt answer stands without it.
        return value

    @staticmethod
    def unresolved(attempt, now):
        """The outcome is not known and nothing is running for it: the server must check (never re-run)."""
        phase = attempt["phase"]
        return (phase == "uncertain" or (phase == "settled" and attempt["native_status"] not in TERMINAL)
                or (phase == "dispatching" and now - attempt["created"] >= 60))

    def _auto_since(self, jid):
        """When the server started checking this job itself (its first auto-recover), else None."""
        with self.read_transaction() as db:
            row = db.execute("SELECT MIN(created) AS t FROM attempts WHERE job_id=? AND operation_key LIKE ?",
                             (jid, AUTO + "%")).fetchone()
        return row["t"] if row is not None else None

    @staticmethod
    def view(job, attempt, now=None, auto_since=None):
        phase = attempt["phase"]
        native = attempt["native_status"]
        keys = attempt.keys() if hasattr(attempt, "keys") else ()
        error = None
        if phase == "settled" and native in TERMINAL:
            status = native
            if native == "failed":
                error = public_error(attempt["error"] if "error" in keys else None)
        elif attempt["operation"] == "delete" and phase in ("uncertain", "settled"):
            # A deletion with an unknown outcome: the user retries it with the same operation key.
            status, error = "failed", public_error('{"code":"delete_not_confirmed"}')
        elif auto_since is not None and now is not None and now - auto_since > RESOLVE_SECONDS and (
                native not in IN_PROGRESS or now - job["created"] > IN_PROGRESS_BACKSTOP):
            # The server checked for a minute and nobody can see the render progressing: a plain failure,
            # never a re-run. A render the native writer reports in progress stays "running" (FMEA lifecycle).
            # FMEA F0: when the last check found no record at all, nothing was ever saved: say so.
            none = phase == "settled" and native is None and attempt["operation"] == "recover"
            status, error = "failed", public_error('{"code":"not_started"}' if none else '{"code":"not_confirmed"}')
        elif phase == "dispatching" and attempt["operation"] == "run":
            status = "queued"
        else:
            status = "running"  # submitted, or an unknown outcome the server is checking (auto-recover)
        value = {"id": job["id"], "key": job["action_key"], "status": status,
                 "runIds": json.loads(attempt["run_ids"]), "operation": attempt["operation"]}
        if error is not None:
            value["error"] = error
        cancel = cancel_view(job["cancel"] if "cancel" in (job.keys() if hasattr(job, "keys") else ()) else None,
                             status)
        if cancel is not None:
            value["cancel"] = cancel
        return value

    def _dispatch(self, seq, payload):
        # Committed dispatching intent precedes any external call. If the
        # process dies here, the same action must NEVER be spawned again.
        try:
            receipt = self.transport.spawn(payload)
            if not isinstance(receipt, str) or not receipt or len(receipt)>256:
                raise ValueError("Invalid receipt")
        except Exception as exc:
            if unreachable(exc):
                # FMEA F4: no connection was ever made, so the writer never got it: a definite failure.
                with self.transaction() as db:
                    db.execute("""UPDATE attempts SET phase='settled',native_status='failed',error=?
                        WHERE seq=? AND phase='dispatching'""", ('{"code":"server_unavailable"}', seq))
                return
            with self.transaction() as db:
                db.execute("UPDATE attempts SET phase='uncertain' WHERE seq=? AND phase='dispatching'", (seq,))
            return
        with self.transaction() as db:
            db.execute("UPDATE attempts SET phase='submitted',receipt=? WHERE seq=? AND phase='dispatching'",
                       (receipt,seq))

    def submit(self, payload):
        owner,key = payload["owner"],payload["key"]
        fingerprint = digest(payload["request"])
        with self.transaction() as db:
            old = db.execute("SELECT * FROM jobs WHERE owner=? AND action_key=?",
                             (owner,key)).fetchone()
            if old:
                if old["fingerprint"] != fingerprint:
                    raise JobConflict("Action key already used with different inputs")
                return self.view(old,self._latest(db,old["id"]))
            jid=uuid.uuid4().hex
            db.execute("INSERT INTO jobs(id,owner,action_key,fingerprint,created) VALUES(?,?,?,?,?)",
                       (jid,owner,key,fingerprint,self.clock()))
            seq=self._insert(db,jid,"run",key)
        self._dispatch(seq,payload)
        return self.status(owner,jid,poll=False)

    def list_jobs(self, owner, *, limit=20, before=None):
        """Bounded, owner-scoped, last-observed receipts; no provider fan-out."""
        if type(limit) is not int or not 1<=limit<=50:
            raise ValueError("Invalid receipt page size")
        # First page = one statement (one database trip); a cursor page also reads the cursor job: snapshot.
        with (self.read_statement() if before is None else self.read_transaction()) as db:
            params=[AUTO+"%",owner]
            sql="""SELECT j.*, a.phase, a.native_status, a.run_ids, a.operation, a.operation_key, a.error,
                (SELECT MIN(c.created) FROM attempts c WHERE c.job_id=j.id AND c.operation_key LIKE ?) AS auto_since
                FROM jobs j LEFT JOIN attempts a ON a.seq=(
                    SELECT MAX(b.seq) FROM attempts b WHERE b.job_id=j.id)
                WHERE j.owner=?"""
            if before is not None:
                cursor=self._job(db,owner,before)
                sql+=" AND (j.created<? OR (j.created=? AND j.id<?))"
                params.extend([cursor["created"],cursor["created"],cursor["id"]])
            sql+=" ORDER BY j.created DESC,j.id DESC LIMIT ?"
            params.append(limit+1)
            rows=db.execute(sql,tuple(params)).fetchall()
            if any(j["phase"] is None for j in rows):
                raise RuntimeError("Incomplete receipt journal")
            now=self.clock()
            items=[self.view(j,j,now,j["auto_since"]) for j in rows[:limit]]
            return {"items":items,"nextCursor":rows[limit-1]["id"] if len(rows)>limit else None}

    def status(self, owner, jid, *, poll=True):
        with self.read_statement() as db:  # P4: one statement, one database trip, no writer lock
            job,attempt=self._job_latest(db,owner,jid)
        original=None
        if attempt["operation"]=="delete":
            # Deletions also need the original run identity: read all three from one snapshot.
            with self.read_transaction() as db:
                job=self._job(db,owner,jid)
                attempt=self._latest(db,jid)
                original=db.execute("""SELECT run_ids FROM attempts WHERE job_id=? AND
                    operation<>'delete' AND phase='settled' ORDER BY seq DESC LIMIT 1""",
                    (jid,)).fetchone()
        if poll and attempt["phase"]=="submitted":
            phase,native,ids="settled",None,[]
            error=None
            try:
                result=self.transport.poll(attempt["receipt"])
                # FMEA F0b: a job the writer never saved is deleted by the writer itself (it saves a tombstone so a
                # late submit cannot start); a missing reply is never taken as "deleted" here.
                native,ids=self._summary(result,job["fingerprint"])
                if attempt["operation"]=="delete" and (
                        native!="deleted" or original is None
                        or set(ids)!=set(json.loads(original["run_ids"]))):
                    raise ValueError("Deletion tombstone or original run identity unconfirmed")
            except (RequestRejected, GpuPaused) as exc:
                # FMEA F0 / X6 breaker: the writer refused before reserving anything: definite, no check needed.
                phase,native,ids,result="settled","failed",[],None
                error='{"code":"invalid_request"}' if isinstance(exc, RequestRejected) else '{"code":"gpu_paused"}'
            except Exception as exc:
                if not isinstance(exc, Pending) and not transport_failure(exc):
                    # Native may have committed despite a failed/expired receipt.
                    # Retain receipt for audit; require explicit recovery.
                    phase,native,ids="uncertain",None,[]
                    result=None
                elif self.clock()-attempt["created"] < POLL_UNCERTAIN_AFTER:
                    # Still running, or the writer is briefly unreachable (FMEA F6): unknown, not failed.
                    return self._with_progress(job,attempt)
                else:
                    # After the observation window, expose uncertainty (the server then checks the
                    # original itself), not a fabricated failure or another generation.
                    phase="uncertain"
                    result=None
            if error is None:
                error=failure_of(result) if native=="failed" else None
            with self.transaction() as db:
                db.execute("""UPDATE attempts SET phase=?,native_status=?,run_ids=?,error=?
                    WHERE seq=? AND phase='submitted'""",
                    (phase,native,json.dumps(ids),error,attempt["seq"]))
                job,attempt=self._job(db,owner,jid),self._latest(db,jid)
        now=self.clock()
        if poll and attempt["operation"]!="delete" and self.unresolved(attempt,now):
            since=self._auto_since(jid)
            progressing=attempt["native_status"] in IN_PROGRESS and now-job["created"]<=IN_PROGRESS_BACKSTOP
            if since is None or now-since<=RESOLVE_SECONDS or progressing:
                try:  # app_recover only inspects the original; it never starts a render
                    self.recover(owner,jid,AUTO+str(int(now//AUTO_EVERY)))
                except JobConflict:
                    pass
                with self.read_transaction() as db:
                    job,attempt=self._job(db,owner,jid),self._latest(db,jid)
                since=self._auto_since(jid)
            return self.view(job,attempt,now,since)
        return self.view(job,attempt)

    def sweep(self):
        """FMEA F3/F28/lost reply: settle jobs that nobody is polling (browser closed, API restarted mid-submit).

        Exactly the path a user's status read takes (receipt poll, then the server's own app_recover check), so
        it only reads and inspects: it never runs app_run again. Jobs older than the in-progress backstop plus
        the poll window are skipped: their view is already final. Returns {"checked": n, "errors": n}."""
        now = self.clock()
        with self.read_transaction() as db:
            rows = db.execute("""SELECT j.owner, j.id FROM jobs j JOIN attempts a ON a.seq=(
                    SELECT MAX(b.seq) FROM attempts b WHERE b.job_id=j.id)
                WHERE a.operation<>'delete' AND j.created>=? AND (a.phase IN ('submitted','uncertain')
                    OR (a.phase='dispatching' AND a.created<=?)
                    OR (a.phase='settled' AND (a.native_status IS NULL OR a.native_status NOT IN (?,?,?,?,?))))""",
                              (now - IN_PROGRESS_BACKSTOP - POLL_UNCERTAIN_AFTER, now - 60,
                               *sorted(TERMINAL))).fetchall()
        report = {"checked": 0, "errors": 0}
        for row in rows:
            try:
                self.status(row["owner"], row["id"])
                report["checked"] += 1
            except Exception as exc:  # one bad job never stops the others; it is tried again next sweep
                report["errors"] += 1
                print(json.dumps({"event": "job_sweep_error", "job": row["id"], "error": type(exc).__name__}),
                      flush=True)
        return report

    @staticmethod
    def _summary(value, fingerprint):
        if value is None:
            return None, []
        if (type(value) is not dict or type(value.get("route")) is not dict
                or value["route"].get("requestHash")!=fingerprint
                or value.get("status") not in NATIVE_STATES):
            raise ValueError("Unverified native result")
        status=value["status"]
        result=value.get("result")
        ids=[]
        if status=="deleted":
            route=value["route"]
            count=route.get("batchCount")
            if type(count) is not int or not 1<=count<=4 or type(result) is not dict:
                raise ValueError("Invalid deletion tombstone")
            if result.get("creative")!=route:
                raise ValueError("Deletion route mismatch")
            reservation=result.get("reservation") is True and "id" not in result  # failed before any run
            if count==1 or reservation:
                if (result.get("deleted") is not True or result.get("inputs")!=[]
                        or result.get("outputs")!=[] or "children" in result
                        or not (reservation or isinstance(result.get("id"),str))):
                    raise ValueError("Incomplete single-image tombstone")
            else:
                children=result.get("children")
                if (result.get("status")!="deleted" or not isinstance(children,list)
                        or len(children)!=count):
                    raise ValueError("Incomplete batch tombstone")
                for i,c in enumerate(children):
                    if (type(c) is not dict or type(c.get("index")) is not int
                            or c["index"]!=i or c.get("creative")!=route
                            or c.get("status") not in ("deleted","skipped")):
                        raise ValueError("Unresolved deletion child")
                    if c["status"]=="skipped":
                        if c.get("runId") is not None or c.get("jobId") is not None:
                            raise ValueError("Dispatched skipped child")
                    elif not isinstance(c.get("runId"),str):
                        raise ValueError("Missing deleted child identity")
        if status=="partial":
            route=value["route"]
            count=route.get("batchCount")
            children=result.get("children") if isinstance(result,dict) else None
            if (type(count) is not int or not 2<=count<=4
                    or not isinstance(children,list) or len(children)!=count
                    or result.get("creative")!=route or result.get("status")!="partial"):
                raise ValueError("Unverified partial batch")
            states=[]
            for i,c in enumerate(children):
                if (type(c) is not dict or type(c.get("index")) is not int
                        or c["index"]!=i or c.get("creative")!=route
                        or c.get("status") not in {"succeeded","failed","canceled","skipped"}):
                    raise ValueError("Unresolved partial child")
                states.append(c["status"])
                if c["status"]=="skipped":
                    if c.get("runId") is not None or c.get("jobId") is not None:
                        raise ValueError("Dispatched skipped child")
                elif not isinstance(c.get("runId"),str):
                    raise ValueError("Missing child receipt")
                if c["status"]=="succeeded" and not re.fullmatch(r"[0-9a-fA-F-]{36}",str(c.get("jobId"))):
                    raise ValueError("Missing successful child job")
            if "succeeded" not in states or all(x=="succeeded" for x in states):
                raise ValueError("Partial status mismatch")
        if result is not None:
            if type(result) is not dict:
                raise ValueError("Invalid native result")
            if "children" in result:
                children=result["children"]
                if not isinstance(children,list) or len(children)>4:
                    raise ValueError("Invalid batch receipt")
                ids=[c.get("runId") for c in children if c.get("runId") is not None]
            elif result.get("id") is not None:
                ids=[result["id"]]
        if any(not isinstance(x,str) or not RUN_ID.fullmatch(x) for x in ids) or len(ids)!=len(set(ids)):
            raise ValueError("Invalid run receipt")
        if status=="succeeded" and not ids:
            raise ValueError("Missing succeeded run receipt")
        return status,ids

    def cancel(self, owner, jid, cancel_batch, image=None):
        """R7 / O1 (owner 2026-12-13): stop a running job, or one image of a batch (image = its index), at any
        stage including active inference. Finished images are kept; nothing is ever re-run."""
        if image is not None and (type(image) is not int or not 0<=image<4):
            raise JobConflict("Invalid image index")
        with self.transaction() as db:
            job=self._job(db,owner,jid)
            latest=self._latest(db,jid)
            if latest["operation"]!="run" or latest["phase"]!="submitted":
                raise JobConflict("Only a running generation may be canceled")
            key,fingerprint=job["action_key"],job["fingerprint"]
        # Native independently verifies the persisted creative route and batch
        # parent. Repeated requests write the same immutable marker.
        value=cancel_batch(owner,key,fingerprint) if image is None else cancel_batch(owner,key,fingerprint,image)
        if (type(value) is not dict or type(value.get("requested")) is not bool
                or value.get("confirmed") is not False):
            raise ValueError("Cancellation outcome unverified")
        if value["requested"]:
            # D1: keep the request on the receipt, so the status shows "requested" until the render settles.
            with self.transaction() as db:
                row = db.execute("SELECT cancel FROM jobs WHERE owner=? AND id=?", (owner, jid)).fetchone()
                old = json.loads(row["cancel"]) if row and row["cancel"] else None
                if image is None or (old is not None and old.get("images") is None):
                    images = None
                else:
                    images = sorted(set((old or {}).get("images") or []) | {image})
                db.execute("UPDATE jobs SET cancel=? WHERE owner=? AND id=?",
                           (json.dumps({"at": round(self.clock(), 3), "images": images}, separators=(",", ":")),
                            owner, jid))
        return {"id":jid,"requested":value["requested"],"confirmed":False,
                "status":"stop_requested" if value["requested"] else "not_requested"}

    def delete(self, owner, jid, operation_key):
        """Explicit asynchronous archive deletion; retries never run inference."""
        with self.transaction() as db:
            job=self._job(db,owner,jid)
            latest=self._latest(db,jid)
            existing=db.execute("""SELECT seq FROM attempts WHERE job_id=? AND operation='delete'
                AND operation_key=?""",(jid,operation_key)).fetchone()
            if existing:
                return self.view(job,latest)
            if latest["phase"]=="settled" and latest["native_status"]=="deleted":
                return self.view(job,latest)
            if latest["operation"]=="delete":
                if latest["phase"]=="submitted":
                    raise JobConflict("Poll the deletion receipt before retrying")
                if self.clock()-latest["created"]<60:
                    raise JobConflict("Deletion outcome uncertain; inspect original receipt")
            elif latest["phase"]!="settled" or latest["native_status"] not in ("succeeded","failed","canceled","partial"):
                # FMEA F0: a job the user already sees as failed (the server's checks ended) may be deleted;
                # the writer still refuses anything it cannot prove finished, and a missing record means
                # nothing was saved.
                now=self.clock()
                since=db.execute("SELECT MIN(created) AS t FROM attempts WHERE job_id=? AND operation_key LIKE ?",
                                 (jid, AUTO + "%")).fetchone()
                if self.view(job,latest,now,since["t"] if since is not None else None)["status"]!="failed":
                    raise JobConflict("Resolve the generation before deletion")
            seq=self._insert(db,jid,"delete",operation_key)
            payload={"action":"app_delete","owner":owner,"key":job["action_key"],
                     "requestHash":job["fingerprint"]}
        self._dispatch(seq,payload)
        return self.status(owner,jid,poll=False)

    def recover(self, owner, jid, recovery_key):
        # An explicit idempotent recovery operation can inspect/recover the
        # native reservation, never submit app_run again. Unknown dispatch
        # receipts remain uncertain. A fresh recovery key after a lost receipt
        # is allowed only after the dispatch grace period.
        with self.transaction() as db:
            job=self._job(db,owner,jid)
            latest=self._latest(db,jid)
            if latest["operation"]=="delete":
                if latest["phase"]=="settled" and latest["native_status"]=="deleted":
                    return self.view(job,latest)
                raise JobConflict("Resolve deletion using its own operation key")
            existing=db.execute("""SELECT seq FROM attempts WHERE job_id=? AND operation='recover'
                AND operation_key=?""",(jid,recovery_key)).fetchone()
            if existing:
                return self.view(job,latest)
            if latest["phase"]=="submitted":
                raise JobConflict("Poll the existing receipt before recovery")
            if latest["phase"]=="dispatching" and self.clock()-latest["created"]<60:
                raise JobConflict("Submission is not yet confirmed; inspect the original receipt")
            if latest["phase"]=="settled" and latest["native_status"] in TERMINAL:
                return self.view(job,latest)
            seq=self._insert(db,jid,"recover",recovery_key)
            payload={"action":"app_recover","owner":owner,"key":job["action_key"]}
        self._dispatch(seq,payload)
        return self.status(owner,jid,poll=False)
