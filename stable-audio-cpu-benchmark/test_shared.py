import json
import os
import subprocess
import unittest
from unittest.mock import patch

import handler


def handoff():
    root = "https://" + "a" * 32 + ".r2.cloudflarestorage.com/test/clay/"
    asset = "1" * 32
    prefix = root + "bake-inputs/" + asset
    query = "?X-Amz-Signature=fixture"
    return dict(operation="pbr_bake", high_url=prefix + "/high.glb" + query,
                low_url=prefix + "/low.glb" + query, put_url=root + asset + ".glb" + query)


class SharedCpu(unittest.TestCase):
    def setUp(self):
        for name in ("storage_client", "prepare_weights"):
            guard = patch.object(handler, name, side_effect=AssertionError("Unexpected audio setup"))
            guard.start()
            self.addCleanup(guard.stop)
        self.worker = handler.CpuAudioWorker()

    def submit(self, data):
        return self.worker.handle({"id": "test", "input": data})

    @patch.dict(os.environ, {"AWS_SECRET_ACCESS_KEY": "audio-only-fixture", "HF_TOKEN": "hf-only-fixture"})
    @patch.object(handler.subprocess, "Popen")
    def test_bake_in_a_separate_process(self, popen):
        child = popen.return_value.__enter__.return_value
        child.returncode = 0
        child.communicate.return_value = (b'{"format":"glb","size_bytes":999}', None)
        data = handoff()
        self.assertEqual(self.submit(data), {"format": "glb", "size_bytes": 999})
        self.assertEqual(json.loads(child.communicate.call_args.args[0]), data)
        self.assertNotIn("Signature", str(popen.call_args))
        for key in ("AWS_SECRET_ACCESS_KEY", "HF_TOKEN"):
            self.assertNotIn(key, popen.call_args.kwargs["env"])
            self.assertNotIn(os.environ[key], str(popen.call_args))
        self.assertEqual(popen.call_args.args[0][-2:], [str(handler.CLAY_DIR / "rp_bake_handler.py"), "--stdio"])
        self.assertNotIn("storage", vars(self.worker))

    @patch.object(handler.subprocess, "Popen")
    def test_mixed_and_incomplete_inputs_do_not_start_a_job(self, popen):
        data = handoff()
        for bad in [dict(data, prompt="walk"), dict(data, model="small-sfx"),
                    dict(data, model="small-music"), dict(data, operation="generate"),
                    dict(data, low_url=None), dict(data, glb_url="private"), dict(data, shared=False),
                    {"operation": "pbr_bake"}]:
            self.assertIn("error", self.submit(bad))
        popen.assert_not_called()

    def test_bad_handoff_rejected_by_real_subprocess_without_network(self):
        data = handoff()
        data["low_url"] = data["low_url"].replace("1" * 32, "2" * 32)
        result = self.submit(data)
        self.assertIn("validate handoff", result["error"])
        self.assertNotIn("fixture", str(result))

    @patch.object(handler.os, "killpg")
    @patch.object(handler.subprocess, "Popen")
    def test_timeout_reaps_blender(self, popen, killpg):
        child = popen.return_value.__enter__.return_value
        child.communicate.side_effect = [subprocess.TimeoutExpired("baker", 680), (b"", None)]
        self.assertIn("timed out", self.submit(handoff())["error"])
        killpg.assert_called_once_with(child.pid, handler.signal.SIGKILL)
