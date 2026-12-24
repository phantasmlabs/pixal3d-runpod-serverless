# Stable Audio 3 Small-SFX 部署

本工作区维护 SFX CPU 推理、容器、镜像测试和服务端直调脚本。先读 [操作说明](stable-audio-sfx-cpu/README.md)。

- 在 `stable-audio-sfx-cpu/` 和 `.github/workflows/sfx-cpu.yml` 中维护部署。基础运行时的输入解析来自 `stable-audio-worker/handler.py`。
- 网站、MCP、报价、扣费和 Edge 属于 Asset-Shed。脚本不得导入其他仓库的文件。修改参数范围时同步检查业务协议和历史任务。
- 提交前检查当前分支和暂存清单。发布分支的工作流会构建并推送镜像。不要把凭据、生成的 WAV 或带签名的 URL 加入 Git。
