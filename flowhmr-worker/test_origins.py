import os
import unittest
from unittest.mock import patch

from handler import supabase_video_url


class VideoOriginTest(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_shared_worker(self):
        path = ("/storage/v1/object/sign/asset-shed-flowhmr-inputs/flowhmr/input/"
                + "a" * 64 + "/" + "1" * 36 + "/" + "b" * 64 + ".mp4?token=fixture")
        internal = "https://internal.example.test"
        public = "https://public.example.test"
        with self.assertRaises(ValueError):
            supabase_video_url(internal + path)
        os.environ["SUPABASE_PUBLIC_URL"] = internal
        self.assertEqual(supabase_video_url(internal + path), internal + path)
        os.environ["FLOWHMR_SUPABASE_ORIGINS"] = f"{internal}/, {public}"
        for origin in (internal, public):
            self.assertEqual(supabase_video_url(origin + path), origin + path)
        for origin in (internal + ".other.test", internal + ":8443", "http://public.example.test",
                       "https://user@public.example.test"):
            with self.assertRaises(ValueError):
                supabase_video_url(origin + path)
