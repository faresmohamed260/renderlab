# RenderLab Studio — user flows (D3)

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [D1 product definition](MVP-PRODUCT-DEFINITION.md) · [D2 information architecture](INFORMATION-ARCHITECTURE.md) · [A5 qualification](../architecture/A5-QUALIFICATION.md)

**Status:** D3 complete as a proposed planning baseline, 2026-12-04. D1 scope and D2 destinations unchanged. This specifies user intent, decisions, UI states, transitions and return paths, not approved wireframes, working screens or implemented endpoints. Source baseline 7f4946e. No UI implementation, deployment or GPU calls.

**Current:** [D1–D6 status](CURRENT-STATUS.md) — D5 approved, D6 in progress, R4 anchors approved; three new core drafts await review. Earlier stage-specific decisions and metrics below are historical unless explicitly current.

![Primary creative journey — vertical chat layout](../visuals/studio-chat-d3-primary-journey.svg)

[Compact engineering journey](../visuals/studio-user-flows.svg). The proposed Activity flow lets the user leave Studio and return to the same job without restarting it; trusted adapter qualification remains required.

## 1. Shared interaction rules

Explore and Library remain independent primary destinations; Image and Apps are creative flyouts. Activity and Account are global utilities. Studio denotes the shared workspace only. Screen IDs N0–N12 refer to D2. P0 essential, P1 desirable. Every flow starts with a valid authorized owner session for private content. Server derives owner, validates current catalog and supplies authorized action/result state. Do not expose privileged Modal calls, raw keys, secrets or private R2 paths. No user-facing progress promise beyond available evidence. Preserve safe drafts in the current session where possible; reload persistence of source bytes remains a D7 privacy/storage decision. Never silently store private uploads in URLs/browser persistence.

A draft is editable; an admitted action is immutable. Snapshot app ID, catalog revision, implementation/variant, values, files and batch count before dispatch. Persist a stable owner-scoped action identity at the trusted boundary before dispatch. Protect against double clicks and concurrent requests. A changed draft is never a changed request under an old key. Explicit Generate creates a new intentional action only after validation and admission checks. Recover/Check status never creates another render. Navigating, switching apps, reloading, dismissing a dialog, signing in or re-opening a result never starts or cancels a job.

## 2. Discovery and input journeys

| Flow | Entry and normal path | Branches / exit |
|---|---|---|
| F01 P0 — Access | N0 entry -> session check -> N1 sign-in if needed -> N2 Explore, or safe authorized intended destination after reauthentication | Denied/expired session: clear private view, sign in again; invalid/foreign destination gets neutral unavailable message; no job resubmission. Sign out clears private client state, not server work. |
| F02 P0 — Discover | N2 Explore -> browse Create/Edit/Enhance or Specialized Tools -> choose eligible app -> N4 workspace | Catalog loading/error: retry read, no GPU. Experimental/unavailable app: explanation, return to Explore or choose eligible app. Neutral placeholder when no reviewed example. |
| F03 P0 — Switch app | N3 Image/Apps flyout or Explore card -> choose eligible app -> load its current catalog form -> restore compatible safe same-session draft if present | Unsaved changes: keep editing or explicitly discard/switch; don't silently transfer incompatible files/settings. Model shortcut selects a compatible tool; FIBO defaults to Create Image. No auto-execution. Existing action continues in Activity. |
| F04 P0 — Create image | Create Image -> enter instruction or supported inspiration -> set dimensions/variant/count -> optional Advanced -> Generate | Required instruction conditional on catalog (inspiration may satisfy); invalid dimensions or missing input gets field errors. Keep draft; no admission until valid. Manual VGL stays developer tooling. |
| F05 P0 — Edit image | Edit Image -> upload 1–4 ordered references -> order/remove -> instruction -> optionally mask when exactly one reference -> variant/count -> Generate | Reject invalid type/size/pixels/count, preserve other valid files. Replacing/removing the masked source or adding second reference requires warning and removal of incompatible mask before continuing. |
| F06 P0 — Mask | N4 eligible reference -> N5 focused mask editor -> paint/erase, undo/reset -> Apply -> return to draft | Cancel discards uncommitted mask changes only, keeps prior mask and source. Reset affects mask, not source. Canonical eligibility checked again on Generate. Focus returns to invoking control. |
| F07 P0 — Other image tools | Remove Background: one image; Enhance & Upscale: one image + scale/creativity; template: source + supported preset/seed -> preview -> Generate | One shared form; hide unsupported controls. BiRefNet and Kandinsky Full only, single result; FIBO templates default Lite and batch only if release-qualified. No hidden preset override. All templates remain subject to quality review. |

