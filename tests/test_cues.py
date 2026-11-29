"""Unit tests for scripts/cues.py (P1-4).

Run from the repo root:
    .venv/bin/python -m unittest tests.test_cues -v
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from cues import CueError, Cues  # noqa: E402


def _word(sid, word, start, end):
    return {"sid": sid, "word": word, "start": start, "end": end}


SCRIPT = {
    "sentences": [
        {"sid": "S01", "text": "Buka printer sekarang."},
        {"sid": "S02", "text": "Tiga juta titik warna."},
        {"sid": "S03", "text": "Satu piksel berisi 1920 titik."},
        {"sid": "S04", "text": "Enam juta titik."},
        {"sid": "S05", "text": "Dua puluh dua."},
    ],
}

WORDS_NEW = {
    "dur": 7.0,
    "offset": 0.0,
    "tail": 0.4,
    "sentences": [
        {"sid": "S01", "text": "Buka printer sekarang.",
         "start": 0.0, "end": 1.4},
        {"sid": "S02", "text": "Tiga juta titik warna.",
         "start": 1.6, "end": 2.8},
        {"sid": "S03", "text": "Satu piksel berisi 1920 titik.",
         "start": 3.0, "end": 4.7},
        {"sid": "S04", "text": "Enam juta titik.",
         "start": 5.0, "end": 5.9},
        {"sid": "S05", "text": "Dua puluh dua.",
         "start": 6.1, "end": 6.9},
    ],
    "words": [
        _word("S01", "Buka", 0.0, 0.4),
        _word("S01", "printer", 0.4, 0.9),
        _word("S01", "sekarang.", 0.9, 1.4),
        _word("S02", "Tiga", 1.6, 1.9),
        _word("S02", "juta", 1.9, 2.2),
        _word("S02", "titik", 2.2, 2.5),
        _word("S02", "warna.", 2.5, 2.8),
        _word("S03", "Satu", 3.0, 3.3),
        _word("S03", "piksel", 3.3, 3.7),
        _word("S03", "berisi", 3.7, 4.0),
        _word("S03", "1920", 4.0, 4.4),
        _word("S03", "titik.", 4.4, 4.7),
        _word("S04", "Enam", 5.0, 5.3),
        _word("S04", "juta", 5.3, 5.6),
        _word("S04", "titik.", 5.6, 5.9),
        _word("S05", "Dua", 6.1, 6.3),
        _word("S05", "puluh", 6.3, 6.5),
        _word("S05", "dua.", 6.5, 6.9),
    ],
}


class TestNumberNormalization(unittest.TestCase):
    def setUp(self):
        self.C = Cues(WORDS_NEW, SCRIPT)

    def test_word_number_and_digit_same(self):
        self.assertAlmostEqual(self.C.T("S02", "3"), 1.6)
        self.assertAlmostEqual(self.C.T("S02", "tiga"), 1.6)

    def test_six_million_found_with_6_million(self):
        self.assertAlmostEqual(self.C.phrase("6 juta"), 5.0)
        self.assertAlmostEqual(self.C.T("S04", "6"), 5.0)

    def test_plain_number_supported(self):
        self.assertAlmostEqual(self.C.T("S03", "1920"), 4.0)

    def test_two_puluh_means_20(self):
        self.assertAlmostEqual(self.C.T("S05", "20"), 6.1)


class TestWordAndSentenceCue(unittest.TestCase):
    def setUp(self):
        self.C = Cues(WORDS_NEW, SCRIPT)

    def test_T_start_and_end(self):
        self.assertAlmostEqual(self.C.T("S01", "printer"), 0.4)
        self.assertAlmostEqual(self.C.T("S01", "printer", end=True), 0.9)

    def test_punctuation_ignored(self):
        self.assertAlmostEqual(self.C.T("S01", "PRINTER"), 0.4)

    def test_sentence_start_and_end(self):
        self.assertAlmostEqual(self.C.sentence("S02"), 1.6)
        self.assertAlmostEqual(self.C.sentence("S02", end=True), 2.8)

    def test_dur_from_metadata(self):
        self.assertAlmostEqual(self.C.dur, 7.0)

    def test_dur_from_last_word_without_meta(self):
        C = Cues({"words": [
            {"sid": "S01", "word": "a", "start": 0.0, "end": 2.5},
        ]}, {"sentences": [{"sid": "S01", "text": "a"}]})
        self.assertAlmostEqual(C.dur, 2.5)


class TestMissingAnchor(unittest.TestCase):
    def setUp(self):
        self.C = Cues(WORDS_NEW, SCRIPT)

    def test_missing_anchor_fails_hard(self):
        with self.assertRaises(KeyError) as ctx:
            self.C.T("S02", "ungu")
        message = str(ctx.exception)
        self.assertIn("S02", message)
        self.assertIn("ungu", message)
        self.assertIn("Tiga juta titik warna.", message)

    def test_missing_anchor_is_systemexit(self):
        with self.assertRaises(SystemExit):
            self.C.T("S02", "ungu")

    def test_missing_sid_fails_hard(self):
        with self.assertRaises(KeyError):
            self.C.sentence("S99")

    def test_missing_phrase_fails_hard(self):
        with self.assertRaises(KeyError):
            self.C.phrase("kalimat yang tidak ada")


class TestCrossSidPhrase(unittest.TestCase):
    def setUp(self):
        self.C = Cues(WORDS_NEW, SCRIPT)

    def test_phrase_across_sid(self):
        # "sekarang" = last word of S01, "Tiga" = first word of S02.
        self.assertAlmostEqual(self.C.phrase("sekarang tiga"), 0.9)
        self.assertAlmostEqual(self.C.phrase("sekarang tiga", end=True), 1.9)


class TestRequiredSidSchema(unittest.TestCase):
    def test_word_without_sid_rejected(self):
        with self.assertRaises(ValueError):
            Cues([{"word": "a", "start": 0.0, "end": 0.5}],
                 {"sentences": [{"sid": "S01", "text": "a"}]})
class TestLoadFromFile(unittest.TestCase):
    def test_words_path_and_script_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = Path(tmp) / "produksi"
            (prod / "01-research").mkdir(parents=True)
            (prod / "04-audio").mkdir()
            (prod / "05-overlay").mkdir()
            (prod / "01-research" / "narration.txt").write_text(
                "Buka printer sekarang.", encoding="utf-8")
            (prod / "04-audio" / "words.json").write_text(
                json.dumps(WORDS_NEW), encoding="utf-8")
            (prod / "04-audio" / "script.json").write_text(
                json.dumps(SCRIPT), encoding="utf-8")

            C = Cues(
                words_path=prod / "04-audio" / "words.json",
                script_path=prod / "04-audio" / "script.json",
            )
            self.assertAlmostEqual(C.T("S01", "printer"), 0.4)


if __name__ == "__main__":
    unittest.main()
