# Playground documentation

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Local usage](../../apps/playground/README.md) · [Screenshots](../visuals/README.md#actual-playground-screenshots)

[![Playground architecture](../visuals/playground-architecture.svg)](../visuals/playground-architecture.svg)

| Phase / feature | Status | Evidence |
|---|---|---|
| P1 contract | 🟢 Complete | [Audit](P1-CONTRACT.md) · [Typed contract](contract.ts) |
| P2 shell / P3 registry-driven forms | 🟢 Complete | [App guide](../../apps/playground/README.md) |
| P4 managed execution | 🟢 Complete | [Lifecycle](P4-LIFECYCLE.md) |
| P5 history / diagnostics | 🟢 Complete | [History](P5-HISTORY.md) |
| P6 real image workflows | 🟢 Complete in scope | [Qualification](P6-QUALIFICATION.md) · [Results](p6-workflow-results.json) |
| Cleanup | 🟢 Complete in scope | [Cleanup](CLEANUP.md) · [Follow-up](CLEANUP-FOLLOWUP.md) |
| Full/Lite and browser verification | 🟢 Representative coverage | [Browser results](cleanup-browser-results.json) · [Full multi-ref](cleanup-full-multiref-results.json) |
| Batch support | 🟢 Implemented; representative Full/Lite renders and hardening verified | [Batch implementation](../architecture/BATCH-IMPLEMENTATION.md) |

[Open local playground](http://127.0.0.1:3300) when its process is running. No automatic startup after reboot. Phase documents retain historical findings; follow-up evidence supersedes earlier limitations.