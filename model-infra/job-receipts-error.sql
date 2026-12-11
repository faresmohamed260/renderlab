-- Owner 2026-12-11 (plain API): a failed job carries a reason code, shown as a fixed message.
-- Applied live as renderlab_job_error_reason. Additive: older API code ignores the new column.
BEGIN;
ALTER TABLE renderlab_jobs.attempts ADD COLUMN IF NOT EXISTS error text
    CHECK (error IS NULL OR (char_length(error) <= 200 AND jsonb_typeof(error::jsonb) = 'object'));
GRANT UPDATE (error) ON renderlab_jobs.attempts TO renderlab_job_writer;
-- Per-pool image time limit (about 5x a normal render); over it the worker stops ComfyUI and reports it.
ALTER TABLE renderlab_jobs.render_pools ADD COLUMN IF NOT EXISTS render_limit_seconds integer NOT NULL DEFAULT 300
    CHECK (render_limit_seconds BETWEEN 30 AND 1800);
COMMIT;
