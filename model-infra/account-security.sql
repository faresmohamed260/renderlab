-- A9 part 1 account security (reference copy of remote migration renderlab_account_security).
-- Backup (recovery) codes for 2-step, sessions/devices, security history with 1-year retention.
-- Requires account-linking-guard.sql (security_events) and auth-own-session-rpc.sql (session_active).
-- Supabase Auth has no recovery codes (docs: "Recovery codes are not supported"), so RenderLab owns them:
-- 10 random 80-bit codes, shown once, stored as SHA-256 hashes, single use, atomically replaced.
-- A code used at AAL1 removes the account's 2-step factors and signs out other sessions so the owner
-- can sign in and set up 2-step again. 5 wrong codes lock code entry for 15 minutes (brute-force
-- safeguard, not a usage limit).

CREATE EXTENSION IF NOT EXISTS pg_cron;

ALTER TABLE renderlab_private.security_events DROP CONSTRAINT security_events_event_check;
ALTER TABLE renderlab_private.security_events ADD CONSTRAINT security_events_event_check CHECK (event IN (
 'link_granted','unlink_granted','identity_linked','identity_linked_same_email','identity_unlinked',
 'signed_in','mfa_enabled','mfa_removed','recovery_codes_generated','recovery_code_used',
 'recovery_code_rejected','recovery_locked','session_revoked','other_sessions_revoked'));
ALTER TABLE renderlab_private.security_events ADD COLUMN detail text CHECK (char_length(detail) <= 200);
CREATE INDEX security_events_user_time ON renderlab_private.security_events (user_id, created_at DESC);
CREATE INDEX security_events_time ON renderlab_private.security_events (created_at);

CREATE TABLE renderlab_private.recovery_codes (
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    code_hash text NOT NULL CHECK (code_hash ~ '^[0-9a-f]{64}$'),
    consumed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT pg_catalog.now(),
    PRIMARY KEY (user_id, code_hash)
);
CREATE TABLE renderlab_private.recovery_attempts (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    failures integer NOT NULL DEFAULT 0 CHECK (failures >= 0),
    locked_until timestamptz
);
REVOKE ALL ON renderlab_private.recovery_codes, renderlab_private.recovery_attempts
 FROM PUBLIC, anon, authenticated, service_role;

-- Caller's own verified RenderLab session (AAL2 when 2-step is on), optionally signed in within 10 minutes.
CREATE FUNCTION renderlab_private.caller_session(p_recent boolean)
RETURNS uuid LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
DECLARE
 v_user uuid := auth.uid();
 v_session uuid;
 v_recent timestamptz;
BEGIN
 IF v_user IS NULL OR auth.jwt()->>'role' IS DISTINCT FROM 'authenticated' THEN
  RAISE EXCEPTION 'renderlab_account: authentication required' USING ERRCODE = '42501';
 END IF;
 v_session := (auth.jwt()->>'session_id')::uuid;
 IF NOT renderlab_private.session_active(v_session, v_user, auth.jwt()->>'aal') THEN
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

CREATE FUNCTION renderlab_private.add_event(p_user uuid, p_event text, p_detail text)
RETURNS void LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
 INSERT INTO renderlab_private.security_events (user_id, event, detail)
 VALUES (p_user, p_event, left(p_detail, 200));
$$;

-- Backup codes: needs recent sign-in at AAL2 with a verified factor. Replaces any earlier set.
CREATE FUNCTION renderlab_private.generate_recovery_codes()
RETURNS text[] LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE
 v_user uuid := auth.uid();
 v_codes text[] := '{}';
 v_raw text;
