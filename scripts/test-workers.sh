#!/bin/sh
# Run the repository's model tests without submitting jobs or fetching model weights.
set -eu
cd "$(dirname "$0")/.."
python -m unittest discover -s tests
python -m unittest discover -s hunyuan-video-worker

# Match the shared CPU image's filenames. Keep the real Clay tree beside /app.
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
mkdir "$stage/app"
ln -s "$PWD/clay-worker" "$stage/clay-worker"
cp stable-audio-worker/handler.py "$stage/app/gpu_handler.py"
cp stable-audio-sfx-cpu/sfx.py stable-audio-sfx-cpu/test_sfx.py "$stage/app/"
cp stable-audio-cpu-benchmark/handler.py stable-audio-cpu-benchmark/test_*.py "$stage/app/"
(cd "$stage/app" && python -m unittest test_sfx test_unified test_shared)
(cd clay-worker && PYTHONPATH=src python -m pytest -q "$@")
