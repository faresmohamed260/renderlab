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

Email/password signup, desktop confirmation, password/session lifecycle, TOTP, cross-account record/action isolation, Google-only signup and Google account continuity are live qualified. Manual Google link/unlink passed QA only; production manual linking remains disabled pending security safeguards. Apple sign-in removed. Next: Resend and password recovery, then authenticated generation/media and production API integration. Google Stitch remains the external UI workspace; production frontend integration is separate. Remaining account settings, media optimizations, video/audio and model expansion retain their existing qualification gates.
