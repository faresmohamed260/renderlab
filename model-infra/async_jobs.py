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
# partial and deleted for batches and deletions) and, on failure, a code with a fixed message.
FAILURES = {
    "gpu_stopped": "The GPU stopped unexpectedly. Try again.",
    "render_error": "The render failed. Try again or change the settings.",
    "timed_out": "The render took too long and was stopped. Try again.",
    "no_output": "The render finished without an image. Try again.",
    "storage_unavailable": "Storage isn't responding, so the image couldn't be saved. Try again.",
    "not_published": "Your request didn't reach the GPU. Try again.",
    "not_started": "Could not start. Try again.",
    "not_finished": "Could not finish. Try again.",
    "not_confirmed": "We couldn't confirm this render. Try again.",
    "delete_not_confirmed": "We couldn't confirm the deletion. Try again.",
    "failed": "The render failed. Try again.",
}
NODE_TYPE = re.compile(r"[A-Za-z0-9_ .:+-]{1,64}")


def failure_of(value):
    """Reason of a failed native result, as stored: {"code", "node"?}. Never stores free text."""
    result = value.get("result") if isinstance(value, dict) else None
    err = result.get("error") if isinstance(result, dict) else None
    code = err.get("code") if isinstance(err, dict) else None
    note = {"code": code if code in FAILURES else "failed"}
    node = err.get("class_type") if isinstance(err, dict) else None
    if note["code"] == "render_error" and isinstance(node, str) and NODE_TYPE.fullmatch(node):
        note["node"] = node
    return json.dumps(note, separators=(",", ":"))


def public_error(stored):
    try:
        note = json.loads(stored) if stored else {}
    except ValueError:
        note = {}
    code = note.get("code") if note.get("code") in FAILURES else "failed"
    node = note.get("node")
    if code == "render_error" and isinstance(node, str) and NODE_TYPE.fullmatch(node):
        return {"code": code, "message": f"The render failed at step {node}. Try again or change the settings."}
    return {"code": code, "message": FAILURES[code]}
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
                j.fingerprint AS jj_fingerprint, j.created AS jj_created, a.*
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
        elif auto_since is not None and now is not None and now - auto_since > RESOLVE_SECONDS:
            # The server checked for a minute and still cannot confirm it: a plain failure, never a re-run.
            status, error = "failed", public_error('{"code":"not_confirmed"}')
        elif phase == "dispatching" and attempt["operation"] == "run":
            status = "queued"
        else:
            status = "running"  # submitted, or an unknown outcome the server is checking (auto-recover)
        value = {"id": job["id"], "key": job["action_key"], "status": status,
                 "runIds": json.loads(attempt["run_ids"]), "operation": attempt["operation"]}
        if error is not None:
            value["error"] = error
        return value

    def _dispatch(self, seq, payload):
        # Committed dispatching intent precedes any external call. If the
        # process dies here, the same action must NEVER be spawned again.
        try:
            receipt = self.transport.spawn(payload)
            if not isinstance(receipt, str) or not receipt or len(receipt)>256:
                raise ValueError("Invalid receipt")
        except Exception:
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
            db.execute("INSERT INTO jobs VALUES(?,?,?,?,?)",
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
            try:
                result=self.transport.poll(attempt["receipt"])
                native,ids=self._summary(result,job["fingerprint"])
                if attempt["operation"]=="delete" and (
                        native!="deleted" or original is None
                        or set(ids)!=set(json.loads(original["run_ids"]))):
                    raise ValueError("Deletion tombstone or original run identity unconfirmed")
            except Pending:
                if self.clock()-attempt["created"] < POLL_UNCERTAIN_AFTER:
                    return self._with_progress(job,attempt)
                # Even a remote built-in TimeoutError can look like an empty
                # poll. After the observation window, expose uncertainty, not
                # a fabricated failure or another generation.
                phase="uncertain"
            except Exception:
                # Native may have committed despite a failed/expired receipt.
                # Retain receipt for audit; require explicit recovery.
                phase,native,ids="uncertain",None,[]
            error=failure_of(result) if native=="failed" else None
            with self.transaction() as db:
                db.execute("""UPDATE attempts SET phase=?,native_status=?,run_ids=?,error=?
                    WHERE seq=? AND phase='submitted'""",
                    (phase,native,json.dumps(ids),error,attempt["seq"]))
                job,attempt=self._job(db,owner,jid),self._latest(db,jid)
        now=self.clock()
        if poll and attempt["operation"]!="delete" and self.unresolved(attempt,now):
            since=self._auto_since(jid)
            if since is None or now-since<=RESOLVE_SECONDS:
                try:  # app_recover only inspects the original; it never starts a render
                    self.recover(owner,jid,AUTO+str(int(now//AUTO_EVERY)))
                except JobConflict:
                    pass
                with self.read_transaction() as db:
                    job,attempt=self._job(db,owner,jid),self._latest(db,jid)
                since=self._auto_since(jid)
            return self.view(job,attempt,now,since)
        return self.view(job,attempt)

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
            if count==1:
                if (result.get("deleted") is not True or result.get("inputs")!=[]
                        or result.get("outputs")!=[] or "children" in result
                        or not isinstance(result.get("id"),str)):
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

    def cancel(self, owner, jid, cancel_batch):
        """Stop future batch children only; never kill an admitted GPU child."""
        with self.transaction() as db:
            job=self._job(db,owner,jid)
            latest=self._latest(db,jid)
            if latest["operation"]!="run" or latest["phase"]!="submitted":
                raise JobConflict("Only an admitted pending batch may request cancellation")
            key,fingerprint=job["action_key"],job["fingerprint"]
        # Native independently verifies the persisted creative route and batch
        # parent. Repeated requests write the same immutable marker.
        value=cancel_batch(owner,key,fingerprint)
        if (type(value) is not dict or type(value.get("requested")) is not bool
                or value.get("confirmed") is not False):
            raise ValueError("Cancellation outcome unverified")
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
