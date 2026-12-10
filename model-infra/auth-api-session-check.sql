-- P4 phase 3 (2026-12-10): database session check for the production API.
-- The API verifies the Supabase ES256 token signature locally, then asks this function on every request
-- whether that exact session is still active (instant sign-out, ban, deletion, unconfirmed email, MFA).
-- Same rules as renderlab_private.session_active, minus auth.jwt() (the token is verified by the API).
-- Executable only by the API's job-receipt role; it can read nothing else in auth.
CREATE FUNCTION renderlab_private.api_session_active(p_session uuid, p_user uuid, p_aal text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
 SELECT COALESCE(
 p_session IS NOT NULL AND p_user IS NOT NULL AND p_aal IN ('aal1','aal2')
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
 ), false);
$$;
REVOKE ALL ON FUNCTION renderlab_private.api_session_active(uuid,uuid,text) FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE ON SCHEMA renderlab_private TO renderlab_job_writer;
GRANT EXECUTE ON FUNCTION renderlab_private.api_session_active(uuid,uuid,text) TO renderlab_job_writer;
