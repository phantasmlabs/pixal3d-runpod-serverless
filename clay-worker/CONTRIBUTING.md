# Contributing to Clay

Make Clay changes in this repository alongside the [shared CPU worker](../stable-audio-cpu-benchmark).
The commands below run from `clay-worker/`.

## Setup

```bash
uv sync --extra postprocess --extra dev
```

## Workflow

- **Atomic commits.** One logical change per commit (ideally one function/method).
- Run the shared worker checks when changing the GPU handoff or baking code.
- Keep the **core headless and config-driven** (TOML + Pydantic). Don't bake in the managed cloud.

## Run checks locally

```bash
uv run ruff check src tests rp_bake_handler.py
uv run ../scripts/test-workers.sh
```

## Architecture

- `clay/config.py`, `clay/schemas.py` — config + data models.
- `clay/providers/` — pluggable model-provider registry (TRELLIS-2, Hunyuan3D, Hi3DGen).
- `clay/generator.py` — orchestrator → GPU backend over the HTTP contract.
- `clay/postprocess.py` — remesh/decimate, UV unwrap, PBR, export (the differentiator).
- `clay/pipeline.py`, `clay/cli.py` — end-to-end + CLI.
- `clay/gpu_backend/`, `clay/deploy/` — the swappable backend + parameterized deploys.
- `clay/tools/` — asset processing tools.

## License

By contributing, you agree your contributions are licensed under the MIT License.
