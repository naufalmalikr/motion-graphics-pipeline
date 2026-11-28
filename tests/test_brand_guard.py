"""Unit test untuk larangan kata brand (tanpa Blender)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import brand_guard  # noqa: E402
import cek_brand  # noqa: E402
import cek_naskah  # noqa: E402


class TestBrandGuard(unittest.TestCase):
    def test_menemukan_kata_dan_turunannya(self):
        for teks in ("BEDAH WARNA", "dibedah", "membedah", "bedahwarna"):
            with self.subTest(teks=teks):
                self.assertTrue(brand_guard.temukan(teks))

    def test_kata_netral_tidak_tertangkap(self):
        self.assertEqual(
            brand_guard.temukan("dibongkar, dibuka, dijelaskan"), []
        )

    def test_pastikan_bersih_melempar_valueerror(self):
        with self.assertRaises(ValueError):
            brand_guard.pastikan_bersih("BEDAH DAPUR", "topbar")


class TestCekBrandProduksi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "01-riset").mkdir()
        (self.root / "02-blender").mkdir()
        (self.root / "05-overlay").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def tulis(self, path: str, teks: str):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(teks, encoding="utf-8")

    def test_temuan_di_caption(self):
        self.tulis("01-riset/caption.txt", "Mau dibedah apa lagi? #bedahwarna")
        temuan = cek_brand.periksa(self.root)
        self.assertTrue(temuan)
        self.assertTrue(any("caption.txt" in t["path"] for t in temuan))

    def test_laporan_historis_tidak_dipindai(self):
        self.tulis("01-riset/naskah.txt", "Naskah bersih tanpa kata terlarang.")
        self.tulis("laporan.md", "Laporan lama: badge BEDAH DAPUR.")
        self.assertEqual(cek_brand.periksa(self.root), [])

    def test_caption_final_ikut_dipindai(self):
        self.tulis("01-riset/naskah.txt", "Naskah bersih.")
        caption = self.root / "06-output" / "caption.txt"
        caption.parent.mkdir()
        caption.write_text("Caption final bedah.", encoding="utf-8")
        temuan = cek_brand.periksa(self.root, caption)
        self.assertTrue(any("caption.txt" in t["path"] for t in temuan))


class TestCekNaskahBrand(unittest.TestCase):
    def test_lint_naskah_menolak_bedah(self):
        laporan = cek_naskah.lint_text(
            "Layar ini dibedah dari dekat. " + " ".join(["kata"] * 118),
            mode="strict",
        )
        check = next(c for c in laporan["checks"] if c["id"] == "brand")
        self.assertEqual(check["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")

    def test_legacy_brand_hanya_info(self):
        laporan = cek_naskah.lint_text(
            "Layar ini dibedah dari dekat. " + " ".join(["kata"] * 118),
            mode="legacy",
        )
        check = next(c for c in laporan["checks"] if c["id"] == "brand")
        self.assertEqual(check["status"], "info")

    def test_caption_baru_diperiksa_saat_brand_guard_aktif(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "01-riset").mkdir()
            (root / "01-riset" / "naskah.txt").write_text(
                "Naskah bersih. " + " ".join(["kata"] * 118),
                encoding="utf-8",
            )
            (root / "01-riset" / "caption.txt").write_text(
                "Mau dibedah apa lagi?", encoding="utf-8"
            )
            (root / "job.env").write_text("BRAND_GUARD=1\n", encoding="utf-8")
            laporan = cek_naskah.analyze(root)
            check = next(
                c for c in laporan["checks"] if c["id"] == "brand_caption"
            )
            self.assertEqual(check["status"], "fail")
            self.assertEqual(laporan["exit_code"], 1)


if __name__ == "__main__":
    unittest.main()
