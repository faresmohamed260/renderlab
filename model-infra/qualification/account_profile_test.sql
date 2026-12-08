-- A9 part 2 live database qualification for account-profile.sql.
-- Uses synthetic users/sessions only and ALWAYS rolls back: the final RAISE aborts the whole
-- implicit transaction and carries the results. Run as one query (prepend the migration for a dry run).
CREATE FUNCTION pg_temp.expect(label text, q text, want text) RETURNS text LANGUAGE plpgsql AS $$
BEGIN
 BEGIN
  EXECUTE q;
 EXCEPTION WHEN others THEN
  IF want <> '' AND position(want IN sqlerrm) > 0 THEN RETURN 'PASS ' || label; END IF;
  RETURN 'FAIL ' || label || ': ' || sqlerrm;
 END;
 IF want = '' THEN RETURN 'PASS ' || label; END IF;
 RETURN 'FAIL ' || label || ': succeeded, expected ' || want;
END $$;
CREATE FUNCTION pg_temp.check(label text, ok boolean) RETURNS text LANGUAGE sql AS $$
 SELECT CASE WHEN ok THEN 'PASS ' ELSE 'FAIL ' END || label;
$$;
CREATE FUNCTION pg_temp.as_user(u uuid, s uuid, aal text) RETURNS void LANGUAGE sql AS $$
 SELECT set_config('request.jwt.claims', json_build_object('sub', u, 'session_id', s, 'aal', aal,
  'role', 'authenticated', 'aud', 'authenticated', 'is_anonymous', false)::text, true);
$$;
CREATE FUNCTION pg_temp.mkuser(u uuid, mail text, pw boolean) RETURNS void LANGUAGE sql AS $$
 INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, email_confirmed_at,
  created_at, updated_at, raw_app_meta_data, raw_user_meta_data)
 VALUES (u, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', mail,
  CASE WHEN pw THEN '$2a$10$synthetic.a9.qualification.hash.only' ELSE '' END,
  now(), now(), now(), '{}', '{}');
$$;
CREATE FUNCTION pg_temp.mkident(i uuid, u uuid, prov text, pid text, mail text, verified boolean) RETURNS void LANGUAGE sql AS $$
 INSERT INTO auth.identities (id, user_id, provider, provider_id, identity_data, created_at, updated_at)
 VALUES (i, u, prov, pid, json_build_object('sub', pid, 'email', mail, 'email_verified', verified)::jsonb, now(), now());
$$;
CREATE FUNCTION pg_temp.mksession(s uuid, u uuid, aal text, age interval) RETURNS void LANGUAGE sql AS $$
 INSERT INTO auth.sessions (id, user_id, created_at, updated_at, aal) VALUES (s, u, now() - age, now(), aal::auth.aal_level);
 INSERT INTO auth.mfa_amr_claims (id, session_id, created_at, updated_at, authentication_method)
 VALUES (gen_random_uuid(), s, now() - age, now() - age, 'password');
$$;
CREATE FUNCTION pg_temp.mkfactor(f uuid, u uuid, st text) RETURNS void LANGUAGE sql AS $$
 INSERT INTO auth.mfa_factors (id, user_id, factor_type, status, created_at, updated_at, friendly_name)
 VALUES (f, u, 'totp', st::auth.factor_status, now(), now(), 'a9-qa-' || left(f::text, 8));
$$;
-- Photo writes run as the authenticated role, exactly as the Storage service does with the user's JWT.
CREATE FUNCTION pg_temp.photo(u uuid, path text) RETURNS text LANGUAGE sql AS $$
 SELECT format('INSERT INTO storage.objects (bucket_id, name, owner_id, metadata) VALUES (''avatars'', %L, %L, ''{"mimetype":"image/png","size":1024}'')', path, u);
$$;

DO $$
DECLARE
 r text[] := '{}';
 u1 uuid := 'a9200000-0000-4000-8000-00000000000a'; u2 uuid := 'a9200000-0000-4000-8000-00000000000b';
 s1 uuid := 'a9200000-0000-4000-8000-0000000005a1'; s2 uuid := 'a9200000-0000-4000-8000-0000000005b1';
 s3 uuid := 'a9200000-0000-4000-8000-0000000005b2';
 b record; n int; fails int; v text;
