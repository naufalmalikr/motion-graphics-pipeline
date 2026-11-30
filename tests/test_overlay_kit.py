"""Unit tests for `scripts/overlay_kit.py` and the production build (P2-7).

Run from the repo root (without Blender):
    .venv/bin/python -m unittest tests.test_overlay_kit -v
"""

import ast
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
BUILD_TPL = ROOT / "template" / "05-overlay" / "build.py.example"

sys.path.insert(0, str(SCRIPTS))

import overlay_engine as oe  # noqa: E402
import overlay_kit as ok  # noqa: E402


def tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


class TestSafeArea(unittest.TestCase):
    def test_limit_10_20_percent(self):
        area = ok.safe_area(1080, 1920)
        self.assertEqual((area.top, area.bottom), (192, 384))
        self.assertEqual(area.limit_bottom, 1536)
        self.assertIn("1080x1920", area.summary_line())

    def test_inner_safe(self):
        area = ok.safe_area()
        self.assertTrue(area.within_safe(300, 200))
        self.assertFalse(area.within_safe(100, 200))     # inside the top UI area
        self.assertFalse(area.within_safe(1400, 200))    # inside the caption
        self.assertTrue(area.within_safe(1336, 200))
        self.assertFalse(area.within_safe(1337, 200))


class TestNumberFormat(unittest.TestCase):
    def test_indonesian_thousands_separator(self):
        self.assertEqual(ok.format_number(6220800), "6.220.800")
        self.assertEqual(ok.format_number(0), "0")
        self.assertEqual(ok.format_number(1080), "1.080")
        self.assertEqual(ok.format_number(6220800.4), "6.220.800")


class TestChipRow(unittest.TestCase):
    def test_html_chip_row(self):
        html = ok.chip_row("hook-chips", 1.5, 4.0, [
            {"id": "hook-r", "text": "MERAH", "color": oe.BRONZE},
            {"id": "hook-g", "text": "HIJAU", "color": oe.GOLD},
        ])
        self.assertIn('<div id="hook-chips" class="clip chips-row"', html)
        self.assertIn('data-start="1.50"', html)
        self.assertIn('data-duration="4.00" data-track-index="4"', html)
        self.assertEqual(html.count('class="chip"'), 2)
        self.assertNotIn("chip-wrap", html)
        self.assertIn("--chip:#e8b923", html)
        self.assertIn("--chip-ink:#ffffff", html)
        # Full words, each keeping its own id for animation.
        self.assertIn('id="hook-r"', html)
        self.assertIn(">MERAH</div>", html)
        self.assertNotIn("caption", html)


    def test_duration_minimum(self):
        html = ok.chip_row("x", 0.0, 0.0, [])
        self.assertIn('data-duration="0.20"', html)


class TestTextCard(unittest.TestCase):
    def test_structure_title_description_body(self):
        html = ok.text_card("card-x", 2.0, 5.0, "paper", 320, 600,
                            title="Judul",
                            description="Isi kartu.",
                            body='<div class="note">isi</div>')
        self.assertIn('class="clip card paper"', html)
        self.assertIn('style="top:320px;height:600px;"', html)
        self.assertIn('<div class="title">Judul</div>', html)
        self.assertIn('<div class="description">Isi kartu.</div>', html)
        self.assertIn('<div class="note">isi</div>', html)
        self.assertNotIn('class="kicker"', html)

    def test_without_title(self):
        html = ok.text_card("card-y", 0.0, 1.0, "paper", 320, 600,
                            description="Isi.",
                            body="<div>x</div>")
        self.assertNotIn('class="title"', html)
        self.assertIn('<div class="description">Isi.</div>', html)


class TestStatCounter(unittest.TestCase):
    def test_html_counter(self):
        html = ok.stat_counter(
            "counter", 10.0, 5.0,
            label="HITUNGAN", formula="1920 × 1080 × 3",
            note="SUBPIKSEL", id_number="counter-number",
        )
        self.assertIn('class="clip counter"', html)
        self.assertIn('data-start="10.00"', html)
        self.assertIn('data-duration="5.00" data-track-index="4"', html)
        self.assertIn('<div class="counter-label">HITUNGAN</div>', html)
        self.assertNotIn('class="kicker"', html)
        self.assertIn('<div class="formula">1920 × 1080 × 3</div>', html)
        self.assertIn('<div class="number" id="counter-number">0</div>', html)


    def test_js_counter(self):
        js = ok.stat_counter_js("counter-number", 6220800, 10.5, 4.25)
        self.assertIn("const hitung = {v: 0};", js)
        self.assertIn("v: 6220800", js)
        self.assertIn("duration: 4.25", js)
        self.assertIn("toLocaleString(\"id-ID\")", js)
        self.assertIn("}}, 10.50);", js)


class TestProgressBar(unittest.TestCase):
    def test_progress_bar_only_bar(self):
        tl = oe.Timeline()
        html = ok.progress_bar(60.13, tl)
        self.assertEqual(html, oe.progress())
        self.assertEqual(len(tl), 1)
        self.assertIn("duration:60.13", tl.lines[0])
        self.assertTrue(tl.lines[0].rstrip().endswith(", 0);"))


class TestTemplateUsesKit(unittest.TestCase):
    def test_template_build_imports_kit(self):
        source = BUILD_TPL.read_text(encoding="utf-8")
        self.assertIn("import overlay_kit as ok", source)
        self.assertIn("ok.chip_row(", source)
        self.assertIn("ok.text_card(", source)
        self.assertIn("ok.progress_bar(", source)

    def test_template_build_does_not_copy_primitives(self):
        source = BUILD_TPL.read_text(encoding="utf-8")
        self.assertNotIn('class="chip-wrap"', source)
        self.assertNotIn("tl.to(hitung", source)
        self.assertIsNone(re.search(r'class="clip chips-row"', source))
        name = {n.name for n in ast.walk(tree(BUILD_TPL))
                if isinstance(n, ast.FunctionDef)}
        self.assertEqual(name & {"chip", "text_card", "chip_row",
                                 "stat_counter", "progress_bar",
                                 "safe_area"}, set())


if __name__ == "__main__":
    unittest.main()
