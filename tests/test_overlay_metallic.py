"""Unit tests for the metallic UI revamp (palette, caption, card, chip, seam).

Run from the repo root:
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


class TestMetallicPalette(unittest.TestCase):
    def test_main_tokens(self):
        self.assertEqual(oe.SILVER, "#e9ebee")
        self.assertEqual(oe.OBSIDIAN, "#17181c")
        self.assertEqual(oe.GOLD, "#e8b923")
        self.assertEqual(oe.GOLD_BRIGHT, "#ffd75e")
        self.assertEqual(oe.BRONZE, "#a97142")

    def test_color_token_aliases(self):
        self.assertEqual(oe.GROUND, oe.SILVER)
        self.assertEqual(oe.INK, oe.OBSIDIAN)
        # The karaoke spoken-word alias is gold: a read word lights up.
        # GOLD_BRIGHT is only for .headline .hl / .stamp.
        self.assertEqual(oe.HL, oe.GOLD)
        self.assertEqual(oe.HL, "#e8b923")
        self.assertEqual(oe.HOT, oe.BRONZE)

    def test_caption_role_constants(self):
        # Permanent contract: bronze = not yet spoken, gold = spoken.
        self.assertEqual(oe.CAPTION_UNSPOKEN, oe.BRONZE)
        self.assertEqual(oe.CAPTION_UNSPOKEN, "#a97142")
        self.assertEqual(oe.CAPTION_SPOKEN, oe.GOLD)
        self.assertEqual(oe.CAPTION_SPOKEN, "#e8b923")
        caption = oe.base_css()[oe.base_css().index(".caption {"):]
        caption = caption[:caption.index("}")]
        self.assertIn("color:var(--caption-unspoken)", caption)
        self.assertIn("--caption-unspoken: #a97142", oe.base_css())
        self.assertIn("--caption-spoken: #e8b923", oe.base_css())



class TestMetallicCSS(unittest.TestCase):
    def setUp(self):
        self.css = oe.base_css()

    def test_caption_without_background(self):
        block = self.css[self.css.index(".caption {"):]
        block = block[:block.index("}")]
        self.assertIn("background:none", block.replace(" ", ""))
        self.assertNotIn("border-radius", block)
        self.assertNotIn("box-shadow", block)
        self.assertIn("var(--caption-unspoken)", block)
        self.assertIn("-webkit-text-stroke", block)
        self.assertIn("var(--obsidian)", block)
        self.assertIn("paint-order: stroke fill", " ".join(block.split()))

    def test_progress_bronze(self):
        self.assertIn("--bronze:", self.css)
        self.assertIn("#progress-fill", self.css)
        block = self.css[self.css.index("#progress-fill {"):]
        block = block[:block.index("}")]
        self.assertIn("var(--bronze", block)

    def test_card_silver_and_obsidian_theme(self):
        self.assertIn(".card.paper", self.css)
        self.assertIn(".card.dark", self.css)
        self.assertIn(".card.steel", self.css)
        self.assertIn("--silver-2", self.css)
        self.assertIn("--obsidian-2", self.css)


class TestNewProgressBar(unittest.TestCase):
    def test_markup_progress_only(self):
        self.assertEqual(ok.progress_bar(3.0), oe.progress())

    def test_tween_kept_present(self):
        tl = oe.Timeline()
        ok.progress_bar(3.0, tl)
        self.assertEqual(len(tl), 1)
        self.assertIn('scaleX:1', tl.lines[0])
        self.assertIn("duration:3.00", tl.lines[0])


class TestNewCard(unittest.TestCase):
    def test_title_description_without_note(self):
        html = ok.text_card(
            "card-x", 0.0, 1.0, "paper", 320, 340,
            title="Judul", description="Isi kartu.",
        )
        self.assertIn('<div class="title">Judul</div>', html)
        self.assertIn('<div class="description">Isi kartu.</div>', html)
        self.assertNotIn('class="note"', html)
        self.assertNotIn('class="kicker"', html)

    def test_kicker_is_gone(self):
        """A card is title + description only; the kicker was removed."""
        with self.assertRaises(TypeError):
            ok.text_card(
                "card-y", 0.0, 1.0, "dark", 320, 340,
                kicker="KICKER", title="Judul", description="Isi.",
            )


class TestMetallicChip(unittest.TestCase):
    def test_chip_uses_metal_variables(self):
        html = oe.chip("GOLD", oe.GOLD, oe.OBSIDIAN)
        self.assertIn("--chip:#e8b923", html)
        self.assertIn("--chip-ink:#17181c", html)
        self.assertIn("class=\"chip\"", html)

    def test_chip_is_one_full_word_never_an_abbreviation(self):
        """EVAPORATOR, not "EV" + a smaller name underneath."""
        html = oe.chip("EVAPORATOR", oe.BLUE)
        self.assertIn(">EVAPORATOR</div>", html)
        self.assertNotIn('class="big"', html)
        self.assertNotIn('class="sub"', html)
        self.assertIn("font-size:31px", html)

    def test_chip_font_size_shrinks_with_length(self):
        self.assertEqual(oe.chip_font_size("GOLD"), 46)
        self.assertEqual(oe.chip_font_size("KOMPRESOR"), 38)
        self.assertEqual(oe.chip_font_size("KATUP EKSPANSI"), 26)
        self.assertEqual(oe.chip_font_size("A" * 30), oe.CHIP_MIN_SIZE)



class TestSeamOut(unittest.TestCase):
    def test_fade_and_reset_progress(self):
        tl = oe.Timeline()
        oe.loop_out(tl, 3.0)
        join = " ".join(tl.lines)
        self.assertIn(".caption", join)
        self.assertIn(".card", join)
        self.assertIn(".headline", join)
        self.assertIn('"#progress-fill"', join)
        self.assertIn("scaleX:0", join)
        self.assertIn("2.95", join)


class TestTemplateBuild(unittest.TestCase):
    def test_card_title_description(self):
        source = TEMPLATE_BUILD.read_text(encoding="utf-8")
        self.assertIn("title=", source)
        self.assertIn("description=", source)
        self.assertNotIn("body=(", source)
        self.assertNotIn('class="note"', source)

    def test_without_still_loop_and_keep_loop_out(self):
        source = TEMPLATE_BUILD.read_text(encoding="utf-8")
        self.assertNotIn("oe.loop_start(", source)
        self.assertNotIn("oe.loop_frame(", source)
        self.assertIn("oe.loop_out(", source)


if __name__ == "__main__":
    unittest.main()
