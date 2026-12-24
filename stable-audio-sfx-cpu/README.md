# Stable Audio 3 Small-SFX API

RunPod Queue 端点为 `typrz9k4y9lhuy`。使用官方 [Small-SFX](https://huggingface.co/stabilityai/stable-audio-3-small-sfx) 的 [TFLite W8A8 版本](https://huggingface.co/stabilityai/stable-audio-3-optimized)，2 vCPU、4 GB、最多 1 个 Worker，常驻 0，空闲 5 秒。冷启动需要下载权重。仅接受文本生成，输出为 44.1 kHz、PCM16、双声道 WAV。

## 从服务端直接调用 RunPod

在仓库根目录使用 Node 24 或更高版本。将 RUNPOD_API_KEY 与 RUNPOD_SFX_ENDPOINT_ID 通过服务端环境注入。请为每次下载使用新文件名。

```sh
node scripts/generate-sfx.mjs "Crisp wooden button click" click.wav 2 42
```

客户端使用以下 HTTP 接口。只有发往 RunPod 的请求需要 Authorization，下载签名地址时不携带 API key。

```sh
base=https://api.runpod.ai/v2/typrz9k4y9lhuy
curl -fsS "$base/run" -H "Authorization: Bearer $RUNPOD_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"input":{"prompt":"Crisp wooden button click","seconds":2,"seed":42}}'
# 将返回的 id 赋给 JOB_ID，轮询至 COMPLETED、FAILED、CANCELLED 或 TIMED_OUT
curl -fsS "$base/status/$JOB_ID" -H "Authorization: Bearer $RUNPOD_API_KEY"
# 如有需要，取消尚未完成的任务
# curl -fsS -X POST "$base/cancel/$JOB_ID" -H "Authorization: Bearer $RUNPOD_API_KEY"
```

也可将 /run 改为 /runsync。超时返回任务 ID 时继续查询原任务。重新 POST /run 会创建新任务并产生新费用。完成后核对 output.model 为 small-sfx，再从 output.audio_url 下载，一小时内有效。prompt 去首尾空白后为 1–2000 个字符。seconds 为 1–120 的整数，默认 4。seed 为 0–4294967295 的整数，缺省从任务 ID 派生。可选 model 只允许 small-sfx，operation 只允许 generate。

## 发布与验证

发布分支为 `codex/stable-audio-sfx-cpu`。镜像工作流在容器内执行 `python -m unittest test_sfx`。直调脚本绕过业务计费，会产生 RunPod 费用。BGS、网站和 MCP 验收见 Asset-Shed 的 `docs/asset-shed-sfx.md`。
