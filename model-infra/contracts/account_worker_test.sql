-- A9 part 3b live database qualification for account-worker.sql (worker role + export guards).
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
DO $$
DECLARE
 r text[] := '{}';
 u1 uuid := 'a9310000-0000-4000-8000-00000000000a'; u2 uuid := 'a9310000-0000-4000-8000-00000000000b';
 s1 uuid := 'a9310000-0000-4000-8000-0000000005a1'; s2 uuid := 'a9310000-0000-4000-8000-0000000005b1';
 e1 uuid; e2 uuid; e3 uuid; got uuid; n int; fails int;
 w text := 'renderlab_account_worker';
BEGIN
 r := r || pg_temp.check('01 worker role cannot log in yet and has no special powers', (SELECT NOT rolcanlogin AND NOT rolsuper
   AND NOT rolbypassrls AND NOT rolcreaterole AND NOT rolcreatedb AND NOT rolinherit FROM pg_roles WHERE rolname = w));
 r := r || pg_temp.check('02 worker can run every worker step', has_function_privilege(w, 'renderlab_private.claim_due_deletion()', 'EXECUTE')
   AND has_function_privilege(w, 'renderlab_private.record_deletion_step(uuid,text,text)', 'EXECUTE')
   AND has_function_privilege(w, 'renderlab_private.finish_account_deletion(uuid)', 'EXECUTE')
   AND has_function_privilege(w, 'renderlab_private.account_snapshot(uuid)', 'EXECUTE')
   AND has_function_privilege(w, 'renderlab_private.claim_export()', 'EXECUTE')
   AND has_function_privilege(w, 'renderlab_private.complete_export(uuid,text,bigint,text)', 'EXECUTE')
   AND has_function_privilege(w, 'renderlab_private.fail_export(uuid,text)', 'EXECUTE')
   AND has_function_privilege(w, 'renderlab_private.clear_export_artifact(uuid)', 'EXECUTE')
   AND has_function_privilege(w, 'renderlab_private.export_files(uuid)', 'EXECUTE'));
 r := r || pg_temp.check('03 worker cannot act as a user (request/cancel/export RPCs)',
   NOT has_function_privilege(w, 'renderlab_private.request_deletion()', 'EXECUTE')
   AND NOT has_function_privilege(w, 'renderlab_private.cancel_deletion()', 'EXECUTE')
   AND NOT has_function_privilege(w, 'renderlab_private.request_export()', 'EXECUTE')
   AND NOT has_function_privilege(w, 'renderlab_private.generate_recovery_codes()', 'EXECUTE')
   AND NOT has_function_privilege(w, 'public.renderlab_account_deletion_request()', 'EXECUTE'));
 r := r || pg_temp.check('04 worker has no direct table access', NOT has_table_privilege(w, 'renderlab_private.account_deletions', 'SELECT,INSERT,UPDATE,DELETE')
   AND NOT has_table_privilege(w, 'renderlab_private.account_exports', 'SELECT,INSERT,UPDATE,DELETE')
   AND NOT has_table_privilege(w, 'auth.users', 'SELECT,DELETE') AND NOT has_table_privilege(w, 'storage.objects', 'SELECT,DELETE')
   AND NOT has_table_privilege(w, 'renderlab_jobs.jobs', 'SELECT,DELETE') AND NOT has_table_privilege(w, 'renderlab_private.recovery_codes', 'SELECT'));
 r := r || pg_temp.check('05 other roles still cannot run worker steps', NOT has_function_privilege('authenticated', 'renderlab_private.export_files(uuid)', 'EXECUTE')
   AND NOT has_function_privilege('service_role', 'renderlab_private.claim_export()', 'EXECUTE')
   AND NOT has_function_privilege('anon', 'renderlab_private.complete_export(uuid,text,bigint,text)', 'EXECUTE'));

 PERFORM pg_temp.mkuser(u1, 'a9w-a@example.invalid', true); PERFORM pg_temp.mkuser(u2, 'a9w-b@example.invalid', true);
 PERFORM pg_temp.mksession(s1, u1, 'aal1', '1 minute'); PERFORM pg_temp.mksession(s2, u2, 'aal1', '1 minute');
 PERFORM pg_temp.as_user(u1, s1, 'aal1'); e1 := public.renderlab_export_request();
 PERFORM public.renderlab_account_deletion_request();
 PERFORM pg_temp.as_user(u2, s2, 'aal1'); e2 := public.renderlab_export_request();
 PERFORM set_config('request.jwt.claims', '', true);
 SELECT c.export_id INTO got FROM renderlab_private.claim_export() c;
 r := r || pg_temp.check('06 export of an account being deleted is never claimed', got = e2
   AND (SELECT state FROM renderlab_private.account_exports WHERE id = e1) = 'requested');
 UPDATE renderlab_private.account_exports SET state = 'building' WHERE id = e1;
 r := r || pg_temp.expect('07 completion refused once deletion is requested', format('SELECT renderlab_private.complete_export(%L, %L, 10, %L)', e1,
   'exports/' || u1 || '/' || e1 || '.zip', repeat('c', 64)), 'account being deleted');
 PERFORM renderlab_private.complete_export(e2, 'exports/' || u2 || '/' || e2 || '.zip', 10, repeat('c', 64));
 r := r || pg_temp.check('08 normal account completes', (SELECT state FROM renderlab_private.account_exports WHERE id = e2) = 'ready');
 r := r || pg_temp.check('09 account file list: that account''s stored files only', (SELECT array_agg(export_id) FROM renderlab_private.export_files(u2)) = ARRAY[e2]
   AND NOT EXISTS (SELECT 1 FROM renderlab_private.export_files(u1)));
 r := r || pg_temp.check('10 expiry list excludes files still within 7 days', NOT EXISTS (SELECT 1 FROM renderlab_private.export_files(NULL) WHERE export_id = e2));
 UPDATE renderlab_private.account_exports SET ready_at = ready_at - interval '8 days', expires_at = expires_at - interval '8 days' WHERE id = e2;
 EXECUTE (SELECT command FROM cron.job WHERE jobname = 'renderlab-export-expiry');
 r := r || pg_temp.check('11 expired file listed for removal, then cleared', EXISTS (SELECT 1 FROM renderlab_private.export_files(NULL) WHERE export_id = e2));
 PERFORM renderlab_private.clear_export_artifact(e2);
 r := r || pg_temp.check('12 cleared file no longer listed', NOT EXISTS (SELECT 1 FROM renderlab_private.export_files(NULL) WHERE export_id = e2));
 SELECT count(*) INTO fails FROM unnest(r) x WHERE x LIKE 'FAIL%';
 RAISE EXCEPTION 'A9W_RESULTS passed=% failed=% | %', cardinality(r) - fails, fails, array_to_string(r, ' | ');
END $$;