BEGIN
 PERFORM renderlab_private.caller_session(true);
 PERFORM 1 FROM auth.users WHERE id = v_user FOR UPDATE;
 IF NOT EXISTS (SELECT 1 FROM auth.mfa_factors WHERE user_id = v_user AND status::text = 'verified') THEN
  RAISE EXCEPTION 'renderlab_account: 2-step verification required' USING ERRCODE = '42501';
 END IF;
 DELETE FROM renderlab_private.recovery_codes WHERE user_id = v_user;
 DELETE FROM renderlab_private.recovery_attempts WHERE user_id = v_user;
 FOR i IN 1..10 LOOP
  v_raw := upper(encode(extensions.gen_random_bytes(10), 'hex'));
  INSERT INTO renderlab_private.recovery_codes (user_id, code_hash)
  VALUES (v_user, encode(extensions.digest(v_raw, 'sha256'), 'hex'));
  v_codes := v_codes || (substr(v_raw,1,5)||'-'||substr(v_raw,6,5)||'-'||substr(v_raw,11,5)||'-'||substr(v_raw,16,5));
 END LOOP;
 PERFORM renderlab_private.add_event(v_user, 'recovery_codes_generated', NULL);
 RETURN v_codes;
END $$;

-- Use a backup code from a signed-in AAL1 session. Wrong codes return false (never raise, so the
-- failure count commits). Success removes 2-step factors, all codes and every other session.
CREATE FUNCTION renderlab_private.use_recovery_code(p_code text)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE
 v_user uuid := auth.uid();
 v_session uuid;
 v_hash text;
 v_lock timestamptz;
 v_fail integer;
BEGIN
 IF v_user IS NULL OR auth.jwt()->>'role' IS DISTINCT FROM 'authenticated'
    OR COALESCE(auth.jwt()->>'is_anonymous','false') <> 'false' THEN
  RAISE EXCEPTION 'renderlab_account: authentication required' USING ERRCODE = '42501';
 END IF;
 v_session := (auth.jwt()->>'session_id')::uuid;
 IF NOT EXISTS (SELECT 1 FROM auth.sessions s JOIN auth.users u ON u.id = s.user_id
   WHERE s.id = v_session AND s.user_id = v_user AND (s.not_after IS NULL OR s.not_after > pg_catalog.now())
   AND u.deleted_at IS NULL AND (u.banned_until IS NULL OR u.banned_until <= pg_catalog.now())) THEN
  RAISE EXCEPTION 'renderlab_account: active session required' USING ERRCODE = '42501';
 END IF;
 PERFORM 1 FROM auth.users WHERE id = v_user FOR UPDATE;
 IF NOT EXISTS (SELECT 1 FROM auth.mfa_factors WHERE user_id = v_user AND status::text = 'verified') THEN
  RAISE EXCEPTION 'renderlab_account: 2-step verification is not on' USING ERRCODE = '22023';
 END IF;
 SELECT locked_until INTO v_lock FROM renderlab_private.recovery_attempts WHERE user_id = v_user;
 IF v_lock > pg_catalog.now() THEN
  RAISE EXCEPTION 'renderlab_account: too many wrong codes, try again later' USING ERRCODE = '42501';
 END IF;
 v_hash := encode(extensions.digest(upper(regexp_replace(COALESCE(p_code,''), '[^0-9A-Fa-f]', '', 'g')), 'sha256'), 'hex');
 UPDATE renderlab_private.recovery_codes SET consumed_at = pg_catalog.now()
  WHERE user_id = v_user AND code_hash = v_hash AND consumed_at IS NULL;
 IF NOT FOUND THEN
  INSERT INTO renderlab_private.recovery_attempts AS a (user_id, failures) VALUES (v_user, 1)
  ON CONFLICT (user_id) DO UPDATE SET failures = a.failures + 1, locked_until = NULL
  RETURNING failures INTO v_fail;
  PERFORM renderlab_private.add_event(v_user, 'recovery_code_rejected', NULL);
  IF v_fail >= 5 THEN
   UPDATE renderlab_private.recovery_attempts SET failures = 0,
    locked_until = pg_catalog.now() + interval '15 minutes' WHERE user_id = v_user;
   PERFORM renderlab_private.add_event(v_user, 'recovery_locked', NULL);
  END IF;
  RETURN false;
 END IF;
 DELETE FROM renderlab_private.recovery_attempts WHERE user_id = v_user;
 DELETE FROM auth.mfa_factors WHERE user_id = v_user;          -- trigger clears remaining codes
 DELETE FROM auth.sessions WHERE user_id = v_user AND id <> v_session;
 PERFORM renderlab_private.add_event(v_user, 'recovery_code_used', NULL);
 RETURN true;
