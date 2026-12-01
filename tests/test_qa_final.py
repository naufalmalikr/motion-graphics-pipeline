"""Unit tests for the verdict helper in `scripts/qa_final.py` (without running ffmpeg).

Run from the repo root:
    python3 -m unittest tests.test_qa_final -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import qa_final  # noqa: E402


def _check(status, fail=None, warn=None):
    return {
        "status": status,
        "detail": {},
        "_fail": list(fail or []),
        "_warn": list(warn or []),
    }


class ComputeVerdictTest(unittest.TestCase):
    def test_all_ok_pass(self):
        checks = {
            "format": _check("ok"),
            "loudness": _check("ok"),
            "contact_sheet": _check("ok"),
            "caption_crops": _check("ok"),
        }
        self.assertEqual(qa_final.compute_verdict(checks), "PASS")
        self.assertEqual(qa_final.skipped_checks(checks), [])

    def test_colour_sync_skipped_pass_partial(self):
        checks = {
            "format": _check("ok"),
            "loudness": _check("ok"),
            "sync": _check("skipped"),
            "colour": _check("skipped"),
        }
        self.assertEqual(qa_final.compute_verdict(checks), "PASS (partial)")
        self.assertEqual(qa_final.skipped_checks(checks), ["sync", "colour"])

    def test_warn_keeps_warn(self):
        checks = {
            "format": _check("ok"),
            "colour": _check("skipped"),
            "caption_crops": _check("warn", warn=["caption_crops: uji"]),
        }
        self.assertEqual(qa_final.compute_verdict(checks), "WARN")

    def test_fail_wins_over_skipped(self):
        checks = {
            "format": _check("ok"),
            "colour": _check("skipped"),
            "loudness": _check("fail", fail=["loudness: uji"]),
        }
        self.assertEqual(qa_final.compute_verdict(checks), "FAIL")

    def test_status_fail_without_message_keeps_fail(self):
        checks = {"format": {"status": "fail", "detail": {}}}
        self.assertEqual(qa_final.compute_verdict(checks), "FAIL")

    def test_status_warn_without_message_keeps_warn(self):
        checks = {"format": {"status": "warn", "detail": {}}}
        self.assertEqual(qa_final.compute_verdict(checks), "WARN")


class BoxCaptionTest(unittest.TestCase):
    """The caption detector must accept the house style and stay honest.

    Regression: the detector only knew the old boxed style, so every caption
    of an outline (coloured glyphs, no box) film read as "not detected"; and
    it only knew gold, so a bronze word read as "not detected" too.
    """

    def _band(self, fill):
        import numpy as np
        return np.full((320, 960, 3), fill, dtype=np.uint8)

    def test_blank_silver_has_no_caption(self):
        # Bright-silver plate #e9ebee: the new house background, no caption.
        self.assertIsNone(qa_final._box_caption(self._band((233, 235, 238))))

    def test_dark_background_is_not_a_caption(self):
        # A dark film band must not pass as a caption box: the whole band is
        # dark, so there is no island of text.
        self.assertIsNone(qa_final._box_caption(self._band(28)))

    def test_gold_spoken_word_is_detected(self):
        # A spoken word turns gold #e8b923.
        import numpy as np
        band = self._band(233)
        band[120:200, 300:660] = np.array([232, 185, 35], dtype=np.uint8)
        self.assertEqual(qa_final._box_caption(band), [300, 120, 660, 200])

    def test_bronze_unspoken_word_is_detected(self):
        # The unspoken base is bronze #a97142; R=169 must still count as ink.
        import numpy as np
        band = self._band(233)
        band[120:200, 300:660] = np.array([169, 113, 66], dtype=np.uint8)
        self.assertEqual(qa_final._box_caption(band), [300, 120, 660, 200])

    def test_boxed_caption_is_detected(self):
        import numpy as np
        band = self._band(233)
        band[100:250, 200:760] = np.array([18, 18, 20], dtype=np.uint8)
        self.assertEqual(qa_final._box_caption(band), [200, 100, 760, 250])


if __name__ == "__main__":
    unittest.main()
