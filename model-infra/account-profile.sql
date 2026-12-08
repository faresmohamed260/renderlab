-- A9 part 2 profile, profile photo and change history (reference copy of remote migrations renderlab_account_profile
-- and renderlab_account_profile_ascii_name_rule, which rewrote the name rule with chr() codes so the file stays ASCII).
-- Requires account-security.sql (caller_session, add_event, security_events).
-- Email and password changes stay in Supabase Auth (updateUser) with project settings:
--   secure email change ON (confirm on old and new address), secure password change ON
--   (signed in within 24 h or emailed reauthentication code), password-changed / email-changed alert emails ON.
-- GoTrue also refuses email/password updates at AAL1 when 2-step is on. This migration only records those
-- changes in the security history.
-- Profile photo: private Storage bucket "avatars", one object per account at "<user id>/avatar", PNG/JPEG/WebP,
-- 2 MB max (enforced by the Storage service), reads only by the owner through short-lived signed URLs.
-- Replacing uses upsert on the same name, so no orphaned photos. Storage forbids SQL deletes of objects,
-- so photo removal at account deletion goes through the Storage API (A9 part 3).

ALTER TABLE renderlab_private.security_events DROP CONSTRAINT security_events_event_check;
ALTER TABLE renderlab_private.security_events ADD CONSTRAINT security_events_event_check CHECK (event IN (
 'link_granted','unlink_granted','identity_linked','identity_linked_same_email','identity_unlinked',
 'signed_in','mfa_enabled','mfa_removed','recovery_codes_generated','recovery_code_used',
 'recovery_code_rejected','recovery_locked','session_revoked','other_sessions_revoked',
 'profile_updated','avatar_changed','avatar_removed','email_changed','password_changed'));

CREATE TABLE renderlab_private.profiles (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    display_name text CHECK (display_name IS NULL OR char_length(display_name) BETWEEN 1 AND 50),
    updated_at timestamptz NOT NULL DEFAULT pg_catalog.now()
);
REVOKE ALL ON renderlab_private.profiles FROM PUBLIC, anon, authenticated, service_role;

-- Own account summary for the settings page. Email comes from Supabase Auth, never from the profile.
CREATE FUNCTION renderlab_private.get_profile()
RETURNS TABLE (user_id uuid, display_name text, email text, pending_email text, has_password boolean,
               providers text[], mfa_enabled boolean, backup_codes_left integer,
               avatar_path text, avatar_updated_at timestamptz, created_at timestamptz)
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 PERFORM renderlab_private.caller_session(false);
 RETURN QUERY SELECT u.id, p.display_name, u.email::text, NULLIF(u.email_change, '')::text,
   (u.encrypted_password IS NOT NULL AND u.encrypted_password <> ''),
   ARRAY(SELECT DISTINCT i.provider::text FROM auth.identities i WHERE i.user_id = u.id ORDER BY 1),
   EXISTS (SELECT 1 FROM auth.mfa_factors f WHERE f.user_id = u.id AND f.status::text = 'verified'),
   (SELECT count(*)::integer FROM renderlab_private.recovery_codes c WHERE c.user_id = u.id AND c.consumed_at IS NULL),
   o.name, o.updated_at, u.created_at
  FROM auth.users u
  LEFT JOIN renderlab_private.profiles p ON p.user_id = u.id
  LEFT JOIN storage.objects o ON o.bucket_id = 'avatars' AND o.name = u.id::text || '/avatar'
  WHERE u.id = auth.uid();
END $$;

-- Display name: trimmed, inner whitespace collapsed, 1-50 characters, no control or invisible/direction
-- characters (stops look-alike and reversed-text names). Empty clears it.
CREATE FUNCTION renderlab_private.update_profile(p_display_name text)
RETURNS text LANGUAGE plpgsql VOLATILE SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_name text := NULLIF(regexp_replace(btrim(COALESCE(p_display_name, '')), '\s+', ' ', 'g'), '');
BEGIN
 PERFORM renderlab_private.caller_session(false);
 IF v_name IS NOT NULL AND (char_length(v_name) > 50
    OR v_name ~ ('[[:cntrl:]' || chr(173) || chr(8203) || '-' || chr(8207) || chr(8234) || '-' || chr(8238)
                 || chr(8288) || '-' || chr(8297) || chr(65279) || ']')) THEN  -- U+00AD, U+200B-200F, U+202A-202E, U+2060-2069, U+FEFF
  RAISE EXCEPTION 'renderlab_account: display name must be 1-50 visible characters' USING ERRCODE = '22023';
 END IF;
 INSERT INTO renderlab_private.profiles AS p (user_id, display_name) VALUES (auth.uid(), v_name)
 ON CONFLICT (user_id) DO UPDATE SET display_name = EXCLUDED.display_name, updated_at = pg_catalog.now()
 WHERE p.display_name IS DISTINCT FROM EXCLUDED.display_name;
 IF FOUND THEN PERFORM renderlab_private.add_event(auth.uid(), 'profile_updated', NULL); END IF;
 RETURN v_name;
