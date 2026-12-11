-- A9 part 2 display-name rule check (after renderlab_account_profile_ascii_name_rule). Synthetic user, always rolled back.
DO $$
DECLARE r text[] := '{}'; u uuid := 'a9300000-0000-4000-8000-00000000000a'; s uuid := 'a9300000-0000-4000-8000-0000000005a1'; c int; x text; fails int;
BEGIN
 INSERT INTO auth.users (id, instance_id, aud, role, email, encrypted_password, email_confirmed_at, created_at, updated_at, raw_app_meta_data, raw_user_meta_data)
 VALUES (u, '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'a9n@example.invalid', '', now(), now(), now(), '{}', '{}');
 INSERT INTO auth.sessions (id, user_id, created_at, updated_at, aal) VALUES (s, u, now(), now(), 'aal1');
 PERFORM set_config('request.jwt.claims', json_build_object('sub', u, 'session_id', s, 'aal', 'aal1', 'role', 'authenticated', 'is_anonymous', false)::text, true);
 FOREACH c IN ARRAY ARRAY[7, 173, 8203, 8207, 8234, 8238, 8288, 8297, 65279] LOOP
  BEGIN
   PERFORM public.renderlab_profile_update('ab' || chr(c) || 'cd');
   r := r || ('FAIL U+' || to_hex(c) || ' accepted');
  EXCEPTION WHEN others THEN
   r := r || (CASE WHEN sqlerrm LIKE '%1-50 visible%' THEN 'PASS' ELSE 'FAIL' END || ' U+' || to_hex(c) || ' refused');
  END;
 END LOOP;
 x := public.renderlab_profile_update(chr(1601) || chr(1575) || chr(1585) || chr(1587) || ' ' || chr(201) || 'mile ' || chr(127912) || ' O''Brien-Smith');
 r := r || (CASE WHEN x = chr(1601) || chr(1575) || chr(1585) || chr(1587) || ' ' || chr(201) || 'mile ' || chr(127912) || ' O''Brien-Smith'
            THEN 'PASS' ELSE 'FAIL' END || ' normal unicode name kept');
 x := public.renderlab_profile_update(repeat(chr(233), 50));
 r := r || (CASE WHEN char_length(x) = 50 THEN 'PASS' ELSE 'FAIL' END || ' 50 characters allowed');
 SELECT count(*) INTO fails FROM unnest(r) t WHERE t LIKE 'FAIL%';
 RAISE EXCEPTION 'A9N_RESULTS passed=% failed=% | %', cardinality(r) - fails, fails, array_to_string(r, ' | ');
END $$;