For each upload, show file label/preview, validation result, remove/replace action. Check server-side type/content/size/pixel/count and aggregate request limit; browser feedback is advisory. Upload to draft does not imply inference. Empty/invalid/unavailable form has guidance and no paid action. On submit, show inline errors with summary/focus on first invalid input. Stale catalog: refresh, flag changed/default/unsupported fields, preserve compatible draft, require user review and another explicit Generate. No automatic resubmission. Return from result detail or app switch never overwrites in-progress draft silently.

### Eight app journeys — D3 chat summary

| Creative app | User journey |
|---|---|
| Create Image | Instructions or inspiration → settings → generate |
| Edit Image | References → instructions → optional mask → generate |
| Remove Background | Upload → process → transparent result |
| Enhance & Upscale | Upload → scale and creativity → generate |
| Product Photography | Upload → select studio style → generate |
| Image Relighting | Upload → select lighting → generate |
| Ghost Mannequin | Upload garment → generate |
| Faithful Upscale | Upload → select scale → generate |

All eight use the same dynamic Studio workspace.

![Mask editing — chat flow](../visuals/studio-chat-d3-mask-editing.svg)

## 3. Generation and cancellation

![Single/batch generation lifecycle — chat layout](../visuals/studio-chat-d3-generation-lifecycle.svg)

Single and batch generations share the same illustrative lifecycle. Only phases actually observable from the backend will be displayed. Completed verified batch outputs remain available when other children fail or are canceled.

| Flow | Entry and normal path | Branches / exit |
|---|---|---|
| F08 P0 — Single generation | N4 Generate -> local advisory checks -> trusted app_validate -> persist stable action identity and immutable request -> app_run once -> N4/N9/N10 follow original action -> verify archive -> result viewer -> N7 Library detail | Validation rejection: correct draft. Network uncertainty after dispatch: status unknown, check same action; never allocate replacement key. Busy/preparing/running: actual status, no fake percent. GPU preview is provisional; verified archive required for durable download. |
| F09 P0 — Batch generation | Choose supported count 2–4 -> same validation and single parent action -> shared preparation -> child status and selected result in workspace -> parent summary -> N8 batch detail | Display each child's actual state and completed/total count (not percentage of GPU work). Distinct child identity; no client fan-out. Partial verified outputs remain usable. Skipped/failed/uncertain children show labels, not invented media. Parent recovery/guarded deletion, not independent child reruns/deletion. |
| F10 P0 — Cancel | N4 or N9/N10 owned eligible action -> Cancel -> confirm intent and consequences -> request cancel once -> show cancellation requested -> reconcile authoritative result | Single: use protected relay only for correlated owned active job; no app_cancel contract. Batch: durable parent stop marker plus best-effort active child interrupt; later children may be skipped. Completion can win race; report actual completed/partial/canceled status. Unconfirmed cancel stays unconfirmed; check same action. No cancel while unavailable, no false success; no deletion as cancel. |

Generate controls remain separate from Activity. Proposed MVP policy: one unresolved submission from a Studio draft at a time; existing backend admits/serializes GPU work, not a guaranteed simultaneous jobs UX. Editing a draft may continue separately while an action runs, but a new submit is intentional and subject to admission; exact concurrent-work policy D7. On navigation, offer View in Activity, not a forced wait screen. No automatic cancellation on leaving Studio. Completed verified result becomes available in Library; download only verified output, with true batch/variant identity. Error messages must distinguish validation, actual render failure and missing evidence.

## 4. Recovery and interrupted actions

![Cancellation and recovery — chat decision tree](../visuals/studio-chat-d3-cancel-recovery.svg)

[Compact engineering recovery diagram](../visuals/studio-recovery-flows.svg). Recovery never automatically starts another generation.

| Flow | Entry and normal path | Branches / exit |
|---|---|---|
| F11 P0 — Reconnect | Reload, network loss or session expiration during work -> reauthenticate if needed -> N9/N10 locate same owner-scoped action -> app_get/status reconciliation -> resume observation or link verified archive | No matching committed action: cannot infer no dispatch; use trusted submission journal, display unresolved until evidence. Reserved only/no run: status and operator guidance, no replay. No new render on reconnect. |
| F12 P0 — Recover | N10 eligible accepted run/parent with interrupted archive or recoverable state -> Recover original -> app_recover with same key -> reconcile same run/job or parent/children -> link verified result if success | Terminal verified result unchanged; archive_pending can recover same job, as A5 demonstrated. Reserved-only remains reserved. Missing receipt/evidence, lost/uncertain or identity mismatch: fail closed, retain record, no fabricated output/delete/replay. Show truthful status and owner/operator guidance. |
| F13 P0 — Failed or canceled action | N4/N10 terminal failure/cancel -> explain available safe reason and retained outputs -> return to draft, Library if verified partial media exists, or Explore | Explicit new Generate only for deliberate separate action after terminal confirmation and current validation; warn new execution is not recovery. For unresolved original, no replacement action presented as retry; unresolved record retained. |

