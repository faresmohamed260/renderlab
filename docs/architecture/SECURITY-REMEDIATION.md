# Security remediation — December 4, 2026

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [A4 contract](APP-ABSTRACTION.md)

![Security remediation](../visuals/security-remediation.svg)

## Changes and verification

The initial audit counted 74 open GitHub alerts: 56 Pillow, 17 aiohttp (all 73 Dependabot findings from tools/requirements-ci.txt), one CodeQL URL-redirection finding and zero secret alerts. Patched versions were verified available for Python 3.12. Pillow 13.0.0 is not available for the previous Python 3.10 environment.

| Environment | Pillow | aiohttp |
|---|---|---|
| Dedicated WANDA RenderLab Python 3.12 venv | 13.0.0 | 3.14.5 |
| Clean CI Python 3.12 | 13.0.0 | 3.14.5 |
| CPU history | 13.0.0 | 3.14.5 |
| Inference (same CPU inspection image as GPU base) | 13.0.0 | 3.14.5 |
| Preparation | 13.0.0 | 3.14.5 |
| Model pack management | Not installed | 3.14.5 |

[Exact evidence](security-remediation-results.json) · [CI pins](../../tools/requirements-ci.txt) · [Inference images](../../model-infra/modal_app.py) · [History image](../../model-infra/history_app.py). Native version probes ran against all four deployed images. Model weights and claims unchanged; no extra service. The dedicated venv lives at B:/homelab/renderlab-inference/security-venv; use its Scripts/python.exe for RenderLab tooling and RENDERLAB_PYTHON for the temporary playground. Do not change other projects' shared interpreter. Local playground rebuilt and restarted, no automatic reboot startup.

First fresh-env Modal CLI failed because Typer 0.29.3 removed click_type; pinned Typer 0.24.1 and Click 8.3.2, validated Modal CLI and added pip check/CLI check to CI. First history image version probe discovered inherited aiohttp 3.10.8; explicitly patched it and pack-management image. First final history deploy hit Windows charmap output encoding; retried with explicit UTF-8 environment and succeeded. Both Modal apps deployed. No manual alert dismissal.

## CodeQL and GitHub

Original #8 referenced removed scripts/dev-fixtures.mjs and last main analysis November 26. Restored the previous pinned CodeQL workflow/category. First analysis fixed #8 and identified #9, biased cryptographic seed sampling in model-form.tsx. Replaced it with rejection sampling, added two deterministic range/rejection tests. Fresh analysis at 7233939 reported zero results and automatically fixed #9. [CodeQL workflow](../../.github/workflows/codeql.yml) · [Final scan](https://github.com/faresmohamed260/renderlab/actions/runs/47250904845) · [Regression gate](https://github.com/faresmohamed260/renderlab/actions/runs/47250904839).

GitHub dependency SBOM showed Pillow 13.0.0 and aiohttp 3.14.5. Following dependency-graph refresh, verified 0 open Dependabot, 0 code-scanning and 0 secret-scanning alerts via GitHub APIs. This is scanner coverage, not a full security audit or a guarantee of no vulnerabilities. JavaScript/TypeScript CodeQL only; no claim of Python static-analysis coverage.

174 existing offline regressions passed under Python 3.12 patched venv and 2 new seed tests passed (176 total); final GitHub CI both jobs passed including clean build/typecheck. Deployed ComfyUI CPU prompt validation 12/12; native app catalog and 7/7 route validations, invalid app and forged identity rejection, no valid app_run. Representative legacy managed inference smoke completed; separate from A5.
## Live managed regression closure

Five legacy managed renders passed: Kandinsky x1 (7.2 s), BiRefNet (1.2 s), Kandinsky x2 (3.5 s), FIBO Lite (12.2 s), FIBO Full (18.5 s). Exact archive readback verified and all five synthetic archives deleted. [Managed evidence](security-managed-results.json). No valid app_run or A5 qualification performed. The temporary playground build passed with a Turbopack dynamic filesystem tracing warning. Two production apps deployed, no live ephemeral qualification apps. One completed GPU worker remained during normal scale-down at the initial closeout check.

**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
