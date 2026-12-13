"""Unit tests for the shared film-duration contract."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import duration_contract as dc  # noqa: E402


class TestDurationContract(unittest.TestCase):
    def test_normal_band(self):
        for duration in (58.0, 59.0, 60.0):
            with self.subTest(duration=duration):
                self.assertEqual(dc.band(duration), "ok")

    def test_below_normal_is_a_warning(self):
        for duration in (50.0, 57.9):
            with self.subTest(duration=duration):
                self.assertEqual(dc.band(duration), "warn")

    def test_warn_band(self):
        for duration in (60.1, 70.0, 75.0):
            with self.subTest(duration=duration):
                self.assertEqual(dc.band(duration), "warn")

    def test_long_band_needs_approval(self):
        for duration in (75.1, 80.0, 90.0):
            with self.subTest(duration=duration):
                self.assertEqual(dc.band(duration), "long")
                self.assertIn("human approval", dc.detail(duration))

    def test_over_90_is_a_fail(self):
        for duration in (90.1, 100.0):
            with self.subTest(duration=duration):
                self.assertEqual(dc.band(duration), "fail")

    def test_atempo_only_above_the_warn_ceiling(self):
        self.assertEqual(dc.ATEMPO_TRIGGER_DUR, 75.0)
        self.assertEqual(dc.ATEMPO_MAX, 1.10)
        self.assertEqual(dc.band(72.4), "warn")


if __name__ == "__main__":
    unittest.main()
