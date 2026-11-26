"""Tes schema words.json lama/baru, validasi alignment, dan pemecahan naskah.

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_words_schema -v
"""

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRODUCTION = REPO / "production" / "kenapa-layar-rgb-printer-cmy"
NASKAH = PRODUCTION / "01-riset" / "naskah.txt"
WORDS_PRODUKSI = PRODUCTION / "04-audio" / "words.json"

os.environ.setdefault("MGP_PRODUCTION", str(PRODUCTION))
sys.path.insert(0, str(REPO / "scripts"))

import align_captions as ac  # noqa: E402


def _muat_modul_tts():
    spec = importlib.util.spec_from_file_location(
        "tts_align", REPO / "scripts" / "04_tts_align.py",
    )
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


tts = _muat_modul_tts()


class TestSchemaLama(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _tulis_lama(self) -> Path:
        path = self.dir / "words.json"
        path.write_text(json.dumps([
            {"word": "Halo", "start": 0.0, "end": 0.4},
            {"word": "dunia.", "start": 0.4, "end": 0.9},
        ]), encoding="utf-8")
        return path

    def test_muat_words_list_datar(self):
        words, meta = ac.muat_words(self._tulis_lama())
        self.assertIsInstance(words, list)
        self.assertGreater(len(words), 0)
        self.assertEqual(meta, {})
        self.assertEqual(set(words[0]), {"word", "start", "end"})
        self.assertLessEqual(words[0]["start"], words[0]["end"])

    def test_muat_kompatibel_dengan_schema_lama(self):
        words = self._tulis_lama()
        naskah = self.dir / "naskah.txt"
        naskah.write_text("Halo dunia.", encoding="utf-8")
        kata, teks = ac.muat(naskah, words)
        self.assertEqual(len(kata), len(teks.split()))
        self.assertIn("start", kata[0])


class TestSchemaBaru(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _tulis(self, data: dict) -> Path:
        path = self.dir / "words.json"
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def test_muat_words_objek_dan_meta(self):
        path = self._tulis({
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
        words, meta = ac.muat_words(path)
        self.assertEqual(len(words), 1)
        self.assertEqual(words[0]["sid"], "S01")
        self.assertEqual(meta["dur"], 1.25)
        self.assertEqual(meta["tail"], 0.4)
        self.assertEqual(len(meta["sentences"]), 1)

    def test_muat_schema_baru_produksi(self):
        kata, naskah = ac.muat(NASKAH, WORDS_PRODUKSI)
        self.assertEqual(len(kata), len(naskah.split()))
        self.assertEqual(len(kata), 124)
        words, meta = ac.muat_words(WORDS_PRODUKSI)
        self.assertTrue(all("sid" in k for k in words))
        self.assertEqual(len(meta["sentences"]), 20)

    def test_sid_kata_interpolasi_mengikuti_naskah(self):
        hasil = ac.selaraskan(
            "satu dua tiga",
            [
                {"word": "satu", "start": 0.0, "end": 0.4},
                {"word": "tiga", "start": 0.8, "end": 1.2},
            ],
            sids=["S01", "S01", "S02"],
        )
        self.assertEqual([k["sid"] for k in hasil], ["S01", "S01", "S02"])
        self.assertGreaterEqual(hasil[1]["end"], hasil[1]["start"] + 0.08)

    def test_sid_salah_jumlah_ditolak(self):
        with self.assertRaises(ValueError):
            ac.selaraskan("satu dua", [], sids=["S01"])


class TestValidasiKata(unittest.TestCase):
    def test_waktu_tidak_monoton_terdeteksi(self):
        kata = [
            {"word": "a", "start": 0.0, "end": 0.5},
            {"word": "b", "start": 0.6, "end": 0.8},
            {"word": "c", "start": 0.5, "end": 0.7},
        ]
        laporan = tts.validasi_kata("a b c", kata, verbose=False)
        self.assertFalse(laporan["monoton"])
        self.assertEqual(len(laporan["turun"]), 1)

    def test_durasi_pendek_dirapikan(self):
        kata = [
            {"word": "a", "start": 0.0, "end": 0.5},
            {"word": "b", "start": 0.5, "end": 0.52},
        ]
        laporan = tts.validasi_kata("a b", kata, verbose=False)
        self.assertEqual(laporan["durasi_pendek"], 1)
        self.assertGreaterEqual(
            kata[1]["end"] - kata[1]["start"],
            tts.MIN_DURASI_KATA - 1e-9,
        )

    def test_gap_besar_dihitung(self):
        kata = [
            {"word": "a", "start": 0.0, "end": 0.4},
            {"word": "b", "start": 1.0, "end": 1.4},
        ]
        laporan = tts.validasi_kata("a b", kata, verbose=False)
        self.assertEqual(laporan["gap_besar"], 1)
        self.assertAlmostEqual(laporan["gap"][0][0], 0.6, places=3)

    def test_diff_allowlist_rgb_full_hd(self):
        whisper = [
            {"word": "Layar", "start": 0.0, "end": 0.2},
            {"word": "RGB", "start": 0.2, "end": 0.4},
            {"word": "FullHD", "start": 0.4, "end": 0.7},
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            laporan = tts.cetak_diff("Layar RGB Full HD", whisper)
        self.assertEqual(laporan["tidak_diizinkan"], 0)
        self.assertGreater(laporan["diizinkan"], 0)

    def test_diff_kata_biasa_tidak_diizinkan(self):
        whisper = [
            {"word": "Kalimat", "start": 0.0, "end": 0.2},
            {"word": "salah", "start": 0.2, "end": 0.4},
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            laporan = tts.cetak_diff("Kalimat lain", whisper)
        self.assertGreater(laporan["tidak_diizinkan"], 0)


class TestFaktorAtempo(unittest.TestCase):
    def test_di_bawah_target_tidak_dipercepat(self):
        self.assertEqual(tts.faktor_atempo(58.0, 60.0), 1.0)

    def test_dibatasi_maksimal_110(self):
        self.assertAlmostEqual(tts.faktor_atempo(70.0, 60.0), 1.10)

    def test_faktor_sesuai_rasio(self):
        self.assertAlmostEqual(tts.faktor_atempo(63.0, 60.0), 1.05)


class TestPemecahanNaskah(unittest.TestCase):
    def test_pecah_per_kalimat(self):
        hasil = tts.pecah_kalimat(
            "Coba dekatkan mata ke layar. Titiknya cuma merah, hijau, biru.",
        )
        self.assertEqual(len(hasil), 2)
        self.assertTrue(hasil[0].endswith("layar."))
        self.assertTrue(hasil[1].endswith("biru."))

    def test_singkatan_tidak_dipecah(self):
        hasil = tts.pecah_kalimat(
            "Ini dll. masih satu kalimat. No. 5 juga! Kok bisa?",
        )
        self.assertEqual(hasil, [
            "Ini dll. masih satu kalimat.",
            "No. 5 juga!",
            "Kok bisa?",
        ])

    def test_prefix_satu_baris_satu_sid(self):
        kalimat = tts.parse_naskah(
            "# komentar\nS01|Satu. Dua.\nS02|Tiga\n",
        )
        self.assertEqual(kalimat, [
            {"sid": "S01", "text": "Satu. Dua."},
            {"sid": "S02", "text": "Tiga"},
        ])

    def test_tanpa_prefix_id_otomatis(self):
        kalimat = tts.parse_naskah("Halo dunia.\n\nIni paragraf kedua? Ya.")
        self.assertEqual([k["sid"] for k in kalimat], ["S01", "S02", "S03"])
        self.assertEqual(kalimat[1]["text"], "Ini paragraf kedua?")

    def test_gabungan_tts_tanpa_id(self):
        kalimat = tts.parse_naskah("S01|Halo.\nS02|Dunia!")
        teks = " ".join(k["text"] for k in kalimat)
        self.assertEqual(teks, "Halo. Dunia!")
        self.assertNotIn("S01|", teks)


if __name__ == "__main__":
    unittest.main()
