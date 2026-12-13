-- PP6 live progress over Supabase Realtime (owner decision 2026-12-13). docs/architecture/PERCEIVED-PERFORMANCE.md#pp6-supabase-realtime
-- NOT APPLIED YET. Apply at P7 after perceived-performance.sql, BEFORE the writer/API deploy.
-- Mechanism: Broadcast from the database on PRIVATE channels (Supabase's recommended option for scale and
-- security). No table is exposed: no Postgres Changes, no publication of renderlab_jobs, no client sends.
BEGIN;
SELECT pg_advisory_xact_lock(726830094201);

-- The writer role may publish ONLY through this function. The topic is derived here from the task's owner, so
-- the writer cannot address another user's channel by mistake; anything that is not a Supabase Auth owner, or an
-- oversized payload, is refused.
CREATE OR REPLACE FUNCTION renderlab_jobs.publish_progress(p_owner text, p_payload jsonb)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    m text[];
BEGIN
    m := regexp_match(p_owner,
        '^supabase:[a-z0-9]{1,64}:([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$');
    IF m IS NULL THEN
        RETURN;  -- not a Supabase Auth user: no live channel (GET /v1/jobs still works)
    END IF;
    IF jsonb_typeof(p_payload) <> 'object' OR length(p_payload::text) > 1000 THEN
        RAISE EXCEPTION 'invalid progress payload';
    END IF;
    PERFORM realtime.send(p_payload, 'progress', 'renderlab:progress:' || m[1], true);  -- private
END;
$$;
REVOKE ALL ON FUNCTION renderlab_jobs.publish_progress(text, jsonb) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION renderlab_jobs.publish_progress(text, jsonb) TO renderlab_render_queue;

-- Realtime Authorization: a signed-in user may join and receive ONLY their own progress topic. Checked by
-- Supabase when the channel is joined (cached for the connection; a new JWT re-checks it). No INSERT policy on
-- realtime.messages for these topics: clients cannot send or forge progress (RLS denies what no policy allows).
DROP POLICY IF EXISTS "renderlab progress: own topic only" ON realtime.messages;
CREATE POLICY "renderlab progress: own topic only" ON realtime.messages
    FOR SELECT TO authenticated
    USING (
        realtime.messages.extension = 'broadcast'
        AND (SELECT realtime.topic()) = 'renderlab:progress:' || (SELECT auth.uid())::text
    );

COMMIT;
-- After applying (P7 0.1): Realtime Settings -> turn OFF "Allow public access" so only private channels exist
-- (owner setting, dashboard: project -> Realtime -> Settings).
