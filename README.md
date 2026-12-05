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
| Kandinsky ImageSR 2.0 | 🟢 Activated; 10/10 isolated A10G tests | [Integration](docs/architecture/KANDINSKY-IMAGESR.md) |
| Creative app abstraction | 🟢 A1–A6 implemented; template execution qualified | [Architecture](docs/architecture/APP-ABSTRACTION.md) |
| Video and audio | 🔵 Later | [Roadmap](docs/README.md#roadmap) |

**Studio:** [D4 wireframe restart](docs/studio/CURRENT-STATUS.md). One screen at a time; approved Interference brand retained. Each screen goes to Stitch after its wireframe is approved; Home (formerly Explore) is approved in Stitch; Library requirements are ready for Stitch (no layout wireframes; Stitch designs freely).

Read [HANDOFF.md](HANDOFF.md) for authoritative state, constraints and the exact next action. Statuses are documented checkpoints, not live service monitors.
