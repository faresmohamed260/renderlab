# Kandinsky ImageSR 2.0 integration

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Registry](../../workflow-registry/README.md) · [Visual library](../visuals/README.md)

**🟢 Enabled and qualified: all three scales managed, 10/10 isolated GPU tests, existing model switching verified.** Owner requested this image model next, ahead of video/audio.

[Output scale and creativity controls — owner reference reconstruction (historical)](https://github.com/faresmohamed260/renderlab/blob/df0069f/docs/visuals/kandinsky-imagesr-controls.svg)

## Controls

| Control | Values | Default | Native binding |
|---|---|---|---|
| Input | One image | Required | LoadImage.image |
| Output scale | ×1 Enhance, ×2 Upscale, ×4 Upscale | ×4 (reference) | KandinskyImageSRUpscale.scale |
| Creativity | Integers 0–8 | 4 | KandinskyImageSRUpscale.creativity |

Faithful, Balanced, Creative slider labels. Registry-driven tile presentation and labeled slider; no model-specific UI branch. No prompt, seed, batch count or variant selector needed initially. The qualified input contract accepts sources up to 1,048,576 pixels and 24 MB. Square 1MP at ×4 qualified; extreme aspect ratios and all settings are not exhaustive.

## Model behavior

| Scale | Native timestep range | Default at creativity 4 |
|---|---|---:|
| ×1 | 0.005–0.118 | 0.05 |
| ×2 | 0.07–0.30 | 0.15 |
| ×4 | 0.17–0.38 | 0.244 |

The official node maps x1/x2/x4 directly to scale factors and accepts integer creativity. The native pipeline owns the timestep mapping. Higher creativity permits more reinterpretation. Qualify exact output dimensions, including odd input sizes.

## Architecture and pinned sources

| Element | Source |
|---|---|
| Model revision | [124c46dec91d01085e2f13cb791bb8ca04ff5722](https://huggingface.co/kandinskylab/Kandinsky-ImageSR-2.0/tree/124c46dec91d01085e2f13cb791bb8ca04ff5722) |
| Official ComfyUI node | [328b8a2ea9f71b76233439f5e29f07581e754ac3](https://github.com/kandinskylab/kandinsky-image-sr/blob/328b8a2ea9f71b76233439f5e29f07581e754ac3/comfyui/__init__.py) |
| Runtime | [v1.1.3 source manifest](https://github.com/kandinskylab/kandinsky-image-sr/blob/328b8a2ea9f71b76233439f5e29f07581e754ac3/pyproject.toml) |
| License | Transformer/runtime MIT; bundled FLUX.1-schnell VAE Apache-2.0 |
| Initial variant | Full BF16; official Lite options not selected yet |
| Canonical files | [Model](../../workflow-registry/models/kandinsky-imagesr-2) · [Workflow](../../workflow-registry/apps/kandinsky-imagesr-upscale) · [Pack](../../workflow-registry/packs/kandinsky-imagesr-2.json) |

LoadImage + LoadKandinskyImageSR → KandinskyImageSRUpscale → SaveImage. Use existing Modal A10G, ComfyUI, managed runner, claims, archives/history and recovery. Native SDPA, compilation disabled initially. No separate backend or untracked runtime downloads.

Five model files total 8,097,600,164 bytes (~8.10 GB decimal); transformer alone ~7.39 GiB. These are file sizes, not VRAM. Upstream H100 measurements are not A10G results.

## Remaining implementation gates

| Gate | Status |
|---|---|
| Audit official node, model and exact parameters | 🟢 Done |
| Candidate graph, form, pinned five-file inventory | 🟢 Done; offline tests |
| Generic tile and slider-label presentation | 🟢 Deployed; browser-tested |
| Bundle-aware staging | 🟢 Implemented; all five pinned SHA-256 and sizes verified on existing Modal model volume |
| Pinned node installation | 🟢 Official pinned Git source installed from comfyui subdirectory in isolated image; pip check passed |
| Isolated CPU node/object_info gate | 🟢 Official nodes and all six existing workflow schemas verified |
| A10G smoke | 🟢 10/10; exact odd-size RGB dimensions and 1MP ×4 |
| Activate and deploy | 🟢 Canonical registry, both services deployed, browser actual inference |

Upstream runtime requires Diffusers >=0.41 and Transformers >=5.20; compatibility with pinned ComfyUI/Torch must be demonstrated. Current flat filename pack contract cannot preserve nested configs and identically named transformer/VAE files. Candidate promoted after isolated gates passed.

## Offline verification

Three candidate tests validate schema, bindings, parameters, pins, file sizes and isolation. All 118 local regression tests passed (67 infrastructure, 30 playground, 21 registry). TypeScript typecheck and existing six-workflow registry validation passed. Documentation: 27 Markdown pages, 440 local links, 13 SVGs, eight visual READMEs, zero errors. No browser or production inference claim.

Historical initial checkpoint; superseded by live evidence below.
## Bundle and runtime qualification checkpoint

Five files staged (8,097,600,164 bytes), all SHA-256 verified. Bundle paths preserve transformer and VAE separately; no filename collisions. Existing flat packs retain their original layout. Reusable custom-node installer supports a validated pinned repo subdirectory. Initial isolated wrapper failed before execution due to remote module import; corrected using local-only image declaration. CPU gate confirmed real object_info and existing six graph schemas. [Exact evidence](kandinsky-imagesr-cpu-results.json).

Resolved versions: torch 2.10.0+cu128, torchvision 0.25.0+cu128, torchaudio 2.10.0+cu128, Diffusers 0.43.0, Transformers 5.24.1, Hugging Face Hub 1.33.0, safetensors 0.8.0, accelerate 1.16.0, Kandinsky ImageSR 1.1.3. Transformers and HF Hub differ from the earlier base image; GPU checks of existing models remain necessary before rollout. Subsequently redeployed after isolated GPU gate.

## Live A10G and playground qualification

![Live qualification](../visuals/kandinsky-imagesr-qualification.svg)

| Input | Scale | Creativity | Result |
|---|---|---|---|
| 257 × 193 | ×1 | 0, 4, 8 | 3/3 · 257 × 193 RGB |
| 257 × 193 | ×2 | 0, 4, 8 | 3/3 · 514 × 386 RGB |
| 257 × 193 | ×4 | 0, 4, 8 | 3/3 · 1028 × 772 RGB |
| 1024 × 1024 | ×4 | 8 | 4096 × 4096 RGB; 43.32 s wall time, 12886 MiB sampled GPU memory |

All 10 cases in isolated offline A10G runtime. [GPU evidence](kandinsky-imagesr-gpu-results.json). Native LoadImage consumes RGB; alpha not preserved in output and transparency not separately qualified. 1MP source cap based on square boundary, not every aspect ratio. Sampled VRAM includes resident process memory.

[Actual browser controls (historical)](https://github.com/faresmohamed260/renderlab/blob/df0069f/docs/visuals/playground-imagesr-controls.png)

Both production apps redeployed; 12/12 deployed graph configurations valid and 5/5 inventory present. Actual browser defaults, three scale tiles, slider endpoints/default, single POST 202 in 3187 ms; 1028 × 772 output displayed after reload. Action e5827fcc-609a-40d4-9a02-550d9d178bd8, job 4bb29bed-fd5d-4072-ac95-467ddc53973a, run 20261203-200144022-c208, execution 11.9 s. Initial history check identified FIBO-oriented projection gap; fixed via registry-declared bounded scalar projection. Reattachment had redundant status timeout; trusted bridge verified exact same input/output hashes and guarded deletion. No second POST/render. [Browser evidence](kandinsky-imagesr-browser-results.json). Actual controls screenshot retained; no result screenshot captured. Additional managed runtime regression completed below.

## Managed runtime regression closure

| Workload | GPU execution | Archive / deletion |
|---|---:|---|
| Kandinsky ×1 (creativity 0) | 10.9 s | 🟢 Verified and deleted |
| BiRefNet | 1.9 s | 🟢 Verified and deleted |
| Kandinsky ×2 (creativity 8) | 3.7 s | 🟢 Verified and deleted |
| FIBO Lite generation | 16.2 s | 🟢 Verified and deleted |
| FIBO Full generation | 25.6 s | 🟢 Verified and deleted |

Together with browser ×4, 6/6 managed runs passed. [Exact managed evidence](kandinsky-imagesr-managed-results.json). All synthetic managed media removed through guarded deletion. 122/122 local regressions, production build and TypeScript passed; seven workflows, fourteen used node definitions, zero schema errors/warnings; 12/12 deployed Full/Lite configurations validated. FIBO and BiRefNet representative switching verified, not a new exhaustive retest of all parameter combinations. Shared inference architecture, one worker, no additional backend or local GPU. Source cap 1MP / 24 MB, RGB output; no Lite or batching enabled for ImageSR, no video/audio started.

## Ephemeral app cleanup

On 2026-12-04 at 00:33 Cairo time, the owner flagged two failed initial CPU qualification apps still listed as live. Verified exact IDs, ephemeral state, zero tasks and zero containers before stopping only those apps.

| App | ID | Final state |
|---|---|---|
| renderlab-imagesr-candidate | ap-PTfDhA4vPoizeAeY7q0Vve | 🟢 Stopped 00:33:50 |
| renderlab-imagesr-candidate | ap-lafEjBfbi9d8vm7tqq7Kh6 | 🟢 Stopped 00:33:55 |
| renderlab-inference | ap-8bVTbCvrqB6LOT288ZrGDF | 🟢 Deployed; untouched |
| renderlab-history | ap-kfrFkxuGZlQdljQUDadbK1 | 🟢 Deployed; untouched |

Post-cleanup Modal app and container lists confirmed two live production apps, zero running containers. No model files, volumes, archives, or production deployments modified. No new inference tests run. Future qualification closeout must check live app IDs and stop orphaned failed ephemeral test apps after verifying ownership and state.

**2026-12-06 frontend retirement:** References to the previous temporary client, browser qualification and design plans above are historical; that frontend is removed. Native contracts and historical backend qualification evidence remain valid within their documented scope. The current Stitch frontend has not been integrated; the earlier Freefield frontend plan is superseded. [Cleanup record](FRONTEND-RETIREMENT.md).
