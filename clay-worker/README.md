<div align="center">

<img src="docs/assets/clay-textmark.png" alt="OpenX Clay" width="260" />

### OpenX Clay — Meshy/Rodin, but yours.

Open-source, self-hostable **image / text → game-ready 3D assets**. Feed it an
image (or a prompt); get back a clean mesh with PBR textures — remeshed to your
poly budget, UV-unwrapped, exported as GLB/FBX. You own everything.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

</div>

## Pixel3D integration

This directory contains the Clay sources imported from
[Phantomxm2021/clay at 30244a9](https://github.com/Phantomxm2021/clay/tree/30244a9a3812787480c8b473950af008b5086a2d).
The [MIT license](LICENSE) and compute CLI remain here. Use the
[repository build and test commands](../README.md#clay-和共享-cpu) for RunPod.

The GPU Dockerfile builds `combined` by default. The previous
`Dockerfile.trellis2` maps to `--target trellis2`. For the lean combined image
previously built with `Dockerfile.trellis2-combined`, use `--target combined`
with `--build-arg CLAY_CUDA_IMAGE=nvidia/cuda:12.8.1-base-ubuntu22.04`.
Both CPU targets use [the shared CPU Dockerfile](../stable-audio-cpu-benchmark/Dockerfile).
The `pbr-bake` target replaces `Dockerfile.pbr-bake` for standalone queues.
The [shared queue contract](../stable-audio-cpu-benchmark/README.md) describes
the normal GPU-to-CPU handoff.

---

## What it does

```
image / text  →  3D generation (open models)  →  game-ready post-processing  →  GLB / FBX
```

Raw AI meshes are unusable in games — 500k-tri blobs with messy UVs. **Clay's job
is the post-processing**: remesh/decimate to a target tri-count, clean UVs, pack
PBR maps, and export in a real game format. Clay ships **game-ready assets, not
blobs**.

## Models (pluggable)

| Category | Provider | License | Status |
|----------|----------|---------|--------|
| shape | TRELLIS-2 (default) | MIT | ✅ validated (A10G) |
| shape | Hunyuan3D-2.1 | non-commercial | ✅ validated (A10G) |
| shape | Hi3DGen | MIT | ✅ validated (A10G) |
| material | StableMaterials (default) | Apache-2.0 | ✅ validated (A10G) |
| texture | Hunyuan3D-Paint | non-commercial | ✅ validated (A10G) |
| texture | Paint3D / SyncMVD | commercial-OK | pluggable slot |

Swap via config — like Flow's TTS providers. Providers are metadata descriptors
in the orchestrator; the actual model inference runs on the GPU backend.
Metrics per runtime: [`benchmarks/results/MODEL_RUNTIMES.md`](benchmarks/results/MODEL_RUNTIMES.md).

> **Honest status:** the orchestrator, the game-ready post-processing (the
> differentiator), and `clay deploy` are implemented
> and tested. Every wired model runtime (TRELLIS-2, Hunyuan3D-2.1, Hi3DGen,
> StableMaterials, Hunyuan3D-Paint) has produced **real output validated on
> Modal A10G** — inference is still GPU-gated (needs a deployed backend with a
> CUDA device), and unwired providers/modes fail *visibly*, never with fake
> output. MIT shape (TRELLIS-2, Hi3DGen) is commercial-OK; Hunyuan weights are
> non-commercial self-host only.

## Game-ready asset tools

Beyond `generate`, Clay ships general-purpose asset tools — each surfaced
everywhere: a **registry tool**, a
**CLI subcommand**, and an **opt-in `generate` flag** that folds the stage into a
run. The default `generate` (image/text → mesh) is unchanged; stages only run
when asked.

| Tool | Does | Engine |
|------|------|--------|
| `export_fbx` | mesh → FBX (meshes + UVs + skeleton) | Blender |
| `make_collision` | convex/box/simplified/compound (VHACD) collider | trimesh (CPU) |
| `make_lods` | LOD chain at descending ratios | trimesh (CPU) |
| `retopo_asset` | clean quad topology + re-unwrap | Blender (Quadriflow) |
| `bake_normals` | high→low tangent-space normal (+AO) bake | Blender (Cycles) |
| `rig_asset` | auto-rig: humanoid/quadruped/**vehicle**/generic → skinned/parented FBX | Blender |
| `generate_material` | tiling PBR material set + `material.json` | GPU (pluggable provider) |
| `texture_asset` | UV-aware (re)texture / livery / skin (+ decals) | GPU (pluggable provider) |
| `generate_variations` | N seed-varied generations | shape provider |

```bash
# opt-in stages fold into a generate run:
clay generate --image van.png --rig --rig-type vehicle --with-lods --collision

# or run any capability standalone:
clay rig van.glb --type vehicle          # → body + per-wheel bones/sockets
clay collision prop.glb --kind compound   # → VHACD collider
clay material --kind facade --prompt "Nairobi CBD glass facade"
```

Blender-backed tools use a headless Blender (set `CLAY_BLENDER` / `[blender].path`)
and **fail visibly** if it's absent; GPU model tools (material/texture) are
**GPU-gated** — pluggable providers per category, honest errors until a backend
is deployed. Pure-geometry steps (collision, LODs) are CPU-only.

## Deploy the GPU backend

Generation needs a GPU backend — the open-source server in
[`src/clay/gpu_backend/`](src/clay/gpu_backend/). It exposes one base64 HTTP
contract (`POST /generate/image-to-3d|text-to-3d`, `/remesh`, `/texture`,
`GET /health`) that the orchestrator consumes, whether it runs on Modal, RunPod,
a self-hosted box, or your own cloud.

> A provider token **is not enough on its own** — the backend has to be
> *deployed* into your account first. That deploy is what produces the endpoint
> URL your jobs route to.

```bash
uv sync --extra gpu && pip install modal && modal token new   # one-time Modal auth

# Deploy as a NAMED instance (stand up several — an A100 pool, an H100 pool…)
clay deploy modal --name clay-gpu-a100 --gpu A100-80GB
# → prints the base URL, e.g. https://<workspace>--clay-gpu-a100.modal.run
```

Put that URL in `[gpu_backend].url`. Deploy defaults live in the `[deploy]`
section of your config; CLI flags override them. Modal auth can be passed
per-invocation (`--modal-token-id/--modal-token-secret`, scoped to that deploy
only). `clay deploy aws` / `clay deploy gcp` print the concrete manual steps —
they never fake a deployment.

**Self-hosted / RunPod:** run the same app directly and point `[gpu_backend].url`
at it:

```bash
uvicorn clay.gpu_backend.server:app --host 0.0.0.0 --port 8000
```

## Commands

| Command | What it does |
|---------|--------------|
| `clay generate` | image/text → game-ready asset (opt-in: `--collision --with-lods --retopo --bake --rig --material --texture`) |
| `clay export-fbx` | convert a mesh to FBX (Blender) |
| `clay collision` | build a physics collider (convex/box/simplified/compound) |
| `clay lods`     | build an LOD chain |
| `clay retopo`   | quad retopology (Blender Quadriflow) |
| `clay bake`     | high→low normal (+AO) bake (Blender) |
| `clay rig`      | auto-rig per profile — humanoid/quadruped/vehicle/generic (Blender) |
| `clay material` | tiling PBR material set (GPU-gated) |
| `clay texture`  | UV-aware (re)texture a mesh (GPU-gated) |
| `clay variations` | N seed-varied generations |
| `clay deploy`   | deploy the GPU backend as a named instance |
| `clay providers`| list the model providers |

## Quick start

```bash
cd clay-worker
uv sync --extra postprocess

cp config/config.example.toml config/config.toml   # set your GPU backend URL

# Validate the plan with no backend / GPU needed
clay generate --prompt "a low-poly treasure chest" --dry-run

# image → game-ready GLB, 60k tris (needs a deployed backend)
clay generate --image nganya.png --format glb --target-tris 60000
```

## Editions

- **Open-source headless core** (this repo) — CLI/API, no UI. Self-hostable from day one.
- **OpenX Clay (managed cloud)** — `openx-clay.stanl.ink`, coming later. Same pipeline, zero infra.

| | Self-Hosted (this repo) | OpenX Clay (managed) |
|--|--|--|
| **Setup** | You deploy, you manage | We handle everything |
| **GPU** | Your own (Modal, RunPod, …) | Ours |
| **Cost** | GPU rental only | Pay per asset |
| **Best for** | Developers, studios, high-volume | Teams who want zero infra |

## Roadmap

- [x] Orchestrator → GPU-backend HTTP contract
- [x] Game-ready post-processing — decimate to tri budget, UV unwrap, GLB/OBJ export
- [x] Pluggable model-provider registry (TRELLIS-2 / Hunyuan3D / Hi3DGen)
- [x] GPU backend (FastAPI contract) + parameterized Modal deploy
- [x] TRELLIS-2 inference — image-to-3D validated on GPU (real textured GLBs)
- [x] FBX export + rig / retopo / normal-bake (headless Blender engine)
- [x] Colliders (VHACD/convex) · LOD chains · seed variations
- [x] Material + texture + Hunyuan3D-2.1/Hi3DGen shape runtimes — validated on Modal A10G
- [ ] AWS + GCP first-class backend deploy
- [~] OpenX Clay managed service — later

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). MIT licensed.

Built by [OpenX-Inc](https://github.com/OpenX-Inc). 🏺

### RunPod Serverless

The queue accepts the same `image_b64` or `prompt` jobs and writes the same
`glb_url` response to R2 when object storage is configured.

The RunPod and Suanli image workers use Microsoft TRELLIS.2-4B for geometry
and materials. Sprint3D handles mesh export only. For one view, send
`image_b64`. For one mesh from two or three views, replace it with
`views_b64` containing a front view and at least one side or back view.
Use PNG, JPEG or WebP, up to 16 MP per view and 7 MiB decoded in total.

```json
{"input":{"provider":"trellis2","views_b64":{"front":"<base64>","side":"<base64>","back":"<base64>"},"multi_view_mode":"multidiffusion","target_tris":30000,"texture_size":2048,"seed":42}}
```

- `stochastic` (default) cycles through the views on each sampling pass.
  `multidiffusion` averages guided predictions for all views at each step,
  increasing inference cost. Both modes share one latent trajectory. No
  camera calibration is inferred. Use consistent object poses across views.
- The images set `CLAY_IMAGE_BACKEND=sprint3d`. Check `metrics.mesh_levers`
  for `fast_gpu_simplify`, `gpu_bvh_build` and `gpu_chart_segmentation`.
  Set `CLAY_TRELLIS2_STOCK_NATIVE=1` to use stock simplification and BVH
  while keeping GPU charts. Multi-view results include `metrics.reference_views`
  and `metrics.multi_view_mode`. Compare `inference_stages_s.export_s` at
  the same seed, triangle target and texture size after warming up.
- The default atlas is 1024 px (`CLAY_TRELLIS2_TEXSIZE`). Set `pbr_bake: true`
  for the existing R2 handoff to CPU baking. The image-only build rejects text.
- Review [Sprint3D dependency terms](https://github.com/AlayaLab/sprint3d/blob/1053b33b4564c7d28a9afe31b711ba660c210204/THIRD_PARTY_LICENSES.md)
  including cubvh and nvdiffrast before commercial use.
- For TRELLIS.2, configure a Hugging Face token with access to
  `facebook/dinov3-vitl16-pretrain-lvd1689m`, or specify an authorized local
  checkpoint with `CLAY_DINOV3_PATH`. Model weights load on the first request.
  RunPod's cached TRELLIS.2-4B snapshot is used when its pinned revision is
  already mounted. `CLAY_TRELLIS2_WEIGHTS` can point to the pinned local
  snapshot instead.
- TRELLIS.2 responses include model-load time, image-to-GLB time, peak
  allocated and reserved CUDA memory, and R2 upload time for URL output.
  RunPod reports queue delay separately.

#### Model residency benchmark

For TRELLIS.2 image jobs, set `keep_models_on_gpu` to `true` to leave the model
weights on a GPU with at least 44 GiB of device memory. Set `false` to use the
low-VRAM path. Requests without this option use the worker default, which can
be enabled with `CLAY_TRELLIS2_KEEP_MODELS_ON_GPU=1`. If the device is below the
memory threshold or the weight transfer runs out of memory, the request uses
the low-VRAM path. The worker can still scale to zero normally.

Compare `output.metrics.model_residency`, `model_cache_hit`,
`model_process_boot_id`, `inference_stages_s`, peak memory, and RunPod execution
time. The first residency request includes a weight transfer. Subsequent
requests in the same mode reuse that placement until the process stops or the
mode changes.

#### Image mesh controls

The Asset Shed API defaults to `auto_decimate: true`, `pbr_bake: true` and
`save_high: false` for TRELLIS.2 single and multi-view jobs. The direct RunPod
handler still defaults to no CPU handoff for standalone callers.

- Disable `auto_decimate` to bypass source simplification, remeshing and target
  simplification. The primary textured GLB can feed Blender decimation directly.
- Disable `pbr_bake` to omit the shared CPU normal and AO pass. GPU material
  projection and UVs are retained.
- Enable `save_high` for a second textured GLB under `high_model`. This requires
  URL output and is independent of the temporary geometry-only CPU input.
  Without decimation the archive uses the primary GLB before CPU baking.

Full meshes and high models are limited to 64 MiB per GLB. Shared CPU baking
accepts up to 500,000 triangles per mesh. If a full mesh exceeds the bake
budget, disable baking or enable decimation. Game Ready uses its own archive.

#### Per-request bake source budget

TRELLIS.2 image jobs with `pbr_bake: true` accept an optional integer
`bake_source_tris` from 1,000 to 16,777,216. Omit it to bake from the full source.
With a budget, the worker simplifies a separate bake mesh after material
projection, up to the requested triangle count. `target_tris` continues to
control the delivery mesh. For example:

```json
{"input":{"image_b64":"<base64>","seed":42,"target_tris":20000,"pbr_bake":true,"bake_source_tris":200000}}
```

`output.metrics.bake_source` records `target_tris`, `source_tris`, `triangles`,
`size_bytes`, and `simplify_s`. If the original already fits the budget, it is
used as-is. The CPU worker reads `high.glb` and follows the same bake handoff.

#### Game Ready source capture

Send `game_ready: "auto"`, `"closed"`, or `"open"` with `pbr_bake: true`
on a TRELLIS.2 image request. Use `closed` for an expected closed surface and
`open` for an asset with intentional boundaries. `auto` sends open boundaries
for review.

The worker records geometry checks on the source, rebuilt, decimated, and
repaired meshes. It removes duplicate and degenerate faces, unifies winding,
and tries bounded hole repairs for closed assets before laying out UVs.
Game Ready defaults to a 2048-pixel atlas. Reprojection uses nearby,
similarly oriented source triangles and verifies sparse material support.
Remaining unsupported texels require review. The
`game_ready` result identifies the private R2 objects under
`clay/bake-inputs/<asset_id>/`:

- The original projection surface is stored as `high.glb`, or as
  `projection-source.glb` when `high.glb` is the smaller CPU bake mesh.
- `material-v1.npz` holds the original sparse voxel coordinates, PBR values,
  voxel size, grid bounds, and channel slices. Load it with
  `clay.material_source.MaterialSource.load()`.
- `quality-v1.json` records the stage metrics, findings, and disposition.

The material grid uses TRELLIS.2's native XYZ axes. For a position `(x, y, z)`
read from the projection surface, use `(x, -z, y)` in the voxel frame, then subtract the
lower grid bound and divide by voxel size. Jobs that reach the quality gate
retain these sources when flagged for review, and only a passed job returns
the CPU bake handoff. The gate checks topology and UV data. Engine-level
visual checks and performance budgets are a separate acceptance step.

### TRELLIS.2 cold starts

On NVIDIA A40, Clay selects the pinned FlexGEMM masked forward kernel
with one 64 × 128 × 32 tile and no split-K search. Other devices retain
upstream tuning. Local snapshot staging can run alongside CUDA and Python
initialization. Set `CLAY_TRELLIS2_FAST_COLD_START=0` before starting the
worker to disable both changes. This does not provision always-on workers.

Compare jobs with `model_cache_hit=false` on separate fresh processes,
using the same input, GPU, seed, output budget and residency setting.
Check `gpu_name`, `sparse_profile` and `model_process_boot_id` in metrics.
Use `model_prepare_wall_s` for the shared interval because `model_import_s`
and `model_stage_s` can overlap. RunPod delay time is separate from execution
time and can include the first image pull on a new host.
