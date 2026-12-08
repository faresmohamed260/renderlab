-- A7 account-linking guard (reference copy of remote migration renderlab_account_linking_guard).
-- Enforced at the Supabase Auth data layer: GoTrue itself writes auth.identities, so a client that calls
-- the provider API directly (linkIdentity/unlinkIdentity) still hits these triggers. No grant, no change.
-- Requires renderlab_private and renderlab_private.session_active (auth-own-session-rpc.sql).

CREATE TABLE renderlab_private.link_grants (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,  -- one outstanding grant per account
    action text NOT NULL CHECK (action IN ('link','unlink')),
    provider text NOT NULL CHECK (provider IN ('google','email')),
    identity_id uuid,
    session_id uuid NOT NULL,
    expires_at timestamptz NOT NULL,
    created_at timestamptz NOT NULL DEFAULT pg_catalog.now(),
    CHECK ((action = 'unlink') = (identity_id IS NOT NULL)),
    CHECK (action = 'unlink' OR provider = 'google')
);
CREATE TABLE renderlab_private.security_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    event text NOT NULL CHECK (event IN ('link_granted','unlink_granted','identity_linked',
        'identity_linked_same_email','identity_unlinked')),
    provider text,
    created_at timestamptz NOT NULL DEFAULT pg_catalog.now()
);
REVOKE ALL ON renderlab_private.link_grants, renderlab_private.security_events FROM PUBLIC, anon, authenticated, service_role;

-- Sign-in methods that still work after removing p_removed: any OAuth identity, or the email
-- identity only when the account has a password and a confirmed address.
CREATE FUNCTION renderlab_private.usable_methods_after(p_user uuid, p_removed uuid)
RETURNS integer LANGUAGE sql STABLE SECURITY DEFINER SET search_path = '' AS $$
 SELECT count(*)::integer FROM auth.identities i JOIN auth.users u ON u.id = i.user_id
 WHERE i.user_id = p_user AND i.id IS DISTINCT FROM p_removed
 AND (i.provider <> 'email' OR (u.encrypted_password IS NOT NULL AND u.encrypted_password <> ''
      AND u.email_confirmed_at IS NOT NULL));
$$;
REVOKE ALL ON FUNCTION renderlab_private.usable_methods_after(uuid,uuid) FROM PUBLIC, anon, authenticated, service_role;

-- Issue a short single-use grant after checking the caller's own verified session:
-- active session, AAL2 when MFA is enrolled (session_active), sign-in within 10 minutes, ownership.
CREATE FUNCTION renderlab_private.issue_identity_grant(p_action text, p_provider text, p_identity uuid)
RETURNS timestamptz LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE
 v_user uuid := auth.uid();
 v_session uuid;
 v_recent timestamptz;
 v_provider text;
 v_expires timestamptz := pg_catalog.now() + interval '10 minutes';
BEGIN
 IF v_user IS NULL OR auth.jwt()->>'role' IS DISTINCT FROM 'authenticated' THEN
  RAISE EXCEPTION 'renderlab_link: authentication required' USING ERRCODE = '42501';
 END IF;
 v_session := (auth.jwt()->>'session_id')::uuid;
 IF NOT renderlab_private.session_active(v_session, v_user, auth.jwt()->>'aal') THEN
  RAISE EXCEPTION 'renderlab_link: active session required' USING ERRCODE = '42501';
 END IF;
 PERFORM 1 FROM auth.users WHERE id = v_user FOR UPDATE;  -- serialize per account
 SELECT max(GREATEST(c.created_at, c.updated_at)) INTO v_recent
   FROM auth.mfa_amr_claims c WHERE c.session_id = v_session;
 IF v_recent IS NULL OR v_recent < pg_catalog.now() - interval '10 minutes' THEN
  RAISE EXCEPTION 'renderlab_link: recent sign-in required' USING ERRCODE = '42501';
 END IF;
 IF p_action = 'link' THEN
  IF p_provider IS DISTINCT FROM 'google' OR p_identity IS NOT NULL THEN
   RAISE EXCEPTION 'renderlab_link: unsupported provider' USING ERRCODE = '22023';
  END IF;
  IF EXISTS (SELECT 1 FROM auth.identities WHERE user_id = v_user AND provider = p_provider) THEN
   RAISE EXCEPTION 'renderlab_link: provider already linked' USING ERRCODE = '23505';
  END IF;
  v_provider := p_provider;
 ELSIF p_action = 'unlink' THEN
  IF p_identity IS NULL OR p_provider IS NOT NULL THEN
   RAISE EXCEPTION 'renderlab_link: identity required' USING ERRCODE = '22023';
  END IF;
  SELECT provider INTO v_provider FROM auth.identities WHERE id = p_identity AND user_id = v_user;
  IF v_provider IS NULL THEN
   RAISE EXCEPTION 'renderlab_link: identity not found' USING ERRCODE = 'P0002';
  END IF;
  IF renderlab_private.usable_methods_after(v_user, p_identity) < 1 THEN
   RAISE EXCEPTION 'renderlab_link: last usable sign-in method' USING ERRCODE = '42501';
  END IF;
 ELSE
  RAISE EXCEPTION 'renderlab_link: invalid action' USING ERRCODE = '22023';
 END IF;
 INSERT INTO renderlab_private.link_grants AS g (user_id, action, provider, identity_id, session_id, expires_at)
 VALUES (v_user, p_action, v_provider, p_identity, v_session, v_expires)
 ON CONFLICT (user_id) DO UPDATE SET action = EXCLUDED.action, provider = EXCLUDED.provider,
  identity_id = EXCLUDED.identity_id, session_id = EXCLUDED.session_id,
  expires_at = EXCLUDED.expires_at, created_at = pg_catalog.now();
 INSERT INTO renderlab_private.security_events (user_id, event, provider)
 VALUES (v_user, p_action || '_granted', v_provider);
 RETURN v_expires;
