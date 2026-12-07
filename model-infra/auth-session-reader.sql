-- Reference copy of applied remote migration 20261207125301.
-- Do not run twice. The role is intentionally NOLOGIN until runtime qualification.
CREATE ROLE renderlab_session_reader NOLOGIN NOINHERIT NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE SCHEMA renderlab_private;
REVOKE ALL ON SCHEMA renderlab_private FROM PUBLIC, anon, authenticated, service_role;
GRANT USAGE ON SCHEMA renderlab_private TO renderlab_session_reader;
CREATE FUNCTION renderlab_private.session_active(p_session uuid, p_user uuid, p_aal text)
RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
 SELECT p_user IS NOT NULL AND p_user = auth.uid()
 AND p_session IS NOT NULL AND p_session::text = auth.jwt()->>'session_id'
 AND p_aal IN ('aal1','aal2') AND p_aal = auth.jwt()->>'aal'
 AND EXISTS (
 SELECT 1 FROM auth.sessions s JOIN auth.users u ON u.id=s.user_id
 WHERE s.id=p_session AND s.user_id=p_user
 AND (s.not_after IS NULL OR s.not_after>pg_catalog.now())
 AND s.oauth_client_id IS NULL AND u.deleted_at IS NULL
 AND (u.banned_until IS NULL OR u.banned_until<=pg_catalog.now())
 AND (s.aal::text=p_aal OR (s.aal IS NULL AND p_aal='aal1'))
 AND (p_aal='aal2' OR NOT EXISTS
 (SELECT 1 FROM auth.mfa_factors f WHERE f.user_id=s.user_id AND f.status::text='verified'))
 );
$$;
REVOKE ALL ON FUNCTION renderlab_private.session_active(uuid,uuid,text) FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION renderlab_private.session_active(uuid,uuid,text) TO renderlab_session_reader;
