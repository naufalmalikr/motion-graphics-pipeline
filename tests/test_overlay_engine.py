"""Unit tests for scripts/overlay_engine.py.

Run from the repo root:
    .venv/bin/python -m unittest tests.test_overlay_engine -v
"""

import ast
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ENTRY = SCRIPTS / "05_build_overlay.py"

sys.path.insert(0, str(SCRIPTS))

import overlay_engine as oe  # noqa: E402


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_words(count=40):
    """Short synthetic words: 0.4 seconds per word."""
    return [
        {"word": f"k{i}", "start": i * 0.4, "end": i * 0.4 + 0.35}
        for i in range(count)
    ]


class TestEngineImport(unittest.TestCase):
    def test_can_be_imported_without_production(self):
        """The engine must not call production_root() at import time."""
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items()
                   if k != "MGP_PRODUCTION"}
            result = subprocess.run(
                [sys.executable, "-c",
                 "import sys; "
                 f"sys.path.insert(0, {str(SCRIPTS)!r}); "
                 "import overlay_engine as oe; "
                 "print(oe.WIDTH, oe.HEIGHT)"],
                cwd=tmp, env=env, capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "1080 1920")


class TestCaption(unittest.TestCase):
    def test_max_6_words_34_chars(self):
        chunks = oe.make_chunks(test_words(40), max_word=6, max_char=34)
        self.assertTrue(chunks)
        all_words = [w["word"] for ch in chunks for w in ch]
        self.assertEqual(all_words, [w["word"] for w in test_words(40)])
        for ch in chunks:
            text = " ".join(w["word"] for w in ch)
            self.assertLessEqual(len(ch), 6, text)
            self.assertLessEqual(len(text), 34, text)

    def test_blocks_never_cross_a_sentence(self):
        """A block may not merge two sentences or end on a dangling word."""
        words = [
            {"word": "Pegang", "start": 0.0, "end": 0.40},
            {"word": "belakang", "start": 0.40, "end": 0.90},
            {"word": "AC.", "start": 0.90, "end": 1.30},
            {"word": "Padahal", "start": 1.60, "end": 2.00},
            {"word": "dingin.", "start": 2.00, "end": 2.50},
        ]
        blocks = oe.make_chunks(words, max_word=6, max_char=34)
        text = [" ".join(w["word"] for w in b) for b in blocks]
        self.assertEqual(text, ["Pegang belakang AC.", "Padahal dingin."])

    def test_no_block_ends_on_a_function_word(self):
        words = [
            {"word": "Pegang", "start": 0.0, "end": 0.40},
            {"word": "bagian", "start": 0.40, "end": 0.80},
            {"word": "belakang", "start": 0.80, "end": 1.20},
            {"word": "AC", "start": 1.20, "end": 1.50},
            {"word": "di", "start": 1.50, "end": 1.65},
            {"word": "jendela.", "start": 1.65, "end": 2.10},
        ]
        blocks = oe.make_chunks(words, max_word=3, max_char=34)
        for block in blocks[:-1]:
            with self.subTest(block=block):
                self.assertNotIn(oe._word_core(block[-1]["word"]),
                                 oe.CONJ | oe.PREP)

    def test_caption_html_karaoke_per_word(self):
        chunks = oe.make_chunks(test_words(9), max_word=6, max_char=34)
        caps = oe.caption_clips(chunks, 4.0)
        tl = oe.Timeline()
        html = oe.caption_html(caps, tl)
        self.assertIn('class="clip caption"', html)
        self.assertIn('data-t="', html)
        self.assertTrue(any("querySelectorAll" in line for line in tl.lines))
        # A spoken word turns gold (the unspoken base is bronze), not
        # GOLD_BRIGHT which belongs to .headline .hl / .stamp.
        self.assertTrue(any(oe.GOLD in line for line in tl.lines))
        self.assertFalse(any(oe.BRONZE in line for line in tl.lines))
        self.assertFalse(any(oe.GOLD_BRIGHT in line for line in tl.lines))



class TestLabels(unittest.TestCase):
    def test_load_labels_default_fails_without_file(self):
        """A missing labels.json must fail hard."""
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                oe.load_labels(None, Path(tmp))


class TestDispatch(unittest.TestCase):
    def test_find_build_production(self):
        entry = load_module("entry_overlay", ENTRY)
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp)
            build = production / "05-overlay" / "build.py"
            build.parent.mkdir(parents=True)
            build.write_text("# build\n", encoding="utf-8")
            self.assertEqual(entry.find_build(production), build)
            with tempfile.TemporaryDirectory() as empty:
                self.assertIsNone(entry.find_build(Path(empty)))
class TestSceneFiles(unittest.TestCase):
    def test_scene_and_template_syntax_valid(self):
        file = [
            ROOT / "template" / "02-blender" / "author.py.example",
            ROOT / "template" / "05-overlay" / "build.py.example",
        ]
        for path in file:
            with self.subTest(path=path.name):
                ast.parse(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
