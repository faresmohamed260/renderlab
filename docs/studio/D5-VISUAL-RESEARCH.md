# D5 visual research — Filmstock

[Current D5](DESIGN-SYSTEM.md) · [Wireframes](WIREFRAMES.md) · [Editable visual library](../visuals/studio-design-system/README.md)

Date: 2026-12-04. Owner rejected Quiet Precision because the light/dark palette looked generic and lacked the character of creative AI studios. The original version is historical at [690851f](https://github.com/faresmohamed260/renderlab/tree/690851fe1065be6109ef5352984fcfa38a158ba9). This revision studies actual public UI imagery and source documentation before choosing new foundations. D1–D4 product scope is unchanged.

## Product reference review

| Reference and inspected evidence | Observed visual/interaction pattern | RenderLab decision |
|---|---|---|
| [OpenArt generation UI screenshot](https://fotober.com/ai-video-generation), [OpenArt image guide](https://openart.ai/blog/how-to-generate-an-ai-image/) | Near-black tool rail; compact model row, reference upload within the prompt area, output settings, vivid pink Generate, image-rich adjacent history. | Adopt grouped inspector and compact, tactile actions with one signature color. Do not copy pink branding, credits, pinned tools or unsupported variation features. |
| [Higgsfield Cinema Studio screenshot](https://www.elephorm.com/formation/generer-des-personnages-coherents-et-recurrents-avec-lia-sur-higgsfield/generer-des-plans-cinematiques-coherents-avec-higgsfield), [official workspace guide](https://higgsfield.ai/enterprise-help-center/platform/tools-creative-workflow), [design rationale](https://higgsfield.ai/blog/how-we-built-cinema-studio) | Near-black workspace; visually dominant cinematic results, compact prompt and contextual controls; specialized tools communicate creative intent. | Media stage leads; darkroom-like surroundings, intentional action dock, creative tool labels. No video tools, camera simulation, credits, or clone of brand accent. |
| [Krea public realtime screenshot](https://www.kyoukasho.net/entry/Kera.ai), [official image generator](https://www.krea.ai/features/ai-image-generator) | Large source/output canvas and compact contextual toolbar; imagery outweighs chrome. Public screenshot is older, not evidence of current authenticated layout. | Neutral image stage, fit/zoom and contextual editing; no real-time inference claim or live generation. |
| [Adobe Firefly public workspace screenshot](https://www.schneider.im/adobe-firefly-all-in-one-creative-ai-studio/) and [generation screenshot](https://mezha.ua/en/news/adobe-photoshop-shi-agent-ta-noviy-firefly-301401/) | Image-forward discovery, prominent prompt composer, generation history grouped around outputs. | Separate editorial discovery from execution, and foreground result media. Do not import video, public community or subscription UI. |

## Design systems and template review

| Reference | What was reviewed | Adopt / reject |
|---|---|---|
| [Adobe Spectrum 2 preview](https://s2.spectrum.adobe.com/index.html), [gray roles](https://spectrum.adobe.com/foundations/color/grays), [color fundamentals](https://spectrum.adobe.com/page/color-fundamentals/) | Public component preview and layered theme guidance; consistent semantic color and accessible control states for creative tools. | Adopt distinction between shell/control surfaces and neutral canvas, semantic status and density; do not inherit Spectrum branding or blue preset. |
| [Vence Framer template](https://www.framer.com/marketplace/templates/vence/) | Public portfolio preview: black gallery, large cinematic imagery, understated captions; marketplace describes editorial serif and sans pairing. | Adopt editorial scale, sparse captions, imagery and typography contrast on Explore, not agency site navigation or decorative scroll effects. |
| [Huehaus Studio portfolio reference](https://www.framer.com/@huehaus-studio/), [Studio Folio template](https://www.framer.com/marketplace/templates/studio-folio/) | Public Selected Works preview uses strong typographic composition and photography. Template description offers light/dark and grid/list. | Adopt image-led composition and intentional alternate themes, not marketing layouts. |
| [Velox](https://www.framer.com/marketplace/templates/velox/) and [Emulsion](https://www.framer.com/marketplace/templates/emulsion/) | Marketplace descriptions: warm paper, serif accents, photo-led editorial details, rust accent. Text reference only; no inspected full live template. | Warm paper light appearance rather than white SaaS shell; use camera/print-inspired labels sparingly, no fictional REC or EXIF. |
| [React Aria](https://react-aria.adobe.com/styling), [Base UI](https://base-ui.com/react/overview/about), [Motion reduced-motion](https://motion.dev/docs/react-use-reduced-motion) | Official guidance for unstyled/composable accessible primitives and reduced motion. | Recommend React Aria as first candidate and Base UI as alternative for D7 evaluation; preserve original Filmstock skin, not third-party default styles. No package selected or installed. |

References were reviewed via public screenshot search previews and indexed source documentation, not authenticated hands-on product testing. Mobbin search was attempted but failed internally; direct page opening for several official URLs was unavailable, so no claim of exact latest design, live workflows, or competitor color/font extraction. External screenshots and templates are linked, not copied into the repository or redistributed. No template purchased or imported.

## Synthesis

Filmstock combines the image-led creative workspace of OpenArt/Higgsfield/Krea with the editorial visual hierarchy of photography portfolios. One ember-orange action signature, warm ink darkroom surfaces, a paper light appearance, a separately neutral dark media stage, an editorial serif headline reserved for discovery, Inter for operational controls. Avoid generic blue SaaS design, blanket gradient glow, excessive pills, nested cards and empty marketing sections. Orange is proposed for RenderLab, not a measured competitor color. Use genuine reviewed examples when qualified; the current source photography and vector motifs are illustrative only.

## Sample media provenance

[Asset manifest](../visuals/studio-design-system/ASSETS.md). The concept specimens use two locally saved, resized public-domain reference photographs from Wikimedia Commons; no images generated, no competitor assets reused. Unsplash page retrieval returned 401 and another Commons request returned 429; no missing asset substituted as generated output. Use the same image in both appearances to assess theme rather than comparing different artwork. Gallery tile crops are illustrative; viewer keeps original aspect. No media samples are approved product output.
