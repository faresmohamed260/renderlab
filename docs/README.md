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
| Account management | [Backend specification and auth foundation](architecture/ACCOUNT-SETTINGS.md) |
| Storage performance | [Optimization proposal (not implemented)](architecture/STORAGE-PERFORMANCE.md) |

![Creative app execution](visuals/creative-app-execution.svg)

## Roadmap

[Active authentication/backend readiness checklist](architecture/AUTH-READINESS.md) · [Latest live qualification](architecture/AUTH-LIVE-QUALIFICATION.md)

Email/password signup, desktop confirmation, password/session lifecycle, TOTP, cross-account record/action isolation, Google-only signup and Google account continuity are live qualified. Manual Google link/unlink passed QA only; production manual linking remains disabled pending security safeguards. Apple sign-in removed. Password recovery and signup email codes passed QA; production email routes remain open. Authenticated creative and private media API implemented for opt-in local QA; offline integration and live authenticated GPU/R2 happy path passed; second-bearer media denial, interrupted recovery, nonblocking receipt API local live happy path passed; private PostgreSQL receipt schema, restricted TLS login and live multi-process synthetic receipt tests passed; protected API hosting, actual pending-GPU interruption and production integration remain. Google Stitch remains the external UI workspace; production frontend integration is separate. Remaining account settings, media optimizations, video/audio and model expansion retain their existing qualification gates.
