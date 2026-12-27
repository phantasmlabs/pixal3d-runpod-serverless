import os
import unittest
from unittest.mock import Mock, patch
import wave

import handler
import sfx


@patch.dict(os.environ, {"STABLE_AUDIO_OUTPUT_BUCKET": "test"})
class UnifiedAudio(unittest.TestCase):
    def setUp(self):
        self.worker = handler.CpuAudioWorker.__new__(handler.CpuAudioWorker)
        self.worker.bucket = "test"
        self.worker.storage = Mock()
        self.worker.storage.generate_presigned_url.return_value = "https://example.test/output"
        self.worker.weight_setup_ms = 99
        sfx.render.cache_clear()
        self.addCleanup(sfx.render.cache_clear)

    def dispatch(self, **data):
        return self.worker.handle({"id": "job", "input": data})

    def test_dispatch_and_storage(self):
        def generate(command, **kwargs):
            self.assertEqual(command[command.index("--dit") + 1], variant)
            self.assertEqual(command[command.index("--seconds") + 1], str(seconds))
            with wave.open(command[command.index("--out") + 1], "wb") as wav:
                wav.setparams((2, 2, 44100, 0, "NONE", ""))
                wav.writeframes(bytes(44100 * seconds * 4))

        with patch.object(handler.subprocess, "run", side_effect=generate) as run:
            for args, variant, model, seconds, prefix in [
                ({}, "sm-music", "small-music", 60, "cpu-benchmark"),
                ({"model": "small-sfx"}, "sm-sfx", "small-sfx", 4, "small-sfx"),
                ({"model": "small-music", "seconds": 2}, "sm-music", "small-music", 2, "cpu-benchmark"),
            ]:
                result = self.dispatch(prompt="tap", seed=42, **args)
                self.assertEqual((result["model"], result["seconds"], result["seed"]), (model, seconds, 42))
                self.assertEqual(result["weight_setup_ms"], 99)
                obj = self.worker.storage.put_object.call_args.kwargs
                self.assertTrue(obj["Key"].startswith(f"stable-audio/{prefix}/"))
                self.assertEqual(obj["Bucket"], "test")
            self.assertEqual(run.call_count, 3)

    def test_invalid_requests_never_render(self):
        with patch.object(handler.subprocess, "run") as run:
            for model in (None, "", "other", [], False):
                self.assertIn("error", self.dispatch(prompt="tap", model=model))
            for extra in ({"reference_id": "a"*64}, {"operation": "create_reference_upload"},
                          {"strength": 0.3}, {"inpaint_range": [0, 1]}):
                self.assertIn("error", self.dispatch(model="small-sfx", prompt="tap", **extra))
            run.assert_not_called()
            self.assertFalse(self.worker.storage.mock_calls)

    def test_music_upload_compatibility(self):
        result = self.dispatch(operation="create_reference_upload", content_type="audio/wav", size_bytes=123)
        self.assertEqual(result["upload_method"], "PUT")
        self.assertEqual(len(result["reference_id"]), 64)
        self.assertEqual(handler.reference_options({"reference_id": result["reference_id"]}, 6)[1], 0.65)
        edit = {"reference_id": result["reference_id"], "inpaint_range": [1, 2]}
        self.assertEqual(handler.reference_options(edit, 6)[2], [1, 2])
