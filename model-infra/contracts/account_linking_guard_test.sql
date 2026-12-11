-- A7 live database qualification for account-linking-guard.sql.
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
  CASE WHEN pw THEN '$2a$10$synthetic.a7.qualification.hash.only' ELSE '' END,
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

DO $$
DECLARE
 r text[] := '{}';
 ua uuid := 'a7000000-0000-4000-8000-00000000000a'; ub uuid := 'a7000000-0000-4000-8000-00000000000b';
 uc uuid := 'a7000000-0000-4000-8000-00000000000c'; ud uuid := 'a7000000-0000-4000-8000-00000000000d';
 sa1 uuid := 'a7000000-0000-4000-8000-0000000005a1'; sa2 uuid := 'a7000000-0000-4000-8000-0000000005a2';
 sold uuid := 'a7000000-0000-4000-8000-0000000005a0'; sb uuid := 'a7000000-0000-4000-8000-0000000005b1';
 sc1 uuid := 'a7000000-0000-4000-8000-0000000005c1'; sc2 uuid := 'a7000000-0000-4000-8000-0000000005c2';
 ia_mail uuid := 'a7000000-0000-4000-8000-00000000a001'; ia_g uuid := 'a7000000-0000-4000-8000-00000000a002';
 ib_g uuid := 'a7000000-0000-4000-8000-00000000b001'; ic_mail uuid := 'a7000000-0000-4000-8000-00000000c001';
 id_mail uuid := 'a7000000-0000-4000-8000-00000000d001';
 fails int;
