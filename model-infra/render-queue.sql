-- P4 parallel renders: render queue tables (render_queue.py) and role renderlab_render_queue.
-- Applied at M4 (2026-12-10). The role's LOGIN password is set separately from a SCRAM verifier
-- (auth-runtime/render_queue_credential.py); no password or verifier is stored here.
-- Additive: new tables only, in the existing private receipts schema. No user-facing grants.
-- Applied history. Superseded in part by render-queue-single-path.sql (single path, 2026-12-12): apply that
-- file AFTER this one (it drops renders_per_gpu and render_budget and narrows the phases).
BEGIN;
SELECT pg_advisory_xact_lock(726830094201);

CREATE TABLE IF NOT EXISTS renderlab_jobs.render_pools (
    id text PRIMARY KEY CHECK (id ~ '^[a-z0-9][a-z0-9-]{0,62}$'),
    gpu text NOT NULL CHECK (gpu IN ('T4','L4','A10G','L40S','A100-40GB','A100-80GB','H100','H200','B200')),
    max_gpus integer NOT NULL CHECK (max_gpus BETWEEN 0 AND 1000),
    renders_per_gpu integer NOT NULL CHECK (renders_per_gpu BETWEEN 1 AND 8),
    keep_warm_seconds integer NOT NULL CHECK (keep_warm_seconds BETWEEN 0 AND 3600),
    render_limit_seconds integer NOT NULL DEFAULT 60 CHECK (render_limit_seconds BETWEEN 30 AND 1800)
);
CREATE TABLE IF NOT EXISTS renderlab_jobs.render_budget (
    id integer PRIMARY KEY CHECK (id = 1),
    max_gpus integer NOT NULL CHECK (max_gpus BETWEEN 0 AND 1000)
);
CREATE TABLE IF NOT EXISTS renderlab_jobs.render_tasks (
    id text PRIMARY KEY,
    job_id text NOT NULL UNIQUE,
    owner text NOT NULL,
    action_key text NOT NULL DEFAULT '' CHECK (length(action_key) <= 200),
    pool text NOT NULL REFERENCES renderlab_jobs.render_pools(id),
    input_ref text NOT NULL,
    phase text NOT NULL CHECK (phase IN ('queued','dispatching','submitted','rendered','settled','uncertain','canceled')),
    call_id text,
    outcome text CHECK (outcome IS NULL OR outcome IN ('succeeded','failed','canceled','interrupted')),
    manifest text,
    created double precision NOT NULL,
    dispatched double precision,
    finished double precision
);
CREATE INDEX IF NOT EXISTS render_tasks_queued ON renderlab_jobs.render_tasks (pool, created) WHERE phase = 'queued';
CREATE UNIQUE INDEX IF NOT EXISTS render_tasks_action ON renderlab_jobs.render_tasks (owner, action_key) WHERE action_key <> '';
CREATE INDEX IF NOT EXISTS render_tasks_active ON renderlab_jobs.render_tasks (pool) WHERE phase IN ('dispatching','submitted','uncertain');

-- Owner decisions 2026-12-10: total 4 GPUs (D4); one pool per model (D10); keep warm 5 min (O1).
INSERT INTO renderlab_jobs.render_budget VALUES (1, 4) ON CONFLICT (id) DO NOTHING;
INSERT INTO renderlab_jobs.render_pools VALUES
    -- render limit (last column, owner 2026-12-11): ~2.5x the slowest measured GPU time, at least 30 s
    ('fibo-2', 'A10G', 4, 1, 300, 60),               -- FIBO Full 25.6 s, Lite 16.2 s
    ('birefnet', 'A10G', 4, 2, 300, 30),             -- 1.9 s
    ('kandinsky-imagesr-2', 'A10G', 4, 1, 300, 30)   -- 10.9 s; M2: 2 at once ran out of GPU memory
ON CONFLICT (id) DO NOTHING;

REVOKE ALL ON renderlab_jobs.render_pools, renderlab_jobs.render_budget, renderlab_jobs.render_tasks FROM PUBLIC, anon, authenticated;

-- Own role: render tables only. Settings (pools, budget) are read-only to it; tasks: read/insert/update,
-- never delete. No access to receipts, library, auth or deletion tables.
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'renderlab_render_queue') THEN
    CREATE ROLE renderlab_render_queue NOLOGIN NOINHERIT;
  END IF;
END $$;
ALTER ROLE renderlab_render_queue SET statement_timeout = '15s';
GRANT USAGE ON SCHEMA renderlab_jobs TO renderlab_render_queue;
GRANT SELECT ON renderlab_jobs.render_pools, renderlab_jobs.render_budget TO renderlab_render_queue;
GRANT SELECT, INSERT, UPDATE ON renderlab_jobs.render_tasks TO renderlab_render_queue;
-- Batches on one GPU and step previews (2026-12-11): tasks of one batch share a GPU slot (gpu_group);
-- the latest sampling step is shown to the user while a task renders.
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS gpu_group text CHECK (length(gpu_group) <= 200);
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS progress_step integer;
ALTER TABLE renderlab_jobs.render_tasks ADD COLUMN IF NOT EXISTS progress_total integer;
GRANT SELECT (progress_step, progress_total) ON renderlab_jobs.render_tasks TO renderlab_job_writer;
-- Stage 2 (2026-12-11): the API shows finished images while history records them. Read-only, these
-- columns only; the API filters by the verified session owner.
GRANT SELECT (id, owner, action_key, phase, outcome, manifest) ON renderlab_jobs.render_tasks TO renderlab_job_writer;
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
COMMIT;
