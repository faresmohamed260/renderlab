-- A9 part 1 live database qualification for account-security.sql.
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

DO $$
DECLARE
 r text[] := '{}';
 u1 uuid := 'a9000000-0000-4000-8000-00000000000a'; u2 uuid := 'a9000000-0000-4000-8000-00000000000b';
 u3 uuid := 'a9000000-0000-4000-8000-00000000000c';
 s1 uuid := 'a9000000-0000-4000-8000-0000000005a1'; s2 uuid := 'a9000000-0000-4000-8000-0000000005a2';
 s3 uuid := 'a9000000-0000-4000-8000-0000000005a3'; s4 uuid := 'a9000000-0000-4000-8000-0000000005a4';
 t1 uuid := 'a9000000-0000-4000-8000-0000000005b1';
 c1 uuid := 'a9000000-0000-4000-8000-0000000005c1'; c2 uuid := 'a9000000-0000-4000-8000-0000000005c2';
 c3 uuid := 'a9000000-0000-4000-8000-0000000005c3';
 f1 uuid := 'a9000000-0000-4000-8000-00000000f001'; f2 uuid := 'a9000000-0000-4000-8000-00000000f002';
 f3 uuid := 'a9000000-0000-4000-8000-00000000f003';
 codes text[]; codes2 text[]; fails int; ok boolean; n int;
