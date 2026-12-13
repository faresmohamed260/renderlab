"""PP6 (owner decision 2026-12-13): live generation progress over Supabase Realtime.

Mechanism (chosen after reading Supabase's docs, see docs/architecture/PERCEIVED-PERFORMANCE.md#pp6-supabase-realtime):
Broadcast from the database on a PRIVATE channel, one channel per signed-in user. No table is exposed: no
Postgres Changes, no publication of renderlab_jobs, and clients cannot send to the channel.

  writer state write (render_queue, one transaction)
    -> SAVEPOINT; SELECT renderlab_jobs.publish_progress(owner, payload)   (SECURITY DEFINER, writer role only)
         -> realtime.send(payload, 'progress', 'renderlab:progress:<auth uid>', private => true)
    -> state committed; the message exists only if the state did (same transaction)

The message is a hint for near-real-time display. GET /v1/jobs/{id} stays the authoritative state: the app reads
it on subscribe, on every reconnect (missed messages), on any gap, and when an image is done (final record,
outputs and links). A failed send never changes or delays a render: it is rolled back to the savepoint and logged.

Payload (version 1, per image, small, no user text): task, seq (ms, increases per task), stage, stageSince (ms),
step/total, waiting {ahead} | outcome | cancel. Stage names and cancel states are perceived.py's.
"""
import json
import re

from perceived import cancel_state, stage_of, stage_since

EVENT = "progress"
VERSION = 1
TOPIC_PREFIX = "renderlab:progress:"
OWNER = re.compile(r"supabase:[a-z0-9]{1,64}:([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")
MAX_PAYLOAD = 1000  # the SQL function refuses larger payloads too (perceived-performance-realtime.sql)


def topic_for(owner):
    """Supabase Auth users only (the channel is authorized by auth.uid()); other owners get no live channel."""
    m = OWNER.fullmatch(owner or "")
    return TOPIC_PREFIX + m.group(1) if m else None


def payload(row, *, canceled=False, pool_full=None, ahead=None, at):
    """One image's live state from its render_tasks row (as committed in the same transaction)."""
    stage = stage_of(row, pool_full=pool_full)
    since = stage_since(row, stage)
    out = {"v": VERSION, "task": row["id"], "seq": int(at * 1000), "stage": stage,
           "stageSince": int(since * 1000) if since else None}
    if stage == "generating" and row.get("progress_step"):
        out["step"], out["total"] = row["progress_step"], row["progress_total"]
    if stage == "waiting_for_gpu" and ahead is not None:
        out["waiting"] = {"ahead": int(ahead)}
    if stage == "done":
        out["outcome"] = row.get("outcome")
    if canceled:
        out["cancel"] = cancel_state(stage, row.get("outcome"))
    return out


def encode(value):
    text = json.dumps(value, separators=(",", ":"))
    if len(text) > MAX_PAYLOAD:
        raise ValueError("Progress payload too large")
    return text


class RealtimeSend:
    """Production publisher: called by RenderQueue inside its own transaction (db = that connection)."""

    def __call__(self, db, owner, value):
        if topic_for(owner) is None:
            return False
        db.execute("SELECT renderlab_jobs.publish_progress(?, ?::jsonb)", (owner, encode(value)))
        return True


_RANK = {s: i for i, s in enumerate(("preparing", "waiting_for_gpu", "starting_gpu", "waiting_in_batch",
                                     "generating", "saving", "done"))}
_RANK["waiting_for_gpu"] = _RANK["starting_gpu"]  # a full pool can free up and fill again: same rank, by seq


def merge(current, message):
    """Reference rule for the app (and its tests): fold a live message into one image's shown state.

    Backend states only move forward (stage forward-only, step never decreases, settled is final), so the app
    orders by lifecycle, not by clocks: a message that is behind what is shown (late, duplicated or replayed after
    a GET) is ignored. Within the same stage and step, the newer seq wins (waiting count, cancel state).
    Returns the new state, or `current` unchanged."""
    if not isinstance(message, dict) or message.get("v") != VERSION or message.get("stage") not in _RANK:
        return current
    if current is None:
        return message
    if current.get("stage") == "done":
        return current  # final; the record comes from GET
    a = (_RANK.get(current.get("stage"), -1), current.get("step") or 0)
    b = (_RANK[message["stage"]], message.get("step") or 0)
    if b > a or (b == a and (message.get("seq") or 0) > (current.get("seq") or 0)):
        return message
    return current
