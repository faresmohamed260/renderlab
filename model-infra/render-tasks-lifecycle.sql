-- FMEA 2026-12-12 (docs/architecture/RENDER-FMEA.md): render task ownership and observed lifecycle.
-- owner_boot: boot ID of the writer process that owns a direct task (NULL = released to the dispatcher).
-- stage/stage_at: last observed stage (claimed, gpu_accepted, rendering, recorded). error: diagnostic note.
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS owner_boot text CHECK (length(owner_boot) <= 64);
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS stage text CHECK (stage IN ('claimed','gpu_accepted','rendering','recorded'));
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS stage_at DOUBLE PRECISION;
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS error text CHECK (length(error) <= 500);
GRANT SELECT (stage, stage_at, error) ON renderlab_jobs.render_tasks TO renderlab_job_writer;
ALTER TABLE renderlab_jobs.render_pools ADD COLUMN IF NOT EXISTS start_limit_seconds integer CHECK (start_limit_seconds BETWEEN 10 AND 1800);
