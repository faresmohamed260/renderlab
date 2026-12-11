-- A9 part 3a live database qualification for account-lifecycle.sql.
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
CREATE FUNCTION pg_temp.mkjob(u uuid, phase text) RETURNS text LANGUAGE plpgsql AS $$
DECLARE j text := replace(gen_random_uuid()::text, '-', '');
BEGIN
 INSERT INTO renderlab_jobs.jobs (id, owner, action_key, fingerprint, created)
 VALUES (j, 'supabase:rashyleshocuvpgcooxy:' || u, 'a9-qa-' || j, repeat('a', 64), extract(epoch FROM now()));
 INSERT INTO renderlab_jobs.attempts (job_id, operation, operation_key, phase, receipt, created)
 VALUES (j, 'run', 'a9-qa-op', phase, CASE WHEN phase IN ('submitted','settled') THEN 'a9-qa-receipt' END, extract(epoch FROM now()));
 RETURN j;
END $$;

DO $$
DECLARE
 r text[] := '{}';
 u1 uuid := 'a9300000-0000-4000-8000-00000000000a'; u2 uuid := 'a9300000-0000-4000-8000-00000000000b';
 u3 uuid := 'a9300000-0000-4000-8000-00000000000c';
 s1 uuid := 'a9300000-0000-4000-8000-0000000005a1'; s1b uuid := 'a9300000-0000-4000-8000-0000000005a2';
 s1old uuid := 'a9300000-0000-4000-8000-0000000005a3'; s1c uuid := 'a9300000-0000-4000-8000-0000000005a4';
 s2a uuid := 'a9300000-0000-4000-8000-0000000005b1'; s2b uuid := 'a9300000-0000-4000-8000-0000000005b2';
 s3 uuid := 'a9300000-0000-4000-8000-0000000005c1'; s3old uuid := 'a9300000-0000-4000-8000-0000000005c2';
 p1 timestamptz; p2 timestamptz; who uuid; e1 uuid; e2 uuid; j1 text; j3 text; snap jsonb; ok boolean; n int; fails int;