The observed A4 contract has app_catalog/app_validate/app_run/app_get/app_recover. app_get can return null, reserved, archive_pending or existing result; no standalone app_cancel. app_recover does not re-dispatch. A5 proved same-job archive recovery and guarded lost/uncertain worker interruption, not provider outage. Existing native batch cancel and progress/cancel relay need trusted adapter integration. A6 verified representative template runs, not all template batch combinations. D7 must verify browser-friendly observation, owner/session correlation, action discovery and writer contention. No assertion of already-existing global Activity API, automatic retry or instant cancellation.

## 5. Library, result and account workflows

| Flow | Entry and normal path | Branches / exit |
|---|---|---|
| F14 P0 — Browse history | N6 Library -> newest owner-scoped archived runs / parent groups -> select item -> N7 run or N8 batch detail | Loading/empty/error: guidance or retry read. No results -> Explore. Legacy model-first entry labeled honestly; missing media/metadata unavailable, not fabricated. Back returns to gallery with view state where feasible. |
| F15 P0 — Inspect/download | N7 or N8 -> select verified output -> fit/zoom, checkerboard for transparency -> inspect available originals/metadata -> Download | Verify owner and archived bytes at trusted boundary. Provisional, lost, skipped, missing or unverified output has no durable download. Download failure: retry same read, not generation. Batch downloads per verified child; no assumed ZIP support. |
| F16 P0 — Delete | N7 single or N8 parent -> Delete -> explicit confirmation naming scope and irreversible media removal -> guarded delete request -> reconcile deletion -> Library | Refuse direct batch child deletion. Unresolved or unverified entries blocked with explanation; keep record. If partially completed/unknown deletion, show deleting/unconfirmed and reconcile original operation; no bypass. Only remove card on confirmed deletion. |
| F17 P1 — Recreate | N7/N8 verified result -> Recreate -> choose original compatible app -> restore available exact original settings and files to editable N4 draft -> review -> explicit Generate | Missing original/control mapping, retired app, changed catalog or legacy identity: explain what cannot be restored; no guessed equivalent or automatic run. Template original controls need audit; disable where exact reconstruction unavailable. New key only on Generate. |
| F18 P1 — Use In | Verified result -> Use In -> compatible eligible app chooser -> transfer selected verified image into supported input slot -> review N4 draft -> Generate | Check source MIME/size/pixels and target limits; user resolves incompatible input or existing draft conflict. No hidden transformation/upload, no automatic model selection or generation. Source history remains intact. |
| F19 P1 — Compare | N4/N7/N8 eligible selected result -> choose available original and verified output -> paired view -> close to originating viewer | No original, multiple references without selection or incompatible media: explain/unavailable. Compare visually, not claim accuracy score. No new run. |
| F20 P1 — Find work | N6 search/filter toolbar -> apply supported app/date/query filters -> select result -> Back preserves filters | No results -> clear filters; loading/error -> retry read. No promise of full-text prompt indexing or search API; audit fields and owner scoping. |
| F21 P0/P1 — Account | Global Account -> N11 Settings -> view session; P1 display/accessibility preferences if persisted (dark only) -> return | Sign out confirmation if unsaved draft, clear private display/state, route N1. Active jobs continue; reauthenticate to inspect same action. No unapproved account creation or profile mutation. |

### Library workflows — D3 chat summary

| Action | User journey | Priority |
|---|---|---|
| Browse | Library → select generation or batch | Essential |
| Inspect | Select result → preview → inspect metadata | Essential |
| Download | Verified result → download | Essential |
| Delete | Select → confirm → guarded deletion | Essential |
| Recreate | Restore previous settings → review → generate | Desirable |
| Use In | Select result → compatible app → configure draft | Desirable |
| Compare | Select original and result → paired viewer | Desirable |
| Search and filter | Library → apply filters → inspect results | Desirable |

Recreate and Use In populate an editable draft. Neither automatically launches inference.

## 6. State and control matrix for wireframes

![Required interaction states — chat grid](../visuals/studio-chat-d3-interaction-states.svg)

State labels are proposed display copy, not additions to server enum. Use actual evidence from committed action, run/parent, claim/receipt, and archive. Child and parent state are distinct. A stale or unavailable observation is a connection status, never a terminal job status.

