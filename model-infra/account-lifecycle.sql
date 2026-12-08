-- A9 part 3a account deletion and data export, database side (reference copy of remote migration
-- renderlab_account_lifecycle). Requires account-security.sql and account-profile.sql.
-- Owner decisions 2026-12-08: deletion = account locked at once, permanent delete after a 7-day grace period
-- unless cancelled; export = everything (profile, sign-in methods, security history, job history, original
-- images) as one zip behind a link that expires after 7 days.
-- The database owns request state, the lock, the account snapshot and safe worker steps. A trusted worker
-- (A9 part 3b, not built here) removes Modal history/R2 media and the Storage photo, builds export zips, and
-- calls the worker functions below. Worker functions are granted to nobody until that worker exists.
-- Never forced: finishing a deletion is refused while any job receipt is unsettled.

ALTER TABLE renderlab_private.security_events DROP CONSTRAINT security_events_event_check;
ALTER TABLE renderlab_private.security_events ADD CONSTRAINT security_events_event_check CHECK (event IN (
 'link_granted','unlink_granted','identity_linked','identity_linked_same_email','identity_unlinked',
 'signed_in','mfa_enabled','mfa_removed','recovery_codes_generated','recovery_code_used',
 'recovery_code_rejected','recovery_locked','session_revoked','other_sessions_revoked',
 'profile_updated','avatar_changed','avatar_removed','email_changed','password_changed',
 'deletion_requested','deletion_canceled','export_requested','export_ready'));

CREATE TABLE renderlab_private.account_deletions (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    state text NOT NULL DEFAULT 'scheduled' CHECK (state IN ('scheduled','purging')),
    requested_at timestamptz NOT NULL DEFAULT pg_catalog.now(),
    purge_after timestamptz NOT NULL,
    checkpoints jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(checkpoints) = 'object'),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error text CHECK (char_length(last_error) <= 500),
    updated_at timestamptz NOT NULL DEFAULT pg_catalog.now(),
    CHECK (purge_after >= requested_at + interval '7 days')
);
CREATE TABLE renderlab_private.account_exports (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    state text NOT NULL DEFAULT 'requested' CHECK (state IN ('requested','building','ready','failed','expired')),
    requested_at timestamptz NOT NULL DEFAULT pg_catalog.now(),
    ready_at timestamptz,
    expires_at timestamptz,
    artifact_ref text CHECK (artifact_ref ~ '^exports/[0-9a-f-]{36}/[0-9a-f-]{36}\.zip$'),
    size_bytes bigint CHECK (size_bytes > 0),
    sha256 text CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    last_error text CHECK (char_length(last_error) <= 500),
    updated_at timestamptz NOT NULL DEFAULT pg_catalog.now(),
    CHECK (state <> 'ready' OR (artifact_ref IS NOT NULL AND size_bytes IS NOT NULL AND sha256 IS NOT NULL
                                AND ready_at IS NOT NULL AND expires_at = ready_at + interval '7 days'))
);
-- One export in progress per account (repeat requests return it: idempotency, not a quota).
CREATE UNIQUE INDEX account_exports_one_active ON renderlab_private.account_exports (user_id)
 WHERE state IN ('requested','building');
CREATE INDEX account_exports_user ON renderlab_private.account_exports (user_id, requested_at DESC);
REVOKE ALL ON renderlab_private.account_deletions, renderlab_private.account_exports
 FROM PUBLIC, anon, authenticated, service_role;

