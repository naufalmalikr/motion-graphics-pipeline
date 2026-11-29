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


if __name__ == "__main__":
    unittest.main()
