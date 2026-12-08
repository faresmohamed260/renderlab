-- Applied live as renderlab_receipt_management_v2 (20261208162734).
-- Registered migration additionally used short timeouts and idle/session guards.
-- Historical isolated-test SQL; do not reapply to live schema v2.
-- Requires upgraded schema-compatible API host and native app_delete handler.
-- Quiesce older API instances before applying. Do not grant additional privileges.
BEGIN;
SELECT pg_advisory_xact_lock(726830094201);
DO $migration$
BEGIN
    IF (SELECT count(*) FROM renderlab_jobs.schema_version WHERE version=1) <> 1 THEN
        RAISE EXCEPTION 'Expected receipt schema version 1';
    END IF;
END $migration$;
ALTER TABLE renderlab_jobs.attempts DROP CONSTRAINT attempts_operation_check;
ALTER TABLE renderlab_jobs.attempts ADD CONSTRAINT attempts_operation_check
    CHECK (operation IN ('run','recover','delete'));
ALTER TABLE renderlab_jobs.schema_version DROP CONSTRAINT schema_version_version_check;
UPDATE renderlab_jobs.schema_version SET version=2 WHERE version=1;
ALTER TABLE renderlab_jobs.schema_version ADD CONSTRAINT schema_version_version_check CHECK (version=2);
COMMIT;
