"""Finite-domain regression properties. No model downloads or GPU imports."""
import base64
import hashlib
import io
import json
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import handler
from scripts.generation_options import SAMPLERS, generation_options
from scripts.global_models import _stream_file
from scripts.mesh_stats import glb_stats
from scripts.worker_diagnostics import _memory_cgroup, _sample


class WorkerProperties(unittest.TestCase):
    def test_delivery_partition(self):
        limits = (handler.MAX_RIG_INLINE_GLB_BYTES, handler.MAX_INLINE_GLB_BYTES)
        sizes = [limit + delta for limit in limits for delta in (-1, 0, 1)]
        for size, mode, bucket in product(sizes, ("base64", "url", "auto"), (None, "bucket")):
            if mode == "url" and not bucket:
                continue  # rejected before inference by handler
            path = Mock()
            path.read_bytes.return_value = b"glTF"
            with patch.object(handler, "_upload_glb", return_value=("key", "url")) as upload:
                result = handler._deliver_asset(path, {"size_bytes": size, "timing": {}}, mode, bucket)
            if mode == "url" or (mode == "auto" and bucket and size > limits[0]):
                self.assertEqual((result["r2_key"], result["glb_url"]), ("key", "url"))
                path.read_bytes.assert_not_called()
            else:
                upload.assert_not_called()
                if size > limits[1]:
                    self.assertIn("error", result)
                else:
                    self.assertEqual(base64.b64decode(result["glb_base64"]), b"glTF")

    def test_generation_domains(self):
        for field, low, high in (("num_samples", 1, 4), ("max_num_tokens", 1, 65536),
                                 ("target_triangles", 1000, 1_000_000)):
            for invalid in (True, False, low - 1, high + 1, float(low), None, str(high)):
                with self.assertRaises(ValueError):
                    generation_options({field: invalid})
            for valid in (low, high):
                generation_options({field: valid})
        points = (-1, 0, 0.5, 1, 2, float("nan"))
        for sampler, a, b in product(SAMPLERS, points, points):
            inputs = {sampler: {"guidance_interval": [a, b]}}
            if 0 <= a <= b <= 1:
                self.assertEqual(generation_options(inputs).pipeline[sampler]["guidance_interval"], (a, b))
            else:
                with self.assertRaises(ValueError):
                    generation_options(inputs)

    def test_download_publication_is_all_or_nothing(self):
        data = b"weights"
        checksum = hashlib.sha256(data).hexdigest()
        response = Mock(ok=True, headers={})
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        sdk = SimpleNamespace(get=Mock(return_value=response), RequestException=OSError)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, requests=sdk), redirect_stdout(io.StringIO()):
            path = Path(tmp) / "model"
            for split, prior, fault in product(range(len(data) + 1), (None, b"old"), ("size", "digest", "io", None)):
                path.unlink(missing_ok=True)
                if prior:
                    path.write_bytes(prior)

                def chunks(chunk_size):
                    yield data[:split]
                    self.assertEqual(path.read_bytes() if path.exists() else None, prior)
                    yield data[split:]
                    if fault == "io":
                        raise OSError("stream interrupted")

                response.iter_content.side_effect = chunks
                kwargs = dict(size=len(data) + (fault == "size"), sha256="bad" if fault == "digest" else checksum)
                if fault:
                    with self.assertRaises(RuntimeError):
                        _stream_file("mock", path, **kwargs)
                    self.assertEqual(path.read_bytes() if path.exists() else None, prior)
                else:
                    self.assertEqual(_stream_file("mock", path, **kwargs), len(data))
                    self.assertEqual(path.read_bytes(), data)
                self.assertFalse(list(Path(tmp).glob(".download-*")))

    def test_glb_counts_and_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.glb"
            for index, count in product((-1, 1, 2, True, 1.0), (-3, 0, 1, 3, 6, 3.0, True)):
                doc = {
                    "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": index}]}],
                    "accessors": [{"count": 3}, {"count": count}],
                    "textures": [{}],
                    "materials": [{"pbrMetallicRoughness": {"baseColorTexture": {"index": 0}}}],
                }
                payload = json.dumps(doc).encode()
                payload += b" " * (-len(payload) % 4)
                path.write_bytes(struct.pack("<4sIII4s", b"glTF", 2, len(payload)+20, len(payload), b"JSON") + payload)
                if type(index) is int and index == 1 and type(count) is int and count in (3, 6):
                    self.assertEqual(glb_stats(path)["triangle_count"], count // 3)
                else:
                    with self.assertRaises(ValueError):
                        glb_stats(path)

    def test_partial_linux_counters_do_not_hide_valid_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "self").mkdir()
            (root / "42").mkdir()
            (root / "memory.current").write_text("123")
            for bad in ("", "broken", "²", "1" * 5000):
                (root / "self/cgroup").write_text(f"{bad}\n0::/\n")
                (root / "42/status").write_text(f"VmRSS: {bad}\nVmHWM: 42 kB\n")
                (root / "memory.events").write_text(f"oom {bad}\noom_kill 1\n")
                group = _memory_cgroup(root, root)
                self.assertEqual(_sample(42, group, root), {
                    "cgroup_version": 2, "current_bytes": 123, "oom_kill": 1, "rss_peak_kib": 42,
                })