-- Lock: an account with a deletion request has no active RenderLab session anywhere (host, RPCs, photo).
CREATE OR REPLACE FUNCTION renderlab_private.session_active(p_session uuid, p_user uuid, p_aal text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
 SELECT COALESCE(
 p_user IS NOT NULL AND p_user = auth.uid()
 AND p_session IS NOT NULL AND p_session::text = auth.jwt()->>'session_id'
 AND auth.jwt()->>'role' = 'authenticated'
 AND COALESCE(auth.jwt()->>'is_anonymous','false') = 'false'
 AND p_aal IN ('aal1','aal2') AND p_aal = auth.jwt()->>'aal'
 AND EXISTS (
 SELECT 1 FROM auth.sessions s JOIN auth.users u ON u.id=s.user_id
 WHERE s.id=p_session AND s.user_id=p_user
 AND (s.not_after IS NULL OR s.not_after>pg_catalog.now())
 AND s.oauth_client_id IS NULL AND u.deleted_at IS NULL
 AND u.email_confirmed_at IS NOT NULL AND NOT u.is_anonymous
 AND (u.banned_until IS NULL OR u.banned_until<=pg_catalog.now())
 AND (s.aal::text=p_aal OR (s.aal IS NULL AND p_aal='aal1'))
 AND (p_aal='aal2' OR NOT EXISTS
 (SELECT 1 FROM auth.mfa_factors f WHERE f.user_id=s.user_id AND f.status::text='verified'))
 AND NOT EXISTS (SELECT 1 FROM renderlab_private.account_deletions d WHERE d.user_id=s.user_id)
 ), false);
$$;

-- Caller check that still works for a locked account (status and cancel only): real session row,
-- AAL2 when 2-step is on, optionally signed in within 10 minutes.
CREATE FUNCTION renderlab_private.locked_caller(p_recent boolean)
RETURNS uuid LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
DECLARE
 v_user uuid := auth.uid();
 v_session uuid;
 v_aal text := auth.jwt()->>'aal';
 v_recent timestamptz;
BEGIN
 IF v_user IS NULL OR auth.jwt()->>'role' IS DISTINCT FROM 'authenticated'
    OR COALESCE(auth.jwt()->>'is_anonymous','false') <> 'false' THEN
  RAISE EXCEPTION 'renderlab_account: authentication required' USING ERRCODE = '42501';
 END IF;
 v_session := (auth.jwt()->>'session_id')::uuid;
 IF NOT EXISTS (SELECT 1 FROM auth.sessions s JOIN auth.users u ON u.id = s.user_id
   WHERE s.id = v_session AND s.user_id = v_user AND (s.not_after IS NULL OR s.not_after > pg_catalog.now())
   AND u.deleted_at IS NULL AND (u.banned_until IS NULL OR u.banned_until <= pg_catalog.now())
   AND COALESCE(s.aal::text, 'aal1') = v_aal
   AND (v_aal = 'aal2' OR NOT EXISTS (SELECT 1 FROM auth.mfa_factors f
        WHERE f.user_id = v_user AND f.status::text = 'verified'))) THEN
  RAISE EXCEPTION 'renderlab_account: active session required' USING ERRCODE = '42501';
 END IF;
 IF p_recent THEN
  SELECT max(GREATEST(c.created_at, c.updated_at)) INTO v_recent
    FROM auth.mfa_amr_claims c WHERE c.session_id = v_session;
  IF v_recent IS NULL OR v_recent < pg_catalog.now() - interval '10 minutes' THEN
   RAISE EXCEPTION 'renderlab_account: recent sign-in required' USING ERRCODE = '42501';
  END IF;
 END IF;
 RETURN v_session;
END $$;

-- Request deletion: recent sign-in (AAL2 with 2-step). Idempotent. Signs out every other device at once.
CREATE FUNCTION renderlab_private.request_deletion()
RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_session uuid; v_purge timestamptz;
BEGIN
 SELECT purge_after INTO v_purge FROM renderlab_private.account_deletions WHERE user_id = auth.uid();
 IF v_purge IS NOT NULL THEN
  PERFORM renderlab_private.locked_caller(false);
  RETURN v_purge;
 END IF;
 v_session := renderlab_private.caller_session(true);
 PERFORM 1 FROM auth.users WHERE id = auth.uid() FOR UPDATE;
 INSERT INTO renderlab_private.account_deletions (user_id, purge_after)
 VALUES (auth.uid(), pg_catalog.now() + interval '7 days')
 ON CONFLICT (user_id) DO NOTHING;
 DELETE FROM auth.sessions WHERE user_id = auth.uid() AND id <> v_session;
 PERFORM renderlab_private.add_event(auth.uid(), 'deletion_requested', NULL);
 SELECT purge_after INTO v_purge FROM renderlab_private.account_deletions WHERE user_id = auth.uid();
 RETURN v_purge;
END $$;

-- Cancel: allowed only before the purge starts; recent sign-in (AAL2 with 2-step) from a locked account.
CREATE FUNCTION renderlab_private.cancel_deletion()
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_state text;
BEGIN
 PERFORM renderlab_private.locked_caller(true);
 SELECT state INTO v_state FROM renderlab_private.account_deletions WHERE user_id = auth.uid() FOR UPDATE;
 IF v_state IS NULL THEN RETURN false; END IF;
 IF v_state <> 'scheduled' THEN
  RAISE EXCEPTION 'renderlab_account: deletion already in progress' USING ERRCODE = '55000';
 END IF;
 DELETE FROM renderlab_private.account_deletions WHERE user_id = auth.uid();
 PERFORM renderlab_private.add_event(auth.uid(), 'deletion_canceled', NULL);
 RETURN true;
END $$;

CREATE FUNCTION renderlab_private.deletion_status()
RETURNS TABLE (state text, requested_at timestamptz, purge_after timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 PERFORM renderlab_private.locked_caller(false);
 RETURN QUERY SELECT d.state, d.requested_at, d.purge_after
  FROM renderlab_private.account_deletions d WHERE d.user_id = auth.uid();
END $$;

-- Export request: recent sign-in (AAL2 with 2-step). Returns the in-progress request if there is one.
CREATE FUNCTION renderlab_private.request_export()
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_id uuid;
BEGIN
 PERFORM renderlab_private.caller_session(true);
 PERFORM 1 FROM auth.users WHERE id = auth.uid() FOR UPDATE;
 SELECT id INTO v_id FROM renderlab_private.account_exports
  WHERE user_id = auth.uid() AND state IN ('requested','building');
 IF v_id IS NOT NULL THEN RETURN v_id; END IF;
 INSERT INTO renderlab_private.account_exports (user_id) VALUES (auth.uid()) RETURNING id INTO v_id;
 PERFORM renderlab_private.add_event(auth.uid(), 'export_requested', NULL);
 RETURN v_id;
END $$;

CREATE FUNCTION renderlab_private.list_exports()
RETURNS TABLE (export_id uuid, state text, requested_at timestamptz, ready_at timestamptz,
               expires_at timestamptz, size_bytes bigint, sha256 text)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 PERFORM renderlab_private.caller_session(false);
 RETURN QUERY SELECT e.id, e.state, e.requested_at, e.ready_at, e.expires_at, e.size_bytes, e.sha256
  FROM renderlab_private.account_exports e WHERE e.user_id = auth.uid()
  ORDER BY e.requested_at DESC LIMIT 20;
END $$;

-- Account part of the export (no secrets: no password hash, no TOTP secrets, no code hashes, no tokens).
CREATE FUNCTION renderlab_private.account_snapshot(p_user uuid)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
 SELECT jsonb_build_object(
  'format', 'renderlab-account-export-v1',
  'generated_at', pg_catalog.now(),
  'account', (SELECT jsonb_build_object('user_id', u.id, 'email', u.email, 'email_confirmed_at', u.email_confirmed_at,
     'created_at', u.created_at, 'last_sign_in_at', u.last_sign_in_at,
     'has_password', COALESCE(u.encrypted_password, '') <> '') FROM auth.users u WHERE u.id = p_user),
  'profile', (SELECT jsonb_build_object('display_name', p.display_name, 'updated_at', p.updated_at)
     FROM renderlab_private.profiles p WHERE p.user_id = p_user),
  'profile_photo', (SELECT jsonb_build_object('path', o.name, 'updated_at', o.updated_at,
     'mimetype', o.metadata->>'mimetype', 'size', o.metadata->>'size')
     FROM storage.objects o WHERE o.bucket_id = 'avatars' AND o.name = p_user::text || '/avatar'),
  'sign_in_methods', COALESCE((SELECT jsonb_agg(jsonb_build_object('provider', i.provider,
     'email', i.identity_data->>'email', 'linked_at', i.created_at) ORDER BY i.created_at)
     FROM auth.identities i WHERE i.user_id = p_user), '[]'),
  'two_step', COALESCE((SELECT jsonb_agg(jsonb_build_object('type', f.factor_type, 'name', f.friendly_name,
     'status', f.status, 'created_at', f.created_at) ORDER BY f.created_at)
     FROM auth.mfa_factors f WHERE f.user_id = p_user), '[]'),
  'backup_codes_left', (SELECT count(*) FROM renderlab_private.recovery_codes c
     WHERE c.user_id = p_user AND c.consumed_at IS NULL),
  'devices', COALESCE((SELECT jsonb_agg(jsonb_build_object('signed_in_at', s.created_at, 'device', s.user_agent,
     'ip', pg_catalog.host(s.ip)) ORDER BY s.created_at) FROM auth.sessions s WHERE s.user_id = p_user), '[]'),
  'security_history', COALESCE((SELECT jsonb_agg(jsonb_build_object('event', e.event, 'detail', e.detail,
     'provider', e.provider, 'at', e.created_at) ORDER BY e.created_at)
     FROM renderlab_private.security_events e WHERE e.user_id = p_user), '[]'),
  'job_receipts', COALESCE((SELECT jsonb_agg(jsonb_build_object('job_id', j.id, 'created',
     pg_catalog.to_timestamp(j.created)) ORDER BY j.created) FROM renderlab_jobs.jobs j
     WHERE j.owner ~ ('^supabase:[a-z0-9]{20}:' || p_user::text || '$')), '[]'));
$$;

-- Worker steps (part 3b). Claims are resumable: a purge/build untouched for 1 hour is reclaimed.
CREATE FUNCTION renderlab_private.claim_due_deletion()
RETURNS uuid LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_user uuid;
BEGIN
 SELECT user_id INTO v_user FROM renderlab_private.account_deletions
  WHERE (state = 'scheduled' AND purge_after <= pg_catalog.now())
     OR (state = 'purging' AND updated_at < pg_catalog.now() - interval '1 hour')
  ORDER BY purge_after LIMIT 1 FOR UPDATE SKIP LOCKED;
 IF v_user IS NULL THEN RETURN NULL; END IF;
 UPDATE renderlab_private.account_deletions SET state = 'purging', attempts = attempts + 1,
   updated_at = pg_catalog.now() WHERE user_id = v_user;
 DELETE FROM auth.sessions WHERE user_id = v_user;
 RETURN v_user;
END $$;

CREATE FUNCTION renderlab_private.record_deletion_step(p_user uuid, p_step text, p_error text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 IF p_step NOT IN ('history','storage','exports') THEN
  RAISE EXCEPTION 'renderlab_account: unknown deletion step' USING ERRCODE = '22023';
 END IF;
 UPDATE renderlab_private.account_deletions SET updated_at = pg_catalog.now(),
   checkpoints = CASE WHEN p_error IS NULL THEN checkpoints || jsonb_build_object(p_step, pg_catalog.now())
                      ELSE checkpoints END,
   last_error = CASE WHEN p_error IS NULL THEN last_error ELSE left(p_step || ': ' || p_error, 500) END
  WHERE user_id = p_user AND state = 'purging';
 IF NOT FOUND THEN
  RAISE EXCEPTION 'renderlab_account: deletion not in progress' USING ERRCODE = '55000';
 END IF;
END $$;

-- Final step: only after the worker confirmed history, storage and export cleanup, no photo remains and
-- every job receipt is settled. Then the receipts and the Auth user go; the user row cascades everything else.
CREATE FUNCTION renderlab_private.finish_account_deletion(p_user uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_cp jsonb; v_owner text := '^supabase:[a-z0-9]{20}:' || p_user::text || '$';
BEGIN
 SELECT checkpoints INTO v_cp FROM renderlab_private.account_deletions
  WHERE user_id = p_user AND state = 'purging' FOR UPDATE;
 IF v_cp IS NULL THEN
  RAISE EXCEPTION 'renderlab_account: deletion not in progress' USING ERRCODE = '55000';
 END IF;
 IF NOT (v_cp ? 'history' AND v_cp ? 'storage' AND v_cp ? 'exports') THEN
  RAISE EXCEPTION 'renderlab_account: cleanup steps not confirmed' USING ERRCODE = '55000';
 END IF;
 IF EXISTS (SELECT 1 FROM storage.objects o WHERE o.bucket_id = 'avatars' AND o.name LIKE p_user::text || '/%') THEN
  RAISE EXCEPTION 'renderlab_account: profile photo still stored' USING ERRCODE = '55000';
 END IF;
 IF EXISTS (SELECT 1 FROM renderlab_private.account_exports e WHERE e.user_id = p_user AND e.artifact_ref IS NOT NULL) THEN
  RAISE EXCEPTION 'renderlab_account: export file still stored' USING ERRCODE = '55000';
 END IF;
 IF EXISTS (SELECT 1 FROM renderlab_jobs.jobs j
   JOIN LATERAL (SELECT a.phase FROM renderlab_jobs.attempts a WHERE a.job_id = j.id ORDER BY a.seq DESC LIMIT 1) l ON true
   WHERE j.owner ~ v_owner AND l.phase <> 'settled') THEN
  RAISE EXCEPTION 'renderlab_account: unsettled jobs need inspection' USING ERRCODE = '55000';
 END IF;
 DELETE FROM renderlab_jobs.attempts a USING renderlab_jobs.jobs j WHERE a.job_id = j.id AND j.owner ~ v_owner;
 DELETE FROM renderlab_jobs.jobs j WHERE j.owner ~ v_owner;
 DELETE FROM auth.users WHERE id = p_user;
 RETURN true;
END $$;

CREATE FUNCTION renderlab_private.claim_export()
RETURNS TABLE (export_id uuid, user_id uuid) LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_id uuid;
BEGIN
 SELECT e.id INTO v_id FROM renderlab_private.account_exports e
  WHERE e.state = 'requested' OR (e.state = 'building' AND e.updated_at < pg_catalog.now() - interval '1 hour')
  ORDER BY e.requested_at LIMIT 1 FOR UPDATE SKIP LOCKED;
 IF v_id IS NULL THEN RETURN; END IF;
 UPDATE renderlab_private.account_exports e SET state = 'building', attempts = e.attempts + 1,
   updated_at = pg_catalog.now() WHERE e.id = v_id;
 RETURN QUERY SELECT e.id, e.user_id FROM renderlab_private.account_exports e WHERE e.id = v_id;
END $$;

CREATE FUNCTION renderlab_private.complete_export(p_id uuid, p_ref text, p_size bigint, p_sha256 text)
RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_user uuid; v_expires timestamptz := pg_catalog.now() + interval '7 days';
BEGIN
 UPDATE renderlab_private.account_exports SET state = 'ready', artifact_ref = p_ref, size_bytes = p_size,
   sha256 = p_sha256, ready_at = pg_catalog.now(), expires_at = v_expires, last_error = NULL,
   updated_at = pg_catalog.now()
  WHERE id = p_id AND state = 'building' AND p_ref = 'exports/' || user_id::text || '/' || id::text || '.zip'
  RETURNING user_id INTO v_user;
 IF v_user IS NULL THEN
  RAISE EXCEPTION 'renderlab_account: export not building or wrong file' USING ERRCODE = '55000';
 END IF;
 PERFORM renderlab_private.add_event(v_user, 'export_ready', NULL);
 RETURN v_expires;
END $$;

CREATE FUNCTION renderlab_private.fail_export(p_id uuid, p_error text)
RETURNS void LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
 UPDATE renderlab_private.account_exports SET state = 'failed', last_error = left(p_error, 500),
   updated_at = pg_catalog.now() WHERE id = p_id AND state = 'building';
$$;

-- After the worker deleted an expired (or deletion-bound) export file.
CREATE FUNCTION renderlab_private.clear_export_artifact(p_id uuid)
RETURNS void LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
 UPDATE renderlab_private.account_exports SET artifact_ref = NULL, state = 'expired',
   updated_at = pg_catalog.now() WHERE id = p_id AND state IN ('ready','expired');
$$;

REVOKE ALL ON FUNCTION renderlab_private.locked_caller(boolean), renderlab_private.request_deletion(),
 renderlab_private.cancel_deletion(), renderlab_private.deletion_status(), renderlab_private.request_export(),
 renderlab_private.list_exports(), renderlab_private.account_snapshot(uuid), renderlab_private.claim_due_deletion(),
 renderlab_private.record_deletion_step(uuid,text,text), renderlab_private.finish_account_deletion(uuid),
 renderlab_private.claim_export(), renderlab_private.complete_export(uuid,text,bigint,text),
 renderlab_private.fail_export(uuid,text), renderlab_private.clear_export_artifact(uuid)
 FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION renderlab_private.request_deletion(), renderlab_private.cancel_deletion(),
 renderlab_private.deletion_status(), renderlab_private.request_export(), renderlab_private.list_exports()
 TO authenticated;

CREATE FUNCTION public.renderlab_account_deletion_request() RETURNS timestamptz LANGUAGE sql VOLATILE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT renderlab_private.request_deletion(); $$;
CREATE FUNCTION public.renderlab_account_deletion_cancel() RETURNS boolean LANGUAGE sql VOLATILE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT renderlab_private.cancel_deletion(); $$;
CREATE FUNCTION public.renderlab_account_deletion_status() RETURNS TABLE (state text, requested_at timestamptz,
 purge_after timestamptz) LANGUAGE sql STABLE SECURITY INVOKER SET search_path = ''
 AS $$ SELECT * FROM renderlab_private.deletion_status(); $$;
CREATE FUNCTION public.renderlab_export_request() RETURNS uuid LANGUAGE sql VOLATILE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT renderlab_private.request_export(); $$;
CREATE FUNCTION public.renderlab_exports() RETURNS TABLE (export_id uuid, state text, requested_at timestamptz,
 ready_at timestamptz, expires_at timestamptz, size_bytes bigint, sha256 text) LANGUAGE sql STABLE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT * FROM renderlab_private.list_exports(); $$;
REVOKE ALL ON FUNCTION public.renderlab_account_deletion_request(), public.renderlab_account_deletion_cancel(),
 public.renderlab_account_deletion_status(), public.renderlab_export_request(), public.renderlab_exports()
 FROM PUBLIC, anon, service_role;
GRANT EXECUTE ON FUNCTION public.renderlab_account_deletion_request(), public.renderlab_account_deletion_cancel(),
 public.renderlab_account_deletion_status(), public.renderlab_export_request(), public.renderlab_exports()
 TO authenticated;

-- Hourly: mark exports past their 7-day link as expired (the worker then deletes the file).
SELECT cron.schedule('renderlab-export-expiry', '23 * * * *', $job$
 UPDATE renderlab_private.account_exports SET state = 'expired', updated_at = now()
  WHERE state = 'ready' AND expires_at < now();
$job$);

NOTIFY pgrst, 'reload schema';
