"""Text-only Stable Audio 3 Small-SFX, using the pinned CPU runtime."""
import hashlib
import os
import subprocess
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache, partial
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from gpu_handler import parse_input

SCRIPTS = Path("/opt/stable-audio/optimized/tflite/scripts")
THREADS = 2


def storage_client():
    import boto3
    from botocore.config import Config

    if not os.environ.get("STABLE_AUDIO_OUTPUT_BUCKET"):
        raise ValueError("STABLE_AUDIO_OUTPUT_BUCKET is required for audio")
    return boto3.client("s3", endpoint_url=os.environ.get("STABLE_AUDIO_OUTPUT_ENDPOINT_URL"),
                        config=Config(signature_version="s3v4", request_checksum_calculation="when_required"))


@lru_cache(maxsize=2)
def prepare_weights(variant):
    """Prepare only the requested DiT. Both CPU models use the same decoder."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    from weights import SHARED, dec_rel, dit_rel, ensure_local

    begin = time.perf_counter()
    files = [SHARED[0][0], dit_rel(variant, "w8a8"), dec_rel("same-s", "w8a8")]
    with ThreadPoolExecutor(len(files)) as pool:
        list(pool.map(ensure_local, files))
    return round((time.perf_counter() - begin) * 1000)


def options(data, job_key):
    if not isinstance(data, dict) or data.get("model", "small-sfx") != "small-sfx":
        raise ValueError("Expected small-sfx input")
    if data.get("operation", "generate") != "generate" or data.keys() - {
        "model", "operation", "prompt", "seconds", "seed"
    }:
        raise ValueError("Only text-to-audio generation is supported")
    prompt, seconds, seed = parse_input({"seconds": 4, **data}, job_key)
    if "\x00" in prompt:
        raise ValueError("Invalid prompt")
    prompt.encode("utf-8")
    return prompt, seconds, seed


@lru_cache(maxsize=1)
def render(prompt, seconds, seed):
    with TemporaryDirectory() as directory:
        path = Path(directory) / "result.wav"
        subprocess.run([
            sys.executable, str(SCRIPTS / "sa3_tflite.py"), f"--prompt={prompt}",
            "--dit", "sm-sfx", "--decoder", "same-s", "--precision", "w8a8",
            "--seconds", str(seconds), "--seed", str(seed), "--threads", str(THREADS),
            "--out", str(path),
        ], check=True, timeout=300)
        audio = path.read_bytes()
    frames = seconds * 44100
    with wave.open(BytesIO(audio)) as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getnframes()) != (2, 2, 44100, frames):
            raise RuntimeError("Unexpected audio format or duration")
        if len(wav.readframes(frames)) != frames * 4:
            raise RuntimeError("Truncated audio")
    return audio


def handler(job, *, storage=None, setup_ms=0):
    job_key = hashlib.sha256(job["id"].encode()).hexdigest()
    try:
        args = options(job.get("input"), job_key)
    except ValueError as error:
        return {"error": str(error)}
    return generate(job_key, args, storage=storage, setup_ms=setup_ms)


def generate(job_key, args, *, storage, setup_ms):
    start = time.perf_counter()
    audio = render(*args)
    ready = time.perf_counter()
    obj = dict(Bucket=os.environ["STABLE_AUDIO_OUTPUT_BUCKET"], Key=f"stable-audio/small-sfx/{job_key}.wav")
    storage.put_object(**obj, Body=audio, ContentType="audio/wav")
    url = storage.generate_presigned_url("get_object", Params=obj, ExpiresIn=3600)
    return dict(audio_url=url, model="small-sfx", mode="text_to_audio", precision="w8a8",
                threads=THREADS, seconds=args[1], seed=args[2], sample_rate=44100,
                render_ms=round((ready - start) * 1000), weight_setup_ms=setup_ms,
                upload_ms=round((time.perf_counter() - ready) * 1000))


if __name__ == "__main__":
    from runpod.serverless import start

    start({"handler": partial(handler, storage=storage_client(), setup_ms=prepare_weights("sm-sfx"))})
