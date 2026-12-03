# Full and Lite model variants

Adapted from Freefield `server/variants.ts`, `lite/variants.json` and pack builder at commit `b9540bc7` (MIT).

A Lite variant is enabled only when `variants.json` maps a full weight to a reviewed smaller weight. Pin its repository commit in `model-revisions.json`, document license and source, rebuild packs, stage the new pack, validate the CPU graph and compare the quality and VRAM in the isolated lab before exposing it. Existing FIBO weights are already INT8; no separate reviewed smaller weight is currently declared. Requests for Lite on FIBO fail before submission.

The runner, preparation binding and native history can carry an explicit `variant: "lite"` for future qualified models. The full variant remains the default.
