"""Unit test helper AUDIO_PREP di scripts/04_tts_align.py.

Nama file diawali angka, jadi modul tidak bisa diimpor dengan `import`
biasa; gunakan importlib.util.spec_from_file_location. Tes ini tidak
menjalankan ffmpeg/TTS.
"""

import importlib.util
import os
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SKRIP = ROOT / "scripts" / "04_tts_align.py"
RGB = ROOT / "production" / "kenapa-layar-rgb-printer-cmy"


def muat_modul_tts():
    spec = importlib.util.spec_from_file_location("tts_align_04", SKRIP)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


class TestAudioPrep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 04_tts_align.py memanggil production_root() saat diimpor; arahkan
        # ke produksi RGB supaya import tidak berhenti.
        cls.patch_mgp = mock.patch.dict(
            os.environ, {"MGP_PRODUCTION": str(RGB)}, clear=False
        )
        cls.patch_mgp.start()
        cls.modul = muat_modul_tts()

    @classmethod
    def tearDownClass(cls):
        cls.patch_mgp.stop()

    def test_nilai_aktif(self):
        for nilai in ("1", "true", "yes", "on", ""):
            with self.subTest(nilai=nilai):
                self.assertTrue(self.modul.prep_aktif(nilai))

    def test_nilai_mati(self):
        for nilai in ("0", "false", "no", "off"):
            with self.subTest(nilai=nilai):
                self.assertFalse(self.modul.prep_aktif(nilai))

    def test_nilai_tidak_peka_huruf_besar_kecil(self):
        self.assertTrue(self.modul.prep_aktif(" TRUE "))
        self.assertFalse(self.modul.prep_aktif(" Off "))

    def test_pesan_jumlah_kata(self):
        pesan = self.modul.pesan_jumlah_kata

        level, teks = pesan(114)
        self.assertEqual(level, "warn")
        self.assertIn("di bawah target 115", teks)

        level, teks = pesan(135)
        self.assertEqual(level, "info")
        self.assertIn("di dalam target", teks)

        level, teks = pesan(150)
        self.assertEqual(level, "info")
        self.assertIn("di atas target", teks)
        self.assertIn("hard fail 150", teks)

        level, teks = pesan(151)
        self.assertEqual(level, "warn")
        self.assertIn("hard fail 150", teks)
        self.assertIn("persetujuan manusia", teks)

    def test_default_baca_job_env(self):
        # Tanpa override environment, AUDIO_PREP=1 di job.env produksi RGB
        # yang dipakai lewat jobcfg.
        with mock.patch.dict(os.environ, {"AUDIO_PREP": ""}, clear=False):
            self.assertTrue(self.modul.audio_prep_aktif())

    def test_environment_menang_atas_job_env(self):
        with mock.patch.dict(os.environ, {"AUDIO_PREP": "0"}, clear=False):
            self.assertFalse(self.modul.audio_prep_aktif())

    def test_jobcfg_gagal_tetap_default_aktif(self):
        with mock.patch.object(
            self.modul, "muat_jobcfg", side_effect=SystemExit("rusak")
        ):
            with mock.patch.dict(os.environ, {"AUDIO_PREP": ""}, clear=False):
                self.assertTrue(self.modul.audio_prep_aktif())


if __name__ == "__main__":
    unittest.main()
