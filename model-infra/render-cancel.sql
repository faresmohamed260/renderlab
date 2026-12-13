-- D1 (owner 2026-12-13): Supabase-backed cancellation. docs/architecture/P3-CLOSURE-PLAN.md#1b.
-- NOT APPLIED YET. Apply at P7 right after render-queue-single-path.sql and BEFORE the API/writer deploy (the new
-- API reads jobs.cancel; the new writer reads render_cancels). Additive only: nothing is started, re-run or deleted.
BEGIN;
SELECT pg_advisory_xact_lock(726830094201);

-- The user's cancel decision, saved before the GPU's R2 stop marker. A row may precede its task row (a cancel in
-- the first moment); the GPU-start claim reads it under the same queue lock and then starts no GPU.
CREATE TABLE IF NOT EXISTS renderlab_jobs.render_cancels (
    task_id text PRIMARY KEY CHECK (task_id ~ '^[0-9a-f]{32}$'),
    owner text NOT NULL CHECK (char_length(owner) BETWEEN 1 AND 256),
    requested double precision NOT NULL,
    delivered double precision,            -- the R2 stop marker exists (the GPU's only signal)
    superseded integer NOT NULL DEFAULT 0 CHECK (superseded IN (0, 1))  -- a system stop decided first
);
CREATE INDEX IF NOT EXISTS render_cancels_undelivered ON renderlab_jobs.render_cancels (requested)
    WHERE delivered IS NULL AND superseded = 0;
GRANT SELECT, INSERT ON renderlab_jobs.render_cancels TO renderlab_render_queue;
GRANT UPDATE (delivered, superseded) ON renderlab_jobs.render_cancels TO renderlab_render_queue;

-- Requested vs confirmed on the user's receipt: {"at": epoch, "images": null (all) | [index, ...]}.
ALTER TABLE renderlab_jobs.jobs ADD COLUMN IF NOT EXISTS cancel text
    CHECK (cancel IS NULL OR (char_length(cancel) <= 200 AND jsonb_typeof(cancel::jsonb) = 'object'));
GRANT UPDATE (cancel) ON renderlab_jobs.jobs TO renderlab_job_writer;

COMMIT;
