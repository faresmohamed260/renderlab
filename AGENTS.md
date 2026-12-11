# RenderLab project instructions

- **Owner status dashboard: required on every message turn** (owner has ADHD; the dashboard is how they track and verify progress). The local read-only dashboard (tools/status-dashboard.ps1, http://127.0.0.1:8790) shows only what agents record, so before ending EVERY turn, with or without code changes:
  1. Update the milestone table in docs/architecture/AUTH-READINESS.md (status emoji, remaining order, "X/N milestones" line) whenever any milestone changed state, then run `python tools/architecture.py` to refresh the system map SVG (a CI test fails if it is stale). Add or relabel map boxes in tools/architecture.py when components are built or planned. Never hard-code status in the dashboard.
  2. Start HANDOFF.md "Current checkpoint" with a new paragraph. Its FIRST sentence is shown on the dashboard as "Latest update", so make it short, plain-language and owner-facing (what changed or that nothing changed). Technical detail follows it or goes in linked evidence.
  3. Run `python tools/status_data.py` (add `--live` to include git fetch and Modal) and check that the output matches reality. Fix the checklist/handoff, not the dashboard, if it does not.
  4. End the reply with a compact visual status taken from that output: overall X/N, A/B/E/U counts, the NOW item, any 🔴/🟠 health, and "Your move" (or "nothing waiting on you"). Keep it short. Details belong behind links.

Read HANDOFF.md and docs/README.md before working. Follow docs/DOCUMENTATION.md for all project communication and documentation. Use docs/architecture/AUTH-READINESS.md as the single authoritative current release checklist; HANDOFF.md records the current checkpoint and historical evidence. Inspect actual git/live state; model-infra/QUALIFICATION.md contains detailed evidence. New owner decisions supersede older notes.

- Preserve Freefield-derived registry. GPU renders on Modal only (renderlab-render); CPU work on the Oracle host. No other providers, local GPU inference, custom quantization, usage limits, billing or subscriptions.
- Generic batch orchestration and hardening are implemented; representative Full/Lite execution, shared storage, durable cancellation and controlled GPU worker replacement verified. See docs/architecture/BATCH-HARDENING.md for evidence and limitations. Audit contracts before adding UI or endpoints.
- Protect credentials, ownership, claims and verified R2 archives. Never automatically resubmit ambiguous jobs or bypass recovery/deletion safeguards.
- Test changes and qualify cloud workloads within authorized scope. Do not claim untested coverage.
- Before ending EVERY RenderLab project turn (including read-only audits, planning, decisions and progress checks), update HANDOFF.md with actual work or no-change checkpoint, evidence, blockers and exact next action. Update affected docs/dashboard; commit and push per existing authorized workflow. Record incomplete/dirty work honestly. Do not wait for the owner to ask.
- Preserve every project illustration from chat, including architecture, comparisons, lifecycle, status cards, and roadmap as version-controlled editable assets under docs/visuals/; update the visual index and linked handoff whenever relevant diagrams are added or changed. Distinguish current implementation from proposals. Never save secrets or private media in diagrams.

- Preserve the visual fidelity of chat diagrams: save the original editable source when available, otherwise faithfully recreate layout, typography, colors and connectors. Do not replace a requested illustration with a denser redesign. Disclose any updates or reconstruction.

- Owner prefers visual feedback, concise sections, color-coded status with text labels, navigable lists and tables, and direct links. Keep technical detail in linked evidence documents. Validate documentation with python tools/check_docs.py before committing. Do not mislabel historical snapshots as live state.

- Every README is a visual landing page, with relevant inline architecture/figure or screenshot, compact tables and links to detailed technical references; no text-only module READMEs. Follow docs/DOCUMENTATION.md.

- Nested model bundles are supported by the canonical pack installer: preserve repository-relative paths under bundles/<id>, require SHA-256 pins, and use validated pinned custom-node subdirectories. Kandinsky ImageSR is activated/qualified; see docs/architecture/KANDINSKY-IMAGESR.md. Do not add model-specific presentation or history projection branches.

- Qualification closeout must inspect Modal app and container lists, even after failed startup or local CLI exit. Stop only exact, owned, obsolete ephemeral qualification app IDs after checking their state, tasks and containers; never stop production deployments or unrelated jobs. Record final live app/container counts and any cleanup exceptions in handoff and evidence.


- Routine CI is CPU/offline only: tools/check_regressions.py plus registry Node tests/schema validation. The shared model form reader is independent of any frontend. Use model-infra/creative_apps.py validate to verify creative manifests. No paid qualification or deployment in routine CI.

- A2/A3 complete in source: four creative app definitions and offline resolver model-infra/creative_routing.py. Shared model-infra/form_validation.py owns form validation; headless legacy validation adapter is retained for qualification only. A4 validates actual prepared workflow against the app-resolved route before GPU admission; route plans are not authorization or durable actions.

- A4 implemented: native history_action app_catalog/app_validate/app_run/app_get/app_recover. Trusted owner/key only; app action reservation commits before actual preparation, app route checks before admission, parent/child identity and exact archive acknowledgment retained. Never replay a reserved or uncertain app action. New app actions preserve original native keys and legacy history shape. A5 qualified representative live app_run workloads and A6 qualified four derived apps.

- Security remediation: use dedicated RenderLab Python 3.12 venv B:/homelab/renderlab-inference/security-venv/Scripts/python.exe for WANDA CLI/tests. Keep dependency pins consistent across CI/deployed images; run pip check, Modal CLI checks, fresh CodeQL and actual version checks. [Evidence](docs/architecture/SECURITY-REMEDIATION.md).

- A5 completed representative live app compatibility; see docs/architecture/A5-QUALIFICATION.md. A6 template system also completed. Historical interruption evidence remains guarded; current creative-contract actual worker interruption is still unqualified. Never force delete or replay uncertain jobs. Completed-output archive interruption recovered the same run/job via app_recover. Old qualification harnesses are archived under archive/ (history only, not run).

- A6: templates at apps/creative/<id>/template.json derive one canonical app implementation using validated declarative scalar bindings and media aliases. Never duplicate graphs, bypass canonical validation, allow arbitrary executable bindings or rewrite durable action identity. See docs/architecture/A6-TEMPLATES.md. Initial templates are technical examples, not aesthetic quality qualification.

- Preserve backend trust boundaries, private archive, catalog validation, durable action identity, no auto-replay, actual cancellation/verification evidence and specialized template quality gate.

- Owner direction (2026-12-07): Google Stitch is the active external UI design workspace. The earlier plan to adopt Freefield's frontend is superseded; preserve the Freefield-derived backend infrastructure. Retired custom frontend/UI work, temporary playground, old studio designs, branding assets, wireframes, exports and UI build/test gate remain removed from active source. Do not restore them. Preserve apps/creative, model-infra and workflow-registry contracts. Headless legacy contract fixtures and validation tests live in model-infra/contracts, not a frontend.
- Owner direction (2026-12-09): agents may run Stitch edits and Design System updates themselves in the RenderLab Stitch project to fix missing components or behaviour. Preserve the current screen style (sync the Design System to it, never regress), snapshot before and audit after every edit, and never hand-patch and upload screen HTML.
- Keep current Stitch design iteration separate from backend implementation. Do not clone Freefield frontend or import Stitch output, select an integration architecture, deploy or run GPU work without separate owner authorization and security/contract review.
- Owner decision (2026-12-11): web app hosting = option A, a static app on Vercel at renderlab.faresuniform.uk calling the Oracle API directly; Oracle keeps the API and writers. See docs/architecture/WEB-APP-HOSTING.md. Building/deploying it still needs owner go-ahead and a security review.

- Owner direction (2026-12-11): CPU work (API, job writer/queue/delivery, prompt writing) moves off Modal to a provider with a persistent free option; Modal only renders, using snapshots to cut cold start and overhead. This supersedes "Modal-only" above for CPU work. Done: Oracle host live since 2026-12-11.
- Owner direction (2026-12-11): one setup. No production/QA/dev/test split, no old/new path, no canary or QA-only lists; only owner + agent use it and all data is disposable. See docs/architecture/ONE-SETUP-CLEANUP.md.
- Owner decision (2026-12-08): no generation usage quotas, hourly submission caps, per-user pending-job caps, global pending-receipt caps, credits or subscription restrictions without explicit owner approval. Preserve idempotency, ownership, durable queueing and existing internal worker resource safeguards; do not confuse them with user quotas.
