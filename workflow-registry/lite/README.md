# Full and Lite model variants

[Dashboard](../../docs/README.md) · [Registry](../README.md) · [Technical reference](REFERENCE.md) · [Qualification](../../docs/architecture/IMAGE-QUALIFICATION-FOLLOWUP.md)

## FIBO 2.0 — model footprint

[![Full versus Lite model weight sizes](../../docs/visuals/variant-comparison.svg)](../../docs/visuals/variant-comparison.svg)

| | Full | Lite |
|---|---|---|
| Precision | BF16 | INT8 ConvRot |
| Model weights | 25.66 GB | 13.60 GB |
| Default | No | Yes |
| Generate + edit 1–4 refs | 🟢 5/5 | 🟢 5/5 |
| Pack staged | 🟢 Yes | 🟢 Yes |

Weights include shared VAE; sizes are not peak VRAM. Representative execution on configured A10G, not exhaustive GPU tiers.

## Model policy

| Rule | Detail |
|---|---|
| Variant selection | Generic manifest default and reviewed mapping |
| License | FIBO CC BY-NC 4.0; non-commercial project |
| BiRefNet | Full only; no reviewed compatible Lite mapping |
| Historical records | Preserve legacy INT8 labels and evidence |

[Mapping file](variants.json) · [Stage and qualify commands](REFERENCE.md) · [Latest managed results](../../docs/architecture/full-multiref-results.json)