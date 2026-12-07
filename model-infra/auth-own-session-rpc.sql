-- Reference copy of remote migration 20261207130914, renderlab_own_session_rpc.
-- Applied after auth-session-reader.sql. No direct database runtime login needed.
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
 ), false);
$$;
REVOKE ALL ON FUNCTION renderlab_private.session_active(uuid,uuid,text) FROM PUBLIC, anon, service_role, renderlab_session_reader;
REVOKE ALL ON SCHEMA renderlab_private FROM renderlab_session_reader;
GRANT USAGE ON SCHEMA renderlab_private TO authenticated;
GRANT EXECUTE ON FUNCTION renderlab_private.session_active(uuid,uuid,text) TO authenticated;
CREATE FUNCTION public.renderlab_session_active()
RETURNS boolean LANGUAGE sql STABLE SECURITY INVOKER SET search_path = '' AS $$
 SELECT renderlab_private.session_active((auth.jwt()->>'session_id')::uuid, auth.uid(), auth.jwt()->>'aal');
$$;
REVOKE ALL ON FUNCTION public.renderlab_session_active() FROM PUBLIC, anon, service_role;
GRANT EXECUTE ON FUNCTION public.renderlab_session_active() TO authenticated;
NOTIFY pgrst, 'reload schema';