BEGIN
 PERFORM pg_temp.mkuser(u1, 'a9-a@example.invalid', true);
 PERFORM pg_temp.mkuser(u2, 'a9-b@example.invalid', true);
 PERFORM pg_temp.mkuser(u3, 'a9-c@example.invalid', true);
 PERFORM pg_temp.mkfactor(f1, u1, 'verified');
 PERFORM pg_temp.mksession(s1, u1, 'aal1', '1 minute'); PERFORM pg_temp.mksession(s2, u1, 'aal2', '1 minute');
 PERFORM pg_temp.mksession(s3, u1, 'aal2', '2 hours'); PERFORM pg_temp.mksession(s4, u1, 'aal1', '3 hours');
 PERFORM pg_temp.mksession(t1, u2, 'aal1', '1 minute');
 PERFORM pg_temp.mksession(c1, u3, 'aal1', '1 minute'); PERFORM pg_temp.mksession(c2, u3, 'aal1', '1 hour');
 PERFORM pg_temp.mksession(c3, u3, 'aal1', '2 hours');

 PERFORM set_config('request.jwt.claims', '', true);
 r := r || pg_temp.expect('01 signed-out caller refused', 'SELECT public.renderlab_sessions()', 'authentication required');
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 r := r || pg_temp.expect('02 backup codes refused at AAL1 when 2-step is on', 'SELECT public.renderlab_recovery_codes_generate()', 'active session required');
 PERFORM pg_temp.as_user(u1, s3, 'aal2');
 r := r || pg_temp.expect('03 backup codes need recent sign-in', 'SELECT public.renderlab_recovery_codes_generate()', 'recent sign-in required');
 PERFORM pg_temp.as_user(u1, s2, 'aal2');
 codes := public.renderlab_recovery_codes_generate();
 r := r || pg_temp.check('04 ten distinct XXXXX-XXXXX-XXXXX-XXXXX codes', cardinality(codes) = 10
   AND (SELECT count(DISTINCT c) FROM unnest(codes) c) = 10
   AND (SELECT bool_and(c ~ '^[0-9A-F]{5}(-[0-9A-F]{5}){3}$') FROM unnest(codes) c));
 r := r || pg_temp.check('05 only SHA-256 hashes stored', (SELECT count(*) FROM renderlab_private.recovery_codes WHERE user_id = u1) = 10
   AND NOT EXISTS (SELECT 1 FROM renderlab_private.recovery_codes rc, unnest(codes) c
                   WHERE rc.code_hash = c OR rc.code_hash = replace(c, '-', '')));
 codes2 := public.renderlab_recovery_codes_generate();
 r := r || pg_temp.check('06 regenerating replaces the whole set', (SELECT count(*) FROM renderlab_private.recovery_codes WHERE user_id = u1) = 10
   AND NOT (codes && codes2));
 PERFORM pg_temp.as_user(u2, t1, 'aal1');
 r := r || pg_temp.expect('07 no backup codes without 2-step', 'SELECT public.renderlab_recovery_codes_generate()', '2-step verification required');
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 r := r || pg_temp.check('08 replaced (old) code rejected', public.renderlab_recovery_code_use(codes[1]) = false);
 r := r || pg_temp.check('09 wrong code rejected, 2-step still on', public.renderlab_recovery_code_use('00000-00000-00000-00000') = false
   AND EXISTS (SELECT 1 FROM auth.mfa_factors WHERE id = f1));
 PERFORM public.renderlab_recovery_code_use('bad'); PERFORM public.renderlab_recovery_code_use('bad');
 PERFORM public.renderlab_recovery_code_use('bad');
 r := r || pg_temp.check('10 fifth wrong code locks entry for 15 minutes', (SELECT locked_until > now() + interval '14 minutes'
   FROM renderlab_private.recovery_attempts WHERE user_id = u1));
 r := r || pg_temp.expect('11 even a right code is refused while locked', format('SELECT public.renderlab_recovery_code_use(%L)', codes2[1]), 'too many wrong codes');
 UPDATE renderlab_private.recovery_attempts SET locked_until = now() - interval '1 second' WHERE user_id = u1;
 PERFORM pg_temp.mkfactor(f2, u2, 'verified');
 PERFORM pg_temp.as_user(u2, t1, 'aal1');
 r := r || pg_temp.check('12 another account cannot use these codes', public.renderlab_recovery_code_use(codes2[2]) = false);
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 r := r || pg_temp.check('13 right code (lower case, spaces) accepted at AAL1',
   public.renderlab_recovery_code_use(lower(replace(codes2[2], '-', ' '))) = true);
 r := r || pg_temp.check('14 2-step factors removed', NOT EXISTS (SELECT 1 FROM auth.mfa_factors WHERE user_id = u1));
 r := r || pg_temp.check('15 remaining codes cleared', NOT EXISTS (SELECT 1 FROM renderlab_private.recovery_codes WHERE user_id = u1));
 r := r || pg_temp.check('16 other sessions signed out, this one kept', (SELECT array_agg(id) FROM auth.sessions WHERE user_id = u1) = ARRAY[s1]);
 r := r || pg_temp.check('17 recovered AAL1 session now works', public.renderlab_session_active());
 PERFORM pg_temp.mkfactor(gen_random_uuid(), u1, 'verified');
 r := r || pg_temp.check('18 used code cannot be replayed', public.renderlab_recovery_code_use(codes2[2]) = false);
 r := r || pg_temp.check('19 history: sign-in, codes generated/used/rejected/locked, 2-step removed', (SELECT count(DISTINCT event)
   FROM renderlab_private.security_events WHERE user_id = u1 AND event IN ('signed_in','recovery_codes_generated',
   'recovery_code_used','recovery_code_rejected','recovery_locked','mfa_removed')) = 6);

 PERFORM pg_temp.as_user(u3, c1, 'aal1');
 r := r || pg_temp.check('20 device list: only own sessions, this device marked',
   (SELECT count(*) FROM public.renderlab_sessions()) = 3
   AND (SELECT array_agg(session_id) FROM public.renderlab_sessions() WHERE is_current) = ARRAY[c1]);
 r := r || pg_temp.expect('21 this device cannot be revoked (use sign out)', format('SELECT public.renderlab_session_revoke(%L)', c1), 'use sign out');
 r := r || pg_temp.check('22 another account''s session untouched', public.renderlab_session_revoke(t1) = false
   AND EXISTS (SELECT 1 FROM auth.sessions WHERE id = t1));
 ok := public.renderlab_session_revoke(c2);  -- separate statement: the check must see the delete
 r := r || pg_temp.check('23 revoke one own device', ok AND NOT EXISTS (SELECT 1 FROM auth.sessions WHERE id = c2));
 PERFORM pg_temp.as_user(u3, c2, 'aal1');
 r := r || pg_temp.check('24 revoked device refused immediately', NOT public.renderlab_session_active());
 PERFORM pg_temp.as_user(u3, c1, 'aal1');
 n := public.renderlab_sessions_revoke_others();
 r := r || pg_temp.check('25 sign out all other devices', n = 1
   AND (SELECT array_agg(id) FROM auth.sessions WHERE user_id = u3) = ARRAY[c1]);
 INSERT INTO renderlab_private.security_events (user_id, event, created_at) VALUES (u3, 'signed_in', now() - interval '13 months');
 r := r || pg_temp.check('26 history: own events, newest first, limit, older than 1 year hidden',
   (SELECT count(*) FROM public.renderlab_security_events(2)) = 2
   AND (SELECT count(*) FROM public.renderlab_security_events(200)) = (SELECT count(*) FROM renderlab_private.security_events
        WHERE user_id = u3 AND created_at > now() - interval '1 year')
   AND NOT EXISTS (SELECT 1 FROM public.renderlab_security_events(200) WHERE occurred_at < now() - interval '1 year')
   AND (SELECT event FROM public.renderlab_security_events(1)) = 'other_sessions_revoked');
 PERFORM pg_temp.mkfactor(f3, u3, 'unverified');
 UPDATE auth.mfa_factors SET status = 'verified' WHERE id = f3;
 r := r || pg_temp.check('27 history: 2-step turned on recorded', EXISTS (SELECT 1 FROM renderlab_private.security_events
   WHERE user_id = u3 AND event = 'mfa_enabled'));
 r := r || pg_temp.check('28 signed-out and public roles cannot call account RPCs',
   NOT has_function_privilege('anon', 'public.renderlab_sessions()', 'EXECUTE')
   AND NOT has_function_privilege('anon', 'public.renderlab_recovery_code_use(text)', 'EXECUTE')
   AND has_function_privilege('authenticated', 'public.renderlab_recovery_code_use(text)', 'EXECUTE'));
 r := r || pg_temp.check('29 signed-in users cannot read code hashes or history tables directly',
   NOT has_table_privilege('authenticated', 'renderlab_private.recovery_codes', 'SELECT')
   AND NOT has_table_privilege('authenticated', 'renderlab_private.security_events', 'SELECT')
   AND NOT has_function_privilege('authenticated', 'renderlab_private.add_event(uuid,text,text)', 'EXECUTE'));
 r := r || pg_temp.check('30 daily 1-year retention job scheduled', EXISTS (SELECT 1 FROM cron.job
   WHERE jobname = 'renderlab-security-retention' AND schedule = '17 3 * * *' AND command LIKE '%interval ''1 year''%'));
 r := r || pg_temp.expect('31 account deletion cascades codes and history', format('DELETE FROM auth.users WHERE id=%L', u1), '');
 r := r || pg_temp.check('32 nothing left for deleted account', NOT EXISTS (SELECT 1 FROM renderlab_private.security_events WHERE user_id = u1)
   AND NOT EXISTS (SELECT 1 FROM renderlab_private.recovery_attempts WHERE user_id = u1));
 SELECT count(*) INTO fails FROM unnest(r) x WHERE x LIKE 'FAIL%';
 RAISE EXCEPTION 'A9_RESULTS passed=% failed=% | %', cardinality(r) - fails, fails, array_to_string(r, ' | ');
END $$;
