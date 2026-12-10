-- B3 media delivery (2026-12-10): library index v2.
-- runs.objects: {file: R2 object key} for every input/output, projected by the single history writer,
--   so the API can sign a link for exactly that object without touching the writer.
-- derivatives: WebP thumbnails/previews written by the parallel media_derive function under its own
--   role (the writer stays the only writer of runs). Rows cascade away when a run row is removed.
-- Private: no anon/authenticated/service_role access. The media role is NOLOGIN until its credential is set.
BEGIN;
SELECT pg_advisory_xact_lock(726830094202);
ALTER TABLE renderlab_library.runs ADD COLUMN objects jsonb NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(objects) = 'object');
CREATE TABLE renderlab_library.derivatives (
    run_id text NOT NULL REFERENCES renderlab_library.runs(id) ON DELETE CASCADE,
    file text NOT NULL CHECK (file ~ '^(input|out)-[a-z0-9_-]+\.(png|jpe?g|webp)$'),
    kind text NOT NULL CHECK (kind IN ('thumb', 'preview')),
    key text NOT NULL CHECK (key ~ '^v1/history/[0-9]{8}-[0-9]{9}-[0-9a-f]{4}/(input|out)-[a-z0-9_-]+_(thumb|preview)\.webp$'),
    width integer NOT NULL CHECK (width BETWEEN 1 AND 4096),
    height integer NOT NULL CHECK (height BETWEEN 1 AND 4096),
    bytes integer NOT NULL CHECK (bytes BETWEEN 1 AND 20000000),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, file, kind)
);
ALTER TABLE renderlab_library.derivatives ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON renderlab_library.derivatives FROM PUBLIC, anon, authenticated, service_role;
-- Additive only: schema_version stays 1, so the deployed API keeps working until it is redeployed
-- (old code ignores the new column and table; a missing column in new code falls back to the writer).
-- Media worker: reads runs (keys, status), owns derivatives only.
CREATE ROLE renderlab_media_writer NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT USAGE ON SCHEMA renderlab_library TO renderlab_media_writer;
GRANT SELECT ON renderlab_library.runs, renderlab_library.schema_version TO renderlab_media_writer;
GRANT SELECT, INSERT, UPDATE, DELETE ON renderlab_library.derivatives TO renderlab_media_writer;
CREATE POLICY media_read_runs ON renderlab_library.runs FOR SELECT TO renderlab_media_writer USING (true);
CREATE POLICY media_version ON renderlab_library.schema_version FOR SELECT TO renderlab_media_writer USING (true);
CREATE POLICY media_derivatives ON renderlab_library.derivatives FOR ALL TO renderlab_media_writer USING (true) WITH CHECK (true);
-- API: reads derivatives too.
GRANT SELECT ON renderlab_library.derivatives TO renderlab_job_writer;
CREATE POLICY library_api_derivatives ON renderlab_library.derivatives FOR SELECT TO renderlab_job_writer USING (true);
COMMIT;
