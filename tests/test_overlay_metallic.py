"""Unit test untuk revamp UI metalik (palette, caption, kartu, chip, loop).

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_overlay_metallic -v
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import overlay_engine as oe  # noqa: E402
import overlay_kit as ok  # noqa: E402

TEMPLATE_BUILD = ROOT / "template" / "05-overlay" / "build.py.example"


class TestPaletteMetalik(unittest.TestCase):
    def test_token_utama(self):
        self.assertEqual(oe.SILVER, "#e9ebee")
        self.assertEqual(oe.OBSIDIAN, "#17181c")
        self.assertEqual(oe.GOLD, "#e8b923")
        self.assertEqual(oe.GOLD_BRIGHT, "#ffd75e")
        self.assertEqual(oe.BRONZE, "#a97142")

    def test_alias_token_warna(self):
        self.assertEqual(oe.GROUND, oe.SILVER)
        self.assertEqual(oe.INK, oe.OBSIDIAN)
        self.assertEqual(oe.HL, oe.GOLD_BRIGHT)
        self.assertEqual(oe.HOT, oe.BRONZE)


class TestCSSMetalik(unittest.TestCase):
    def setUp(self):
        self.css = oe.css_dasar()

    def test_caption_tanpa_background(self):
        blok = self.css[self.css.index(".caption {"):]
        blok = blok[:blok.index("}")]
        self.assertIn("background:none", blok.replace(" ", ""))
        self.assertNotIn("border-radius", blok)
        self.assertNotIn("box-shadow", blok)
        self.assertIn("var(--gold)", blok)
        self.assertIn("-webkit-text-stroke", blok)
        self.assertIn("var(--obsidian)", blok)
        self.assertIn("paint-order: stroke fill", " ".join(blok.split()))

    def test_progress_bronze(self):
        self.assertIn("--bronze:", self.css)
        self.assertIn("#progress-fill", self.css)
        blok = self.css[self.css.index("#progress-fill {"):]
        blok = blok[:blok.index("}")]
        self.assertIn("var(--bronze", blok)

    def test_card_tema_silver_dan_obsidian(self):
        self.assertIn(".card.paper", self.css)
        self.assertIn(".card.dark", self.css)
        self.assertIn(".card.steel", self.css)
        self.assertIn("--silver-2", self.css)
        self.assertIn("--obsidian-2", self.css)


class TestProgressBarBaru(unittest.TestCase):
    def test_markup_progress_saja(self):
        self.assertEqual(ok.progress_bar(3.0), oe.progress())

    def test_tween_tetap_ada(self):
        tl = oe.Timeline()
        ok.progress_bar(3.0, tl)
        self.assertEqual(len(tl), 1)
        self.assertIn('scaleX:1', tl.baris[0])
        self.assertIn("duration:3.00", tl.baris[0])


class TestKartuBaru(unittest.TestCase):
    def test_title_description_tanpa_note(self):
        html = ok.text_card(
            "card-x", 0.0, 1.0, "paper", 320, 340,
            title="Judul", description="Isi kartu.",
        )
        self.assertIn('<div class="title">Judul</div>', html)
        self.assertIn('<div class="description">Isi kartu.</div>', html)
        self.assertNotIn('class="note"', html)
        self.assertNotIn('class="kicker"', html)

    def test_kicker_opsional(self):
        html = ok.text_card(
            "card-y", 0.0, 1.0, "dark", 320, 340,
            kicker="KICKER", title="Judul", description="Isi.",
        )
        self.assertIn('<div class="kicker">KICKER</div>', html)


class TestChipMetalik(unittest.TestCase):
    def test_chip_memakai_variabel_metal(self):
        html = oe.chip("Au", "GOLD", oe.GOLD, oe.OBSIDIAN)
        self.assertIn("--chip:#e8b923", html)
        self.assertIn("--chip-ink:#17181c", html)
        self.assertIn("class=\"chip\"", html)


class TestLoopOut(unittest.TestCase):
    def test_fade_dan_reset_progress(self):
        tl = oe.Timeline()
        oe.loop_out(tl, 3.0)
        gabung = " ".join(tl.baris)
        self.assertIn(".caption", gabung)
        self.assertIn(".card", gabung)
        self.assertIn(".headline", gabung)
        self.assertIn('"#progress-fill"', gabung)
        self.assertIn("scaleX:0", gabung)
        self.assertIn("2.95", gabung)

    def _overlay_png(self, tmp):
        import io
        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(buf, "PNG")
        overlay = Path(tmp)
        (overlay / "assets").mkdir()
        (overlay / "assets" / "loop-frame.png").write_bytes(buf.getvalue())
        return overlay

    def test_loop_frame_bisa_satu_frame(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            overlay = self._overlay_png(tmp)
            html = oe.loop_frame(
                overlay, 3.0, oe.Timeline(), mulai=3.0 - 0.05,
            )
        self.assertIn('data-start="2.95"', html)
        self.assertIn('data-duration="0.05"', html)

    def test_loop_start_menutup_frame_0(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            overlay = self._overlay_png(tmp)
            tl = oe.Timeline()
            html = oe.loop_start(overlay, 3.0, tl)
            self.assertIn('id="loop-frame-start"', html)
            self.assertIn('data-start="0"', html)
            self.assertIn('data-duration="0.05"', html)
            self.assertIn("loop-frame-start", html)
            self.assertIn('"#loop-frame-start"', " ".join(tl.baris))


class TestTemplateBuild(unittest.TestCase):
    def test_kartu_title_description(self):
        sumber = TEMPLATE_BUILD.read_text(encoding="utf-8")
        self.assertIn("title=", sumber)
        self.assertIn("description=", sumber)
        self.assertNotIn("body=(", sumber)
        self.assertNotIn('class="note"', sumber)

    def test_loop_frame_dan_loop_out(self):
        sumber = TEMPLATE_BUILD.read_text(encoding="utf-8")
        self.assertIn("oe.loop_start(", sumber)
        self.assertIn("oe.loop_frame(", sumber)
        self.assertIn("oe.loop_out(", sumber)


if __name__ == "__main__":
    unittest.main()
