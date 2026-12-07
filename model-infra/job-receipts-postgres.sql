-- New private receipt journal; apply once as an administrator.
-- The service role deliberately has NOLOGIN until credential provisioning.
BEGIN;
CREATE ROLE renderlab_job_writer NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE SCHEMA renderlab_jobs;
REVOKE ALL ON SCHEMA renderlab_jobs FROM PUBLIC, anon, authenticated, service_role;
CREATE TABLE renderlab_jobs.jobs (
    id text PRIMARY KEY CHECK (id ~ '^[0-9a-f]{32}$'),
    owner text NOT NULL CHECK (owner ~ '^supabase:[a-z0-9]{20}:[0-9a-f-]{36}$'),
    action_key text NOT NULL CHECK (char_length(action_key) BETWEEN 1 AND 200 AND length(btrim(action_key)) > 0),
    fingerprint text NOT NULL CHECK (fingerprint ~ '^[0-9a-f]{64}$'),
    created double precision NOT NULL,
    UNIQUE(owner, action_key)
);
CREATE TABLE renderlab_jobs.attempts (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    job_id text NOT NULL REFERENCES renderlab_jobs.jobs(id),
    operation text NOT NULL CHECK (operation IN ('run','recover')),
    operation_key text NOT NULL CHECK (char_length(operation_key) BETWEEN 1 AND 200),
    phase text NOT NULL CHECK (phase IN ('dispatching','submitted','uncertain','settled')),
    receipt text CHECK (receipt IS NULL OR char_length(receipt) BETWEEN 1 AND 256),
    native_status text CHECK (native_status IS NULL OR native_status IN ('succeeded','failed','canceled','deleted','reserved','running','queued','archive_pending','recoverable','partial','lost','expired','uncertain','deleting','skipped')),
    run_ids text NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(run_ids::jsonb) = 'array' AND jsonb_array_length(run_ids::jsonb) <= 4),
    created double precision NOT NULL,
    UNIQUE(job_id,operation,operation_key),
    CHECK (phase <> 'submitted' OR receipt IS NOT NULL)
);
CREATE INDEX attempts_latest ON renderlab_jobs.attempts(job_id,seq DESC);
CREATE TABLE renderlab_jobs.schema_version (version integer PRIMARY KEY CHECK (version=1));
INSERT INTO renderlab_jobs.schema_version VALUES (1);
REVOKE ALL ON ALL TABLES IN SCHEMA renderlab_jobs FROM PUBLIC, anon, authenticated, service_role;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA renderlab_jobs FROM PUBLIC, anon, authenticated, service_role;
ALTER TABLE renderlab_jobs.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE renderlab_jobs.attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE renderlab_jobs.schema_version ENABLE ROW LEVEL SECURITY;
CREATE POLICY job_read ON renderlab_jobs.jobs FOR SELECT TO renderlab_job_writer USING (true);
CREATE POLICY job_insert ON renderlab_jobs.jobs FOR INSERT TO renderlab_job_writer WITH CHECK (true);
CREATE POLICY attempt_read ON renderlab_jobs.attempts FOR SELECT TO renderlab_job_writer USING (true);
CREATE POLICY attempt_insert ON renderlab_jobs.attempts FOR INSERT TO renderlab_job_writer WITH CHECK (phase='dispatching' AND receipt IS NULL AND native_status IS NULL AND run_ids='[]');
CREATE POLICY attempt_update ON renderlab_jobs.attempts FOR UPDATE TO renderlab_job_writer USING (true) WITH CHECK (true);
CREATE POLICY version_read ON renderlab_jobs.schema_version FOR SELECT TO renderlab_job_writer USING (true);
GRANT USAGE ON SCHEMA renderlab_jobs TO renderlab_job_writer;
GRANT SELECT, INSERT ON renderlab_jobs.jobs, renderlab_jobs.attempts TO renderlab_job_writer;
GRANT UPDATE (phase,receipt,native_status,run_ids) ON renderlab_jobs.attempts TO renderlab_job_writer;
GRANT USAGE ON SEQUENCE renderlab_jobs.attempts_seq_seq TO renderlab_job_writer;
GRANT SELECT ON renderlab_jobs.schema_version TO renderlab_job_writer;
COMMIT;
