# RenderLab — dashboard

[Handoff](../HANDOFF.md) | [Visual library](visuals/README.md) | [Documentation rules](DOCUMENTATION.md)

**2026-12-07:** Google Stitch is the active external UI design workspace; the earlier Freefield frontend adoption plan is superseded. Retired custom frontend and UI remain removed; backend remains intact. Recovery records and historical qualification evidence retained.

![Managed architecture](visuals/system-overview.svg)

| Area | Evidence |
|---|---|
| Inference / preparation / history | [Infrastructure](../model-infra/README.md) |
| Registry and models | [Registry](../workflow-registry/README.md) |
| Apps and templates | [A1–A6](architecture/APP-ABSTRACTION.md) · [Templates](architecture/A6-TEMPLATES.md) |
| Batch execution | [Implementation](architecture/BATCH-IMPLEMENTATION.md) · [Hardening](architecture/BATCH-HARDENING.md) |
| Compatibility | [A5](architecture/A5-QUALIFICATION.md) · [Image follow-up](architecture/IMAGE-QUALIFICATION-FOLLOWUP.md) |
| Kandinsky ImageSR | [Qualification](architecture/KANDINSKY-IMAGESR.md) |
| Security | [Remediation](architecture/SECURITY-REMEDIATION.md) |
| Freefield comparison | [Post-A6 audit](architecture/FREEFIELD-COMPARISON.md) |
| Frontend retirement | [Cleanup scope and evidence](architecture/FRONTEND-RETIREMENT.md) |
| Production operations | [Recovery runbook](architecture/OPERATIONS-RUNBOOK.md) · [Enterprise gap audit](architecture/ENTERPRISE-GAP-AUDIT.md) · [P1 library index](architecture/P1-LIBRARY-INDEX.md) · [B3 media delivery](architecture/B3-MEDIA-DELIVERY.md) · [P4 scaling](architecture/P4-SCALING.md) · [P4 parallel renders](architecture/P4-PARALLEL-RENDERS.md) |
| Account management | [Backend specification and auth foundation](architecture/ACCOUNT-SETTINGS.md) · [A9 live-session runbook](architecture/A9-LIVE-SESSION.md) |
| Stitch UI vs backend | [UI ↔ backend map](architecture/UI-BACKEND-MAP.md): 🟢 covered · 🟠 backend missing · 🔵 UI missing (shown on the status dashboard) |
| Storage performance | [Optimization proposal (not implemented)](architecture/STORAGE-PERFORMANCE.md) |

![Creative app execution](visuals/creative-app-execution.svg)

## Roadmap

[Authoritative release checklist](architecture/AUTH-READINESS.md) | [Live auth evidence](architecture/AUTH-LIVE-QUALIFICATION.md)

**Live status dashboard (this PC only):** it starts by itself at login (task `RenderLab status dashboard`, owner decision 2026-12-10; `-RemoveAutoStart` removes it), or run [status-dashboard.ps1](../tools/status-dashboard.ps1); open http://127.0.0.1:8790. No window is shown. A hidden watchdog restarts it if it stops or stops answering, and an open tab reloads itself if its data is over 3 minutes old. `-Stop` stops both; log in `B:\homelab
enderlab-inference\dashboard-logs`. It is read-only: milestones are parsed from the checklist, and git, CI, Modal and local test relays are checked live. Agents keep it accurate by updating the checklist; do not hard-code status in the dashboard.

| Stage | Status |
|---|---|
| Inference, registry, creative apps, archives | Representative qualification passed |
| Auth, receipts, hosted API restart, batch stop, isolation | Live qualified in protected environment |
| Hosted archive deletion (B1a) | [Complete and live verified](architecture/AUTH-READINESS.md#b1a-final-live-qualification). Cancellation-only host restored. |
| Execution reliability (B1b) | [Complete and live verified](architecture/AUTH-READINESS.md#b1b-final-live-queue-and-reconnect-qualification---2026-12-08): worker interruption, bounded retry, queue and reconnect |
| Account settings and private media optimization | Open |
| Production API and Stitch integration | Not released |

**Reliability Engineering (P3): 🟢 engineering complete, live qualification pending** → [P7 acceptance criteria](architecture/P7-ACCEPTANCE.md) · [FMEA §11](architecture/RENDER-FMEA.md#11-d1d3-implemented-2026-12-13) · [P3 closure plan](architecture/P3-CLOSURE-PLAN.md).

**Now: Perceived Performance Engineering** — 🟡 [source of truth](architecture/PERCEIVED-PERFORMANCE.md): PP1–PP9 decided 2026-12-13, backend and PP6 Supabase Realtime built offline, Stitch designs ready for owner review ([investigation](architecture/PERCEIVED-PERFORMANCE-INVESTIGATION.md) · [proposals](architecture/PERCEIVED-PERFORMANCE-PROPOSALS.md) · [PP4](architecture/PP4-QUEUE-POSITION.md)). Earlier reliability work: [Modal platform audit](architecture/MODAL-PLATFORM-AUDIT.md) · [Modal architecture assessment](architecture/MODAL-ARCHITECTURE-ASSESSMENT.md) · [Single-path render design](architecture/SINGLE-PATH-RENDER-DESIGN.md) (deploy at P7) · [Started-render cancel study](architecture/RENDER-CANCELLATION-STUDY.md).

**Owner scope:** no generation quotas, billing, credits, subscriptions or Apple sign-in. Stitch remains external; retired frontend stays removed. Current tasks live in the release checklist only. Historical evidence is retained.

Audit baseline (2026-12-08): 222 Python and 22 Node regression tests passed, seven workflows validated, 471 local documentation links and 24 SVGs passed; GitHub CI and CodeQL green with no open CodeQL/Dependabot alerts. Three deployed Modal apps, zero active containers at inspection. Dated observations, not a continuous health guarantee.
