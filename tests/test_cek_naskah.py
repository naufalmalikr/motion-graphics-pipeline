"""Unit test untuk scripts/cek_naskah.py (tanpa dependensi baru)."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import cek_naskah  # noqa: E402

RGB_NASKAH = (
    ROOT
    / "production"
    / "kenapa-layar-rgb-printer-cmy"
    / "01-riset"
    / "naskah.txt"
)
RGB_FAKTA = (
    ROOT
    / "production"
    / "kenapa-layar-rgb-printer-cmy"
    / "01-riset"
    / "fakta.md"
)


def check(laporan, cek_id):
    return next(c for c in laporan["checks"] if c["id"] == cek_id)


class TestCekNaskah(unittest.TestCase):
    def test_naskah_124_kata_bukan_fail(self):
        teks, prefix = cek_naskah.read_naskah(RGB_NASKAH)
        fakta = RGB_FAKTA.read_text(encoding="utf-8")
        laporan = cek_naskah.lint_text(teks, fakta=fakta, mode="normal")

        self.assertEqual(laporan["metrik"]["kata"], 124)
        self.assertFalse(prefix)
        self.assertIn(laporan["verdict"], ("PASS",))
        self.assertNotEqual(laporan["exit_code"], 1)
        self.assertNotEqual(check(laporan, "jumlah_kata")["status"], "fail")

    def test_naskah_lebih_150_kata_fail(self):
        teks = " ".join(["kata"] * 155)
        laporan = cek_naskah.lint_text(teks, mode="strict")

        self.assertEqual(laporan["metrik"]["kata"], 155)
        self.assertEqual(check(laporan, "jumlah_kata")["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertEqual(laporan["exit_code"], 1)

    def test_cta_dan_pembuka_fail_di_strict(self):
        teks = (
            "Hai guys, jangan lupa follow dan like video ini. "
            + " ".join(["kata"] * 120)
        )
        laporan = cek_naskah.lint_text(teks, mode="strict")

        self.assertEqual(check(laporan, "cta")["status"], "fail")
        self.assertEqual(check(laporan, "pembuka")["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")

    def test_cta_dan_pembuka_warn_di_mode_normal(self):
        teks = (
            "Hai guys, jangan lupa follow dan like video ini. "
            + " ".join(["kata"] * 120)
        )
        laporan = cek_naskah.lint_text(teks, mode="normal")

        self.assertEqual(check(laporan, "cta")["status"], "warn")
        self.assertEqual(check(laporan, "pembuka")["status"], "warn")

    def test_pemecahan_kalimat_tidak_memecah_singkatan(self):
        teks = (
            "Beli kertas, tinta, dll. lalu cetak. "
            "No. 5 ada di rak. Ini kalimat."
        )
        kalimat = cek_naskah.pecah_kalimat(teks)

        self.assertEqual(len(kalimat), 3)
        self.assertIn("dll.", kalimat[0])
        self.assertTrue(kalimat[1].startswith("No. 5"))
        self.assertEqual(kalimat[2], "Ini kalimat")

    def test_ekstraksi_angka_menemukan_1920_dan_60(self):
        angka = cek_naskah.ekstrak_angka("Layar 1.920 piksel dan 60 detik.")
        token = [n["teks"] for n in angka]

        self.assertIn("1.920", token)
        self.assertIn("60", token)
        self.assertTrue(
            cek_naskah._angka_ada_di_fakta("1.920", "1920 x 1080", "digit")
        )
        satuan_60 = next(n for n in angka if n["teks"] == "60")["satuan"]
        self.assertEqual(satuan_60, "detik")

    def test_angka_bersatuan_tanpa_sumber_fail_di_strict(self):
        teks = "Daya lampu ini 500 watt."
        laporan = cek_naskah.lint_text(teks, fakta="Tidak ada angka.", mode="strict")

        self.assertEqual(check(laporan, "angka")["status"], "fail")

    def test_prefix_s01_diabaikan_saat_hitung_kata(self):
        teks, prefix = cek_naskah.parse_naskah(
            "S01|Satu dua tiga.\nS02|Empat lima."
        )

        self.assertTrue(prefix)
        self.assertEqual(cek_naskah.kata_list(teks), ["Satu", "dua", "tiga", "Empat", "lima"])


if __name__ == "__main__":
    unittest.main()
