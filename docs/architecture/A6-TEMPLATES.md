# A6 — Template app system

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [App contract](APP-ABSTRACTION.md) · [Qualification evidence](a6-qualification-results.json)

![Template app system](../visuals/template-app-system.svg)

## Architecture

Adapt the declarative manifest-generation pattern from [Freefield at b9540bc](https://github.com/neuregex/freefield/blob/b9540bc7e65c17efa1d3a0a68fc931fd544e5ccb/tools/template_apps.py). Unlike Freefield's generated workflow files, RenderLab compiles a template into an app catalog entry without duplicating any execution graph, weights, model form, service or database. Templates are checked-in definitions at apps/creative/<id>/template.json. Exactly one manifest per app directory. One-level inheritance from a canonical app and one declared implementation; no template chains, arbitrary expressions, executable bindings, model additions or credentials.

[Template schema](../../apps/creative/schema/template.schema.json) · [Compiler](../../model-infra/creative_templates.py) · [Catalog and generator](../../model-infra/creative_apps.py) · [Routing](../../model-infra/creative_routing.py).

The compiler validates the base app, implementation, readiness and identity, target field ownership, scalar presets using the shared canonical validator, unique controls/targets, media bounds, required inputs and finite preset combinations against canonical numeric constraints. Conditional and manual JSON targets are deliberately excluded from v1. Exposed inputs may alias fields, narrow media counts and select declared scalar bindings; fixed values and hidden fields cannot be supplied by callers. Unknown fields, invalid choices, transports, variants, batch counts and stale catalog revisions are rejected. After expansion, existing canonical validation and actual prepared-workflow guard apply before admission. Catalog hashes include template definitions and resolved forms. Durable A4 route identity uses the derived app ID, inherited implementation/model/workflow, original request hash and catalog revision; no history migration. Identical retries return the original action and do not recompile against a changed catalog.

## Author and inspect

Add a reviewed template.json under a new slug directory. Use the existing trusted Python 3.12 environment and run:

```sh
python model-infra/creative_apps.py validate
python model-infra/creative_apps.py generate --app faithful-upscale
python model-infra/creative_apps.py catalog
python tools/check_regressions.py
```

The generator prints the derived catalog entry; it does not create duplicate generated files. Registration is automatic from validated source definitions. The existing native app_catalog/app_validate/app_run/app_get/app_recover API is unchanged. A client submits the template app ID, its own exposed controls and files, and optional inherited implementation/variant/batchCount/catalogRevision. It never supplies expanded native inputs or a graph. No permanent studio UI.

## Initial templates and representative qualification

| Template | Base | Exposed controls | GPU seconds | Verified output |
|---|---|---|---:|---|
| [Product Photography](../../apps/creative/product-photography/template.json) | Edit Image | Source, studio style, seed | 32.6 | 1024 × 1024 RGB |
| [Image Relighting](../../apps/creative/image-relighting/template.json) | Edit Image | Source, lighting, seed | 28.5 | 1024 × 1024 RGB |
| [Ghost Mannequin](../../apps/creative/ghost-mannequin/template.json) | Edit Image | Source, seed | 29.7 | 1024 × 1024 RGB |
| [Faithful Upscale](../../apps/creative/faithful-upscale/template.json) | Enhance & Upscale | Source, scale | 6.4 | 514 × 386 RGB |

The initial examples were implementation choices, not a final approved product catalog. Product Photography, Relighting and Ghost Mannequin use server-owned editing instructions and four steps; Faithful Upscale fixes creativity at zero and offers x2/x4. Eight apps total, four canonical and four derived, seven existing workflows unchanged.

187/187 offline tests, including 11 new template tests and 34 total creative tests. Deployed CPU catalog exactly matched local catalog; all seven finite preset configurations passed read-only route parity. An invalid instruction override was rejected before reservation. Four real native app_run renders (FIBO Lite, Full, Lite and Kandinsky Full respectively) passed; exact original/output readback, SHA-256 and size, dimensions, owner isolation and distinct app identity verified. Product Photography identical retry and terminal recovery returned the original action; changed inputs and direct legacy key reuse rejected. All four synthetic archives deleted; action tombstones retained. [Opt-in harness](../../archive/model-infra/qualify_a6.py) · [Tests](../../apps/creative/tests/test_templates.py).

Only CPU history service redeployed, using existing patched Python dependencies. Inference deployment unchanged. The fresh base CPU smoke passed all seven routes and invalid/forged request rejection and legacy empty list. No new GPU graph or provider. A5's guarded lost action remains untouched. No exhaustive live template batch or all-preset render qualification, no assessment of aesthetic fidelity from synthetic inputs, no claim of visual-quality approval. Fresh GitHub CI and CodeQL passed at 0f449c1.
## Final closeout

[Regression gate](https://github.com/faresmohamed260/renderlab/actions/runs/47277177348) and [CodeQL](https://github.com/faresmohamed260/renderlab/actions/runs/47277177343) succeeded. Open alerts: Dependabot 0, CodeQL 0, secret scanning 0. Two production deployments, 0 running containers, no ephemeral qualification apps. All four synthetic archives removed. A6 and the A1–A6 app-abstraction migration complete within documented scope; await owner direction.

**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
