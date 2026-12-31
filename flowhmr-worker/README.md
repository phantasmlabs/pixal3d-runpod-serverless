# FlowHMR on Runpod Serverless

The queue worker reconstructs one person from a video in the existing private Cloudflare R2 bucket. It saves 30 FPS SMPL-H motion as NPZ and, by default, a binary FBX with 52 animated joints and no mesh. Source videos use `flowhmr/input/`. Output keys use `flowhmr/<job hash>.{npz,fbx}`, with one-hour signed download links. Object retention follows the bucket lifecycle.

## Deploy

Use GitHub source with Dockerfile path `/flowhmr-worker/Dockerfile` and build context `flowhmr-worker`. Select **Queue** and previous-generation GPUs. Use **RTX 4000 Ada (16 GB Flex)** with the previous-generation **24 GB Flex** tier (RTX 3090, L4 and RTX A5000) as a capacity fallback. Keep the latest-generation GPU options unchecked, including the separate 24 GB Blackwell MIG tier, because the image uses PyTorch 2.5.1 with CUDA 11.8. Use one GPU per worker, zero active workers, a maximum of one worker, a five-second idle timeout, FlashBoot, and a 900-second execution timeout. Start with 40 GB of container disk and no network volume. Restricted weights are provisioned separately. [Runpod pricing](https://docs.runpod.io/serverless/pricing) · [Runpod CUDA compatibility](https://www.runpod.io/articles/guides/pytorch-2-4-cuda-12-4)

| Environment variable | Value |
| --- | --- |
| `FLOWHMR_OUTPUT_BUCKET` | Existing private R2 bucket |
| `FLOWHMR_OUTPUT_ENDPOINT_URL` | Existing Cloudflare R2 S3 API endpoint |
| `AWS_DEFAULT_REGION` | `auto` |
| `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` | Existing R2 secret references with object read/write permissions |
| `FLOWHMR_SMPLH_R2_KEY` | Key in that bucket for the authorized MANO/AMASS `smplh_amass_neutral` `model.npz` |
| `HF_TOKEN` | Runpod secret reference for a Hugging Face token with approved access to `facebook/sam-3d-body-dinov3` |
| `FLOWHMR_SAM_COMPILE` | Optional `1` to compile the SAM backbone. Start with eager mode for cold-start benchmarks. |
| `FLOWHMR_SAM_CHUNK_SIZE` | Optional default SAM batch size, initially `16` |

If available as a cached model, select `facebook/sam-3d-body-dinov3` and use the authorized Hugging Face secret in Runpod's cache configuration. The worker checks the mounted cache for the exact pinned revision and downloads missing files with the endpoint token. The public FlowHMR, YOLO and Pi4 checkpoints are also pinned. Pi4 downloads on its first use. [Runpod model caching](https://docs.runpod.io/serverless/endpoints/model-caching)

FlowHMR pretrained weights are limited to eligible non-commercial uses. SAM and SMPL-H require access under their respective terms. [FlowHMR model license](https://huggingface.co/fafsaf1/flowhmr-0.46B) · [SAM 3D Body](https://huggingface.co/facebook/sam-3d-body-dinov3) · [SMPL-H](https://mano.is.tue.mpg.de/)

## Run a job

Upload a supported MP4, MOV, AVI or WebM to `flowhmr/input/` in R2. Use a clip of 10 frames to 30 seconds, up to 1080p in either orientation and up to 128 MiB.

```sh
curl -fsS "https://api.runpod.ai/v2/$RUNPOD_ENDPOINT_ID/run" \
  -H "Authorization: Bearer $RUNPOD_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"input":{"video_key":"flowhmr/input/example.mp4","camera":"static","seed":0}}'
```

Poll `/v2/$RUNPOD_ENDPOINT_ID/status/$JOB_ID` and read the `output.npz_url` and `output.fbx_url` fields. A job can return an `output.error` if the input or model setup is invalid.

| Input | Behavior |
| --- | --- |
| `video_key` | Required private R2 key under `flowhmr/input/` |
| `camera` | `pi4` by default, `static` for fixed shots, or `simplevo` for CPU-based rotation estimation without camera translation |
| `camera_interval` | Optional Pi4 stride in frames, 1–30. The default is at least 8 and samples roughly 48 frames at most on longer clips. |
| `seed` | Unsigned 32-bit integer. Defaults to 0. |
| `sam_chunk_size` | 4, 8, 16, or 32. The worker halves the batch and retries if SAM runs out of GPU memory. |
| `export_fbx` | Defaults to true. Set false to request only NPZ. |

## Measure cost per clip

The worker reuses loaded models, batches body and hand feature inference, keeps one-shot SAM features in memory, and uses query-batched attention for longer clips. The FBX export creates the skeleton directly. It reports `gpu`, `peak_vram_mib`, `load_ms`, `inference_ms`, `stage_ms`, `export_ms`, `download_ms`, and `delivery_ms`.

Benchmark the same static and moving clips and seed on each GPU, including a scale-to-zero run and repeated warm runs. Compare successful-job billed seconds at each GPU rate, along with delay, peak VRAM and tracking fidelity. The 16 GB Flex tier at $0.58/hour is cheaper than $0.75/hour only when its billable time is less than 1.29 times the 24 GB tier and it finishes both clips reliably. Upstream's A100 timings establish which stages to profile. [Upstream performance report](https://github.com/flowhmr/flowhmr/blob/main/docs/performance.md)
