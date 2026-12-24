import itertools
import unittest
from unittest.mock import patch

import sfx


class Properties(unittest.TestCase):
    def test_generation_contract(self):
        for seconds, seed in itertools.product(range(1, 121), (0, 42, 2**32 - 1)):
            data = dict(prompt=" click ", seconds=seconds, seed=seed)
            self.assertEqual(sfx.options(data, "ffffffff"), ("click", seconds, seed))
        for i in range(256):
            self.assertEqual(sfx.options(dict(prompt="tap"), f"{i:08x}"), ("tap", 4, i))

    def test_reject_before_render(self):
        invalid = dict(model=["small-music", None, []], operation=["create_reference_upload", None],
                       seconds=[False, True, -1, 0, 121, 3.5], seed=[True, -1, 2**32],
                       prompt=[" ", "x"*2001, "\x00", "\ud800"], reference_id=[None, "a"*64],
                       strength=[0.5], inpaint_range=[[1, 2]])
        with patch.object(sfx, "render") as render:
            for key, values in invalid.items():
                for value in values:
                    self.assertIn("error", sfx.handler({"id": "a", "input": {"prompt": "tap", key: value}}))
            render.assert_not_called()

    def test_cache_and_audio(self):
        def generate(command, **kwargs):
            self.assertEqual(command[command.index("--dit") + 1], "sm-sfx")
            with sfx.wave.open(command[-1], "wb") as wav:
                wav.setparams((2, 2, 44100, 0, "NONE", ""))
                wav.writeframes(bytes(44100 * 4))

        sfx.render.cache_clear()
        with patch.object(sfx.subprocess, "run", side_effect=generate) as run:
            for args in [("tap", 1, 1), ("tap", 1, 1), ("tap", 1, 2), ("pop", 1, 2)]:
                sfx.render(*args)
            self.assertEqual(run.call_count, 3)
            for length in range(2, 121):
                with self.assertRaises(RuntimeError):
                    sfx.render("pop", length, 2)
        sfx.render.cache_clear()
