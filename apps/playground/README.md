# RenderLab internal playground

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Technical reference](REFERENCE.md) · [Phase documentation](../../docs/playground/README.md)

**🟢 Implemented in image scope.** [Open playground](http://127.0.0.1:3300) when running on WANDA. Local loopback only; no automatic reboot startup.

## Preview

[![Implemented mask painter — browser capture](../../docs/visuals/playground-mask-painter.png)](../../docs/visuals/playground-mask-painter.png)

[Generate form](../../docs/visuals/playground-p3-generate.png) · [Edit form](../../docs/visuals/playground-p3-edit.png) · [Result](../../docs/visuals/playground-p4-result.png) · [History](../../docs/visuals/playground-p5-history.png)

Historical browser captures using synthetic inputs or redacted metadata, not final product design.

## Architecture

[![Playground architecture](../../docs/visuals/playground-architecture.svg)](../../docs/visuals/playground-architecture.svg)

| App capability | Status |
|---|---|
| Registry-driven forms / Astryx | 🟢 Implemented |
| Validation and managed submit | 🟢 Implemented |
| Progress, preview, cancellation and recovery | 🟢 Qualified within scope |
| Owner-scoped history and diagnostics | 🟢 Implemented |
| Mask drawing | 🟢 App-owned |
| Generic batch controls | 🟢 Implemented; browser checked |
| Reboot startup | ⚪ Excluded |

[![Batch count selector](../../docs/visuals/playground-batch-controls.png)](../../docs/architecture/BATCH-IMPLEMENTATION.md)

## Run locally

From this directory on WANDA (authenticated trusted SDK profile required):

```sh
npm ci
npm run build
npm start
```

Do not expose the trusted bridge publicly. [Setup and operator details](REFERENCE.md#local-use).

## Engineering references

| Need | Open |
|---|---|
| Runtime / diagnostics | [Technical reference](REFERENCE.md) |
| Forms and validation | [P3](REFERENCE.md#p3-forms-and-offline-validation) |
| Managed lifecycle | [P4](../../docs/playground/P4-LIFECYCLE.md) |
| History and diagnostics | [P5](../../docs/playground/P5-HISTORY.md) |
| Real image workflows | [P6](../../docs/playground/P6-QUALIFICATION.md) |
| Latest image qualification | [Cleanup](../../docs/playground/CLEANUP-FOLLOWUP.md) |
| Model-agnostic batching | [Implementation](../../docs/architecture/BATCH-IMPLEMENTATION.md) |
## Kandinsky ImageSR 2.0

[![Scale and creativity reference](../../docs/visuals/kandinsky-imagesr-controls.svg)](../../docs/architecture/KANDINSKY-IMAGESR.md)

[![Actual browser controls](../../docs/visuals/playground-imagesr-controls.png)](../../docs/architecture/KANDINSKY-IMAGESR.md)

Activated and browser tested. Real managed ×4 output and archive verified. Read [qualification details](../../docs/architecture/KANDINSKY-IMAGESR.md).

## Scope clarification

This playground is a temporary developer testing and qualification environment, not the permanent RenderLab studio. Keep it focused on testing infrastructure and app contracts. See [proposed creative app abstraction](../../docs/architecture/APP-ABSTRACTION.md).

The temporary client's existing catalog now shares canonical form and variant validation with the [A1 creative app contract](../creative/README.md). No app-first navigation or app dispatch is introduced yet.

A2/A3 shares the authoritative [offline form validation](../../model-infra/form_validation.py) with the [creative app resolver](../../model-infra/creative_routing.py). Existing playground model-first request and validation response shapes are unchanged; the permanent app layer does not depend on this client.

A4 adds optional app/implementation/model/mode identifiers to history projections while preserving existing model-first requests. The native app API lives in the shared history service, not this temporary client. [A4 contract](../../docs/architecture/APP-ABSTRACTION.md#a4-implementation--2026-12-04).
