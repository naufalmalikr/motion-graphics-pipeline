"""Unit test untuk scripts/cues.py (P1-4).

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_cues -v
"""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from cues import CueError, Cues  # noqa: E402


def _kata(sid, kata, start, end):
    return {"sid": sid, "word": kata, "start": start, "end": end}


SCRIPT = {
    "sentences": [
        {"sid": "S01", "text": "Buka printer sekarang."},
        {"sid": "S02", "text": "Tiga juta titik warna."},
        {"sid": "S03", "text": "Satu piksel berisi 1920 titik."},
        {"sid": "S04", "text": "Enam juta titik."},
        {"sid": "S05", "text": "Dua puluh dua."},
    ],
}

WORDS_BARU = {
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
        _kata("S01", "Buka", 0.0, 0.4),
        _kata("S01", "printer", 0.4, 0.9),
        _kata("S01", "sekarang.", 0.9, 1.4),
        _kata("S02", "Tiga", 1.6, 1.9),
        _kata("S02", "juta", 1.9, 2.2),
        _kata("S02", "titik", 2.2, 2.5),
        _kata("S02", "warna.", 2.5, 2.8),
        _kata("S03", "Satu", 3.0, 3.3),
        _kata("S03", "piksel", 3.3, 3.7),
        _kata("S03", "berisi", 3.7, 4.0),
        _kata("S03", "1920", 4.0, 4.4),
        _kata("S03", "titik.", 4.4, 4.7),
        _kata("S04", "Enam", 5.0, 5.3),
        _kata("S04", "juta", 5.3, 5.6),
        _kata("S04", "titik.", 5.6, 5.9),
        _kata("S05", "Dua", 6.1, 6.3),
        _kata("S05", "puluh", 6.3, 6.5),
        _kata("S05", "dua.", 6.5, 6.9),
    ],
}


class TestNormalisasiAngka(unittest.TestCase):
    def setUp(self):
        self.C = Cues(WORDS_BARU, SCRIPT)

    def test_kata_angka_dan_digit_sama(self):
        self.assertAlmostEqual(self.C.T("S02", "3"), 1.6)
        self.assertAlmostEqual(self.C.T("S02", "tiga"), 1.6)

    def test_enam_juta_dicari_dengan_6_juta(self):
        self.assertAlmostEqual(self.C.phrase("6 juta"), 5.0)
        self.assertAlmostEqual(self.C.T("S04", "6"), 5.0)

    def test_angka_biasa_tetap_didukung(self):
        self.assertAlmostEqual(self.C.T("S03", "1920"), 4.0)

    def test_dua_puluh_jadi_20(self):
        self.assertAlmostEqual(self.C.T("S05", "20"), 6.1)


class TestCueKataDanKalimat(unittest.TestCase):
    def setUp(self):
        self.C = Cues(WORDS_BARU, SCRIPT)

    def test_T_mulai_dan_akhir(self):
        self.assertAlmostEqual(self.C.T("S01", "printer"), 0.4)
        self.assertAlmostEqual(self.C.T("S01", "printer", end=True), 0.9)

    def test_tanda_baca_diabaikan(self):
        self.assertAlmostEqual(self.C.T("S01", "PRINTER"), 0.4)

    def test_sentence_mulai_dan_akhir(self):
        self.assertAlmostEqual(self.C.sentence("S02"), 1.6)
        self.assertAlmostEqual(self.C.sentence("S02", end=True), 2.8)

    def test_dur_dari_metadata(self):
        self.assertAlmostEqual(self.C.dur, 7.0)

    def test_dur_dari_kata_terakhir_tanpa_meta(self):
        C = Cues([{"word": "a", "start": 0.0, "end": 2.5}],
                 {"sentences": [{"sid": "S01", "text": "a"}]})
        self.assertAlmostEqual(C.dur, 2.5)


