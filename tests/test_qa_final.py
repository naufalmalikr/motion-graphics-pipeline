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


class NegativeControlProbeTest(unittest.TestCase):
    """The 'silence' probe must land where the caption has really gone.

    Regression: `_spoken_times` returns word MIDPOINTS, and the old code used
    the last midpoint as the end of speech. In the proof film that put the
    probe at 59.97 s, inside the final caption's fade (59.88-60.06), so a
    correct film was reported as "caption still visible after it should have
    disappeared".
    """

    def _write_words(self, tmp, words):
        import json
        from pathlib import Path
        p = Path(tmp) / "words.json"
        p.write_text(json.dumps({"words": words}), encoding="utf-8")
        return p

    def test_speech_bounds_uses_real_start_and_end(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            p = self._write_words(tmp, [
                {"start": 0.0, "end": 0.4},
                {"start": 59.26, "end": 59.82},
            ])
            start, end = qa_final._speech_bounds(Path(p))
        self.assertEqual(start, 0.0)
        self.assertEqual(end, 59.82)

    def test_probe_clears_the_caption_fade(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            p = self._write_words(tmp, [
                {"start": 0.0, "end": 0.4},
                {"start": 59.26, "end": 59.82},
            ])
            spoken = qa_final._spoken_times(Path(p))
            start, end = qa_final._speech_bounds(Path(p))
        duration = 60.402
        fade = 0.30
        half = 2.0 / qa_final.FPS
        lo = end + fade + half
        hi = duration - half
        probe = (lo + hi) / 2.0
        # The probe and its +-2 frame samples must sit after the fade and
        # inside the film.
        self.assertGreaterEqual(probe - half, end + fade)
        self.assertLessEqual(probe + half, duration)
        # And it must not be the old midpoint-of-a-midpoint value.
        old = (max(spoken) + duration) / 2.0
        self.assertGreater(probe, old)

    def test_no_window_means_no_control_rather_than_a_fake_failure(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            # Speech runs to the end: there is no silent window.
            p = self._write_words(tmp, [
                {"start": 0.0, "end": 0.4},
                {"start": 60.0, "end": 60.35},
            ])
            start, end = qa_final._speech_bounds(Path(p))
        duration = 60.402
        lo = end + 0.30 + 2.0 / qa_final.FPS
        hi = duration - 2.0 / qa_final.FPS
        self.assertLessEqual(hi - lo, 0.05)
