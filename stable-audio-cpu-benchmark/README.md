# 共享 CPU 队列 · Clay PBR 和 Stable Audio 3

在仓库根目录使用 `docker build --platform linux/amd64 -f stable-audio-cpu-benchmark/Dockerfile .` 构建。共享队列按请求类型分发，只有音频生成任务才会按需准备对应模型的权重。参考音频上传只使用对象存储。原有音频请求和返回字段保持不变。

## Clay PBR 烘焙（仅服务端）

GPU 返回 `output.pbr_bake` 后，服务端保存其中的 `glb_url`，只把同一资产的 `high_url`、`low_url`、`put_url` 和 `operation: "pbr_bake"` 放入 CPU 请求的 `input`。在顶层设置 `policy.executionTimeout` 为 720000 毫秒。服务端按原任务 ID 轮询，保留原低模以便重试，避免把签名地址写入日志。

[烘焙进程](../clay-worker/rp_bake_handler.py) 通过标准输入接收签名地址，不继承音频凭据。共享模式限制每个网格最多 50 万三角面，高模 48 MiB，低模和输出各 64 MiB，贴图内嵌且交付图集最大 2048 × 2048。进程超时为 680 秒。完成后返回 `format`、`size_bytes`、`bake_job_s` 和 `quality`，成品写到指定的 GLB 对象。

## Audio jobs

Use the RunPod API key with `POST /v2/{endpoint_id}/run` to submit a generation
job and `GET /v2/{endpoint_id}/status/{job_id}` to check its result. Completed
generation jobs return a signed WAV URL in `output.audio_url`.

## Generate from text

```json
{
  "input": {
    "prompt": "Quiet instrumental game menu music, celesta and soft strings",
    "seconds": 60,
    "seed": 173
  }
}
```

`seconds` is an integer from 1 to 120 and defaults to 60. Omit `seed` to get a
seed derived from the job ID.

## Upload a reference

Use `POST /v2/{endpoint_id}/runsync` for the short request that signs an upload.
Send the exact file size and either `audio/wav` or `audio/mpeg` (MP3).

```json
{
  "input": {
    "operation": "create_reference_upload",
    "content_type": "audio/wav",
    "size_bytes": 10584044
  }
}
```

Read `reference_id`, `upload_url`, and `upload_headers` from `output`. Within
10 minutes, PUT the original bytes to that URL with the returned headers.
The HTTP request must have the same content length as `size_bytes`.
The RunPod authorization header is only used on RunPod requests. For example,
to send a WAV after obtaining its upload URL:

```bash
curl --fail-with-body --upload-file reference.wav \
  -H 'Content-Type: audio/wav' -H 'If-None-Match: *' "$UPLOAD_URL"
```

The file size limit is 40 MiB. A successful upload cannot be overwritten using
the same URL. The file remains in private storage and can be reused by passing
its reference ID. The 10-minute limit is for the upload URL.

## Make a variation

After the upload succeeds, send a generation request with the returned ID:

```json
{
  "input": {
    "prompt": "Keep the mellow rhythm and change the arrangement to jazz piano",
    "seconds": 60,
    "reference_id": "<reference_id>",
    "strength": 0.65
  }
}
```

A lower `strength` makes less change. The range is 0.01 to 1, with a default
of 0.65. At 1 the model regenerates from noise. If the input is shorter than
the requested output, the model pads the reference with silence. A reference
close to the target duration gives the model context throughout the clip.

## Regenerate a section

Send `inpaint_range` with the start and end in seconds, and omit `strength`.
The reference must cover the requested output duration. Audio outside the edit
is used as context and is re-decoded by the model.

```json
{
  "input": {
    "prompt": "Add a soft drum fill that leads into the next phrase",
    "seconds": 60,
    "reference_id": "<reference_id>",
    "inpaint_range": [16, 24]
  }
}
```

## Small-SFX 使用同一端点

提交 `{"input":{"model":"small-sfx","prompt":"Short wooden button click","seconds":4}}` 生成音效，回包中的 `model` 为 `small-sfx`。配乐请求默认使用 `small-music`，沿用参考音频上传、变奏和区间重生成。音效仅接受文本生成，默认时长 4 秒。