END $$;

-- History triggers; they swallow their own errors so they can never block Auth or Storage.
CREATE FUNCTION renderlab_private.record_user_change()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
 BEGIN
  IF NEW.email IS DISTINCT FROM OLD.email THEN
   PERFORM renderlab_private.add_event(NEW.id, 'email_changed', NULL);
  END IF;
  IF NEW.encrypted_password IS DISTINCT FROM OLD.encrypted_password AND COALESCE(NEW.encrypted_password, '') <> '' THEN
   PERFORM renderlab_private.add_event(NEW.id, 'password_changed', NULL);
  END IF;
 EXCEPTION WHEN others THEN NULL;
 END;
 RETURN NULL;
END $$;
CREATE FUNCTION renderlab_private.record_avatar_change()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
DECLARE v_owner uuid;
BEGIN
 BEGIN
  IF TG_OP = 'DELETE' THEN
   IF OLD.bucket_id = 'avatars' THEN
    v_owner := (pg_catalog.split_part(OLD.name, '/', 1))::uuid;
    IF EXISTS (SELECT 1 FROM auth.users WHERE id = v_owner) THEN
     PERFORM renderlab_private.add_event(v_owner, 'avatar_removed', NULL);
    END IF;
   END IF;
  ELSIF NEW.bucket_id = 'avatars' THEN
   PERFORM renderlab_private.add_event((pg_catalog.split_part(NEW.name, '/', 1))::uuid, 'avatar_changed', NULL);
  END IF;
 EXCEPTION WHEN others THEN NULL;
 END;
 RETURN NULL;
END $$;

REVOKE ALL ON FUNCTION renderlab_private.get_profile(), renderlab_private.update_profile(text),
 renderlab_private.record_user_change(), renderlab_private.record_avatar_change()
 FROM PUBLIC, anon, authenticated, service_role;
GRANT EXECUTE ON FUNCTION renderlab_private.get_profile(), renderlab_private.update_profile(text) TO authenticated;

CREATE TRIGGER renderlab_user_history AFTER UPDATE OF email, encrypted_password ON auth.users
 FOR EACH ROW EXECUTE FUNCTION renderlab_private.record_user_change();
CREATE TRIGGER renderlab_avatar_history AFTER INSERT OR UPDATE OR DELETE ON storage.objects
 FOR EACH ROW EXECUTE FUNCTION renderlab_private.record_avatar_change();

CREATE FUNCTION public.renderlab_profile() RETURNS TABLE (user_id uuid, display_name text, email text,
 pending_email text, has_password boolean, providers text[], mfa_enabled boolean, backup_codes_left integer,
 avatar_path text, avatar_updated_at timestamptz, created_at timestamptz) LANGUAGE sql STABLE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT * FROM renderlab_private.get_profile(); $$;
CREATE FUNCTION public.renderlab_profile_update(p_display_name text) RETURNS text LANGUAGE sql VOLATILE
 SECURITY INVOKER SET search_path = '' AS $$ SELECT renderlab_private.update_profile(p_display_name); $$;
REVOKE ALL ON FUNCTION public.renderlab_profile(), public.renderlab_profile_update(text) FROM PUBLIC, anon, service_role;
GRANT EXECUTE ON FUNCTION public.renderlab_profile(), public.renderlab_profile_update(text) TO authenticated;

-- Private photo bucket and owner-only policies (exact single path; a verified RenderLab session is required,
-- so an AAL1 login on a 2-step account cannot change or read the photo).
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES ('avatars', 'avatars', false, 2097152, ARRAY['image/png','image/jpeg','image/webp']);

CREATE POLICY renderlab_avatar_read ON storage.objects FOR SELECT TO authenticated
 USING (bucket_id = 'avatars' AND name = (SELECT auth.uid())::text || '/avatar'
        AND (SELECT public.renderlab_session_active()));
CREATE POLICY renderlab_avatar_insert ON storage.objects FOR INSERT TO authenticated
 WITH CHECK (bucket_id = 'avatars' AND name = (SELECT auth.uid())::text || '/avatar'
        AND (SELECT public.renderlab_session_active()));
CREATE POLICY renderlab_avatar_update ON storage.objects FOR UPDATE TO authenticated
 USING (bucket_id = 'avatars' AND name = (SELECT auth.uid())::text || '/avatar'
        AND (SELECT public.renderlab_session_active()))
 WITH CHECK (bucket_id = 'avatars' AND name = (SELECT auth.uid())::text || '/avatar');
CREATE POLICY renderlab_avatar_delete ON storage.objects FOR DELETE TO authenticated
 USING (bucket_id = 'avatars' AND name = (SELECT auth.uid())::text || '/avatar'
        AND (SELECT public.renderlab_session_active()));

NOTIFY pgrst, 'reload schema';
