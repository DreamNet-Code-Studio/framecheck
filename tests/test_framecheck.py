"""framecheck test suite (stdlib unittest — no extra test deps).

Run:  python3 -m unittest discover -s tests -v
"""
import os
import shutil
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "src")
)

from framecheck import motion, report, signature, stats  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(HERE, "..", "samples")
SIG_FILE = os.path.join(
    HERE, "..", "signatures", "example-figure-icon.json"
)


def flat_image(w=200, h=400, rgb=(250, 246, 239)):
    arr = np.zeros((h, w, 3), dtype=np.int32)
    arr[:, :] = rgb
    return arr


def noisy_image(w=200, h=400, seed=7):
    rng = np.random.default_rng(seed)
    return rng.integers(0, 256, size=(h, w, 3)).astype(np.int32)


class TestStats(unittest.TestCase):
    def test_flat_image_stats(self):
        s = stats.frame_stats(flat_image())
        self.assertEqual(s["distinct_colors"], 1)
        self.assertAlmostEqual(s["dominant_color_share"], 1.0, places=3)
        self.assertAlmostEqual(s["flat_fraction"], 1.0, places=3)
        self.assertAlmostEqual(s["edge_density"], 0.0, places=3)

    def test_noisy_image_stats(self):
        s = stats.frame_stats(noisy_image())
        self.assertGreater(s["distinct_colors"], 1000)
        self.assertLess(s["dominant_color_share"], 0.05)
        self.assertLess(s["flat_fraction"], 0.05)
        self.assertGreater(s["edge_density"], 0.5)


class TestSignature(unittest.TestCase):
    def _spec(self):
        return {
            "name": "test-icon",
            "reference_size": [200, 400],
            "region": {"x": [0.4, 0.6], "y": [0.74, 0.92]},
            "colors": [
                {"name": "teal", "hex": "#0F766E", "tolerance": 10,
                 "expected_count": 500, "count_tolerance": 0.35},
            ],
        }

    def test_match_when_icon_present(self):
        arr = flat_image()
        # paint a teal block inside the signature region:
        # region is x 80-120, y 296-368 -> paint 25x20 = 500 px
        arr[296:316, 80:105] = (0x0F, 0x76, 0x6E)
        sig = signature.Signature(self._spec())
        res = sig.match(arr)
        self.assertTrue(res["matched"], res)
        self.assertEqual(res["observed_counts"]["teal"], 500)

    def test_no_match_without_icon(self):
        sig = signature.Signature(self._spec())
        res = sig.match(flat_image())
        self.assertFalse(res["matched"])

    def test_no_match_on_noise(self):
        sig = signature.Signature(self._spec())
        res = sig.match(noisy_image())
        self.assertFalse(res["matched"])


class TestMotion(unittest.TestCase):
    def test_identical_frames_are_static(self):
        a = noisy_image()
        m = motion.assess_motion(a, a.copy())
        self.assertEqual(m["changed_fraction"], 0.0)
        self.assertTrue(m["static"])

    def test_moved_block_is_motion(self):
        a = flat_image(rgb=(10, 10, 10))
        b = a.copy()
        a[100:160, 50:110] = (240, 240, 240)
        b[100:160, 90:150] = (240, 240, 240)
        m = motion.assess_motion(a, b)
        self.assertGreater(m["changed_fraction"], 0.01)
        self.assertFalse(m["static"])

    def test_size_mismatch_raises(self):
        with self.assertRaises(ValueError):
            motion.motion_fraction(flat_image(100, 100), flat_image())


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class TestRealSamples(unittest.TestCase):
    """The bundled samples are real frames from a production incident:
    a flat text-card render that slipped through, and a real scene."""

    @classmethod
    def setUpClass(cls):
        cls.signatures = signature.Signature.from_file(SIG_FILE)

    def test_text_card_frame_matches_signature(self):
        arr = stats.load_frame(os.path.join(SAMPLES, "text-card-t7.jpg"))
        results = signature.match_signatures(arr, self.signatures)
        self.assertTrue(any(r["matched"] for r in results), results)

    def test_scene_frame_does_not_match(self):
        arr = stats.load_frame(os.path.join(SAMPLES, "scene-t7.jpg"))
        results = signature.match_signatures(arr, self.signatures)
        self.assertFalse(any(r["matched"] for r in results), results)

    def test_video_checks(self):
        card = report.check_video(
            os.path.join(SAMPLES, "text-card.mp4"), self.signatures)
        self.assertIn("suspect-flat-template", card["flags"])
        scene = report.check_video(
            os.path.join(SAMPLES, "scene.mp4"), self.signatures)
        self.assertNotIn("suspect-flat-template", scene["flags"])
        self.assertIn("motion", scene)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class TestExtract(unittest.TestCase):
    def test_extract_from_generated_video(self):
        import tempfile

        from framecheck import extract

        with tempfile.TemporaryDirectory() as tmp:
            video = os.path.join(tmp, "testsrc.mp4")
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                 "testsrc=duration=3:size=320x240:rate=10", video],
                check=True, timeout=60,
            )
            outs = extract.extract_frames(video, tmp, times=(1,))
            self.assertIsNotNone(outs[1])
            self.assertTrue(os.path.exists(outs[1]))


if __name__ == "__main__":
    unittest.main()
