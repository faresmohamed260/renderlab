# RenderLab

Model-agnostic managed AI inference on Modal. Personal research and portfolio project.

[**Project dashboard →**](docs/README.md) · [Living handoff](HANDOFF.md) · [Visual library](docs/visuals/README.md) · [Engineering instructions](AGENTS.md)

![Current system architecture](docs/visuals/system-overview.svg)

| Current capability | Status | Details |
|---|---|---|
| Managed image inference and archive | 🟢 Verified | [Infrastructure](model-infra/README.md) |
| FIBO Full and Lite | 🟢 5/5 each | [Qualification](docs/playground/CLEANUP-FOLLOWUP.md) |
| Internal playground | 🟢 Implemented | [Local access](apps/playground/README.md) |
| Generic batch generation | 🟢 Implemented; representative Full/Lite renders and hardening verified | [Implementation](docs/architecture/BATCH-IMPLEMENTATION.md) · [Hardening](docs/architecture/BATCH-HARDENING.md) |
| Video and audio | 🔵 Later | [Roadmap](docs/README.md#roadmap) |

**Next:** Plan video/audio model integration on owner instruction. Representative batch hardening passed. Physical-host/provider outages remain external limitations.

Read [HANDOFF.md](HANDOFF.md) for authoritative state, constraints and the exact next action. Statuses are documented checkpoints, not live service monitors.