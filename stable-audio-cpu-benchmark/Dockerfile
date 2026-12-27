# Reuse the tested TFLite runtime. Dockerfile.runtime documents its upstream build.
FROM ghcr.io/phantasmlabs/stable-audio-3-runpod@sha256:cbb6fb557730c36128b1ae1869141f08f994d946c1d562b4d657e8ac5349e335
WORKDIR /app
COPY stable-audio-worker/handler.py gpu_handler.py
COPY stable-audio-sfx-cpu/sfx.py stable-audio-sfx-cpu/test_sfx.py ./
COPY stable-audio-cpu-benchmark/handler.py stable-audio-cpu-benchmark/test_unified.py ./
RUN python -m unittest test_sfx test_unified
CMD ["python", "-u", "/app/handler.py"]
