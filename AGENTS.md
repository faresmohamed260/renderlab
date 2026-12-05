# RenderLab project instructions

Read HANDOFF.md and docs/README.md before working. Follow docs/DOCUMENTATION.md for all project communication and documentation. It is the canonical current state, scope and next action. Inspect actual git/live state; model-infra/QUALIFICATION.md contains detailed evidence. New owner decisions supersede older notes.

- Preserve Freefield-derived registry and Modal-only architecture. No alternative providers, local GPU inference, custom quantization, usage limits, billing or subscriptions.
- Astryx is the primary playground design system. The internal image playground is implemented. Generic batch orchestration and hardening are implemented; representative Full/Lite execution, shared storage, durable cancellation and controlled GPU worker replacement verified. See docs/architecture/BATCH-HARDENING.md for evidence and limitations. Audit contracts before adding UI or endpoints.
- Protect credentials, ownership, claims and verified R2 archives. Never automatically resubmit ambiguous jobs or bypass recovery/deletion safeguards.
- Test changes and qualify cloud workloads within authorized scope. Do not claim untested coverage.
- Before ending EVERY RenderLab project turn (including read-only audits, planning, decisions and progress checks), update HANDOFF.md with actual work or no-change checkpoint, evidence, blockers and exact next action. Update affected docs/dashboard; commit and push per existing authorized workflow. Record incomplete/dirty work honestly. Do not wait for the owner to ask.
- Preserve every project illustration from chat, including architecture, comparisons, lifecycle, status cards, roadmap and UI wireframes as version-controlled editable assets under docs/visuals/; update the visual index and linked handoff whenever relevant diagrams are added or changed. Distinguish current implementation from proposals. Never save secrets or private media in diagrams.

- Preserve the visual fidelity of chat diagrams: save the original editable source when available, otherwise faithfully recreate layout, typography, colors and connectors. Do not replace a requested illustration with a denser redesign. Disclose any updates or reconstruction.

- Owner prefers visual feedback, concise sections, color-coded status with text labels, navigable lists and tables, and direct links. Keep technical detail in linked evidence documents. Validate documentation with python tools/check_docs.py before committing. Do not mislabel historical snapshots as live state.

- Every README is a visual landing page, with relevant inline architecture/figure or screenshot, compact tables and links to detailed technical references; no text-only module READMEs. Follow docs/DOCUMENTATION.md.

- Nested model bundles are supported by the canonical pack installer: preserve repository-relative paths under bundles/<id>, require SHA-256 pins, and use validated pinned custom-node subdirectories. Kandinsky ImageSR is activated/qualified; see docs/architecture/KANDINSKY-IMAGESR.md. Do not add model-specific presentation or history projection branches.

- Qualification closeout must inspect Modal app and container lists, even after failed startup or local CLI exit. Stop only exact, owned, obsolete ephemeral qualification app IDs after checking their state, tasks and containers; never stop production deployments or unrelated jobs. Record final live app/container counts and any cleanup exceptions in handoff and evidence.

- Owner clarification (2026-12-04): apps/playground is a temporary developer testing/qualification client, never the permanent RenderLab studio. Do not redesign it into the final product. Owner wants Freefield-style creative app abstraction; A1 contract is implemented in apps/creative/schema/app.schema.json; definitions live under apps/creative/<id>/app.json. See docs/architecture/APP-ABSTRACTION.md. Do not duplicate canonical model forms or rename existing execution IDs.

- Routine CI is CPU/offline only: tools/check_regressions.py plus registry Node tests/schema validation, and a clean temporary playground build/typecheck. The shared model form reader is independent of the temporary playground. Use model-infra/creative_apps.py validate to verify creative manifests. No paid qualification or deployment in routine CI.

- A2/A3 complete in source: four creative app definitions and offline resolver model-infra/creative_routing.py. Shared model-infra/form_validation.py owns form validation; temporary playground is a compatibility wrapper, not an architectural dependency. A4 must validate actual prepared workflow against the app-resolved route before GPU admission; route plans are not authorization or durable actions.

- A4 implemented: native history_action app_catalog/app_validate/app_run/app_get/app_recover. Trusted owner/key only; app action reservation commits before actual preparation, app route checks before admission, parent/child identity and exact archive acknowledgment retained. Never replay a reserved or uncertain app action. New app actions preserve original native keys and legacy history shape. A5 qualified representative live app_run workloads and A6 qualified four derived apps.

- Security remediation: use dedicated RenderLab Python 3.12 venv B:/homelab/renderlab-inference/security-venv/Scripts/python.exe for WANDA CLI/tests and RENDERLAB_PYTHON for the temporary playground. Keep dependency pins consistent across CI/deployed images; run pip check, Modal CLI checks, fresh CodeQL and actual version checks. [Evidence](docs/architecture/SECURITY-REMEDIATION.md).

- A5 completed representative live app compatibility; see docs/architecture/A5-QUALIFICATION.md. A6 template system also completed. The uncommitted synthetic worker interruption remains guarded (no receipt/ack/archive objects); never force delete or replay. Completed-output archive interruption recovered the same run/job via app_recover. Qualification harnesses require opt-in and unique journals.

- A6: templates at apps/creative/<id>/template.json derive one canonical app implementation using validated declarative scalar bindings and media aliases. Never duplicate graphs, bypass canonical validation, allow arbitrary executable bindings or rewrite durable action identity. See docs/architecture/A6-TEMPLATES.md. Initial templates are technical examples, not aesthetic quality qualification.

- Studio design reset (2026-12-05): owner rejected dashboard-like layouts and requested one wireframe at a time before Stitch. All prior D4/D6 screen compositions withdrawn. D1–D3 requirements retained; D5 Interference brand/tokens, dark-only and physical motion principles approved. Library independent, scalable app organization, Activity/Account utilities retained as functional requirements, not fixed geometry. Start Explore wireframe, obtain explicit owner approval, then next screen. Do not use Stitch until new wireframes approved. Old project deleted; no active project. Never reuse deleted designs. No production UI or runtime changes authorized.
- Every substantive project reply and generated artifact must be reflected in repo; use docs/DOCUMENTATION.md and docs/studio/CHAT-ARTIFACT-REGISTER.md. Save actual editable wireframe and approval for each screen. Update docs/studio/CURRENT-STATUS.md, dashboard and handoff; validate docs and verify remote HEAD before claiming publication.
- Preserve backend trust boundaries, private archive, catalog validation, durable action identity, no auto-replay, actual cancellation/verification evidence and specialized template quality gate.
