# RenderLab visual reference

Editable, version-controlled SVG source files. Open this page on GitHub or open an SVG directly in a browser. These are documentation assets, not executable UI. All diagrams describe the state and plan recorded in the living handoff.

## System overview — current implementation and planned playground

![RenderLab system overview](system-overview.svg)

## Internal infrastructure — inference lifecycle

![Managed inference lifecycle](inference-lifecycle.svg)

## FIBO — model architecture

![Current FIBO architecture](fibo-architecture.svg)

## Playground — proposed architecture

![Playground architecture](playground-architecture.svg)

## Playground — proposed functional wireframe

![Three-pane playground wireframe](playground-wireframe.svg)

The FIBO illustration closely recreates the supplied chat reference (green outlines, centered labels, rounded containers, and simple connectors), with the current Full/Lite status noted. The system and lifecycle illustrations use the same visual language, with details based on the current architecture. The playground diagrams preserve the original chat layout. These are editable recreations, not exact exports of the chat renderer. The playground remains a proposal, not a deployed UI.

## Maintenance

Save new architecture illustrations, internal infrastructure diagrams and UI wireframes here as editable SVG (or retain other original editable source formats where appropriate). Link them from this index and HANDOFF.md. Preserve the chat illustration's composition, typography, colors and hierarchy when saving it. Reuse original SVG source when available; otherwise recreate faithfully and disclose any differences. Keep the existing visual style rather than substituting dense technical cards. Revise affected diagrams together with architecture/design decisions. Clearly identify planned vs implemented components. Keep credentials, private data and generated customer media out of documentation assets. Retain git history rather than accumulating obsolete duplicate diagrams.

## Playground — actual P2 shell

![Implemented P2 local shell](playground-shell-p2.png)

Actual browser screenshot, not a proposal. Inputs and inference remain pending P3/P4; this is not final product design.

## Playground — actual P3 model interfaces

![FIBO generation form](playground-p3-generate.png)

![FIBO ordered references](playground-p3-edit.png)

Browser screenshots using synthetic test inputs. Validation is functional; GPU execution is still pending P4.

## Playground — actual P4 verified result

![Actual archived result after reattachment](playground-p4-result.png)

Synthetic BiRefNet output, verified by the managed archive; screenshot captured on reattachment. Form resets independently on page refresh. No actual preview frame is claimed.

## Playground — actual P5 history screen

![History screen with private media and metadata masked](playground-p5-history.png)

Actual browser screenshot; private reference and output media, filenames and run metadata masked.

## Playground — implemented mask painter

![Actual source-image mask painter with synthetic input](playground-mask-painter.png)

Captured from the local browser qualification. White-on-black PNG mask is exported at original image dimensions; the red overlay is preview-only. No private media. Not final product UI.
