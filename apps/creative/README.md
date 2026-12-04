# Creative app definitions

[Dashboard](../../docs/README.md) · [Handoff](../../HANDOFF.md) · [Architecture and phase boundaries](../../docs/architecture/APP-ABSTRACTION.md)

![A1 creative app contract](../../docs/visuals/creative-app-contract.svg)

**A1 implemented.** This directory is the permanent declarative app namespace, not a frontend or a deployable service. Production app registration starts in A2.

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

Catalog entries are deterministic and include a content revision of the projected manifest/form data, not a full model-weight or deployment revision. No existing execution identifiers or user archives are changed. A1 has zero registered creative apps. Tests exercise temporary synthetic manifests against actual registered models. The temporary playground still uses its existing model-first catalog.