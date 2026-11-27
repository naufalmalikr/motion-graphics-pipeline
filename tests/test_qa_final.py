"""Unit test helper verdict `scripts/qa_final.py` (tanpa menjalankan ffmpeg).

Jalankan dari root repo:
    python3 -m unittest tests.test_qa_final -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import qa_final  # noqa: E402


def _cek(status, fail=None, warn=None):
    return {
        "status": status,
        "detail": {},
        "_fail": list(fail or []),
        "_warn": list(warn or []),
    }


class HitungVerdictTest(unittest.TestCase):
    def test_semua_ok_pass(self):
        checks = {
            "format": _cek("ok"),
            "loudness": _cek("ok"),
            "contact_sheet": _cek("ok"),
            "caption_crops": _cek("ok"),
        }
        self.assertEqual(qa_final.hitung_verdict(checks), "PASS")
        self.assertEqual(qa_final.checks_skipped(checks), [])

    def test_colour_sync_skipped_pass_partial(self):
        checks = {
            "format": _cek("ok"),
            "loudness": _cek("ok"),
            "sync": _cek("skipped"),
            "colour": _cek("skipped"),
        }
        self.assertEqual(qa_final.hitung_verdict(checks), "PASS (partial)")
        self.assertEqual(qa_final.checks_skipped(checks), ["sync", "colour"])

    def test_warn_tetap_warn(self):
        checks = {
            "format": _cek("ok"),
            "colour": _cek("skipped"),
            "caption_crops": _cek("warn", warn=["caption_crops: uji"]),
        }
        self.assertEqual(qa_final.hitung_verdict(checks), "WARN")

    def test_fail_menang_atas_skipped(self):
        checks = {
            "format": _cek("ok"),
            "colour": _cek("skipped"),
            "loudness": _cek("fail", fail=["loudness: uji"]),
        }
        self.assertEqual(qa_final.hitung_verdict(checks), "FAIL")

    def test_status_fail_tanpa_pesan_tetap_fail(self):
        checks = {"format": {"status": "fail", "detail": {}}}
        self.assertEqual(qa_final.hitung_verdict(checks), "FAIL")

    def test_status_warn_tanpa_pesan_tetap_warn(self):
        checks = {"format": {"status": "warn", "detail": {}}}
        self.assertEqual(qa_final.hitung_verdict(checks), "WARN")


if __name__ == "__main__":
    unittest.main()
