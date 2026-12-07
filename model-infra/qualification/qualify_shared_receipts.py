"""Opt-in live PostgreSQL receipt qualification; synthetic transport, no GPU.

Run only against an empty approved receipt schema using restricted credentials
from the operator environment. Leaves exact synthetic rows for administrator
verification and cleanup; no destructive SQL or credential output.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from async_jobs import JobConflict, JobMissing, Pending
from managed_batch import digest
from postgres_jobs import PostgresJobStore


class SyntheticTransport:
    def __init__(self, root, plan):
        self.root, self.plan = root, plan

    def spawn(self, payload):
        # Atomic exclusive marker proves only one submission across processes.
        assert payload["owner"] == self.plan["owner"]
        assert payload["key"] == self.plan["key"]
        assert payload["action"] == "app_run"
        with (self.root / "spawn-once").open("x", encoding="utf-8") as f:
            f.write("synthetic-only")
            f.flush()
            os.fsync(f.fileno())
        time.sleep(1)
        return "synthetic-receipt-" + self.plan["key"]

    def poll(self, receipt):
        assert receipt == "synthetic-receipt-" + self.plan["key"]
        if not (self.root / "settled").exists():
            raise Pending()
        return {"route": {"requestHash": digest(self.plan["request"])},
                "status": "succeeded",
                "result": {"id": self.plan["run"]}}


def make_store(root, plan):
    return PostgresJobStore(
        dsn=os.environ["RENDERLAB_AUTH_JOB_DSN"],
        project_ref=os.environ["RENDERLAB_SUPABASE_REF"],
        expected_host=os.environ["RENDERLAB_AUTH_JOB_DB_HOST"],
        ca_file=os.environ["RENDERLAB_AUTH_JOB_DB_CA"],
        transport=SyntheticTransport(root, plan),
    )


def child(root, mode):
    plan = json.loads((root / "plan.json").read_text())
    store = make_store(root, plan)
    payload = {"action": "app_run", "owner": plan["owner"],
               "key": plan["key"], "request": plan["request"]}
    if mode.startswith("submit-"):
        (root / (mode + ".ready")).touch()
        deadline = time.monotonic() + 20
        while not (root / "start").exists():
            if time.monotonic() > deadline:
                raise RuntimeError("Start barrier timed out")
            time.sleep(.05)
        view = store.submit(payload)
        (root / (mode + ".json")).write_text(json.dumps(view))
    elif mode == "restart":
        one = json.loads((root / "submit-1.json").read_text())
        two = json.loads((root / "submit-2.json").read_text())
        jid = one["id"]
        assert jid == two["id"]
        assert store.status(plan["owner"], jid)["status"] == "submitted"
        assert store.submit(payload)["id"] == jid
        try:
            store.submit({**payload, "request": {"different": True}})
        except JobConflict:
            pass
        else:
            raise AssertionError("Changed input accepted")
        try:
            store.status(plan["foreign"], jid)
        except JobMissing:
            pass
        else:
            raise AssertionError("Foreign receipt visible")
        try:
            store.recover(plan["foreign"], jid, "foreign-recovery")
        except JobMissing:
            pass
        else:
            raise AssertionError("Foreign recovery allowed")
        (root / "settled").touch()
        result = store.status(plan["owner"], jid)
        assert result["status"] == "succeeded" and result["runIds"] == [plan["run"]]
        assert store.recover(plan["owner"], jid, "terminal-recovery") == result
        with store.transaction() as db:
            rows = db.execute("SELECT operation,phase,native_status FROM attempts WHERE job_id=?", (jid,)).fetchall()
            assert rows == [{"operation": "run", "phase": "settled", "native_status": "succeeded"}]
        # Use savepoints to assert actual restricted role privileges without
        # changing a row even if the policy is misconfigured.
        import psycopg
        with store.transaction() as db:
            for sql, params in [
                ("DELETE FROM attempts WHERE job_id=?", (jid,)),
                ("UPDATE jobs SET owner=owner WHERE id=?", (jid,)),
                ("UPDATE attempts SET operation_key=operation_key WHERE job_id=?", (jid,)),
                ("SELECT count(*) FROM auth.users", ()),
            ]:
                db.execute("SAVEPOINT privilege_test")
                denied = False
                try:
                    db.execute(sql, params)
                except psycopg.errors.InsufficientPrivilege:
                    denied = True
                finally:
                    db.execute("ROLLBACK TO SAVEPOINT privilege_test")
                    db.execute("RELEASE SAVEPOINT privilege_test")
                assert denied, "Restricted role unexpectedly allowed operation"
        (root / "verified.json").write_text(json.dumps({
            "jobId": jid, "owner": plan["owner"], "key": plan["key"],
            "attempts": 1, "sameReceipt": True, "restartPending": True,
            "changedInputDenied": True, "foreignDenied": True,
            "terminalRecoveryNoDispatch": True, "restrictedWritesDenied": True,
            "syntheticTransport": True,
        }, indent=2))
    else:
        raise ValueError("Unknown qualification mode")


def main(root):
    root.mkdir(parents=True, exist_ok=False)
    ref = os.environ["RENDERLAB_SUPABASE_REF"]
    plan = {"owner": "supabase:" + ref + ":" + str(uuid.uuid4()),
            "foreign": "supabase:" + ref + ":" + str(uuid.uuid4()),
            "key": "shared-receipt-qa-" + uuid.uuid4().hex,
            "request": {"appId": "synthetic-receipt-only", "values": {}},
            "run": "20261207-123456789-abcd"}
    (root / "plan.json").write_text(json.dumps(plan))
    store = make_store(root, plan)
    with store.transaction() as db:
        assert db.execute("SELECT count(*) AS n FROM jobs").fetchone()["n"] == 0
        assert db.execute("SELECT count(*) AS n FROM attempts").fetchone()["n"] == 0
    command = [sys.executable, str(Path(__file__).resolve()), str(root)]
    children = [subprocess.Popen(command + ["--child", m])
                for m in ("submit-1", "submit-2")]
    try:
        deadline = time.monotonic() + 25
        while not all((root / (m + ".ready")).exists() for m in ("submit-1", "submit-2")):
            if any(p.poll() is not None for p in children) or time.monotonic() > deadline:
                raise RuntimeError("Worker readiness failed")
            time.sleep(.05)
        (root / "start").touch()
        for p in children:
            assert p.wait(timeout=30) == 0
        print("Two independent submit processes returned one durable job ID", flush=True)
        subprocess.run(command + ["--child", "restart"], check=True, timeout=60)
        print("Fresh process restored pending receipt and settled it; duplicate, foreign access, terminal recovery and restricted-role permissions passed", flush=True)
        print("Synthetic transport only; exact verification evidence saved for cleanup", flush=True)
    finally:
        for p in children:
            if p.poll() is None:
                p.terminate()
                p.wait(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--child")
    args = parser.parse_args()
    try:
        child(args.root, args.child) if args.child else main(args.root)
    except Exception as exc:
        # Never print DSNs, environment variables or provider credentials.
        print("Qualification failed:", type(exc).__name__, getattr(exc, "sqlstate", None), file=sys.stderr)
        raise SystemExit(1)
