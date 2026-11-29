"""Tes schema words.json, validasi alignment, dan pemecahan naskah.

Jalankan dari akar repo:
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
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


tts = _load_module_tts()


class TestSchemaWords(unittest.TestCase):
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

    def test_load_words_list_datar_rejected(self):
        path = self._write([
            {"word": "Halo", "start": 0.0, "end": 0.4},
            {"word": "dunia.", "start": 0.4, "end": 0.9},
        ])
        with self.assertRaises(ValueError):
            ac.load_words(path)

    def test_load_fixture_selftest(self):
        words, meta = ac.load_words(WORDS_FIXTURE)
        self.assertGreater(len(words), 0)
        self.assertTrue(all("sid" in word for word in words))
        self.assertEqual(len(meta["sentences"]), 2)
        self.assertAlmostEqual(meta["dur"], 2.0)

    def test_sid_word_interpolasi_mengikuti_narration(self):
        hasil = ac.align(
            "satu dua tiga",
            [
                {"word": "satu", "start": 0.0, "end": 0.4},
                {"word": "tiga", "start": 0.8, "end": 1.2},
            ],
            sids=["S01", "S01", "S02"],
        )
        self.assertEqual([k["sid"] for k in hasil], ["S01", "S01", "S02"])
        self.assertGreaterEqual(hasil[1]["end"], hasil[1]["start"] + 0.08)

    def test_sid_wrong_count_rejected(self):
        with self.assertRaises(ValueError):
            ac.align("satu dua", [], sids=["S01"])


class TestValidasiKata(unittest.TestCase):
    def test_time_tidak_monoton_detected(self):
        word = [
            {"word": "a", "start": 0.0, "end": 0.5},
            {"word": "b", "start": 0.6, "end": 0.8},
            {"word": "c", "start": 0.5, "end": 0.7},
        ]
        laporan = tts.validate_words("a b c", word, verbose=False)
        self.assertFalse(laporan["monoton"])
        self.assertEqual(len(laporan["turun"]), 1)

    def test_duration_short_dirapikan(self):
        word = [
            {"word": "a", "start": 0.0, "end": 0.5},
            {"word": "b", "start": 0.5, "end": 0.52},
        ]
        laporan = tts.validate_words("a b", word, verbose=False)
        self.assertEqual(laporan["durasi_pendek"], 1)
        self.assertGreaterEqual(
            word[1]["end"] - word[1]["start"],
            tts.MIN_DURATION_WORD - 1e-9,
        )

    def test_gap_large_computed(self):
        word = [
            {"word": "a", "start": 0.0, "end": 0.4},
            {"word": "b", "start": 1.0, "end": 1.4},
        ]
        laporan = tts.validate_words("a b", word, verbose=False)
        self.assertEqual(laporan["gap_besar"], 1)
        self.assertAlmostEqual(laporan["gap"][0][0], 0.6, places=3)

    def test_diff_allowlist_istilah_technical(self):
        whisper = [
            {"word": "Layar", "start": 0.0, "end": 0.2},
            {"word": "RGB", "start": 0.2, "end": 0.4},
            {"word": "FullHD", "start": 0.4, "end": 0.7},
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            laporan = tts.print_diff("Layar RGB Full HD", whisper)
        self.assertEqual(laporan["tidak_diizinkan"], 0)
        self.assertGreater(laporan["diizinkan"], 0)

    def test_diff_word_normal_tidak_allowed(self):
        whisper = [
            {"word": "Kalimat", "start": 0.0, "end": 0.2},
            {"word": "salah", "start": 0.2, "end": 0.4},
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            laporan = tts.print_diff("Kalimat lain", whisper)
        self.assertGreater(laporan["tidak_diizinkan"], 0)


class TestFaktorAtempo(unittest.TestCase):
    def test_at_bottom_target_tidak_dipercepat(self):
        self.assertEqual(tts.atempo_factor(58.0, 60.0), 1.0)

    def test_clamped_maksimal_110(self):
        self.assertAlmostEqual(tts.atempo_factor(70.0, 60.0), 1.10)

    def test_faktor_sesuai_rasio(self):
        self.assertAlmostEqual(tts.atempo_factor(63.0, 60.0), 1.05)


class TestPemecahanNaskah(unittest.TestCase):
    def test_split_per_sentence(self):
        hasil = tts.split_sentences(
            "Coba dekatkan mata ke layar. Titiknya cuma merah, hijau, biru.",
        )
        self.assertEqual(len(hasil), 2)
        self.assertTrue(hasil[0].endswith("layar."))
        self.assertTrue(hasil[1].endswith("biru."))

    def test_singkatan_tidak_dipecah(self):
        hasil = tts.split_sentences(
            "Ini dll. masih satu kalimat. No. 5 juga! Kok bisa?",
        )
        self.assertEqual(hasil, [
            "Ini dll. masih satu kalimat.",
            "No. 5 juga!",
            "Kok bisa?",
        ])

    def test_prefix_one_line_one_sid(self):
        kalimat = tts.parse_narration(
            "# komentar\nS01|Satu. Dua.\nS02|Tiga\n",
        )
        self.assertEqual(kalimat, [
            {"sid": "S01", "text": "Satu. Dua."},
            {"sid": "S02", "text": "Tiga"},
        ])

    def test_without_prefix_id_automatic(self):
        kalimat = tts.parse_narration("Halo dunia.\n\nIni paragraf kedua? Ya.")
        self.assertEqual([k["sid"] for k in kalimat], ["S01", "S02", "S03"])
        self.assertEqual(kalimat[1]["text"], "Ini paragraf kedua?")

    def test_gabungan_tts_without_id(self):
        kalimat = tts.parse_narration("S01|Halo.\nS02|Dunia!")
        teks = " ".join(k["text"] for k in kalimat)
        self.assertEqual(teks, "Halo. Dunia!")
        self.assertNotIn("S01|", teks)


if __name__ == "__main__":
    unittest.main()
