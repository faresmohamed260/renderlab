-- P1 library index (2026-12-09). A read model of committed history runs.
-- Source of truth stays the history volume (runs/<id>/meta.json); rows are
-- rebuilt from it by the single history writer (projection + reconcile).
-- Private: no anon/authenticated/service_role access. Writer role is NOLOGIN
-- until its credential is set separately; the API role only reads.
BEGIN;
SELECT pg_advisory_xact_lock(726830094202);
CREATE ROLE renderlab_library_writer NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE SCHEMA renderlab_library;
REVOKE ALL ON SCHEMA renderlab_library FROM PUBLIC, anon, authenticated, service_role;
CREATE TABLE renderlab_library.runs (
    id text PRIMARY KEY CHECK (id ~ '^[0-9]{8}-[0-9]{9}-[0-9a-f]{4}$'),
    owner text NOT NULL CHECK (length(owner) BETWEEN 1 AND 200),
    status text NOT NULL CHECK (length(status) BETWEEN 1 AND 40),
    view jsonb NOT NULL CHECK (jsonb_typeof(view) = 'object' AND view->>'id' = id),
    projected_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX runs_owner_id ON renderlab_library.runs (owner, id DESC);
CREATE TABLE renderlab_library.schema_version (version integer PRIMARY KEY CHECK (version=1));
INSERT INTO renderlab_library.schema_version VALUES (1);
ALTER TABLE renderlab_library.runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE renderlab_library.schema_version ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON ALL TABLES IN SCHEMA renderlab_library FROM PUBLIC, anon, authenticated, service_role;
-- Writer: the history app only.
GRANT USAGE ON SCHEMA renderlab_library TO renderlab_library_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON renderlab_library.runs TO renderlab_library_writer;
GRANT SELECT ON renderlab_library.schema_version TO renderlab_library_writer;
CREATE POLICY library_writer_all ON renderlab_library.runs FOR ALL TO renderlab_library_writer USING (true) WITH CHECK (true);
CREATE POLICY library_writer_version ON renderlab_library.schema_version FOR SELECT TO renderlab_library_writer USING (true);
-- Reader: the API's existing server-only role, SELECT only.
GRANT USAGE ON SCHEMA renderlab_library TO renderlab_job_writer;
GRANT SELECT ON renderlab_library.runs, renderlab_library.schema_version TO renderlab_job_writer;
CREATE POLICY library_api_read ON renderlab_library.runs FOR SELECT TO renderlab_job_writer USING (true);
CREATE POLICY library_api_version ON renderlab_library.schema_version FOR SELECT TO renderlab_job_writer USING (true);
COMMIT;