END $$;

CREATE FUNCTION renderlab_private.list_sessions()
RETURNS TABLE (session_id uuid, signed_in_at timestamptz, last_active_at timestamptz,
               device text, ip text, aal text, is_current boolean)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_session uuid := renderlab_private.caller_session(false);
BEGIN
 RETURN QUERY SELECT s.id, s.created_at, COALESCE(s.refreshed_at::timestamptz, s.updated_at, s.created_at),
   left(s.user_agent, 200), pg_catalog.host(s.ip), COALESCE(s.aal::text, 'aal1'), s.id = v_session
  FROM auth.sessions s WHERE s.user_id = auth.uid()
   AND (s.not_after IS NULL OR s.not_after > pg_catalog.now()) AND s.oauth_client_id IS NULL
  ORDER BY 3 DESC;
END $$;

-- Signing other devices out is protective, so it needs an active session but not a recent sign-in.
CREATE FUNCTION renderlab_private.revoke_session(p_session uuid)
RETURNS boolean LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_session uuid := renderlab_private.caller_session(false);
BEGIN
 IF p_session IS NULL OR p_session = v_session THEN
  RAISE EXCEPTION 'renderlab_account: use sign out for this device' USING ERRCODE = '22023';
 END IF;
 DELETE FROM auth.sessions WHERE id = p_session AND user_id = auth.uid();
 IF NOT FOUND THEN RETURN false; END IF;
 PERFORM renderlab_private.add_event(auth.uid(), 'session_revoked', NULL);
 RETURN true;
END $$;

CREATE FUNCTION renderlab_private.revoke_other_sessions()
RETURNS integer LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_session uuid := renderlab_private.caller_session(false); v_count integer;
BEGIN
 DELETE FROM auth.sessions WHERE user_id = auth.uid() AND id <> v_session;
 GET DIAGNOSTICS v_count = ROW_COUNT;
 PERFORM renderlab_private.add_event(auth.uid(), 'other_sessions_revoked', v_count::text);
 RETURN v_count;
END $$;

