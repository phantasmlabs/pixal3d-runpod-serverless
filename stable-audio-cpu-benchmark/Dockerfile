FROM debian:bookworm-slim AS blender
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl xz-utils \
    && curl --retry 3 -fSL https://download.blender.org/release/Blender4.5/blender-4.5.16-linux-x64.tar.xz -o /tmp/blender.tar.xz \
    && echo '23432b064977908beb1ab4b7f32f024e7331105c875c187dce002aff84b10c11  /tmp/blender.tar.xz' | sha256sum -c - \
    && mkdir -p /opt/blender && tar -xJf /tmp/blender.tar.xz -C /opt/blender --strip-components=1

# Reuse the tested TFLite runtime. Dockerfile.runtime documents its upstream build.
FROM ghcr.io/phantasmlabs/stable-audio-3-runpod@sha256:cbb6fb557730c36128b1ae1869141f08f994d946c1d562b4d657e8ac5349e335
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libgomp1 libice6 libsm6 libx11-6 libx11-xcb1 libxcursor1 libxext6 libxfixes3 libxi6 \
    libxinerama1 libxkbcommon0 libxrandr2 libxrender1 libxxf86vm1 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir --target /opt/baker-libs pillow==13.0.0 httpx==0.28.1
COPY --from=blender /opt/blender /opt/blender
RUN /opt/blender/blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python-expr 'import numpy'
COPY stable-audio-worker/handler.py gpu_handler.py
COPY stable-audio-sfx-cpu/sfx.py stable-audio-sfx-cpu/test_sfx.py ./
COPY stable-audio-cpu-benchmark/baker ./baker
COPY stable-audio-cpu-benchmark/handler.py stable-audio-cpu-benchmark/test_unified.py stable-audio-cpu-benchmark/test_shared.py ./
RUN python -m unittest test_sfx test_unified test_shared
CMD ["python", "-u", "/app/handler.py"]