class TestAnchorHilang(unittest.TestCase):
    def setUp(self):
        self.C = Cues(WORDS_BARU, SCRIPT)

    def test_anchor_hilang_gagal_keras(self):
        with self.assertRaises(KeyError) as ctx:
            self.C.T("S02", "ungu")
        pesan = str(ctx.exception)
        self.assertIn("S02", pesan)
        self.assertIn("ungu", pesan)
        self.assertIn("Tiga juta titik warna.", pesan)

    def test_anchor_hilang_adalah_systemexit(self):
        with self.assertRaises(SystemExit):
            self.C.T("S02", "ungu")

    def test_sid_hilang_gagal_keras(self):
        with self.assertRaises(KeyError):
            self.C.sentence("S99")

    def test_frasa_hilang_gagal_keras(self):
        with self.assertRaises(KeyError):
            self.C.phrase("kalimat yang tidak ada")

    def test_allow_fallback_mengembalikan_none(self):
        C = Cues(WORDS_BARU, SCRIPT, allow_fallback=True)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertIsNone(C.T("S02", "ungu"))
            self.assertIsNone(C.sentence("S99"))
        self.assertIn("fallback", err.getvalue())

    def test_allow_fallback_frasa_memakai_kalimat_terdekat(self):
        C = Cues(WORDS_BARU, SCRIPT, allow_fallback=True)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertIsNotNone(C.phrase("kalimat yang tidak ada"))
        self.assertIn("fallback", err.getvalue())


class TestFrasaLintasSid(unittest.TestCase):
    def setUp(self):
        self.C = Cues(WORDS_BARU, SCRIPT)

    def test_phrase_lintas_sid(self):
        # "sekarang" = kata terakhir S01, "Tiga" = kata pertama S02.
        self.assertAlmostEqual(self.C.phrase("sekarang tiga"), 0.9)
        self.assertAlmostEqual(self.C.phrase("sekarang tiga", end=True), 1.9)

    def test_phrase_fallback_kalimat_terdekat(self):
        C = Cues(WORDS_BARU, SCRIPT, allow_fallback=True)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            waktu = C.phrase("warna ungu")
        self.assertIsNotNone(waktu)
        self.assertIn("fallback", err.getvalue())


class TestSchemaLama(unittest.TestCase):
    def test_list_tanpa_sid_memakai_sid_dari_script(self):
        lama = [
            {"word": "Buka", "start": 0.0, "end": 0.4},
            {"word": "printer", "start": 0.4, "end": 0.9},
            {"word": "sekarang.", "start": 0.9, "end": 1.4},
        ]
        C = Cues(lama, {"sentences": [
            {"sid": "S01", "text": "Buka printer sekarang."},
        ]})
        self.assertAlmostEqual(C.T("S01", "printer"), 0.4)
        self.assertAlmostEqual(C.sentence("S01"), 0.0)
        self.assertAlmostEqual(C.dur, 1.4)

    def test_schema_lama_tanpa_script_ditolak(self):
        with self.assertRaises(ValueError):
            Cues([{"word": "a", "start": 0.0, "end": 0.5}])


class TestMuatDariBerkas(unittest.TestCase):
    def test_words_path_dan_script_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = Path(tmp) / "produksi"
            (prod / "01-riset").mkdir(parents=True)
            (prod / "04-audio").mkdir()
            (prod / "05-overlay").mkdir()
            (prod / "01-riset" / "naskah.txt").write_text(
                "Buka printer sekarang.", encoding="utf-8")
            (prod / "04-audio" / "words.json").write_text(
                json.dumps(WORDS_BARU), encoding="utf-8")
            (prod / "04-audio" / "script.json").write_text(
                json.dumps(SCRIPT), encoding="utf-8")

            C = Cues(
                words_path=prod / "04-audio" / "words.json",
                script_path=prod / "04-audio" / "script.json",
            )
            self.assertAlmostEqual(C.T("S01", "printer"), 0.4)


if __name__ == "__main__":
    unittest.main()
