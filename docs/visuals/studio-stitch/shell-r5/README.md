# D6 R5 — shared shell correction

[Current studio status](../../../studio/CURRENT-STATUS.md) · [Design system](../../../studio/DESIGN-SYSTEM.md) · [Stitch project](https://stitch.google.com/projects/12211594650434054590)

Owner request, 2026-12-04: match Activity and Account component shapes across all screens; align all page titles in position and font size; remove Private Studio sidebar footer, Studio No active job line and Library Private media only badge. Apply to all six existing screens, including the three pending core drafts. Approved R4 brand and layouts otherwise preserved. No additional approval inferred.

One shared header: 44px row, 30px/36px semibold title, common main-content origin (16px shell padding, 184px rail, 16px gap, 4px header inset), 36px tall utility buttons with 12px radius, 1px neutral border, 13px medium label, 18px icons and 8px group gap. Library title moved into header. Remove Background outer padding normalized to 16px for alignment. No footer cards or redundant idle/privacy labels. Privacy enforcement and real execution status/recovery requirements unchanged. Ready draft and no generated output remain distinct from job status.

All six exact prior live screen file identities verified; no new nodes or canvas position changes. [Deterministic patch](refine.py) reproduces updated HTML; Chrome screenshots visually inspected at common 1440x900 and each existing canvas size (1280x1024 anchors, 1440x1024 core). Updated existing Stitch HTML/PNG and get_screen readback verified for each. Historical R4 and core exports retained as before versions.

| Screen | Existing node ID | Updated files |
|---|---|---|
| explore | 23dd8715133b466ab69f3df5409ff41f | [HTML](explore.html) · [PNG](explore.png) · [Before metadata](explore-before-screen.json) · [Updated metadata](explore-screen.json) |
| studio | 7729546e56b34e808ce136e7f924c780 | [HTML](studio.html) · [PNG](studio.png) · [Before metadata](studio-before-screen.json) · [Updated metadata](studio-screen.json) |
| library | d260f05440c54881aec740b08c329a6a | [HTML](library.html) · [PNG](library.png) · [Before metadata](library-before-screen.json) · [Updated metadata](library-screen.json) |
| create-image | 07902be300be4e9b8f04f0ed7a869b4e | [HTML](create-image.html) · [PNG](create-image.png) · [Before metadata](create-image-before-screen.json) · [Updated metadata](create-image-screen.json) |
| remove-background | 4dd3754db5174ee2a2eb1523cedcbef7 | [HTML](remove-background.html) · [PNG](remove-background.png) · [Before metadata](remove-background-before-screen.json) · [Updated metadata](remove-background-screen.json) |
| enhance-upscale | 03a657d8f00d4bf2ba9906d34fbba2ed | [HTML](enhance-upscale.html) · [PNG](enhance-upscale.png) · [Before metadata](enhance-upscale-before-screen.json) · [Updated metadata](enhance-upscale-screen.json) |

![explore R5](explore.png)

![studio R5](studio.png)

![library R5](library.png)

![create-image R5](create-image.png)

![remove-background R5](remove-background.png)

![enhance-upscale R5](enhance-upscale.png)

| Current export | SHA-256 |
|---|---|
| explore.html | 8f927112535f49505a7bcade6fe5c663066e2b70a52e932eb9394b5c504adfba |
| explore.png | 2f7409019aca3f9c6811cd6f9690af27d1e70f2fc7c15edff27ed883b8737a2b |
| studio.html | 2ff1b430455f82c3760267689ae651056f643fbe8487a9b3fa6d94eab2b900e5 |
| studio.png | 785b9529b63dd861173e277a98dac3886b8b1ed645228abcefa10efef6d12d50 |
| library.html | 89c51e5420387161f78c93cda05502ed4b4f8ecf47287f72740a22cfabf22277 |
| library.png | 4c6dc1b9594bfde76d223ac6c45c70baacc07a275f44e1a9703e3e2ed75fa267 |
| create-image.html | d7f83eb0a9f4134554de7099769bdcfab8020f158892e53659c36ed2c9fd0312 |
| create-image.png | 1ca2277955b2f80d85f9616274816d78203dd0ed0edee11f8fdb9876233c6faa |
| remove-background.html | c65ee9c2e299fff1b175f1181582610afde047cc0ca1e73ce51bc750d7a6b5f6 |
| remove-background.png | b8be67bf56f2615cea80efe4f826a6670359b249abfa46ea2d23dade1fe8232c |
| enhance-upscale.html | 990866ca76218fb0eb0b993646343491fe06fd8f39a075f2a48670502be28db9 |
| enhance-upscale.png | 33a3ebe7ce6f0d238c0f6dbda0803c09a0187d0fe4ed754781f83042b92451d3 |

Scope: static design correction only. Three approved anchor layouts retained with owner-requested R5 changes; three core drafts still require review. No new production code or runtime verification. Future screens must follow the shared shell.

**R6 current:** [owner-directed scalable navigation and eight current exports](../navigation-r6/README.md). Six existing nodes updated and two open-menu states attached; R5 shell retained, earlier navigation historical. No production changes.
