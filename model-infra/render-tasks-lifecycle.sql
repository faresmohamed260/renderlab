-- FMEA 2026-12-12 (docs/architecture/RENDER-FMEA.md): render task ownership and observed lifecycle.
-- owner_boot: boot ID of the writer process that owns a direct task (NULL = released to the dispatcher).
-- stage/stage_at: last observed stage (claimed, gpu_accepted, rendering, recorded). error: diagnostic note.
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS owner_boot text CHECK (length(owner_boot) <= 64);
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS stage text CHECK (stage IN ('claimed','gpu_accepted','rendering','recorded'));
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS stage_at DOUBLE PRECISION;
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS error text CHECK (length(error) <= 500);
GRANT SELECT (stage, stage_at, error) ON renderlab_jobs.render_tasks TO renderlab_job_writer;
ALTER TABLE renderlab_jobs.render_pools ADD COLUMN IF NOT EXISTS start_limit_seconds integer CHECK (start_limit_seconds BETWEEN 10 AND 1800);
-- FMEA 2026-12-12 (dispatcher retry loop): a failed recording is retried with persisted, bounded backoff.
-- record_attempts: failed recordings so far; record_after: no new try before this time; record_note: last reason.
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS record_attempts integer NOT NULL DEFAULT 0 CHECK (record_attempts >= 0);
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS record_after DOUBLE PRECISION;
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS record_note text CHECK (length(record_note) <= 120);
GRANT SELECT (record_attempts, record_note) ON renderlab_jobs.render_tasks TO renderlab_job_writer;
-- FMEA X6 crash-loop breaker (2026-12-12): failed GPU starts in a row and the pause end (render_queue.BREAKER_*).
ALTER TABLE renderlab_jobs.render_pools ADD COLUMN IF NOT EXISTS start_failures integer NOT NULL DEFAULT 0 CHECK (start_failures >= 0);
ALTER TABLE renderlab_jobs.render_pools ADD COLUMN IF NOT EXISTS paused_until DOUBLE PRECISION;
GRANT UPDATE (start_failures, paused_until) ON renderlab_jobs.render_pools TO renderlab_render_queue;
