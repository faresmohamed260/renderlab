# Creative app definitions

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Architecture and phase boundaries](../../docs/architecture/APP-ABSTRACTION.md)

![Creative app routing](../../docs/visuals/creative-app-routing.svg)

**A1–A6 implemented; representative template qualification passed.** This directory is the permanent declarative app namespace, not a frontend or deployable service.

| Component | Source |
|---|---|
| Manifest schema | [app.schema.json](schema/app.schema.json) |
| Semantic validation and read-only catalog | [creative_apps.py](../../model-infra/creative_apps.py) |
| Shared canonical form and variant reader | [model_forms.py](../../model-infra/model_forms.py) |
| Synthetic fixture regressions | [test_contract.py](tests/test_contract.py) |

From the repository root:

```sh
python -m pip install -r tools/requirements-ci.txt
python model-infra/creative_apps.py validate
python model-infra/creative_apps.py catalog
python tools/check_regressions.py
```

An app lives at apps/creative/<id>/app.json. Its implementation references a model and mode, and lists exactly the workflow IDs belonging to that mode. The inherited form is the single source for field semantics, defaults and conditional rules. App-level default variant and implementation may narrow/select existing capabilities, but cannot introduce new weights, credentials, routes, form fields or execution graphs. Draft apps can reference draft workflows; ready apps must reference ready workflows. Ready is a declaration status, not a live availability or GPU qualification claim.

Catalog entries are deterministic and include a content revision of the projected manifest/form data, not a full model-weight or deployment revision. No existing execution identifiers or user archives are changed. Eight creative apps are registered: four canonical and four derived. Tests cover the actual manifests and synthetic multi-implementation cases. No active frontend consumes this catalog yet; integration of the current Stitch UI is a separate future task.
## Registered creative apps

| App | Implementation | Default / allowed variants |
|---|---|---|
| [Create Image](create-image/app.json) | FIBO generate | Lite / Lite, Full |
| [Edit Image](edit-image/app.json) | FIBO edit 1–4 references | Lite / Lite, Full |
| [Remove Background](remove-background/app.json) | BiRefNet | Full |
| [Enhance & Upscale](enhance-upscale/app.json) | Kandinsky ImageSR | Full |

[Offline resolver](../../model-infra/creative_routing.py) · [Shared validation](../../model-infra/form_validation.py) · [Routing tests](tests/test_routing.py). Run the resolver from the repository root with a JSON request on stdin. It prints non-media route facts only. The Python function returns the validated legacy model request separately for the implemented trusted A4 integration. The offline resolver itself performs no submission. The trusted native A4 history service now admits resolved requests through the existing single/batch runner.

![Trusted app execution](../../docs/visuals/creative-app-execution.svg)

[Native A4 API and execution contract](../../docs/architecture/APP-ABSTRACTION.md#a4-implementation--2026-12-04): app_catalog/app_validate/app_run/app_get/app_recover. Use native Modal from a trusted server; no browser-supplied owner or native plan. [A5 live compatibility qualification](../../docs/architecture/A5-QUALIFICATION.md) passed; A6 template system implemented.

## Derived template apps

[![Template app system](../../docs/visuals/template-app-system.svg)](../../docs/architecture/A6-TEMPLATES.md)

Four derived apps inherit the existing model implementation, validated presets and simplified fields without graph duplication. [Template schema](schema/template.schema.json) · [Authoring and qualification](../../docs/architecture/A6-TEMPLATES.md). Use python model-infra/creative_apps.py generate --app faithful-upscale to inspect the compiled entry.
