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

Backend image scope complete within documented qualification limits. External Stitch UI design is in progress; frontend integration architecture remains a separate decision. Authentication foundation and read-only ASGI API implemented; own-session RPC deployed. Single-user live password sign-in, session refresh, logout and read-only backend access passed; signup, desktop email confirmation, two-account access and TOTP challenge passed. [Latest live qualification](architecture/AUTH-LIVE-QUALIFICATION.md); live cross-account record and action isolation passed. Production email improvements, social providers, authenticated generation/media delivery and production deployment remain pending. Account management remains planned. Next milestone: complete remaining auth qualification, then the first authenticated Stitch-to-backend flow. Video/audio and model expansion remain deferred. No production changes during cleanup.