| State / evidence | UI treatment | Allowed user action / prohibited action |
|---|---|---|
| Empty draft | App-specific guidance and missing inputs | Enter/upload; no invalid submission |
| Ready draft | Preview and eligible fields, Generate | Validate and intentionally submit |
| Invalid / stale catalog | Inline errors and changed controls | Correct/refresh/review; no automatic Generate |
| Submitting / reserved | Submission feedback; accepted action identity if available | View/check Activity; no duplicate admission |
| Preparing / queued / running | Actual available phase and preview; indeterminate if no progress evidence | Leave workspace/check status; cancel only when eligible |
| Cancel requested | Pending confirmation, preserve outputs | Check status; no claim of cancellation until settled |
| Archive pending | Render may have finished, result not yet verified | Check/recover same eligible run; no durable download |
| Verified success | Result with correct app and metadata | Inspect/download; P1 reuse; guarded delete |
| Partial batch | Completed/total and child status; verified output subset | Inspect/download verified children, reconcile parent; guarded parent delete only when eligible |
| Failed / canceled / skipped | Honest reason/status, no fake output | Inspect; edit draft and explicitly new action only after definitive settlement, skipped child not a standalone retry |
| Unknown / reserved-only / lost / recoverable | Show unresolved evidence and original identity; no success claim | Check status, eligible same-action recovery or operator guidance; no auto-replay, forced deletion or hidden replacement |
| Deleting / deleted | Pending versus confirmed removal | Reconcile exact guarded deletion; return to Library after confirmation |
| Session expired / access denied | Clear private data, neutral sign-in/error surface | Reauthenticate; no foreign existence disclosure or job resubmit |

Every state must be accessible without color alone: meaningful text, status semantics, keyboard focus, readable error summary, focus restoration on mask/dialog close, and no hover-only essential action. Do not announce noisy polling updates continuously. Reduced-motion support to be specified D5. D4 must cover empty, loading, valid, invalid, active, provisional, success, partial, failure, cancel, recovery/uncertain, deleted and session states; the flows above identify their surfaces.

## 7. D1/D2 traceability and acceptance for planning

| D1 feature | Flow(s) |
|---|---|
| App discovery | F02, F03 |
| Dynamic creative workspace | F03–F07 |
| Image uploads and mask editing | F04–F07 |
| Model and variant selection | F04, F05, F07 |
| Single and supported batch generation | F08, F09 |
| Generation progress and cancellation | F08–F10 |
| Result preview and download | F08, F09, F15 |
| Generation history and library | F14–F16 |
| Interrupted execution recovery | F11–F13 |
| Authentication and private access | F01, F21; all private flows |
| Recreate | F17 |
| Use In | F18 |
| Before/after comparison | F19 |
| Library search and filters | F20 |
| Display/accessibility preferences | F21 |

All 13 D2 surfaces (N0–N12) are accounted for by F01–F21 and shared error rules. All eight apps use the existing shared workspace; all six D1 exclusions and seven release acceptance gates remain in force. These are proposed design paths, not completed browser tests. Future D7 acceptance scenarios should exercise happy and alternate branches for each P0 flow and any enabled P1 flow.

## 8. Handoff and next stage

[![Planning roadmap D3](../visuals/studio-planning-roadmap-d3.svg)](../visuals/studio-planning-roadmap-d3.svg)

3 of 7 planning stages complete (43%, rounded). No implementation progress implied.

Decisions made in D3: explicit confirmation for cancel/delete, no auto-submit from navigation/reuse, separate editable draft and immutable action, Activity recovery entry, exact original identity, status-specific available actions, preserve last verified output separate from pending preview, guarded parent deletion. Proposed single unresolved submit per Studio draft; actual global admission policy and draft persistence require D7 review. Do not interpret this as a new usage limit. Prior D1/D2 decisions remain proposed, not final owner approvals.

Outstanding implementation dependencies: authenticated web/session adapter and hosting; durable action journal and owner-scoped discovery across reload; read/progress/cancel path during serialized CPU history execution; safe upload/readback and verification, session-scoped draft restoration/privacy; template release and batch qualification; exact original template reconstruction, search scope and persistent preferences. Actual physical provider outage is not qualified. No implementation authorized.

**Historical D3 next step — D4 wireframes (completed):** map the N0–N12 surfaces and the above state matrix into low-fidelity desktop/smaller-screen layouts, especially Explore, shared Studio, mask editor, Activity, Library run/batch detail and sign-in/settings. Use only the new owner-approved Interference Stitch anchors (older concepts deleted) only as optional references; no selected visual styling yet. D5 design system, D6 high-fidelity designs, D7 frontend implementation plan follow under owner direction.

This was a source/contract and documentation planning pass, not a new regression, security, GPU, deployment or UX qualification. Documentation validation and Git synchronization recorded in living handoff.

[Chat-to-repository completeness register](CHAT-ARTIFACT-REGISTER.md) — all D3 requirements and illustrations retained, including screenshot-referenced artifacts.




**Owner constraint (D5 revision 3):** true black/dark only; no theme switch, light/system appearance or replacement logo. Honor reduced motion and transparency. This supersedes earlier appearance variants; functional scope unchanged.

**R6 navigation revision:** [current flyouts](../visuals/studio-stitch/navigation-r6/README.md) supersede Studio destination and in-form app switcher in earlier flow diagrams; F03 draft guards and Activity continuity are unchanged.
