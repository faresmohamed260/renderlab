# Google Stitch — per-screen high fidelity

[Wireframe review](WIREFRAMES.md) | [Current status](CURRENT-STATUS.md) | [Approved brand](DESIGN-SYSTEM.md)

**Active (2026-12-05):** private project `projects/11302625025765802401` "RenderLab — Home (D6)" (renamed 2026-12-05; canvas holds only the design system and three Home screens), design system Interference v0.3. Owner decision: take each screen to Stitch right after its wireframe is approved. Home (formerly Explore): [record](stitch/home/README.md), awaiting review. Stitch generation replaces requested asset paths with generated images; brand assets are embedded in screen HTML via `update_screen` and verified by readback.

**Earlier, 2026-12-05:** Owner rejected the dashboard-like layouts, requested scrapping the designs in the repository and Stitch, and directed a one-screen-at-a-time wireframe redesign. Deleted private project 12211594650434054590 (RenderLab - Interference D6; eight visible nodes) and verified it absent from owned projects. No active project. Old R1–R6 exports are not design inputs.

Process: create a fresh private project using the authenticated WANDA Stitch bridge at B:/homelab/stitch-mcp/Invoke-Stitch.ps1. Inspect current tool schemas; never expose keys. Generate each design from its exact approved wireframe and approved Interference tokens/assets. Review actual exports with owner; save exact HTML, screenshots, IDs, iteration records and approvals in the repository. Verify canvas membership and screen readback. Do not start production implementation until D6 approval and D7 planning. Static previews are not runtime, motion or accessibility qualification.
