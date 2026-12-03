# Kandinsky ImageSR 2.0 integration

[Dashboard](../README.md) · [Handoff](../../HANDOFF.md) · [Registry](../../workflow-registry/README.md) · [Visual library](../visuals/README.md)

**🟠 Bundle staged and CPU node gate passed; isolated GPU qualification underway.** Owner requested this image model next, ahead of video/audio.

![Output scale and creativity controls — owner reference reconstruction](../visuals/kandinsky-imagesr-controls.svg)

## Controls

| Control | Values | Default | Native binding |
|---|---|---|---|
| Input | One image | Required | LoadImage.image |
| Output scale | ×1 Enhance, ×2 Upscale, ×4 Upscale | ×4 (reference) | KandinskyImageSRUpscale.scale |
| Creativity | Integers 0–8 | 4 | KandinskyImageSRUpscale.creativity |

Faithful, Balanced, Creative slider labels. Registry-driven tile presentation and labeled slider; no model-specific UI branch. No prompt, seed, batch count or variant selector needed initially. The candidate's 1 megapixel source bound is provisional, not a measured limit.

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
| Candidate files | [Model and graph](../../workflow-registry/candidates/kandinsky-imagesr-2) |

LoadImage + LoadKandinskyImageSR → KandinskyImageSRUpscale → SaveImage. Use existing Modal A10G, ComfyUI, managed runner, claims, archives/history and recovery. Native SDPA, compilation disabled initially. No separate backend or untracked runtime downloads.

Five model files total 8,097,600,164 bytes (~8.10 GB decimal); transformer alone ~7.39 GiB. These are file sizes, not VRAM. Upstream H100 measurements are not A10G results.

## Remaining implementation gates

| Gate | Status |
|---|---|
| Audit official node, model and exact parameters | 🟢 Done |
| Candidate graph, form, pinned five-file inventory | 🟢 Done; offline tests |
| Generic tile and slider-label presentation | 🟢 Code/typecheck; not deployed |
| Bundle-aware staging | 🟢 Implemented; all five pinned SHA-256 and sizes verified on existing Modal model volume |
| Pinned node installation | 🟢 Official pinned Git source installed from comfyui subdirectory in isolated image; pip check passed |
| Isolated CPU node/object_info gate | 🟢 Official nodes and all six existing workflow schemas verified |
| A10G smoke | 🟠 Running: x1/x2/x4 × creativity 0/4/8; dimensions, color/alpha policy, memory, timings, archive integrity |
| Activate and deploy | 🔵 Promote candidate to canonical apps/models/packs only after gates; browser and lifecycle qualification |

Upstream runtime requires Diffusers >=0.41 and Transformers >=5.20; compatibility with pinned ComfyUI/Torch must be demonstrated. Current flat filename pack contract cannot preserve nested configs and identically named transformer/VAE files. Candidate stays outside active registry. No model weights downloaded, cloud redeploy or GPU jobs this turn.

## Offline verification

Three candidate tests validate schema, bindings, parameters, pins, file sizes and isolation. All 118 local regression tests passed (67 infrastructure, 30 playground, 21 registry). TypeScript typecheck and existing six-workflow registry validation passed. Documentation: 27 Markdown pages, 440 local links, 13 SVGs, eight visual READMEs, zero errors. No browser or production inference claim.

Next: implement bundle-aware pack staging and isolated pinned custom-node installation, then qualify before enabling.
## Bundle and runtime qualification checkpoint

Five files staged (8,097,600,164 bytes), all SHA-256 verified. Bundle paths preserve transformer and VAE separately; no filename collisions. Existing flat packs retain their original layout. Reusable custom-node installer supports a validated pinned repo subdirectory. Initial isolated wrapper failed before execution due to remote module import; corrected using local-only image declaration. CPU gate confirmed real object_info and existing six graph schemas. [Exact evidence](kandinsky-imagesr-cpu-results.json).

Resolved versions: torch 2.10.0+cu128, torchvision 0.25.0+cu128, torchaudio 2.10.0+cu128, Diffusers 0.43.0, Transformers 5.24.1, Hugging Face Hub 1.33.0, safetensors 0.8.0, accelerate 1.16.0, Kandinsky ImageSR 1.1.3. Transformers and HF Hub differ from the earlier base image; GPU checks of existing models remain necessary before rollout. No production redeploy yet. Isolated A10G gate running with offline HF/Transformers environment; source size cap and dimensions subject to results.
