# Historical Filmstock boards — REJECTED

**Do not use for D6.** [Current Interference system](../studio-interference/README.md). Exact historical design and generator/token combination preserved in [8890913](https://github.com/faresmohamed260/renderlab/tree/8890913). Reproduce the historical boards at that revision, not with current tokens.

[Design system specification](../../studio/DESIGN-SYSTEM.md) · [Token reference](../../studio/design-system/tokens.json) · [Visual library](../README.md) · [Handoff](../../../HANDOFF.md)

![Light component specimens](ds03-components-light.svg)

Filmstock v0.2 was a rejected historical candidate following Quiet Precision. Twelve actual editable SVG boards (eight reference boards and four contextual compositions); rejected by owner, not implemented UI. [Research](../../studio/D5-VISUAL-RESEARCH.md) · [Asset provenance](ASSETS.md). Open the boards at full size. Reproduce with [generate.py](generate.py) and [context.py](context.py) and the project's existing Python/Pillow environment; no production dependency. The motion storyboard is schematic, not a literal frame-by-frame animation. Only the pinned historical revision governs these historical specimens; linked current Interference tokens must not be used to reproduce Filmstock.

| Board | Purpose |
|---|---|
| [DS01](ds01-palette.svg) | Light/dark semantic palette |
| [DS02](ds02-foundations.svg) | Typography, spacing, shape and dimensions |
| [DS03](ds03-components-light.svg) | Light component specimens |
| [DS04](ds04-components-dark.svg) | Dark component specimens |
| [DS05](ds05-status.svg) | 13 execution-state groups in both themes |
| [DS06](ds06-motion.svg) | Motion timing storyboard and reduced motion |
| [DS07](ds07-responsive.svg) | Responsive layout behavior |
| [DS08](ds08-supporting-components.svg) | Supporting controls, transparency, activity and feedback |
| [DS09 dark](ds09-explore-dark.svg) · [paper](ds09-explore-light.svg) | Explore visual language in context |
| [DS10 dark](ds10-studio-dark.svg) · [paper](ds10-studio-light.svg) | Studio inspector and neutral image stage |

![Dark component specimens](ds04-components-dark.svg)

![Motion storyboard](ds06-motion.svg)

All twelve SVGs generated, XML and element/text bounds checked, rasterized and contact sheets reviewed with existing Sharp. These are representative visual specimens; the full 25 component contracts are in the specification. Actual interactive behavior, accessibility and responsive browser testing remain future work.

![Supporting component specimens](ds08-supporting-components.svg)


![Explore darkroom](ds09-explore-dark.svg)

![Studio paper](ds10-studio-light.svg)

Prior visual version: [rejected D5 at 690851f](https://github.com/faresmohamed260/renderlab/tree/690851fe1065be6109ef5352984fcfa38a158ba9/docs/visuals/studio-design-system).