BEGIN
 PERFORM pg_temp.mkuser(ua, 'a7-a@example.invalid', true);
 PERFORM pg_temp.mkuser(ub, 'a7-b@example.invalid', false);
 PERFORM pg_temp.mkuser(uc, 'a7-c@example.invalid', true);
 PERFORM pg_temp.mkuser(ud, 'a7-d@example.invalid', true);
 r := r || pg_temp.expect('01 signup first identity allowed', format('SELECT pg_temp.mkident(%L,%L,''email'',%L,''a7-a@example.invalid'',true)', ia_mail, ua, ua), '');
 PERFORM pg_temp.mkident(ib_g, ub, 'google', 'a7-google-b', 'a7-b@example.invalid', true);
 PERFORM pg_temp.mkident(ic_mail, uc, 'email', uc::text, 'a7-c@example.invalid', true);
 PERFORM pg_temp.mkident(id_mail, ud, 'email', ud::text, 'a7-d@example.invalid', true);
 PERFORM pg_temp.mksession(sa1, ua, 'aal1', '1 minute'); PERFORM pg_temp.mksession(sa2, ua, 'aal1', '2 hours');
 PERFORM pg_temp.mksession(sold, ua, 'aal1', '30 minutes'); PERFORM pg_temp.mksession(sb, ub, 'aal1', '1 minute');

 -- Direct provider path: no grant, no link.
 r := r || pg_temp.expect('02 direct link without grant denied', format('SELECT pg_temp.mkident(%L,%L,''google'',''a7-google-a'',''other@example.invalid'',true)', ia_g, ua), 'requires a recent RenderLab grant');
 PERFORM set_config('request.jwt.claims', '', true);
 r := r || pg_temp.expect('03 anonymous grant denied', 'SELECT public.renderlab_identity_grant(''link'',''google'')', 'authentication required');
 PERFORM pg_temp.as_user(ua, sold, 'aal1');
 r := r || pg_temp.expect('04 stale sign-in denied', 'SELECT public.renderlab_identity_grant(''link'',''google'')', 'recent sign-in required');
 PERFORM pg_temp.as_user(ua, sb, 'aal1');
 r := r || pg_temp.expect('05 foreign session denied', 'SELECT public.renderlab_identity_grant(''link'',''google'')', 'active session required');
 PERFORM pg_temp.as_user(ua, sa1, 'aal2');
 r := r || pg_temp.expect('06 forged aal claim denied', 'SELECT public.renderlab_identity_grant(''link'',''google'')', 'active session required');
 PERFORM pg_temp.as_user(ua, sa1, 'aal1');
 r := r || pg_temp.expect('07 unsupported provider denied', 'SELECT public.renderlab_identity_grant(''link'',''github'')', 'unsupported provider');
 r := r || pg_temp.expect('08 recent grant issued', 'SELECT public.renderlab_identity_grant(''link'',''google'')', '');
 r := r || pg_temp.expect('09 granted link allowed', format('SELECT pg_temp.mkident(%L,%L,''google'',''a7-google-a'',''other@example.invalid'',true)', ia_g, ua), '');
 r := r || pg_temp.check('10 grant consumed once', NOT EXISTS (SELECT 1 FROM renderlab_private.link_grants WHERE user_id = ua));
 r := r || pg_temp.check('11 same owner kept', (SELECT user_id FROM auth.identities WHERE id = ia_g) = ua);
 r := r || pg_temp.expect('12 grant replay denied', format('SELECT pg_temp.mkident(gen_random_uuid(),%L,''google'',''a7-google-a2'',''x@example.invalid'',true)', ua), 'requires a recent RenderLab grant');
 r := r || pg_temp.expect('13 already linked denied', 'SELECT public.renderlab_identity_grant(''link'',''google'')', 'provider already linked');
 r := r || pg_temp.expect('14 cross-owner unlink denied', format('SELECT public.renderlab_identity_grant(''unlink'',NULL,%L)', ib_g), 'identity not found');
 r := r || pg_temp.expect('15 unlink without grant denied', format('DELETE FROM auth.identities WHERE id=%L', ia_g), 'requires a recent RenderLab grant');
 r := r || pg_temp.expect('16 reparent denied', format('UPDATE auth.identities SET user_id=%L WHERE id=%L', ub, ia_g), 'cannot move between accounts');
 r := r || pg_temp.expect('17 sign-in metadata update allowed', format('UPDATE auth.identities SET last_sign_in_at=now() WHERE id=%L', ia_g), '');
 r := r || pg_temp.expect('18 unlink grant issued', format('SELECT public.renderlab_identity_grant(''unlink'',NULL,%L)', ia_g), '');
 r := r || pg_temp.expect('19 granted unlink allowed', format('DELETE FROM auth.identities WHERE id=%L', ia_g), '');
 r := r || pg_temp.check('20 other sessions revoked', NOT EXISTS (SELECT 1 FROM auth.sessions WHERE id IN (sa2, sold)));
 r := r || pg_temp.check('21 granting session kept', EXISTS (SELECT 1 FROM auth.sessions WHERE id = sa1));
 r := r || pg_temp.expect('22 last method grant denied', format('SELECT public.renderlab_identity_grant(''unlink'',NULL,%L)', ia_mail), 'last usable sign-in method');
 INSERT INTO renderlab_private.link_grants (user_id, action, provider, identity_id, session_id, expires_at)
 VALUES (ua, 'unlink', 'email', ia_mail, sa1, now() + interval '5 minutes');
 r := r || pg_temp.expect('23 last method blocked even with grant', format('DELETE FROM auth.identities WHERE id=%L', ia_mail), 'last usable sign-in method');
 DELETE FROM renderlab_private.link_grants WHERE user_id = ua;
 PERFORM pg_temp.as_user(ub, sb, 'aal1');
 r := r || pg_temp.expect('24 oauth-only last method denied', format('SELECT public.renderlab_identity_grant(''unlink'',NULL,%L)', ib_g), 'last usable sign-in method');
 INSERT INTO renderlab_private.link_grants (user_id, action, provider, session_id, expires_at)
 VALUES (ua, 'link', 'google', sa1, now() - interval '1 second');
 r := r || pg_temp.expect('25 expired grant denied', format('SELECT pg_temp.mkident(gen_random_uuid(),%L,''google'',''a7-google-a3'',''x@example.invalid'',true)', ua), 'requires a recent RenderLab grant');
 DELETE FROM renderlab_private.link_grants WHERE user_id = ua;
 PERFORM pg_temp.as_user(ua, sa1, 'aal1');
 PERFORM public.renderlab_identity_grant('link', 'google');
 INSERT INTO renderlab_private.link_grants (user_id, action, provider, identity_id, session_id, expires_at)
 VALUES (ua, 'unlink', 'email', ia_mail, sa1, now() + interval '5 minutes')
 ON CONFLICT (user_id) DO UPDATE SET action='unlink', provider='email', identity_id=EXCLUDED.identity_id, expires_at=EXCLUDED.expires_at;
 r := r || pg_temp.expect('26 newer grant supersedes older', format('SELECT pg_temp.mkident(gen_random_uuid(),%L,''google'',''a7-google-a4'',''x@example.invalid'',true)', ua), 'requires a recent RenderLab grant');
 DELETE FROM renderlab_private.link_grants WHERE user_id = ua;
 r := r || pg_temp.expect('27 same verified email auto-link allowed', format('SELECT pg_temp.mkident(gen_random_uuid(),%L,''google'',''a7-google-d'',''A7-D@example.invalid'',true)', ud), '');
 r := r || pg_temp.expect('28 unverified same email denied', format('SELECT pg_temp.mkident(gen_random_uuid(),%L,''google'',''a7-google-c'',''a7-c@example.invalid'',false)', uc), 'requires a recent RenderLab grant');
 INSERT INTO auth.mfa_factors (id, user_id, factor_type, status, created_at, updated_at, friendly_name)
 VALUES (gen_random_uuid(), uc, 'totp', 'verified', now(), now(), 'a7-qa');
 PERFORM pg_temp.mksession(sc1, uc, 'aal1', '1 minute'); PERFORM pg_temp.mksession(sc2, uc, 'aal2', '1 minute');
 PERFORM pg_temp.as_user(uc, sc1, 'aal1');
 r := r || pg_temp.expect('29 MFA account needs AAL2', 'SELECT public.renderlab_identity_grant(''link'',''google'')', 'active session required');
 PERFORM pg_temp.as_user(uc, sc2, 'aal2');
 r := r || pg_temp.expect('30 MFA account with AAL2 granted', 'SELECT public.renderlab_identity_grant(''link'',''google'')', '');
 r := r || pg_temp.check('31 security events recorded', (SELECT count(*) FROM renderlab_private.security_events
   WHERE user_id = ua AND event IN ('link_granted','identity_linked','unlink_granted','identity_unlinked')) >= 4);
 r := r || pg_temp.expect('32 account deletion cascade allowed', format('DELETE FROM auth.users WHERE id=%L', ua), '');
 r := r || pg_temp.check('33 deleted account identities gone', NOT EXISTS (SELECT 1 FROM auth.identities WHERE user_id = ua));
 SELECT count(*) INTO fails FROM unnest(r) x WHERE x LIKE 'FAIL%';
 RAISE EXCEPTION 'A7_RESULTS passed=% failed=% | %', cardinality(r) - fails, fails, array_to_string(r, ' | ');
END $$;
