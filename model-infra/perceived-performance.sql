-- Perceived Performance PP1/PP2/PP4 (owner 2026-12-13). docs/architecture/PERCEIVED-PERFORMANCE.md.
-- NOT APPLIED YET. Apply at P7 after render-queue-single-path.sql and render-cancel.sql, BEFORE the writer/API
-- deploy (the writer writes timeline; the API reads it). Additive only: nothing is started, re-run or deleted.
BEGIN;
SELECT pg_advisory_xact_lock(726830094201);

-- PP2: first time each lifecycle event was seen, per image (JSON object of epoch seconds; at most 9 keys).
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS timeline text
    CHECK (timeline IS NULL OR (char_length(timeline) <= 1000 AND jsonb_typeof(timeline::jsonb) = 'object'));

-- PP1/PP3/PP4: the API's existing read role (renderlab_job_writer, SELECT only here) reads the columns it needs.
GRANT SELECT (created, pool, gpu_group, timeline, finished) ON renderlab_jobs.render_tasks TO renderlab_job_writer;
GRANT SELECT (id, max_gpus) ON renderlab_jobs.render_pools TO renderlab_job_writer;
GRANT SELECT (task_id, superseded) ON renderlab_jobs.render_cancels TO renderlab_job_writer;

-- PP4 waiting count (per poll, only while a call waits) and PP3 samples (only once an ETA policy is approved).
CREATE INDEX IF NOT EXISTS render_tasks_waiting ON renderlab_jobs.render_tasks (pool, created)
    WHERE phase IN ('dispatching', 'submitted') AND stage = 'claimed';
CREATE INDEX IF NOT EXISTS render_tasks_samples ON renderlab_jobs.render_tasks (pool, finished DESC)
    WHERE phase = 'settled' AND outcome = 'succeeded' AND timeline IS NOT NULL;

COMMIT;