BEGIN
 PERFORM pg_temp.mkuser(u1, 'a9l-a@example.invalid', true);
 PERFORM pg_temp.mkuser(u2, 'a9l-b@example.invalid', true);
 PERFORM pg_temp.mkuser(u3, 'a9l-c@example.invalid', true);
 PERFORM pg_temp.mksession(s1, u1, 'aal1', '1 minute'); PERFORM pg_temp.mksession(s1b, u1, 'aal1', '1 minute');
 PERFORM pg_temp.mksession(s1old, u1, 'aal1', '2 hours');
 PERFORM pg_temp.mkfactor(gen_random_uuid(), u2, 'verified');
 PERFORM pg_temp.mksession(s2a, u2, 'aal1', '1 minute'); PERFORM pg_temp.mksession(s2b, u2, 'aal2', '1 minute');
 PERFORM pg_temp.mksession(s3, u3, 'aal1', '1 minute'); PERFORM pg_temp.mksession(s3old, u3, 'aal1', '2 hours');

 PERFORM set_config('request.jwt.claims', '', true);
 r := r || pg_temp.expect('01 signed-out caller refused', 'SELECT * FROM public.renderlab_account_deletion_status()', 'authentication required');
 PERFORM pg_temp.as_user(u1, s1old, 'aal1');
 r := r || pg_temp.expect('02 deletion needs a recent sign-in', 'SELECT public.renderlab_account_deletion_request()', 'recent sign-in required');
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 p1 := public.renderlab_account_deletion_request();
 r := r || pg_temp.check('03 deletion scheduled 7 days out', p1 BETWEEN now() + interval '7 days' - interval '1 minute' AND now() + interval '7 days' + interval '1 minute');
 r := r || pg_temp.check('04 every other device signed out, this one kept', (SELECT array_agg(id) FROM auth.sessions WHERE user_id = u1) = ARRAY[s1]);
 r := r || pg_temp.check('05 account locked at once (RenderLab refuses the session)', NOT public.renderlab_session_active());
 r := r || pg_temp.expect('06 locked: profile refused', 'SELECT * FROM public.renderlab_profile()', 'active session required');
 r := r || pg_temp.expect('07 locked: new export refused', 'SELECT public.renderlab_export_request()', 'active session required');
 r := r || pg_temp.check('08 locked account can still see its deletion status', (SELECT state = 'scheduled' AND purge_after = p1
   FROM public.renderlab_account_deletion_status()));
 r := r || pg_temp.check('09 asking again keeps the same date', public.renderlab_account_deletion_request() = p1);
 PERFORM pg_temp.mksession(s1old, u1, 'aal1', '2 hours');
 PERFORM pg_temp.as_user(u1, s1old, 'aal1');
 r := r || pg_temp.expect('10 cancel needs a recent sign-in', 'SELECT public.renderlab_account_deletion_cancel()', 'recent sign-in required');
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 ok := public.renderlab_account_deletion_cancel();
 r := r || pg_temp.check('11 cancel within the 7 days unlocks the account', ok AND public.renderlab_session_active()
   AND NOT EXISTS (SELECT 1 FROM public.renderlab_account_deletion_status()));
 r := r || pg_temp.check('12 history: requested and cancelled', (SELECT count(DISTINCT event) FROM renderlab_private.security_events
   WHERE user_id = u1 AND event IN ('deletion_requested','deletion_canceled')) = 2);

 PERFORM pg_temp.as_user(u2, s2a, 'aal1');
 r := r || pg_temp.expect('13 2-step account at AAL1 cannot request deletion', 'SELECT public.renderlab_account_deletion_request()', 'active session required');
 PERFORM pg_temp.as_user(u2, s2b, 'aal2');
 p2 := public.renderlab_account_deletion_request();
 PERFORM pg_temp.mksession(s2a, u2, 'aal1', '1 minute');
 PERFORM pg_temp.as_user(u2, s2a, 'aal1');
 r := r || pg_temp.expect('14 2-step account at AAL1 cannot cancel', 'SELECT public.renderlab_account_deletion_cancel()', 'active session required');

 PERFORM set_config('request.jwt.claims', '', true);
 r := r || pg_temp.check('15 nothing is purged before the 7 days end', renderlab_private.claim_due_deletion() IS NULL);
 PERFORM pg_temp.as_user(u1, s1, 'aal1');
 p1 := public.renderlab_account_deletion_request();
 UPDATE renderlab_private.account_deletions SET requested_at = requested_at - interval '8 days',
   purge_after = purge_after - interval '8 days' WHERE user_id = u1;
 PERFORM set_config('request.jwt.claims', '', true);
 who := renderlab_private.claim_due_deletion();
 r := r || pg_temp.check('16 due account claimed for purge; all its sessions ended', who = u1
   AND (SELECT state FROM renderlab_private.account_deletions WHERE user_id = u1) = 'purging'
   AND NOT EXISTS (SELECT 1 FROM auth.sessions WHERE user_id = u1));
 PERFORM pg_temp.mksession(s1c, u1, 'aal1', '1 minute');
 PERFORM pg_temp.as_user(u1, s1c, 'aal1');
 r := r || pg_temp.expect('17 cannot cancel once the purge has started', 'SELECT public.renderlab_account_deletion_cancel()', 'already in progress');
 PERFORM set_config('request.jwt.claims', '', true);
 r := r || pg_temp.expect('18 finish refused before cleanup steps confirmed', format('SELECT renderlab_private.finish_account_deletion(%L)', u1), 'cleanup steps not confirmed');
 r := r || pg_temp.expect('19 unknown cleanup step refused', format('SELECT renderlab_private.record_deletion_step(%L, ''everything'')', u1), 'unknown deletion step');
 PERFORM renderlab_private.record_deletion_step(u1, 'history', 'R2 timeout');
 r := r || pg_temp.check('20 failed step recorded as error, not as done', (SELECT NOT (checkpoints ? 'history') AND last_error LIKE 'history: R2 timeout%'
   FROM renderlab_private.account_deletions WHERE user_id = u1));
 PERFORM renderlab_private.record_deletion_step(u1, 'history'); PERFORM renderlab_private.record_deletion_step(u1, 'storage');
 PERFORM renderlab_private.record_deletion_step(u1, 'exports');
 j1 := pg_temp.mkjob(u1, 'submitted');
 j3 := pg_temp.mkjob(u3, 'submitted');
 r := r || pg_temp.expect('21 never forced: refused while a job is unsettled', format('SELECT renderlab_private.finish_account_deletion(%L)', u1), 'unsettled jobs need inspection');
 INSERT INTO renderlab_jobs.attempts (job_id, operation, operation_key, phase, receipt, native_status, created)
 VALUES (j1, 'recover', 'a9-qa-op2', 'settled', 'a9-qa-receipt', 'succeeded', extract(epoch FROM now()));
 INSERT INTO storage.objects (bucket_id, name, owner_id, metadata) VALUES ('avatars', u1::text || '/avatar', u1::text, '{}');
 r := r || pg_temp.expect('22 refused while the profile photo is still stored', format('SELECT renderlab_private.finish_account_deletion(%L)', u1), 'profile photo still stored');
 PERFORM set_config('storage.allow_delete_query', 'true', true);
 DELETE FROM storage.objects WHERE bucket_id = 'avatars' AND name = u1::text || '/avatar';
 ok := renderlab_private.finish_account_deletion(u1);
 r := r || pg_temp.check('23 finish deletes the account and its receipts', ok AND NOT EXISTS (SELECT 1 FROM auth.users WHERE id = u1)
   AND NOT EXISTS (SELECT 1 FROM renderlab_jobs.jobs WHERE id = j1) AND NOT EXISTS (SELECT 1 FROM renderlab_jobs.attempts WHERE job_id = j1));
 r := r || pg_temp.check('24 nothing left: request, history, profile', NOT EXISTS (SELECT 1 FROM renderlab_private.account_deletions WHERE user_id = u1)
   AND NOT EXISTS (SELECT 1 FROM renderlab_private.security_events WHERE user_id = u1));
 r := r || pg_temp.check('25 another account''s receipts untouched', EXISTS (SELECT 1 FROM renderlab_jobs.jobs WHERE id = j3));
 UPDATE renderlab_private.account_deletions SET requested_at = requested_at - interval '8 days',
   purge_after = purge_after - interval '8 days' WHERE user_id = u2;
 who := renderlab_private.claim_due_deletion();
 r := r || pg_temp.check('26 a running purge is not claimed twice', who = u2 AND renderlab_private.claim_due_deletion() IS NULL);
 UPDATE renderlab_private.account_deletions SET updated_at = now() - interval '2 hours' WHERE user_id = u2;
 who := renderlab_private.claim_due_deletion();
 r := r || pg_temp.check('27 a stalled purge is resumed after 1 hour', who = u2
   AND (SELECT attempts FROM renderlab_private.account_deletions WHERE user_id = u2) = 2);

 PERFORM pg_temp.as_user(u3, s3old, 'aal1');
 r := r || pg_temp.expect('28 export needs a recent sign-in', 'SELECT public.renderlab_export_request()', 'recent sign-in required');
 PERFORM pg_temp.as_user(u3, s3, 'aal1');
 e1 := public.renderlab_export_request();
 r := r || pg_temp.check('29 asking again returns the same export', public.renderlab_export_request() = e1
   AND (SELECT count(*) FROM renderlab_private.account_exports WHERE user_id = u3) = 1);
 r := r || pg_temp.check('30 own export list shows it as requested', (SELECT state FROM public.renderlab_exports() WHERE export_id = e1) = 'requested');
 PERFORM set_config('request.jwt.claims', '', true);
 SELECT c.export_id = e1 AND c.user_id = u3 INTO ok FROM renderlab_private.claim_export() c;
 r := r || pg_temp.check('31 worker claims it', ok AND (SELECT state FROM renderlab_private.account_exports WHERE id = e1) = 'building');
 r := r || pg_temp.expect('32 export file must be at its own path', format('SELECT renderlab_private.complete_export(%L, %L, 10, %L)', e1,
   'exports/' || u1 || '/' || e1 || '.zip', repeat('b', 64)), 'wrong file');
 PERFORM renderlab_private.complete_export(e1, 'exports/' || u3 || '/' || e1 || '.zip', 1234, repeat('b', 64));
 r := r || pg_temp.check('33 ready with a 7-day link, history recorded', (SELECT state = 'ready' AND expires_at = ready_at + interval '7 days'
   FROM renderlab_private.account_exports WHERE id = e1) AND EXISTS (SELECT 1 FROM renderlab_private.security_events WHERE user_id = u3 AND event = 'export_ready'));
 PERFORM pg_temp.as_user(u3, s3, 'aal1');
 e2 := public.renderlab_export_request();
 r := r || pg_temp.check('34 a new export can be requested after one is ready', e2 <> e1);
 snap := renderlab_private.account_snapshot(u3);
 r := r || pg_temp.check('35 snapshot: account, history and job receipts included', snap->'account'->>'email' = 'a9l-c@example.invalid'
   AND jsonb_array_length(snap->'security_history') >= 2 AND jsonb_array_length(snap->'job_receipts') = 1
   AND snap->>'format' = 'renderlab-account-export-v1');
 r := r || pg_temp.check('36 snapshot has no secrets (password hash, 2-step secret, code hashes, tokens)',
   snap::text !~* '(encrypted_password|\$2a\$|secret|code_hash|token)');
 UPDATE renderlab_private.account_exports SET ready_at = ready_at - interval '8 days', expires_at = expires_at - interval '8 days' WHERE id = e1;
 EXECUTE (SELECT command FROM cron.job WHERE jobname = 'renderlab-export-expiry');
 r := r || pg_temp.check('37 hourly job expires the 7-day link', (SELECT state FROM renderlab_private.account_exports WHERE id = e1) = 'expired');
 PERFORM renderlab_private.clear_export_artifact(e1);
 r := r || pg_temp.check('38 file reference cleared after worker removal', (SELECT artifact_ref IS NULL FROM renderlab_private.account_exports WHERE id = e1));
 r := r || pg_temp.check('39 worker steps callable by nobody yet; user RPCs signed-in only',
   NOT has_function_privilege('authenticated', 'renderlab_private.finish_account_deletion(uuid)', 'EXECUTE')
   AND NOT has_function_privilege('service_role', 'renderlab_private.claim_due_deletion()', 'EXECUTE')
   AND NOT has_function_privilege('authenticated', 'renderlab_private.account_snapshot(uuid)', 'EXECUTE')
   AND NOT has_function_privilege('authenticated', 'renderlab_private.complete_export(uuid,text,bigint,text)', 'EXECUTE')
   AND NOT has_function_privilege('anon', 'public.renderlab_account_deletion_request()', 'EXECUTE')
   AND has_function_privilege('authenticated', 'public.renderlab_account_deletion_cancel()', 'EXECUTE'));
 SELECT count(*) INTO fails FROM unnest(r) x WHERE x LIKE 'FAIL%';
 RAISE EXCEPTION 'A9L_RESULTS passed=% failed=% | %', cardinality(r) - fails, fails, array_to_string(r, ' | ');
END $$;
