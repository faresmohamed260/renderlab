"""Perceived Performance (owner decisions 2026-12-13): what the user is told while a render runs.

Pure functions, no I/O. Every value comes from recorded backend events (render_tasks rows and their PP2
timeline); nothing is invented. When evidence is missing the field is None and the app shows less, never a guess.

Stages (per image, PP1/PP8):
  preparing        the request is being prepared (prompt, inputs); not yet published to a GPU
  waiting_for_gpu  published, no GPU has taken it, and every GPU of this model is busy (PP4: `ahead` = calls
                   submitted EARLIER that are still waiting; a confirmed count, not an execution position)
  starting_gpu     published, no GPU has taken it yet, a GPU is free or starting
  waiting_in_batch a GPU took this batch and renders the earlier images first (exact: `imagesAhead`)
  generating       rendering now (`step`/`total` from the GPU)
  saving           the image exists; it is being saved to the library
  done             settled: `outcome` succeeded | failed | canceled | interrupted

ETA and delay notices (PP3/PP5) need an owner-approved EtaPolicy. Owner decision 2026-12-13: no numbers until P7
measurements and enough real renders exist; no provisional estimates. ETA_POLICY stays None until then, so no ETA
and no "slower than usual" flag are produced. They are user-feedback thresholds, independent of backend timeouts.
"""
import json
import statistics
from dataclasses import dataclass

def cancel_state(stage, outcome):
    """PP8: one image's cancel feedback once a cancel is saved for it. requested: saved, the image has not ended;
    confirmed: it ended canceled; finished_first: it finished before the stop reached it; not_applied: it ended
    another way (failed, interrupted)."""
    if stage != "done":
        return "requested"
    return {"canceled": "confirmed", "succeeded": "finished_first"}.get(outcome, "not_applied")


STAGES = ("preparing", "waiting_for_gpu", "starting_gpu", "waiting_in_batch", "generating", "saving", "done")
OUTCOMES = frozenset({"succeeded", "failed", "canceled", "interrupted"})


@dataclass(frozen=True)
class EtaPolicy:
    min_samples: int      # fewer measured samples for a segment: no ETA (owner: omit without enough evidence)
    low_q: float          # lower quantile of the shown range, 0..1
    high_q: float         # upper quantile of the shown range, 0..1
    window: int           # most recent successful renders per model used as samples
    slow_factor: float    # "slower than usual" once the current stage runs longer than slow_factor x its median

    def __post_init__(self):
        if not (self.min_samples >= 2 and 0 <= self.low_q < self.high_q <= 1 and self.window >= self.min_samples
                and self.slow_factor > 1):
            raise ValueError("Invalid ETA policy")


# Owner decision pending (see docs/architecture/PERCEIVED-PERFORMANCE.md#decisions-waiting-for-you).
ETA_POLICY = None


def timeline(row):
    try:
        line = json.loads(row.get("timeline") or "{}")
    except (TypeError, ValueError):
        line = {}
    line = {k: float(v) for k, v in line.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    if isinstance(row.get("created"), (int, float)):
        line["admitted"] = float(row["created"])
    return line


def stage_of(row, *, pool_full=None):
    """One image's stage from its render_tasks row. pool_full: our own evidence (None = unknown)."""
    if row.get("phase") == "settled":
        return "done"
    line = timeline(row)
    if row.get("phase") == "rendered" or "image_ready" in line:
        return "saving"
    stage = row.get("stage")
    if stage == "rendering":
        return "generating"
    if stage == "gpu_accepted":
        return "waiting_in_batch"  # accepted with the batch, its own render not started yet
    if "published" not in line:
        return "preparing"
    return "waiting_for_gpu" if pool_full else "starting_gpu"


def stage_since(row, stage):
    """When this image entered its stage (epoch), from recorded events only."""
    line = timeline(row)
    key = {"preparing": "admitted", "waiting_for_gpu": "published", "starting_gpu": "published",
           "waiting_in_batch": "gpu_accepted", "generating": "rendering", "saving": "image_ready"}.get(stage)
    if key and key in line:
        return line[key]
    return row.get("stage_at") if stage != "done" else None


def segments(sample_rows):
    """Measured durations (seconds) from recent successful renders of one model.

    prep:   admitted -> published (once per GPU call)
    start:  published -> first image rendering in that call; calls that waited for a full pool are left out
            (that wait is a queue, not a start)
    render: rendering -> image_ready (every image)
    save:   image_ready -> recorded (every image)"""
    groups, out = {}, {"prep": [], "start": [], "render": [], "save": []}
    for row in sample_rows:
        line = timeline(row)
        groups.setdefault(row.get("gpu_group") or row.get("id"), []).append(line)
        if "rendering" in line and "image_ready" in line and line["image_ready"] >= line["rendering"]:
            out["render"].append(line["image_ready"] - line["rendering"])
        if "image_ready" in line and "recorded" in line and line["recorded"] >= line["image_ready"]:
            out["save"].append(line["recorded"] - line["image_ready"])
    for lines in groups.values():
        first = min(lines, key=lambda l: l.get("rendering", float("inf")))
        if "admitted" in first and "published" in first and first["published"] >= first["admitted"]:
            out["prep"].append(first["published"] - first["admitted"])
        if "pool_wait" not in first and "published" in first and "rendering" in first \
                and first["rendering"] >= first["published"]:
            out["start"].append(first["rendering"] - first["published"])
    return out


def _quantile(values, q):
    values = sorted(values)
    if len(values) == 1:
        return values[0]
    pos = q * (len(values) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(values) - 1)
    return values[lo] + (values[hi] - values[lo]) * (pos - lo)


# Segments still ahead of the image, by stage. The current one is reduced by the time already spent in it.
_REMAINING = {"preparing": ("prep", "start", "render"), "starting_gpu": ("start", "render"),
              "generating": ("render",)}
_STAGE_SEGMENT = {"preparing": "prep", "starting_gpu": "start", "generating": "render", "saving": "save",
                  "waiting_in_batch": None, "waiting_for_gpu": None}


def eta(stage, elapsed, segs, policy):
    """Seconds until this image is on screen, as {"low", "high"} (whole seconds), or None.

    None when: no policy, too few samples for any needed segment, a stage with no reliable model
    (waiting_for_gpu: no measured turnover; waiting_in_batch: depends on the images ahead), or the current
    stage already ran past its measured upper bound (then the app says it is taking longer than usual)."""
    needed = _REMAINING.get(stage)
    if policy is None or needed is None or elapsed is None or elapsed < 0:
        return None
    low = high = 0.0
    for i, name in enumerate(needed):
        values = segs.get(name) or []
        if len(values) < policy.min_samples:
            return None
        lo, hi = _quantile(values, policy.low_q), _quantile(values, policy.high_q)
        if i == 0:
            if elapsed > hi:
                return None
            lo, hi = max(0.0, lo - elapsed), hi - elapsed
        low, high = low + lo, high + hi
    return {"low": int(low), "high": max(int(low) + 1, int(high + 0.999))}


def slow(stage, elapsed, segs, policy):
    """True when the current stage runs longer than slow_factor x its measured median; None when unknown.
    A display hint only: it never fails, stops or re-runs anything."""
    name = _STAGE_SEGMENT.get(stage)
    values = (segs.get(name) or []) if name else []
    if policy is None or elapsed is None or len(values) < policy.min_samples:
        return None
    return elapsed > policy.slow_factor * statistics.median(values)
