# Studio design system reference library — D5

[Design system specification](../../studio/DESIGN-SYSTEM.md) · [Token reference](../../studio/design-system/tokens.json) · [Visual library](../README.md) · [Handoff](../../../HANDOFF.md)

![Light component specimens](ds03-components-light.svg)

Eight actual editable static SVG boards. Quiet Precision is a proposed visual direction, not a selected final brand or implemented UI. Open the boards at full size. Reproduce with [generate.py](generate.py) and the project's existing Python/Pillow environment; no production dependency. The motion storyboard is schematic, not a literal frame-by-frame animation. The token reference and specification govern exact durations and displacement.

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

![Dark component specimens](ds04-components-dark.svg)

![Motion storyboard](ds06-motion.svg)

All eight SVGs generated, XML and element/text bounds checked, rasterized and contact sheets reviewed with existing Sharp. These are representative visual specimens; the full 25 component contracts are in the specification. Actual interactive behavior, accessibility and responsive browser testing remain future work.

![Supporting component specimens](ds08-supporting-components.svg)