BEGIN
 PERFORM pg_temp.mkuser(u1, 'a9p-a@example.invalid', true);
 PERFORM pg_temp.mkuser(u2, 'a9p-b@example.invalid', false);
 INSERT INTO auth.identities (id, user_id, provider, provider_id, identity_data, created_at, updated_at)
 VALUES (gen_random_uuid(), u1, 'email', u1::text, json_build_object('sub', u1)::jsonb, now(), now()),
        (gen_random_uuid(), u2, 'google', 'a9p-google-b', '{"sub":"a9p-google-b"}'::jsonb, now(), now());
 PERFORM pg_temp.mksession(s1, u1, 'aal1', '1 minute');
 PERFORM pg_temp.mksession(s2, u2, 'aal1', '1 minute'); PERFORM pg_temp.mksession(s3, u2, 'aal2', '1 minute');

 PERFORM set_config('request.jwt.claims', '', true);
 r := r || pg_temp.expect('01 signed-out caller refused', 'SELECT * FROM public.renderlab_profile()', 'authentication required');
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 r := r || pg_temp.check('02 profile: email from Auth, password set, email provider, no name yet',
   (SELECT email = 'a9p-a@example.invalid' AND has_password AND providers = ARRAY['email'] AND display_name IS NULL
      AND NOT mfa_enabled AND backup_codes_left = 0 AND avatar_path IS NULL FROM public.renderlab_profile()));
 v := public.renderlab_profile_update('  Fares   QA  ');  -- separate statement: the read-back must see the write
 r := r || pg_temp.check('03 name trimmed and spaces collapsed', v = 'Fares QA'
   AND (SELECT display_name FROM public.renderlab_profile()) = 'Fares QA');
 r := r || pg_temp.expect('04 51-character name refused', format('SELECT public.renderlab_profile_update(%L)', repeat('x', 51)), '1-50 visible characters');
 r := r || pg_temp.expect('05 control character refused', format('SELECT public.renderlab_profile_update(%L)', 'bad' || chr(7)), '1-50 visible characters');
 r := r || pg_temp.expect('06 right-to-left override refused', format('SELECT public.renderlab_profile_update(%L)', 'abc' || chr(8238) || 'gpj'), '1-50 visible characters');
 r := r || pg_temp.expect('07 zero-width space refused', format('SELECT public.renderlab_profile_update(%L)', 'ad' || chr(8203) || 'min'), '1-50 visible characters');
 r := r || pg_temp.check('08 unicode names allowed (Arabic, accents, emoji)', public.renderlab_profile_update('فارس Émile 🎨') = 'فارس Émile 🎨');
 v := public.renderlab_profile_update('   ');
 r := r || pg_temp.check('09 empty clears the name', v IS NULL
   AND (SELECT display_name FROM public.renderlab_profile()) IS NULL);
 r := r || pg_temp.check('10 name changes recorded, unchanged saves not', (SELECT count(*) FROM renderlab_private.security_events
   WHERE user_id = u1 AND event = 'profile_updated') = 3);
 PERFORM public.renderlab_profile_update('');
 r := r || pg_temp.check('11 repeat of same value adds no history', (SELECT count(*) FROM renderlab_private.security_events
   WHERE user_id = u1 AND event = 'profile_updated') = 3);

 PERFORM pg_temp.as_user(u2, s2, 'aal1');
 r := r || pg_temp.check('12 Google-only account: no password, google provider', (SELECT NOT has_password AND providers = ARRAY['google']
   FROM public.renderlab_profile()));
 PERFORM pg_temp.mkfactor(gen_random_uuid(), u2, 'verified');
 r := r || pg_temp.expect('13 2-step account at AAL1 cannot read profile', 'SELECT * FROM public.renderlab_profile()', 'active session required');
 r := r || pg_temp.expect('14 2-step account at AAL1 cannot rename', 'SELECT public.renderlab_profile_update(''x'')', 'active session required');
 PERFORM pg_temp.as_user(u2, s3, 'aal2');
 r := r || pg_temp.check('15 at AAL2 profile shows 2-step on', (SELECT mfa_enabled FROM public.renderlab_profile()));

 SELECT * INTO b FROM storage.buckets WHERE id = 'avatars';
 r := r || pg_temp.check('16 photo bucket private, 2 MB, PNG/JPEG/WebP only (no SVG)', NOT b.public AND b.file_size_limit = 2097152
   AND b.allowed_mime_types = ARRAY['image/png','image/jpeg','image/webp']);
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 PERFORM set_config('role', 'authenticated', true);
 r := r || pg_temp.expect('17 upload own photo at own path', pg_temp.photo(u1, u1::text || '/avatar'), '');
 r := r || pg_temp.expect('18 cannot upload into another account''s folder', pg_temp.photo(u1, u2::text || '/avatar'), 'row-level security');
 r := r || pg_temp.expect('19 cannot add extra files', pg_temp.photo(u1, u1::text || '/second.png'), 'row-level security');
 r := r || pg_temp.expect('20 cannot escape with ../', pg_temp.photo(u1, u1::text || '/../' || u2::text || '/avatar'), 'row-level security');
 r := r || pg_temp.check('21 owner can see own photo', (SELECT count(*) FROM storage.objects WHERE bucket_id = 'avatars') = 1);
 PERFORM set_config('role', 'none', true);
 PERFORM pg_temp.as_user(u2, s3, 'aal2');
 PERFORM set_config('role', 'authenticated', true);
 r := r || pg_temp.check('22 another account cannot see it', (SELECT count(*) FROM storage.objects WHERE bucket_id = 'avatars') = 0);
 UPDATE storage.objects SET metadata = '{}' WHERE bucket_id = 'avatars';
 GET DIAGNOSTICS n = ROW_COUNT;
 r := r || pg_temp.check('23 another account cannot overwrite it', n = 0);
 PERFORM set_config('role', 'none', true);
 PERFORM pg_temp.as_user(u2, s2, 'aal1');
 PERFORM set_config('role', 'authenticated', true);
 r := r || pg_temp.expect('24 2-step account at AAL1 cannot upload a photo', pg_temp.photo(u2, u2::text || '/avatar'), 'row-level security');
 PERFORM set_config('role', 'none', true);
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 PERFORM set_config('role', 'authenticated', true);
 UPDATE storage.objects SET metadata = '{"mimetype":"image/webp","size":2048}' WHERE bucket_id = 'avatars' AND name = u1::text || '/avatar';
 GET DIAGNOSTICS n = ROW_COUNT;
 r := r || pg_temp.check('25 owner can replace own photo (same name, no orphan)', n = 1);
 PERFORM set_config('role', 'none', true);
 r := r || pg_temp.check('26 profile returns the photo path', (SELECT avatar_path = u1::text || '/avatar' FROM public.renderlab_profile()));
 PERFORM set_config('storage.allow_delete_query', 'true', true);
 PERFORM set_config('role', 'authenticated', true);
 DELETE FROM storage.objects WHERE bucket_id = 'avatars' AND name = u1::text || '/avatar';
 GET DIAGNOSTICS n = ROW_COUNT;
 PERFORM set_config('role', 'none', true);
 r := r || pg_temp.check('27 owner can remove own photo', n = 1 AND (SELECT avatar_path FROM public.renderlab_profile()) IS NULL);
 r := r || pg_temp.check('28 history: photo changed (upload + replace) and removed', (SELECT count(*) FROM renderlab_private.security_events
   WHERE user_id = u1 AND event = 'avatar_changed') = 2 AND EXISTS (SELECT 1 FROM renderlab_private.security_events
   WHERE user_id = u1 AND event = 'avatar_removed'));

 UPDATE auth.users SET encrypted_password = '$2a$10$synthetic.a9.qualification.hash.new' WHERE id = u1;
 UPDATE auth.users SET email = 'a9p-a2@example.invalid' WHERE id = u1;
 UPDATE auth.users SET raw_user_meta_data = '{"x":1}' WHERE id = u1;
 r := r || pg_temp.check('29 history: password and email changes recorded once each', (SELECT count(*) FROM renderlab_private.security_events
   WHERE user_id = u1 AND event IN ('password_changed','email_changed')) = 2);
 r := r || pg_temp.check('30 profile shows the new email from Auth', (SELECT email FROM public.renderlab_profile()) = 'a9p-a2@example.invalid');
 r := r || pg_temp.check('31 signed-out role cannot call profile RPCs; tables private',
   NOT has_function_privilege('anon', 'public.renderlab_profile()', 'EXECUTE')
   AND NOT has_function_privilege('anon', 'public.renderlab_profile_update(text)', 'EXECUTE')
   AND NOT has_table_privilege('authenticated', 'renderlab_private.profiles', 'SELECT'));
 r := r || pg_temp.expect('32 account deletion cascades the profile', format('DELETE FROM auth.users WHERE id=%L', u1), '');
 r := r || pg_temp.check('33 nothing left for deleted account', NOT EXISTS (SELECT 1 FROM renderlab_private.profiles WHERE user_id = u1)
   AND NOT EXISTS (SELECT 1 FROM renderlab_private.security_events WHERE user_id = u1));
 SELECT count(*) INTO fails FROM unnest(r) x WHERE x LIKE 'FAIL%';
 RAISE EXCEPTION 'A9P_RESULTS passed=% failed=% | %', cardinality(r) - fails, fails, array_to_string(r, ' | ');
END $$;
