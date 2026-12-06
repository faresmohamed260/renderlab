# RenderLab workflow registry

[Dashboard](../docs/README.md) · [Handoff](../HANDOFF.md) · [Technical reference](REFERENCE.md) · [Full/Lite variants](lite/README.md)

**🟢 Seven registered image workflows across three model families.** Model definitions describe their own inputs, graph, weights and optional preprocessing. The generic runner executes them.

## How a model becomes runnable

[![Registry architecture](../docs/visuals/registry-flow.svg)](../docs/visuals/registry-flow.svg)

## Available models

| Model | Mode | Variant | Status |
|---|---|---|---|
| FIBO 2.0 | Generate | Full / Lite | 🟢 Verified |
| FIBO 2.0 | Edit 1–4 references | Full / Lite | 🟢 Verified |
| BiRefNet | Remove background | Full | 🟢 Verified |
| Kandinsky ImageSR 2.0 | Enhance / Upscale | Full BF16 | 🟢 [Qualification](../docs/architecture/KANDINSKY-IMAGESR.md) |
| Video / audio | Future workflows | — | 🔵 Later |

[![Full/Lite graph qualification snapshot](../docs/visuals/qualification-status.svg)](../docs/architecture/IMAGE-QUALIFICATION-FOLLOWUP.md)

Historical checkpoint 420e5ea; representative graph tests, not exhaustive parameters.

## Where things live

| Area | Source |
|---|---|
| Workflow graph + manifest | [apps](apps) |
| Model contracts and preparation | [models](models) |
| Generic runner and registry | [server](server) |
| Schema | [schema](schema) |
| Variant mapping | [lite](lite) |
| Lab / managed evidence | [lab](lab) |
| Trusted SDK adapter | [renderlab.ts](renderlab.ts) |

## Operator guide

| Need | Details |
|---|---|
| Register a new model or workflow | [Add a workflow](REFERENCE.md#add-a-workflow) · [Ownership convention](REFERENCE.md#model-ownership-convention) |
| Use the SDK | [Server-side integration](REFERENCE.md#server-side-integration) |
| Pack staging and diagnostics | [Operational tooling](REFERENCE.md#operational-tooling) |
| Managed archive and recovery | [Native history](REFERENCE.md#durable-native-cpu-history) |
| Validate graphs and GPU compatibility | [Schema gate](REFERENCE.md#operator-diagnostics-and-cpu-schema-gate) · [Lab and variants](REFERENCE.md#measured-gpu-map-variants-and-lab) |
| Generic batch capability | 🟢 [Implementation and qualification](../docs/architecture/BATCH-IMPLEMENTATION.md) |

## BiRefNet background removal

🟢 Native original-size RGBA output. Full only; reviewed Lite backbone is incompatible with the pinned loader. [Integration and evidence](REFERENCE.md#birefnet-background-removal).

Preserve Freefield attribution. Technical reference retains all prior implementation details and operator commands.