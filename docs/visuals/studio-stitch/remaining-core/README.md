# Remaining core app workspaces — D6

[Approved anchor exports](../README.md) · [Workflow](../../../studio/STITCH-WORKFLOW.md)

![Approved Edit Image workspace — visual baseline](../studio-r4.png)

New candidates requested using the same Interference design system. Do not modify the approved three nodes. Requests target actual core app controls, not additional features or live inference.

| App | Prompt | Request |
|---|---|---|
| Create Image | [Prompt](create-image-prompt.md) | [Request](create-image-request.json) |
| Remove Background | [Prompt](remove-background-prompt.md) | [Request](remove-background-request.json) |
| Enhance & Upscale | [Prompt](enhance-upscale-prompt.md) | [Request](enhance-upscale-request.json) |

Three actual Stitch-generated candidates downloaded, refined and visually reviewed. New instances explicitly placed on the canvas using update_project; get_project verified six visible screens and the original hidden source asset. Approved three anchors retain exact HTML and screenshot file IDs.

## Current designs

| App | Stitch node | Raw Stitch | Refined |
|---|---|---|---|
| create-image | 07902be300be4e9b8f04f0ed7a869b4e | [HTML](create-image.html) · [PNG](create-image.png) · [metadata](create-image-screen.json) | [HTML](create-image-refined.html) · [PNG](create-image-refined.png) · [metadata](create-image-refined-screen.json) |
| remove-background | 4dd3754db5174ee2a2eb1523cedcbef7 | [HTML](remove-background.html) · [PNG](remove-background.png) · [metadata](remove-background-screen.json) | [HTML](remove-background-refined.html) · [PNG](remove-background-refined.png) · [metadata](remove-background-refined-screen.json) |
| enhance-upscale | 03a657d8f00d4bf2ba9906d34fbba2ed | [HTML](enhance-upscale.html) · [PNG](enhance-upscale.png) · [metadata](enhance-upscale-screen.json) | [HTML](enhance-upscale-refined.html) · [PNG](enhance-upscale-refined.png) · [metadata](enhance-upscale-refined-screen.json) |

![create-image refined](create-image-refined.png)

![remove-background refined](remove-background-refined.png)

![enhance-upscale refined](enhance-upscale-refined.png)

## Review and limitations

- Create Image: sample prompt, optional inspiration, width/height 1024 defaults and correct 256–1536 step 16, Lite/Full, batch and advanced disclosure. Reproduce actual contract constraints (pixel product limit, manual VGL, conditional prompt and inspiration, exact steps and validation) in later advanced/state designs; not fully represented in this ready draft.
- Remove Background: one sample source, Full only, no batch, no fake output. Original Stitch imagery failed to load. Existing Stitch illustrative headphone image recovered from the approved Library sample and cropped to remove nested interface (crop 127,45,436,264; original [subject-reference.jpg](subject-reference.jpg) retained). Not a verified app result.
- Enhance & Upscale: one sample terrain image from previously documented public-domain [reference assets](../../studio-design-system/ASSETS.md), x1/x2/x4, default x4, creativity 0–8 default 4, Full only and single result. Added replacement affordance.
- All: actual mark, approved dark ink, purple/violet active nav, cyan action; static desktop preview 1440×900. Minor inspector/control treatment differences retained as candidates; exact shared component implementation is D7. No interactive runtime qualification, no new inference or production code.

[Refinement source](refine.py) reproduces all three final HTML files exactly. [Canvas before](canvas-before.json) · [Canvas after](canvas-after.json). Updated screen file identities read back. Three approved anchors verified unchanged. All three new workspaces await owner review. Next: four specialized app forms.

| Final artifact | SHA-256 |
|---|---|
| create-image-refined.html | bc8977a54fd0be51bc32e766f2c5c9d0052fe4e9aa932d336f70365b1a36d611 |
| create-image-refined.png | 01b33f79ca5a6e2b9a41f9d02720ab85f6872057bdfddca5181db026d0007226 |
| remove-background-refined.html | 70719bf949467aaa8538523f12e09edde3ddadbeafe4ac4af2463d4f4fc7e7db |
| remove-background-refined.png | e059bcf08d042cea81ec8bc5a16ebd8b3849a0f97dfe3c0c691f38ed79b4a8f0 |
| enhance-upscale-refined.html | 97786ca24db15a66dc47f138fa76b4f02664a0f4200fea77bb930cd2722243af |
| enhance-upscale-refined.png | bb9e9449b4817e6aa9c0f98c6b3d4b1adb030f8a8263b314e769939e3a9b371f |

**Current R5 shared shell:** [Owner-directed correction and exact exports](../shell-r5/README.md). All six existing nodes updated; older exports retained as historical evidence. Future screens use R5. Approved R4 layouts remain the baseline with these authorized changes; three core candidates still await review.
