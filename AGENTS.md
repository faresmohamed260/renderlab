# RenderLab project instructions

Read HANDOFF.md before working. It is the canonical current state, scope and next action. Inspect actual git/live state; model-infra/QUALIFICATION.md contains detailed evidence. New owner decisions supersede older notes.

- Preserve Freefield-derived registry and Modal-only architecture. No alternative providers, local GPU inference, custom quantization, usage limits, billing or subscriptions.
- Internal playground is next; Astryx is the primary design system. Audit contract (P1) before coding UI or adding endpoints.
- Protect credentials, ownership, claims and verified R2 archives. Never automatically resubmit ambiguous jobs or bypass recovery/deletion safeguards.
- Test changes and qualify cloud workloads within authorized scope. Do not claim untested coverage.
- Before ending every substantive project turn, update HANDOFF.md with changed decisions, actual work, evidence, blockers and exact next action. Record incomplete/dirty work honestly. Commit the handoff with changes and push per existing authorized workflow. Read-only turns with no change need no edit. Do not wait for the owner to ask for a handoff.
- Preserve architecture illustrations, internal infrastructure diagrams and UI wireframes as version-controlled editable assets under docs/visuals/; update the visual index and linked handoff whenever relevant diagrams are added or changed. Distinguish current implementation from proposals. Never save secrets or private media in diagrams.

- Preserve the visual fidelity of chat diagrams: save the original editable source when available, otherwise faithfully recreate layout, typography, colors and connectors. Do not replace a requested illustration with a denser redesign. Disclose any updates or reconstruction.
