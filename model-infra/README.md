# RenderLab inference infrastructure

[Project dashboard](../docs/README.md) · [Handoff](../HANDOFF.md) · [Technical reference](REFERENCE.md) · [Qualification evidence](QUALIFICATION.md)

**🟢 Managed image inference implemented.** One on-demand Modal GPU worker, one trusted CPU history writer, private R2 archives. Generic batch generation is implemented in the existing history service; representative Lite and Full renders and exact archive readbacks passed. [Hardening](../docs/architecture/BATCH-HARDENING.md).

## Architecture

[![Managed inference lifecycle](../docs/visuals/inference-lifecycle.svg)](../docs/visuals/inference-lifecycle.svg)

[Full system diagram](../docs/visuals/system-overview.svg) · [FIBO internals](../docs/visuals/fibo-architecture.svg)

## Infrastructure at a glance

| Layer | Configuration | Status |
|---|---|---|
| CPU preparation | Model-owned input processing | 🟢 Implemented |
| GPU inference | A10G · ComfyUI + proxy · max 1 worker | 🟢 Qualified |
| Worker lifetime | Scale to zero · 120s idle | 🟢 Implemented |
| Managed history | One CPU writer · stable action keys | 🟢 Implemented |
| Media archive | Private R2 · SHA-256 verification | 🟢 Verified |
| Scratch recovery | Retain uncertain outputs; committed claims | 🟢 Isolated relocation verified |
| Provider/physical host failure | Actual provider outage/physical loss; current creative-path interruption (historical native worker replacement passed) | 🟠 Unverified |
| Generic batching | Durable parent / independent children | 🟢 [Qualification](../docs/architecture/BATCH-IMPLEMENTATION.md) |

## Storage and execution boundaries

| Storage | Purpose |
|---|---|
| Modal /models | Pinned model weights |
| Modal /data | Claims, receipts, scratch |
| Modal /history | Managed run metadata |
| Modal /lab | Isolated qualification |
| Private R2 | Verified original and generated media |

> [!IMPORTANT]
> Reuse the original owner/action key for recovery. Never resubmit uncertain work with a new key or delete unacknowledged scratch. Keep credentials server-side.

## Go directly to the details

| Task | Open reference |
|---|---|
| Submit, poll, cancel, SSE and idempotency | [Submission contract](REFERENCE.md#submission-contract) |
| FIBO / Gemini preparation | [FIBO integration](REFERENCE.md#fibo-20-integration) |
| Workflow registry and model management | [Registry](REFERENCE.md#shared-workflow-registry) · [Consolidated interface](REFERENCE.md#consolidated-interface) |
| Archive, recovery and quarantine | [Media lifecycle](REFERENCE.md#managed-media-lifecycle) · [Recovery](REFERENCE.md#durable-output-recovery-and-quarantine) |
| Model installation / downloads | [Pack tracking](REFERENCE.md#durable-pack-tracking) |
| Deployment and operator commands | [Technical reference](REFERENCE.md) · [Qualification commands](REFERENCE.md#reliability-qualification-commands) |
| Test results and limitations | [Qualification](QUALIFICATION.md) · [Latest image tests](../docs/architecture/IMAGE-QUALIFICATION-FOLLOWUP.md) |

## Generic batch execution

[![Implemented model-agnostic batch architecture](../docs/visuals/batch-architecture.svg)](../docs/architecture/BATCH.md)

🟢 Implemented and deployed; representative Full/Lite execution and archive verified. [Implementation and native API](../docs/architecture/BATCH-IMPLEMENTATION.md) · [Freefield audit](../docs/architecture/BATCH.md).

Based on Freefield MIT; [license](THIRD_PARTY_LICENSE).
## Nested model bundles

[![Kandinsky qualification](../docs/visuals/kandinsky-imagesr-qualification.svg)](../docs/architecture/KANDINSKY-IMAGESR.md)

The pinned pack installer supports nested Diffusers bundles in addition to flat ComfyUI checkpoints. [Bundle staging, node runtime and GPU qualification](../docs/architecture/KANDINSKY-IMAGESR.md).

## Creative app execution (A4)

[![Trusted app execution](../docs/visuals/creative-app-execution.svg)](../docs/architecture/APP-ABSTRACTION.md#a4-implementation--2026-12-04)

Existing CPU history service owns app admission, committed identity, exact prepared workflow guard and recovery. [Native actions and evidence](../docs/architecture/APP-ABSTRACTION.md#a4-implementation--2026-12-04). No additional service; A5 live compatibility and A6 representative derived-app qualification passed. [Latest comparison](../docs/architecture/FREEFIELD-COMPARISON.md).
