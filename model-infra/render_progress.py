"""Read-only render progress for the API (PP1, PP4, PP8; owner decisions 2026-12-13).

Reads the render queue in Supabase (renderlab_jobs.render_tasks, written by the job writer) with the API's
existing read role, one statement per question, no locks, no writes. Replaces the old Modal-volume claim reads
(single path never wrote them; investigation finding G1). SQL is plain enough to run on SQLite in the tests.
"""
from render_queue import GPU_CALL_LIMIT_SECONDS

_T = "renderlab_jobs.render_tasks"
_COLUMNS = ("id, action_key, phase, stage, stage_at, progress_step, progress_total, outcome, error, created, pool, "
            "gpu_group, timeline")


class ProgressReads:
    """`statement()` yields a connection whose execute(sql, params) uses %s placeholders and returns rows that
    support row["column"] (library_index.LibraryReader in production)."""

    def __init__(self, database, clock=None):
        import time
        self.db, self.clock = database, clock or time.time

    def tasks(self, owner, keys):
        """This action's own task rows (owner from the verified session), by action key."""
        keys = [k for k in keys if isinstance(k, str) and 0 < len(k) <= 300]
        if not keys or not isinstance(owner, str) or not owner:
            return {}
        with self.db.statement() as db:
            rows = db.execute(f"SELECT {_COLUMNS} FROM {_T} WHERE owner=%s AND action_key IN "
                              f"({','.join(['%s'] * len(keys))})", (owner, *keys)).fetchall()
        return {r["action_key"]: dict(r) for r in rows}

    def waiting(self, row):
        """PP4 option B. For a call nobody's GPU has taken yet: is every GPU of its pool busy (our own durable
        evidence, same rule as RenderQueue.pool_full), and how many calls of that pool submitted EARLIER are still
        waiting (all owners; canceled and settled ones excluded). A confirmed count, never an execution position:
        Modal does not document its order (N3). Returns {"full": bool, "ahead": int}."""
        since = self.clock() - GPU_CALL_LIMIT_SECONDS
        group = row.get("gpu_group") or row["id"]
        with self.db.statement() as db:
            pool = db.execute("SELECT max_gpus FROM renderlab_jobs.render_pools WHERE id=%s",
                              (row["pool"],)).fetchone()
            busy = db.execute(f"""SELECT count(DISTINCT COALESCE(gpu_group, id)) AS n FROM {_T}
                WHERE pool=%s AND phase='submitted' AND stage IN ('gpu_accepted','rendering') AND stage_at > %s""",
                              (row["pool"], since)).fetchone()
            ahead = db.execute(f"""SELECT count(DISTINCT COALESCE(t.gpu_group, t.id)) AS n FROM {_T} t
                WHERE t.pool=%s AND t.created<%s AND COALESCE(t.gpu_group, t.id)<>%s
                AND t.phase IN ('dispatching','submitted') AND t.stage='claimed' AND t.created>%s
                AND NOT EXISTS (SELECT 1 FROM renderlab_jobs.render_cancels c
                                WHERE c.task_id=t.id AND c.superseded=0)""",
                               (row["pool"], row["created"], group, since)).fetchone()
        full = pool is not None and int(busy["n"]) >= int(pool["max_gpus"])
        return {"full": full, "ahead": int(ahead["n"])}

    def samples(self, pool, window):
        """The most recent successful renders of this model with a recorded timeline (PP3 evidence)."""
        if type(window) is not int or not 0 < window <= 500:
            raise ValueError("Invalid window")
        with self.db.statement() as db:
            rows = db.execute(f"""SELECT id, gpu_group, created, timeline FROM {_T}
                WHERE pool=%s AND phase='settled' AND outcome='succeeded' AND timeline IS NOT NULL
                ORDER BY finished DESC LIMIT %s""", (pool, window)).fetchall()
        return [dict(r) for r in rows]
