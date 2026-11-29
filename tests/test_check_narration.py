"""Unit test untuk scripts/cek_naskah.py (tanpa dependensi baru)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import cek_naskah  # noqa: E402


def check(laporan, cek_id):
    return next(c for c in laporan["checks"] if c["id"] == cek_id)


class TestCekNaskah(unittest.TestCase):
    def test_naskah_150_kata_bukan_fail(self):
        teks = " ".join(["kata"] * 150)
        laporan = cek_naskah.lint_text(teks, mode="normal")

        self.assertEqual(laporan["metrik"]["kata"], 150)
        self.assertEqual(check(laporan, "jumlah_kata")["status"], "ok")
        self.assertEqual(laporan["exit_code"], 0)

    def test_naskah_lebih_165_kata_fail(self):
        teks = " ".join(["kata"] * 180)
        laporan = cek_naskah.lint_text(teks, mode="strict")

        self.assertEqual(laporan["metrik"]["kata"], 180)
        self.assertEqual(check(laporan, "jumlah_kata")["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertEqual(laporan["exit_code"], 1)

    def test_batas_kata_baru_150_sampai_158(self):
        for n in (150, 158):
            with self.subTest(n=n):
                laporan = cek_naskah.lint_text(
                    " ".join(["kata"] * n), mode="normal"
                )
                self.assertEqual(
                    check(laporan, "jumlah_kata")["status"], "ok"
                )

        laporan = cek_naskah.lint_text(
            " ".join(["kata"] * 159), mode="normal"
        )
        self.assertEqual(
            check(laporan, "jumlah_kata")["status"], "warn"
        )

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

    def test_cli_tail_dibaca_dari_job_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp) / "produksi"
            (produksi / "01-research").mkdir(parents=True)
            (produksi / "01-research" / "narration.txt").write_text(
                " ".join(["kata"] * 150) + "\n", encoding="utf-8"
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
                    str(ROOT / "scripts" / "cek_naskah.py"),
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

    def test_kata_bilangan_tanpa_satuan_bukan_warning(self):
        laporan = cek_naskah.lint_text(
            "Satu piksel berisi tiga subpiksel.",
            fakta="Tidak ada angka di fakta ini.",
            mode="normal",
        )

        self.assertEqual(check(laporan, "angka")["status"], "info")
        self.assertEqual(laporan["verdict"], "PASS")
        self.assertEqual(laporan["metrik"]["angka_penting_hilang"], 0)
        self.assertEqual(laporan["angka_penting_hilang"], [])

    def test_angka_500_watt_tanpa_sumber_fail_di_strict(self):
        laporan = cek_naskah.lint_text(
            "Daya lampu 500 watt.",
            fakta="Tidak ada angka.",
            mode="strict",
        )

        self.assertEqual(check(laporan, "angka")["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertEqual(laporan["exit_code"], 1)

    def test_warning_hanya_menyebut_angka_penting(self):
        laporan = cek_naskah.lint_text(
            "Satu piksel, daya 500 watt.",
            fakta="Tidak ada angka.",
            mode="normal",
        )
        detail = check(laporan, "angka")["detail"]

        self.assertEqual(check(laporan, "angka")["status"], "warn")
        self.assertIn("500", detail)
        self.assertNotIn("Satu", detail)
        self.assertEqual(laporan["metrik"]["angka_penting_hilang"], 1)


if __name__ == "__main__":
    unittest.main()
