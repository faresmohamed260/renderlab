# Full and Lite model variants

> [Back to visual overview](README.md) · Detailed engineering reference retained from the previous README. Historical commissioning notes are not current status.


[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Visual library](../../docs/visuals/README.md)

**🟢 Current:** FIBO Lite INT8 (default) and Full BF16 each qualified on five representative graphs on configured A10G. BiRefNet Full only. [Managed qualification](../../docs/architecture/IMAGE-QUALIFICATION-FOLLOWUP.md). Not exhaustive parameters or device tiers.


Adapted from Freefield `server/variants.ts`, `lite/variants.json` and pack builder at commit `b9540bc7` (MIT).

FIBO 2.0 uses official Comfy-Org BF16 and INT8 ConvRot files from the same immutable revision, CC BY-NC 4.0. Full uses the BF16 denoiser and Qwen3-VL text encoder (25.66 GB including the shared VAE); Lite uses the existing INT8 versions (13.60 GB). No workflow topology or preprocessing changes. Default selection comes from the generic app manifest's `default_variant`; FIBO defaults to Lite to preserve its existing behavior, while an explicit Full selects BF16. Other models without a reviewed Lite mapping still reject Lite. The default GPU remains A10G.

Old FIBO history entries were labeled full when INT8 was the only variant. They are not rewritten. Historical compatibility measurements have been reclassified as Lite with a legacy_variant marker, and the source lab runs remain unchanged. Explicit Full now means the BF16 files. The current qualification covers synthetic generation and single-reference editing on A10G; larger inputs and BF16 multi-reference editing are not GPU-qualified by this comparison. Earlier multi-reference INT8 qualification remains valid.

Use `python workflow-registry/stage-pack.py fibo-2 --execute` for Full or `python workflow-registry/stage-pack.py fibo-2-lite --execute` for Lite; both packs are already staged. Use `python -m modal run --env main model-infra/qualify_variants.py --execute --tier a10g` for the isolated comparison (paid GPU), or `--tier l40s` to test that tier. `python model-infra/qualify_variants_managed.py --execute` verifies native history selection and actual output prompt metadata. No implicit downloads.

A Lite variant is enabled only when variants.json maps a full weight to a reviewed smaller weight. Pin its repository commit, document the license and source, build and stage packs, validate both CPU graphs, and compare outputs and VRAM before exposing. BiRefNet Lite uses a different backbone unsupported by the current native loader; no mapping was added.