CREATE FUNCTION renderlab_private.list_security_events(p_limit integer)
RETURNS TABLE (event text, detail text, provider text, occurred_at timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 PERFORM renderlab_private.caller_session(false);
 RETURN QUERY SELECT e.event, e.detail, e.provider, e.created_at FROM renderlab_private.security_events e
  WHERE e.user_id = auth.uid() AND e.created_at > pg_catalog.now() - interval '1 year'
  ORDER BY e.created_at DESC, e.id DESC LIMIT LEAST(GREATEST(COALESCE(p_limit, 50), 1), 200);
END $$;

-- History triggers on Supabase Auth tables. They must never block sign-in or 2-step changes,
-- so any failure is swallowed (the auth change still happens; only the history row is lost).
CREATE FUNCTION renderlab_private.record_session_insert()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 BEGIN
  PERFORM renderlab_private.add_event(NEW.user_id, 'signed_in', NEW.user_agent);
 EXCEPTION WHEN others THEN NULL;
 END;
 RETURN NEW;
END $$;
CREATE FUNCTION renderlab_private.record_factor_change()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 BEGIN
  IF TG_OP = 'UPDATE' AND NEW.status::text = 'verified' AND OLD.status::text IS DISTINCT FROM 'verified' THEN
   PERFORM renderlab_private.add_event(NEW.user_id, 'mfa_enabled', NEW.factor_type::text);
  ELSIF TG_OP = 'DELETE' AND OLD.status::text = 'verified' THEN
   PERFORM renderlab_private.add_event(OLD.user_id, 'mfa_removed', OLD.factor_type::text);
   IF NOT EXISTS (SELECT 1 FROM auth.mfa_factors WHERE user_id = OLD.user_id
                  AND status::text = 'verified' AND id <> OLD.id) THEN
    DELETE FROM renderlab_private.recovery_codes WHERE user_id = OLD.user_id;
   END IF;
  END IF;
 EXCEPTION WHEN others THEN NULL;
 END;
 RETURN NULL;
END $$;

REVOKE ALL ON FUNCTION renderlab_private.caller_session(boolean), renderlab_private.add_event(uuid,text,text),
 renderlab_private.generate_recovery_codes(), renderlab_private.use_recovery_code(text),
 renderlab_private.list_sessions(), renderlab_private.revoke_session(uuid), renderlab_private.revoke_other_sessions(),
 renderlab_private.list_security_events(integer), renderlab_private.record_session_insert(),
 renderlab_private.record_factor_change() FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION renderlab_private.generate_recovery_codes(), renderlab_private.use_recovery_code(text),
 renderlab_private.list_sessions(), renderlab_private.revoke_session(uuid), renderlab_private.revoke_other_sessions(),
 renderlab_private.list_security_events(integer) TO authenticated;

CREATE TRIGGER renderlab_session_history AFTER INSERT ON auth.sessions
 FOR EACH ROW EXECUTE FUNCTION renderlab_private.record_session_insert();
CREATE TRIGGER renderlab_factor_history AFTER UPDATE OR DELETE ON auth.mfa_factors
 FOR EACH ROW EXECUTE FUNCTION renderlab_private.record_factor_change();

-- Public RPC wrappers (invoker; authenticated only).
CREATE FUNCTION public.renderlab_recovery_codes_generate() RETURNS text[] LANGUAGE sql VOLATILE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT renderlab_private.generate_recovery_codes(); $$;
CREATE FUNCTION public.renderlab_recovery_code_use(p_code text) RETURNS boolean LANGUAGE sql VOLATILE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT renderlab_private.use_recovery_code(p_code); $$;
CREATE FUNCTION public.renderlab_sessions() RETURNS TABLE (session_id uuid, signed_in_at timestamptz,
 last_active_at timestamptz, device text, ip text, aal text, is_current boolean) LANGUAGE sql STABLE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT * FROM renderlab_private.list_sessions(); $$;
CREATE FUNCTION public.renderlab_session_revoke(p_session uuid) RETURNS boolean LANGUAGE sql VOLATILE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT renderlab_private.revoke_session(p_session); $$;
CREATE FUNCTION public.renderlab_sessions_revoke_others() RETURNS integer LANGUAGE sql VOLATILE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT renderlab_private.revoke_other_sessions(); $$;
CREATE FUNCTION public.renderlab_security_events(p_limit integer DEFAULT 50) RETURNS TABLE (event text,
 detail text, provider text, occurred_at timestamptz) LANGUAGE sql STABLE SECURITY INVOKER SET search_path = ''
 AS $$ SELECT * FROM renderlab_private.list_security_events(p_limit); $$;
REVOKE ALL ON FUNCTION public.renderlab_recovery_codes_generate(), public.renderlab_recovery_code_use(text),
 public.renderlab_sessions(), public.renderlab_session_revoke(uuid), public.renderlab_sessions_revoke_others(),
 public.renderlab_security_events(integer) FROM PUBLIC, anon, service_role;
GRANT EXECUTE ON FUNCTION public.renderlab_recovery_codes_generate(), public.renderlab_recovery_code_use(text),
 public.renderlab_sessions(), public.renderlab_session_revoke(uuid), public.renderlab_sessions_revoke_others(),
 public.renderlab_security_events(integer) TO authenticated;

-- 1-year security-history retention; expired link grants removed. Daily at 03:17 UTC.
SELECT cron.schedule('renderlab-security-retention', '17 3 * * *', $job$
 DELETE FROM renderlab_private.security_events WHERE created_at < now() - interval '1 year';
 DELETE FROM renderlab_private.link_grants WHERE expires_at < now();
 DELETE FROM renderlab_private.recovery_attempts WHERE failures = 0 AND (locked_until IS NULL OR locked_until < now());
$job$);

NOTIFY pgrst, 'reload schema';
