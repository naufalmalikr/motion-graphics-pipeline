"""Unit test untuk scripts/check_narration.py (tanpa dependensi baru)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import check_narration  # noqa: E402


def check(laporan, cek_id):
    return next(c for c in laporan["checks"] if c["id"] == cek_id)


class TestCekNaskah(unittest.TestCase):
    def test_narration_150_word_not_fail(self):
        teks = " ".join(["word"] * 150)
        laporan = check_narration.lint_text(teks, mode="normal")

        self.assertEqual(laporan["metrik"]["word"], 150)
        self.assertEqual(check(laporan, "word_count")["status"], "ok")
        self.assertEqual(laporan["exit_code"], 0)

    def test_narration_more_165_word_fail(self):
        teks = " ".join(["word"] * 180)
        laporan = check_narration.lint_text(teks, mode="strict")

        self.assertEqual(laporan["metrik"]["word"], 180)
        self.assertEqual(check(laporan, "word_count")["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertEqual(laporan["exit_code"], 1)

    def test_limit_word_new_150_until_158(self):
        for n in (150, 158):
            with self.subTest(n=n):
                laporan = check_narration.lint_text(
                    " ".join(["word"] * n), mode="normal"
                )
                self.assertEqual(
                    check(laporan, "word_count")["status"], "ok"
                )

        laporan = check_narration.lint_text(
            " ".join(["word"] * 159), mode="normal"
        )
        self.assertEqual(
            check(laporan, "word_count")["status"], "warn"
        )

    def test_cta_and_opening_fail_at_strict(self):
        teks = (
            "Hai guys, jangan lupa follow dan like video ini. "
            + " ".join(["word"] * 120)
        )
        laporan = check_narration.lint_text(teks, mode="strict")

        self.assertEqual(check(laporan, "cta")["status"], "fail")
        self.assertEqual(check(laporan, "pembuka")["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")

    def test_cta_and_opening_warn_at_mode_normal(self):
        teks = (
            "Hai guys, jangan lupa follow dan like video ini. "
            + " ".join(["word"] * 120)
        )
        laporan = check_narration.lint_text(teks, mode="normal")

        self.assertEqual(check(laporan, "cta")["status"], "warn")
        self.assertEqual(check(laporan, "pembuka")["status"], "warn")

    def test_pemecahan_sentence_tidak_memecah_singkatan(self):
        teks = (
            "Beli kertas, tinta, dll. lalu cetak. "
            "No. 5 ada di rak. Ini kalimat."
        )
        kalimat = check_narration.split_sentences(teks)

        self.assertEqual(len(kalimat), 3)
        self.assertIn("dll.", kalimat[0])
        self.assertTrue(kalimat[1].startswith("No. 5"))
        self.assertEqual(kalimat[2], "Ini kalimat")

    def test_ekstraksi_number_find_1920_and_60(self):
        number = check_narration.extract_numbers("Layar 1.920 piksel dan 60 detik.")
        token = [n["teks"] for n in number]

        self.assertIn("1.920", token)
        self.assertIn("60", token)
        self.assertTrue(
            check_narration._number_ada_at_facts("1.920", "1920 x 1080", "digit")
        )
        satuan_60 = next(n for n in number if n["teks"] == "60")["satuan"]
        self.assertEqual(satuan_60, "detik")

    def test_number_bersatuan_without_source_fail_at_strict(self):
        teks = "Daya lampu ini 500 watt."
        laporan = check_narration.lint_text(teks, fakta="Tidak ada angka.", mode="strict")

        self.assertEqual(check(laporan, "number")["status"], "fail")

    def test_prefix_s01_ignored_when_count_word(self):
        teks, prefix = check_narration.parse_narration(
            "S01|Satu dua tiga.\nS02|Empat lima."
        )

        self.assertTrue(prefix)
        self.assertEqual(check_narration.word_list(teks), ["Satu", "dua", "tiga", "Empat", "lima"])

    def test_cli_tail_read_from_job_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp) / "produksi"
            (produksi / "01-research").mkdir(parents=True)
            (produksi / "01-research" / "narration.txt").write_text(
                " ".join(["word"] * 150) + "\n", encoding="utf-8"
            )
            (produksi / "job.env").write_text(
                "TAIL=0.134\n", encoding="utf-8"
            )
            env = {
                kunci: nilai
                for kunci, nilai in os.environ.items()
                if kunci not in ("TAIL", "MGP_PRODUCTION")
            }
            hasil = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "check_narration.py"),
                    "--production",
                    str(produksi),
                    "--json",
                ],
                capture_output=True,
                text=True,
                cwd=str(ROOT),
                env=env,
            )

        self.assertEqual(hasil.returncode, 0, hasil.stderr)
        laporan = json.loads(hasil.stdout)
        self.assertEqual(laporan["metrik"]["tail_detik"], 0.134)

    def test_word_bilangan_without_unit_not_warning(self):
        laporan = check_narration.lint_text(
            "Satu piksel berisi tiga subpiksel.",
            fakta="Tidak ada angka di fakta ini.",
            mode="normal",
        )

        self.assertEqual(check(laporan, "number")["status"], "info")
        self.assertEqual(laporan["verdict"], "PASS")
        self.assertEqual(laporan["metrik"]["angka_penting_hilang"], 0)
        self.assertEqual(laporan["angka_penting_hilang"], [])

    def test_number_500_watt_without_source_fail_at_strict(self):
        laporan = check_narration.lint_text(
            "Daya lampu 500 watt.",
            fakta="Tidak ada angka.",
            mode="strict",
        )

        self.assertEqual(check(laporan, "number")["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertEqual(laporan["exit_code"], 1)

    def test_warning_only_mention_number_important(self):
        laporan = check_narration.lint_text(
            "Satu piksel, daya 500 watt.",
            fakta="Tidak ada angka.",
            mode="normal",
        )
        detail = check(laporan, "number")["detail"]

        self.assertEqual(check(laporan, "number")["status"], "warn")
        self.assertIn("500", detail)
        self.assertNotIn("Satu", detail)
        self.assertEqual(laporan["metrik"]["angka_penting_hilang"], 1)


if __name__ == "__main__":
    unittest.main()
