# Stable Audio 3 Small-Music and Small-SFX CPU API

Use the RunPod API key with `POST /v2/{endpoint_id}/run` to submit a generation
job and `GET /v2/{endpoint_id}/status/{job_id}` to check its result. Completed
generation jobs return a signed WAV URL in `output.audio_url`.

Both models use the same queue and storage credentials. Each worker downloads
both sets of weights, then runs one job at a time. The existing music CPU
endpoint can be upgraded in place. Build from the repository root using
`docker build -f stable-audio-cpu-benchmark/Dockerfile .`.

## Generate a sound effect

Send `{"input":{"model":"small-sfx","prompt":"Short wooden click","seconds":2,"seed":42}}`.
The default is 4 seconds. SFX accepts text only. Verify `output.model` before
using the result. See [SFX](../stable-audio-sfx-cpu/README.md) for the CLI.

## Generate music from text

Use `model: "small-music"` or omit it for compatibility with existing clients.
Music is the only model that accepts reference uploads, variations and inpainting.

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
