-- A9 part 3b account-worker database role (reference copy of remote migration renderlab_account_worker).
-- Requires account-lifecycle.sql. Created NOLOGIN; on 2026-12-09 (owner-approved) switched to LOGIN, CONNECTION LIMIT 3,
-- statement_timeout 15s, with a SCRAM verifier only (password generated locally, DPAPI + Modal secret). The role it can only call the worker steps below (no table access, no Auth/Storage tables).
CREATE ROLE renderlab_account_worker NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT USAGE ON SCHEMA renderlab_private TO renderlab_account_worker;

-- Export files to remove: one account's (deletion) or, with NULL, every expired one (7-day link ended).
CREATE FUNCTION renderlab_private.export_files(p_user uuid)
RETURNS TABLE (export_id uuid, artifact_ref text) LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
 SELECT e.id, e.artifact_ref FROM renderlab_private.account_exports e
  WHERE e.artifact_ref IS NOT NULL
    AND ((p_user IS NOT NULL AND e.user_id = p_user) OR (p_user IS NULL AND e.state = 'expired'))
  ORDER BY e.requested_at LIMIT 200;
$$;

-- An account with a deletion request never gets a new export: claim skips it, complete refuses it
-- (the worker then deletes the uploaded file and marks the export failed).
CREATE OR REPLACE FUNCTION renderlab_private.claim_export()
RETURNS TABLE (export_id uuid, user_id uuid) LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_id uuid;
BEGIN
 SELECT e.id INTO v_id FROM renderlab_private.account_exports e
  WHERE (e.state = 'requested' OR (e.state = 'building' AND e.updated_at < pg_catalog.now() - interval '1 hour'))
    AND NOT EXISTS (SELECT 1 FROM renderlab_private.account_deletions d WHERE d.user_id = e.user_id)
  ORDER BY e.requested_at LIMIT 1 FOR UPDATE SKIP LOCKED;
 IF v_id IS NULL THEN RETURN; END IF;
 UPDATE renderlab_private.account_exports e SET state = 'building', attempts = e.attempts + 1,
   updated_at = pg_catalog.now() WHERE e.id = v_id;
 RETURN QUERY SELECT e.id, e.user_id FROM renderlab_private.account_exports e WHERE e.id = v_id;
END $$;

CREATE OR REPLACE FUNCTION renderlab_private.complete_export(p_id uuid, p_ref text, p_size bigint, p_sha256 text)
RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_user uuid; v_expires timestamptz := pg_catalog.now() + interval '7 days';
BEGIN
 UPDATE renderlab_private.account_exports e SET state = 'ready', artifact_ref = p_ref, size_bytes = p_size,
   sha256 = p_sha256, ready_at = pg_catalog.now(), expires_at = v_expires, last_error = NULL,
   updated_at = pg_catalog.now()
  WHERE e.id = p_id AND e.state = 'building' AND p_ref = 'exports/' || e.user_id::text || '/' || e.id::text || '.zip'
    AND NOT EXISTS (SELECT 1 FROM renderlab_private.account_deletions d WHERE d.user_id = e.user_id)
  RETURNING e.user_id INTO v_user;
 IF v_user IS NULL THEN
  RAISE EXCEPTION 'renderlab_account: export not building, wrong file or account being deleted' USING ERRCODE = '55000';
 END IF;
 PERFORM renderlab_private.add_event(v_user, 'export_ready', NULL);
 RETURN v_expires;
END $$;

REVOKE ALL ON FUNCTION renderlab_private.export_files(uuid), renderlab_private.claim_export(),
 renderlab_private.complete_export(uuid,text,bigint,text) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION renderlab_private.claim_due_deletion(), renderlab_private.record_deletion_step(uuid,text,text),
 renderlab_private.finish_account_deletion(uuid), renderlab_private.account_snapshot(uuid),
 renderlab_private.claim_export(), renderlab_private.complete_export(uuid,text,bigint,text),
 renderlab_private.fail_export(uuid,text), renderlab_private.clear_export_artifact(uuid),
 renderlab_private.export_files(uuid) TO renderlab_account_worker;