END $$;
REVOKE ALL ON FUNCTION renderlab_private.issue_identity_grant(text,text,uuid) FROM PUBLIC, anon, service_role;
GRANT EXECUTE ON FUNCTION renderlab_private.issue_identity_grant(text,text,uuid) TO authenticated;

CREATE FUNCTION public.renderlab_identity_grant(p_action text, p_provider text DEFAULT NULL, p_identity uuid DEFAULT NULL)
RETURNS timestamptz LANGUAGE sql VOLATILE SECURITY INVOKER SET search_path = '' AS $$
 SELECT renderlab_private.issue_identity_grant(p_action, p_provider, p_identity);
$$;
REVOKE ALL ON FUNCTION public.renderlab_identity_grant(text,text,uuid) FROM PUBLIC, anon, service_role;
GRANT EXECUTE ON FUNCTION public.renderlab_identity_grant(text,text,uuid) TO authenticated;

CREATE FUNCTION renderlab_private.guard_identity_insert()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
 v_user auth.users%ROWTYPE;
 v_grant renderlab_private.link_grants%ROWTYPE;
BEGIN
 SELECT * INTO v_user FROM auth.users WHERE id = NEW.user_id FOR UPDATE;
 -- First identity of a brand-new account (signup).
 IF NOT EXISTS (SELECT 1 FROM auth.identities WHERE user_id = NEW.user_id) THEN
  RETURN NEW;
 END IF;
 -- The account's own confirmed address, or provider auto-linking of the same verified email.
 IF v_user.email_confirmed_at IS NOT NULL AND v_user.email IS NOT NULL
    AND lower(NEW.identity_data->>'email') = lower(v_user.email)
    AND (NEW.provider = 'email' OR NEW.identity_data->>'email_verified' = 'true') THEN
  INSERT INTO renderlab_private.security_events (user_id, event, provider)
  VALUES (NEW.user_id, 'identity_linked_same_email', NEW.provider);
  RETURN NEW;
 END IF;
 DELETE FROM renderlab_private.link_grants
  WHERE user_id = NEW.user_id AND action = 'link' AND provider = NEW.provider
    AND expires_at > pg_catalog.now()
  RETURNING * INTO v_grant;
 IF v_grant.user_id IS NULL THEN
  RAISE EXCEPTION 'renderlab_link: identity link requires a recent RenderLab grant' USING ERRCODE = '42501';
 END IF;
 INSERT INTO renderlab_private.security_events (user_id, event, provider)
 VALUES (NEW.user_id, 'identity_linked', NEW.provider);
 RETURN NEW;
END $$;

CREATE FUNCTION renderlab_private.guard_identity_delete()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE
 v_grant renderlab_private.link_grants%ROWTYPE;
BEGIN
 -- Whole-account deletion cascades here after the user row is gone; allow it.
 IF NOT EXISTS (SELECT 1 FROM auth.users WHERE id = OLD.user_id) THEN
  RETURN OLD;
 END IF;
 PERFORM 1 FROM auth.users WHERE id = OLD.user_id FOR UPDATE;
 DELETE FROM renderlab_private.link_grants
  WHERE user_id = OLD.user_id AND action = 'unlink' AND identity_id = OLD.id
    AND expires_at > pg_catalog.now()
  RETURNING * INTO v_grant;
 IF v_grant.user_id IS NULL THEN
  RAISE EXCEPTION 'renderlab_link: identity unlink requires a recent RenderLab grant' USING ERRCODE = '42501';
 END IF;
 IF renderlab_private.usable_methods_after(OLD.user_id, OLD.id) < 1 THEN
  RAISE EXCEPTION 'renderlab_link: last usable sign-in method' USING ERRCODE = '42501';
 END IF;
 -- Removing a method signs out every other session of the account (refresh tokens cascade).
 DELETE FROM auth.sessions WHERE user_id = OLD.user_id AND id <> v_grant.session_id;
 INSERT INTO renderlab_private.security_events (user_id, event, provider)
 VALUES (OLD.user_id, 'identity_unlinked', OLD.provider);
 RETURN OLD;
END $$;

CREATE FUNCTION renderlab_private.guard_identity_update()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 IF NEW.user_id IS DISTINCT FROM OLD.user_id OR NEW.provider IS DISTINCT FROM OLD.provider
    OR NEW.provider_id IS DISTINCT FROM OLD.provider_id THEN
  RAISE EXCEPTION 'renderlab_link: identities cannot move between accounts' USING ERRCODE = '42501';
 END IF;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION renderlab_private.guard_identity_insert(), renderlab_private.guard_identity_delete(),
 renderlab_private.guard_identity_update() FROM PUBLIC, anon, authenticated, service_role;

CREATE TRIGGER renderlab_identity_insert_guard BEFORE INSERT ON auth.identities
 FOR EACH ROW EXECUTE FUNCTION renderlab_private.guard_identity_insert();
CREATE TRIGGER renderlab_identity_delete_guard BEFORE DELETE ON auth.identities
 FOR EACH ROW EXECUTE FUNCTION renderlab_private.guard_identity_delete();
CREATE TRIGGER renderlab_identity_update_guard BEFORE UPDATE ON auth.identities
 FOR EACH ROW EXECUTE FUNCTION renderlab_private.guard_identity_update();
NOTIFY pgrst, 'reload schema';
