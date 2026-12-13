"""Tests for the words.json schema, alignment validation, and narration splitting.

Run from the repo root:
    .venv/bin/python -m unittest tests.test_words_schema -v
"""

import importlib.util
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FIXTURE = REPO / "tests" / "fixtures" / "selftest"
WORDS_FIXTURE = FIXTURE / "04-audio" / "words.json"

os.environ.setdefault("MGP_PRODUCTION", str(FIXTURE))
sys.path.insert(0, str(REPO / "scripts"))

import align_captions as ac  # noqa: E402


def _load_module_tts():
    spec = importlib.util.spec_from_file_location(
        "tts_align", REPO / "scripts" / "04_tts_align.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tts = _load_module_tts()


class TestWordsSchema(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, data) -> Path:
        path = self.dir / "words.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def test_load_words_object_and_meta(self):
        path = self._write({
            "dur": 1.25,
            "offset": 0.0,
            "tail": 0.4,
            "sentences": [
                {"sid": "S01", "text": "Halo.", "start": 0.0, "end": 1.25},
            ],
            "words": [
                {"sid": "S01", "word": "Halo", "start": 0.0, "end": 0.5},
            ],
        })
        words, meta = ac.load_words(path)
        self.assertEqual(len(words), 1)
        self.assertEqual(words[0]["sid"], "S01")
        self.assertEqual(meta["dur"], 1.25)
        self.assertEqual(meta["tail"], 0.4)
        self.assertEqual(len(meta["sentences"]), 1)

    def test_load_flat_word_list_rejected(self):
        path = self._write([
            {"word": "Halo", "start": 0.0, "end": 0.4},
            {"word": "dunia.", "start": 0.4, "end": 0.9},
        ])
        with self.assertRaises(ValueError):
            ac.load_words(path)

    def test_load_selftest_fixture(self):
        words, meta = ac.load_words(WORDS_FIXTURE)
        self.assertGreater(len(words), 0)
        self.assertTrue(all("sid" in word for word in words))
        self.assertEqual(len(meta["sentences"]), 2)
        self.assertAlmostEqual(meta["dur"], 2.0)

    def test_sid_word_interpolation_follows_narration(self):
        result = ac.align(
            "satu dua tiga",
            [
                {"word": "satu", "start": 0.0, "end": 0.4},
                {"word": "tiga", "start": 0.8, "end": 1.2},
            ],
            sids=["S01", "S01", "S02"],
        )
        self.assertEqual([k["sid"] for k in result], ["S01", "S01", "S02"])
        self.assertGreaterEqual(result[1]["end"], result[1]["start"] + 0.08)

    def test_wrong_sid_count_rejected(self):
        with self.assertRaises(ValueError):
            ac.align("satu dua", [], sids=["S01"])

    def test_narration_tokens_strip_sids_comments_and_tags(self):
        raw = (
            "# a comment with an example [pause]\n"
            "S01|[serious] Satu dua [pause] tiga.\n"
            "S02|Empat lima.\n"
        )
        self.assertEqual(
            ac.narration_tokens(raw),
            ["Satu", "dua", "tiga.", "Empat", "lima."],
        )


class TestWordValidation(unittest.TestCase):
    def test_non_monotonic_time_detected(self):
        word = [
            {"word": "a", "start": 0.0, "end": 0.5},
            {"word": "b", "start": 0.6, "end": 0.8},
            {"word": "c", "start": 0.5, "end": 0.7},
        ]
        report = tts.validate_words("a b c", word, verbose=False)
        self.assertFalse(report["monotonic"])
        self.assertEqual(len(report["going_backwards"]), 1)

    def test_short_duration_fixed(self):
        word = [
            {"word": "a", "start": 0.0, "end": 0.5},
            {"word": "b", "start": 0.5, "end": 0.52},
        ]
        report = tts.validate_words("a b", word, verbose=False)
        self.assertEqual(report["short_duration"], 1)
        self.assertGreaterEqual(
            word[1]["end"] - word[1]["start"],
            tts.MIN_DURATION_WORD - 1e-9,
        )

    def test_large_gap_computed(self):
        word = [
            {"word": "a", "start": 0.0, "end": 0.4},
            {"word": "b", "start": 1.0, "end": 1.4},
        ]
        report = tts.validate_words("a b", word, verbose=False)
        self.assertEqual(report["large_gap"], 1)
        self.assertAlmostEqual(report["gap"][0][0], 0.6, places=3)

    def test_diff_allowlist_technical_term(self):
        whisper = [
            {"word": "Layar", "start": 0.0, "end": 0.2},
            {"word": "RGB", "start": 0.2, "end": 0.4},
            {"word": "FullHD", "start": 0.4, "end": 0.7},
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            report = tts.print_diff("Layar RGB Full HD", whisper)
        self.assertEqual(report["not_allowed"], 0)
        self.assertGreater(report["allowed"], 0)

    def test_diff_normal_word_not_allowed(self):
        whisper = [
            {"word": "Kalimat", "start": 0.0, "end": 0.2},
            {"word": "salah", "start": 0.2, "end": 0.4},
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            report = tts.print_diff("Kalimat lain", whisper)
        self.assertGreater(report["not_allowed"], 0)


class TestAtempoFactor(unittest.TestCase):
    def test_at_lower_target_not_sped_up(self):
        self.assertEqual(tts.atempo_factor(58.0, 60.0), 1.0)

    def test_clamped_to_max_110(self):
        self.assertAlmostEqual(tts.atempo_factor(70.0, 60.0), 1.10)

    def test_factor_follows_ratio(self):
        self.assertAlmostEqual(tts.atempo_factor(63.0, 60.0), 1.05)

    def test_natural_warn_band_is_not_sped_up(self):
        for duration in (60.0, 65.0, 72.39, 75.0):
            with self.subTest(duration=duration):
                self.assertEqual(tts.rescue_atempo_factor(duration), 1.0)

    def test_rescue_starts_above_75(self):
        self.assertAlmostEqual(tts.rescue_atempo_factor(80.0), 80.0 / 75.0)

    def test_rescue_is_clamped_to_110(self):
        self.assertAlmostEqual(tts.rescue_atempo_factor(100.0), 1.10)


class TestNarrationSplitting(unittest.TestCase):
    def test_split_per_sentence(self):
        result = tts.split_sentences(
            "Coba dekatkan mata ke layar. Titiknya cuma merah, hijau, biru.",
        )
        self.assertEqual(len(result), 2)
        self.assertTrue(result[0].endswith("layar."))
        self.assertTrue(result[1].endswith("biru."))

    def test_abbreviations_not_split(self):
        result = tts.split_sentences(
            "Ini dll. masih satu kalimat. No. 5 juga! Kok bisa?",
        )
        self.assertEqual(result, [
            "Ini dll. masih satu kalimat.",
            "No. 5 juga!",
            "Kok bisa?",
        ])

    def test_prefix_one_line_one_sid(self):
        sentence = tts.parse_narration(
            "# komentar\nS01|Satu. Dua.\nS02|Tiga\n",
        )
        self.assertEqual(sentence, [
            {"sid": "S01", "text": "Satu. Dua."},
            {"sid": "S02", "text": "Tiga"},
        ])

    def test_without_prefix_id_automatic(self):
        sentence = tts.parse_narration("Halo dunia.\n\nIni paragraf kedua? Ya.")
        self.assertEqual([k["sid"] for k in sentence], ["S01", "S02", "S03"])
        self.assertEqual(sentence[1]["text"], "Ini paragraf kedua?")

    def test_tts_join_without_id(self):
        sentence = tts.parse_narration("S01|Halo.\nS02|Dunia!")
        text = " ".join(k["text"] for k in sentence)
        self.assertEqual(text, "Halo. Dunia!")
        self.assertNotIn("S01|", text)


class TestTtsDirection(unittest.TestCase):
    """Inline tags in narration.txt: TTS sees them, every other consumer does not."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, text: str) -> Path:
        path = self.dir / "narration.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def test_strip_tags(self):
        self.assertEqual(
            tts.strip_tags("[serious] AC [pause] biasa."),
            "AC biasa.",
        )

    def test_read_script_keeps_tags_only_in_tts_text(self):
        path = self._write(
            "# direction\n"
            "S01|[serious] AC biasa [pause] karena kompresornya mati.\n"
        )
        with contextlib.redirect_stdout(io.StringIO()):
            script = tts.read_script(path)
        self.assertEqual(
            script["sentences"],
            [{"sid": "S01", "text": "AC biasa karena kompresornya mati."}],
        )
        self.assertEqual(script["text"], "AC biasa karena kompresornya mati.")
        self.assertEqual(
            script["tts_text"],
            "[serious] AC biasa [pause] karena kompresornya mati.",
        )
        self.assertEqual(script["tags"], 2)

    def test_read_script_without_tags_is_unchanged(self):
        path = self._write("S01|AC biasa.\n")
        with contextlib.redirect_stdout(io.StringIO()):
            script = tts.read_script(path)
        self.assertEqual(script["sentences"], [{"sid": "S01", "text": "AC biasa."}])
        self.assertEqual(script["tts_text"], "AC biasa.")
        self.assertEqual(script["tags"], 0)

    def test_closing_tag_is_rejected(self):
        path = self._write("S01|[serious] AC biasa.[/serious]\n")
        with self.assertRaises(SystemExit):
            tts.read_script(path)

    def test_missing_space_after_tag_is_rejected(self):
        path = self._write("S01|[serious]AC biasa.\n")
        with self.assertRaises(SystemExit):
            tts.read_script(path)

    def test_uppercase_tag_is_rejected(self):
        path = self._write("S01|[Serious] AC biasa.\n")
        with self.assertRaises(SystemExit):
            tts.read_script(path)

    def test_stacked_tags_are_rejected(self):
        path = self._write("S01|[serious][pause] AC biasa.\n")
        with self.assertRaises(SystemExit):
            tts.read_script(path)


if __name__ == "__main__":
    unittest.main()
