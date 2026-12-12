-- Single-path render design (2026-12-12): docs/architecture/SINGLE-PATH-RENDER-DESIGN.md.
-- NOT APPLIED YET. Apply at P7 in the same window as the writer and renderlab-render deploy: the new code
-- inserts pool settings without renders_per_gpu and never reads render_budget.
-- All render task rows are disposable test data (owner 2026-12-11). Nothing here starts or re-runs a render.
BEGIN;
SELECT pg_advisory_xact_lock(726830094201);

-- Owner decision 1: one render per GPU container for every model (BiRefNet was 2).
ALTER TABLE renderlab_jobs.render_pools DROP COLUMN IF EXISTS renders_per_gpu;

-- Owner decision 4: no cross-pool GPU budget (per-pool max_gpus = Modal max_containers; $30 workspace limit).
DROP TABLE IF EXISTS renderlab_jobs.render_budget;

-- Owner decisions 3/5: no waiting list or dispatcher in our database. Rows left in queue-only phases are test
-- data; they are closed (never started, never re-run).
UPDATE renderlab_jobs.render_tasks SET phase = 'settled', outcome = 'interrupted',
       finished = extract(epoch FROM now())
 WHERE phase IN ('queued', 'uncertain');
UPDATE renderlab_jobs.render_tasks SET phase = 'settled' WHERE phase = 'canceled';
ALTER TABLE renderlab_jobs.render_tasks DROP CONSTRAINT IF EXISTS render_tasks_phase_check;
ALTER TABLE renderlab_jobs.render_tasks ADD CONSTRAINT render_tasks_phase_check
    CHECK (phase IN ('dispatching', 'submitted', 'rendered', 'settled'));
DROP INDEX IF EXISTS renderlab_jobs.render_tasks_queued;
DROP INDEX IF EXISTS renderlab_jobs.render_tasks_active;
CREATE INDEX IF NOT EXISTS render_tasks_active ON renderlab_jobs.render_tasks (pool)
    WHERE phase IN ('dispatching', 'submitted');

COMMIT;
