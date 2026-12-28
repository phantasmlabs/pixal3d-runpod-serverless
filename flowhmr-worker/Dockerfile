# Reuse this endpoint's working CUDA/FBX runtime while the INRIA package registry is unavailable.
# Dockerfile.base retains the complete source build.
FROM registry.runpod.net/phantomxm2021-pixal3d-runpod-serverless-codex-flowhmr-runpod-flowhmr-worker-dockerfile_1470276866_8594d6f8f2cd6b2747f3:3b3afa43e
WORKDIR /opt/flowhmr
COPY handler.py test_origins.py ./
RUN python -m unittest test_origins && python -c 'import fbx, runpod, handler'
CMD ["python", "-u", "handler.py"]
