# D6 R6 - media and specialized app navigation

[Current status](../../../studio/CURRENT-STATUS.md) | [Information architecture](../../../studio/INFORMATION-ARCHITECTURE.md) | [Stitch](https://stitch.google.com/projects/12211594650434054590)

Owner approved the Higgsfield-inspired expandable menu pattern adapted to the existing sidebar. Explore and Library remain independent persistent top-level destinations, in that order. Creative Tools contains Image and Apps flyouts. Studio is a reusable workspace concept, no longer a destination or app selector. Each tool has its own contextual title. Existing logo, dark palette, hero, R5 title/utility geometry, controls and media preserved.

![Image flyout](image-menu.png)

![Specialized Apps flyout](apps-menu.png)

Image: featured Create Image and Edit Image, Features (Remove Background, Enhance & Upscale), Models (FIBO 2.0, BiRefNet, Kandinsky ImageSR 2.0). Model entries are shortcuts to compatible tools, not new apps or endpoints; proposed FIBO shortcut defaults to Create Image, with Edit separately accessible. Apps: Products & Fashion (Product Photography, Ghost Mannequin), Lighting (Image Relighting), Enhancement (Faithful Upscale). These four remain marked release review, no generation affordance. Future media categories shown only once supported.

The [deterministic refinement](refine.py) applies shared navigation to six R5 exports and produces two menu-open states on Explore. Rendered at existing desktop dimensions; all eight previews inspected. Six existing screens updated in place; two new Stitch variants created as separate review states, raw generation exports retained, then replaced with exact menu-open HTML and screenshots. Readback verified each screen file identity; canvas readback confirms eight visible nodes, existing hidden asset preserved, original six positions retained (Studio canvas label renamed Edit Image).

Standalone HTML previews use clickable disclosure buttons, Escape/outside click dismissal and relative local links between exported pages. Design-only prototype: cross-screen navigation inside hosted Stitch preview, keyboard/focus completeness, responsive behavior, spring/morph animation and production routing are not qualified. Model shortcut and route choices are proposed D7 details, not new endpoint contracts. Existing draft protection and Activity continuity remain mandatory. No new backend features or production implementation.

| Screen/state | Stitch ID | HTML / PNG / metadata |
|---|---|---|
| Explore | 23dd8715133b466ab69f3df5409ff41f | [HTML](explore.html) - [PNG](explore.png) - [metadata](explore-screen.json) |
| Edit Image | 7729546e56b34e808ce136e7f924c780 | [HTML](studio.html) - [PNG](studio.png) - [metadata](studio-screen.json) |
| Library | d260f05440c54881aec740b08c329a6a | [HTML](library.html) - [PNG](library.png) - [metadata](library-screen.json) |
| Create Image | 07902be300be4e9b8f04f0ed7a869b4e | [HTML](create-image.html) - [PNG](create-image.png) - [metadata](create-image-screen.json) |
| Remove Background | 4dd3754db5174ee2a2eb1523cedcbef7 | [HTML](remove-background.html) - [PNG](remove-background.png) - [metadata](remove-background-screen.json) |
| Enhance & Upscale | 03a657d8f00d4bf2ba9906d34fbba2ed | [HTML](enhance-upscale.html) - [PNG](enhance-upscale.png) - [metadata](enhance-upscale-screen.json) |
| image-menu | 6d3cc2a4eb1b4f52be0e9b6ef5d76c92 | [HTML](image-menu.html) - [PNG](image-menu.png) - [metadata](image-menu-screen.json) |
| apps-menu | fab3031be8ee4d0a8cd51dc8cf69227d | [HTML](apps-menu.html) - [PNG](apps-menu.png) - [metadata](apps-menu-screen.json) |

[Canvas before](canvas-before.json) | [Canvas after](canvas-after.json). Original six screen metadata saved as before snapshots. [Image raw variant](image-menu-raw.html) | [PNG](image-menu-raw.png) | [request](image-menu-request.json). [Apps raw variant](apps-menu-raw.html) | [PNG](apps-menu-raw.png) | [request](apps-menu-request.json).

![Explore R6](explore.png)

![Edit Image R6](studio.png)

![Library R6](library.png)

![Create Image R6](create-image.png)

![Remove Background R6](remove-background.png)

![Enhance & Upscale R6](enhance-upscale.png)

| Artifact | SHA-256 |
|---|---|
| explore.html | 6b9a477dc3fe6177eb91800c4e95195a36c6236f19fe59e518ec8cbbeadc8428 |
| explore.png | ea4ce8a28b2d9cb4880036d3e13f1a7bfab88c366077f300b38ad24fb67d5da4 |
| studio.html | 23fe487ac9b7bf1a846dce32ecd9f3db1425777dcd4607b3054c71b0e1f959d5 |
| studio.png | 19376065fd4e1cb58d196408a4d168c9b319689a845f21ba24d820fba47d3a4f |
| library.html | e9e2d1d174ac3cdadf04eb50a4abb21cade99ad9f0fd3e0cbc9daf5541e129f6 |
| library.png | 3fb3909dd4b0816583bfacdb272ceee6035137129c3bc5856a8973a530b18599 |
| create-image.html | a5bde816cb897575ca5a5ac5dfe7230c91458a34bd5e86d556755d0215fb5927 |
| create-image.png | 674781ea18d94f44c0a2aa4a4a8868557044da1c0daefbea7f1201d9ffa19398 |
| remove-background.html | 7c0cc730d62bf094b81dc2c2aebc5e35c790d3ad62f008fd2d54a66ae0d9ca1c |
| remove-background.png | 6efc4d59da014559b727bb1d17b1df10ba24489925d6a98ff4b220714cf74c7b |
| enhance-upscale.html | 7522cc164b1ddb90e69a298e5a4f1db5604d99c051eb649a3244be3494a601a3 |
| enhance-upscale.png | 4c4b60dd0d97b02c06eca22d9fe56ca3b5ab033de3c9fbbf4e1cc931f7692933 |
| image-menu.html | d451890531f2572dd9949b0c767a7ec899c7b6223211dee186f640fa0c6d829c |
| image-menu.png | 5a29374ec7781c17b8b5eb51cd5f8d79921d6bd444c127cee7e298054cdd75f4 |
| apps-menu.html | 7a7534a63f76a31219bfb7d444327d85fea82d19c72a4c8e706de376985e2291 |
| apps-menu.png | f05fcca31a9f12c19d642a0ca7a62fcd6a54b4866a9c5e1c7a9028ee6b9d9690 |
