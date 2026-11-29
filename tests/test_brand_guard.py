"""Unit test untuk larangan kata brand (tanpa Blender)."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import brand_guard  # noqa: E402
import check_brand  # noqa: E402
import check_narration  # noqa: E402


class TestBrandGuard(unittest.TestCase):
    def test_find_word_and_turunannya(self):
        for teks in ("BEDAH WARNA", "dibedah", "membedah", "bedahwarna"):
            with self.subTest(teks=teks):
                self.assertTrue(brand_guard.temukan(teks))

    def test_word_netral_tidak_tertangkap(self):
        self.assertEqual(
            brand_guard.temukan("dibongkar, dibuka, dijelaskan"), []
        )

    def test_ensure_clean_melempar_valueerror(self):
        with self.assertRaises(ValueError):
            brand_guard.ensure_clean("BEDAH DAPUR", "label")


class TestCekBrandProduksi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "01-research").mkdir()
        (self.root / "02-blender").mkdir()
        (self.root / "05-overlay").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path: str, teks: str):
        p = self.root / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(teks, encoding="utf-8")

    def test_finding_at_caption(self):
        self.write("01-research/caption.txt", "Mau dibedah apa lagi? #bedahwarna")
        temuan = check_brand.check(self.root)
        self.assertTrue(temuan)
        self.assertTrue(any("caption.txt" in t["path"] for t in temuan))

    def test_report_historis_tidak_scanned(self):
        self.write("01-research/narration.txt", "Naskah bersih tanpa kata terlarang.")
        self.write("report.md", "Laporan historis: badge BEDAH DAPUR.")
        self.assertEqual(check_brand.check(self.root), [])

    def test_caption_final_ikut_scanned(self):
        self.write("01-research/narration.txt", "Naskah bersih.")
        caption = self.root / "06-output" / "caption.txt"
        caption.parent.mkdir()
        caption.write_text("Caption final bedah.", encoding="utf-8")
        temuan = check_brand.check(self.root, caption)
        self.assertTrue(any("caption.txt" in t["path"] for t in temuan))


class TestCekNaskahBrand(unittest.TestCase):
    def test_lint_narration_menolak_bedah(self):
        laporan = check_narration.lint_text(
            "Layar ini dibedah dari dekat. " + " ".join(["word"] * 118),
            mode="strict",
        )
        check_data = next(c for c in laporan["checks"] if c["id"] == "brand")
        self.assertEqual(check_data["status"], "fail")
        self.assertEqual(laporan["verdict"], "FAIL")

    def test_caption_new_diperiksa_when_brand_guard_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "01-research").mkdir()
            (root / "01-research" / "narration.txt").write_text(
                "Naskah bersih. " + " ".join(["word"] * 118),
                encoding="utf-8",
            )
            (root / "01-research" / "caption.txt").write_text(
                "Mau dibedah apa lagi?", encoding="utf-8"
            )
            (root / "job.env").write_text("BRAND_GUARD=1\n", encoding="utf-8")
            laporan = check_narration.analyze(root)
            check_data = next(
                c for c in laporan["checks"] if c["id"] == "brand_caption"
            )
            self.assertEqual(check_data["status"], "fail")
            self.assertEqual(laporan["exit_code"], 1)


if __name__ == "__main__":
    unittest.main()
