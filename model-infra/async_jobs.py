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
POLL_UNCERTAIN_AFTER = 9 * 3600  # native timeout is eight hours; queued work can still settle
RUN_ID = re.compile(r"\d{8}-\d{9}-[0-9a-f]{4}")
TERMINAL = frozenset({"succeeded", "failed", "canceled", "deleted"})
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

    def poll(self, receipt):
        import modal
        try:
            return modal.FunctionCall.from_id(receipt).get(timeout=0)
        except (TimeoutError, modal.exception.TimeoutError) as exc:
            # Expired outputs and execution timeouts subclass TimeoutError.
            # Neither is evidence that an output is merely pending.
            if type(exc) in (TimeoutError, modal.exception.TimeoutError):
                raise Pending() from None
            raise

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
                run_ids TEXT NOT NULL DEFAULT '[]', created REAL NOT NULL,
                UNIQUE(job_id,operation,operation_key))""")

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

    def _insert(self, db, jid, operation, key):
        return db.execute("""INSERT INTO attempts(job_id,operation,operation_key,phase,created)
            VALUES(?,?,?,'dispatching',?) RETURNING seq""",(jid,operation,key,self.clock())).fetchone()["seq"]

    @staticmethod
    def view(job, attempt):
        phase = attempt["phase"]
        native = attempt["native_status"]
        if phase == "dispatching":
            status = "submission_unknown"
        elif phase == "submitted":
            status = "submitted"
        elif phase == "settled" and native in TERMINAL:
            status = native
        else:
            status = "needs_recovery"
        return {"id": job["id"], "key": job["action_key"], "status": status,
                "nativeStatus": native, "runIds": json.loads(attempt["run_ids"]),
                "operation": attempt["operation"]}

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

    def status(self, owner, jid, *, poll=True):
        with self.transaction() as db:
            job=self._job(db,owner,jid)
            attempt=self._latest(db,jid)
        if poll and attempt["phase"]=="submitted":
            phase,native,ids="settled",None,[]
            try:
                result=self.transport.poll(attempt["receipt"])
                native,ids=self._summary(result,job["fingerprint"])
            except Pending:
                if self.clock()-attempt["created"] < POLL_UNCERTAIN_AFTER:
                    return self.view(job,attempt)
                # Even a remote built-in TimeoutError can look like an empty
                # poll. After the observation window, expose uncertainty, not
                # a fabricated failure or another generation.
                phase="uncertain"
            except Exception:
                # Native may have committed despite a failed/expired receipt.
                # Retain receipt for audit; require explicit recovery.
                phase="uncertain"
            with self.transaction() as db:
                db.execute("""UPDATE attempts SET phase=?,native_status=?,run_ids=?
                    WHERE seq=? AND phase='submitted'""",
                    (phase,native,json.dumps(ids),attempt["seq"]))
                return self.view(self._job(db,owner,jid),self._latest(db,jid))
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

    def recover(self, owner, jid, recovery_key):
        # An explicit idempotent recovery operation can inspect/recover the
        # native reservation, never submit app_run again. Unknown dispatch
        # receipts remain uncertain. A fresh recovery key after a lost receipt
        # is allowed only after the dispatch grace period.
        with self.transaction() as db:
            job=self._job(db,owner,jid)
            latest=self._latest(db,jid)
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
