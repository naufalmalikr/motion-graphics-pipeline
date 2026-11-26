"""Unit test untuk `scripts/overlay_kit.py` dan build produksi (P2-7).

Jalankan dari akar repo (tanpa Blender):
    .venv/bin/python -m unittest tests.test_overlay_kit -v
"""

import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
RGB = ROOT / "production" / "kenapa-layar-rgb-printer-cmy"
BUILD_RGB = RGB / "05-overlay" / "build.py"
BUILD_TPL = ROOT / "template" / "05-overlay" / "build.py.example"

sys.path.insert(0, str(SCRIPTS))

import overlay_engine as oe  # noqa: E402
import overlay_kit as ok  # noqa: E402


def pohon(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


class TestSafeArea(unittest.TestCase):
    def test_batas_10_20_persen(self):
        area = ok.safe_area(1080, 1920)
        self.assertEqual((area.top, area.bottom), (192, 384))
        self.assertEqual(area.batas_bawah, 1536)
        self.assertIn("1080x1920", area.ringkas())

    def test_dalam_aman(self):
        area = ok.safe_area()
        self.assertTrue(area.dalam_aman(300, 200))
        self.assertFalse(area.dalam_aman(100, 200))     # masuk topbar
        self.assertFalse(area.dalam_aman(1400, 200))    # masuk caption
        self.assertTrue(area.dalam_aman(1336, 200))
        self.assertFalse(area.dalam_aman(1337, 200))


class TestFormatAngka(unittest.TestCase):
    def test_pemisah_ribuan_indonesia(self):
        self.assertEqual(ok.format_angka(6220800), "6.220.800")
        self.assertEqual(ok.format_angka(0), "0")
        self.assertEqual(ok.format_angka(1080), "1.080")
        self.assertEqual(ok.format_angka(6220800.4), "6.220.800")


class TestChipRow(unittest.TestCase):
    def test_html_chip_row(self):
        html = ok.chip_row("hook-chips", 1.5, 4.0, [
            {"id": "hook-r", "letter": "R", "name": "MERAH",
             "color": oe.HOT, "besar": True},
            {"id": "hook-g", "letter": "G", "name": "HIJAU",
             "color": oe.GREEN},
        ])
        self.assertIn('<div id="hook-chips" class="clip chips-row"', html)
        self.assertIn('data-start="1.50"', html)
        self.assertIn('data-duration="4.00" data-track-index="4"', html)
        self.assertEqual(html.count('class="chip-wrap"'), 2)
        self.assertIn('<div class="chip chip-lg"', html)
        self.assertIn('style="background:#128a4e;color:#ffffff"', html)
        self.assertNotIn("caption", html)

    def test_durasi_minimum(self):
        html = ok.chip_row("x", 0.0, 0.0, [])
        self.assertIn('data-duration="0.20"', html)


class TestTextCard(unittest.TestCase):
    def test_struktur_kicker_title_body(self):
        html = ok.text_card("card-x", 2.0, 5.0, "paper", 320, 600,
                            kicker="KICKER", title="Judul",
                            body='<div class="note">isi</div>')
        self.assertIn('class="clip card paper"', html)
        self.assertIn('style="top:320px;height:600px;"', html)
        self.assertIn('<div class="kicker">KICKER</div>', html)
        self.assertIn('<div class="title">Judul</div>', html)
        self.assertIn('<div class="note">isi</div>', html)

    def test_kicker_style_dan_tanpa_title(self):
        html = ok.text_card("card-y", 0.0, 1.0, "paper", 320, 600,
                            kicker="K", kicker_style="opacity:.5",
                            body="<div>x</div>")
        self.assertIn('<div class="kicker" style="opacity:.5">K</div>', html)
        self.assertNotIn('class="title"', html)


class TestStatCounter(unittest.TestCase):
    def test_html_counter(self):
        html = ok.stat_counter(
            "counter", 10.0, 5.0,
            kicker="HITUNGAN", formula="1920 × 1080 × 3",
            note="SUBPIKSEL", id_angka="counter-number",
        )
        self.assertIn('class="clip counter"', html)
        self.assertIn('data-start="10.00"', html)
        self.assertIn('data-duration="5.00" data-track-index="4"', html)
        self.assertIn('<div class="formula">1920 × 1080 × 3</div>', html)
        self.assertIn('<div class="number" id="counter-number">0</div>', html)

    def test_js_counter(self):
        js = ok.stat_counter_js("counter-number", 6220800, 10.5, 4.25)
        self.assertIn("const hitung = {v: 0};", js)
        self.assertIn("v: 6220800", js)
        self.assertIn("duration: 4.25", js)
        self.assertIn("toLocaleString(\"id-ID\")", js)
        self.assertIn("}}, 10.50);", js)


class TestTopbarTag(unittest.TestCase):
    def test_progress_bar_dan_tween(self):
        tl = oe.Timeline()
        html = ok.progress_bar(60.13, tl, "BEDAH WARNA")
        self.assertIn('id="progress-fill"', html)
        self.assertIn("BEDAH WARNA", html)
        self.assertEqual(len(tl), 1)
        self.assertIn("duration:60.13", tl.baris[0])
        self.assertTrue(tl.baris[0].rstrip().endswith(", 0);"))

    def test_label_tag_escape(self):
        html = ok.label_tag("tag-0", 1.0, 2.0, "A & B")
        self.assertIn('class="clip tag"', html)
        self.assertIn("A &amp; B", html)


class TestProduksiMemakaiKit(unittest.TestCase):
    def test_build_rgb_impor_kit(self):
        sumber = BUILD_RGB.read_text(encoding="utf-8")
        self.assertIn("import overlay_kit as ok", sumber)
        self.assertIn("ok.chip_row(", sumber)
        self.assertIn("ok.text_card(", sumber)
        self.assertIn("ok.progress_bar(", sumber)
        self.assertIn("ok.stat_counter(", sumber)

    def test_build_rgb_tidak_menyalin_primitif(self):
        sumber = BUILD_RGB.read_text(encoding="utf-8")
        # Chip dan kartu tidak lagi ditulis mentah di produksi.
        self.assertNotIn('class="chip-wrap"', sumber)
        self.assertNotIn('class="kicker">RETINA', sumber)
        self.assertNotIn("tl.to(hitung", sumber)
        self.assertIsNone(re.search(r'class="clip chips-row"', sumber))

    def test_build_rgb_masih_pakai_engine_untuk_caption(self):
        sumber = BUILD_RGB.read_text(encoding="utf-8")
        self.assertIn("oe.caption_html(", sumber)
        self.assertIn("oe.label_clips(", sumber)
        self.assertIn("oe.css_dasar(", sumber)

    def test_template_build_impor_kit(self):
        sumber = BUILD_TPL.read_text(encoding="utf-8")
        self.assertIn("import overlay_kit as ok", sumber)
        self.assertIn("ok.chip_row(", sumber)
        self.assertIn("ok.text_card(", sumber)

    def test_build_rgb_tidak_mendefinisikan_chip_kartu(self):
        nama = {n.name for n in ast.walk(pohon(BUILD_RGB))
                if isinstance(n, ast.FunctionDef)}
        self.assertEqual(nama & {"chip", "text_card", "chip_row",
                                 "stat_counter", "progress_bar",
                                 "safe_area", "label_tag"}, set())


if __name__ == "__main__":
    unittest.main()
