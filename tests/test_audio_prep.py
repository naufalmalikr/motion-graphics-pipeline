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
SCRIPT_PATH = ROOT / "scripts" / "04_tts_align.py"
FIXTURE = ROOT / "tests" / "fixtures" / "selftest"


def load_tts_module():
    spec = importlib.util.spec_from_file_location("tts_align_04", SCRIPT_PATH)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


class TestAudioPrep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 04_tts_align.py memanggil production_root() saat diimpor; arahkan
        # ke fixture selftest supaya import tidak berhenti.
        cls.patch_mgp = mock.patch.dict(
            os.environ, {"MGP_PRODUCTION": str(FIXTURE)}, clear=False
        )
        cls.patch_mgp.start()
        cls.modul = load_tts_module()

    @classmethod
    def tearDownClass(cls):
        cls.patch_mgp.stop()

    def test_value_active(self):
        for nilai in ("1", "true", "yes", "on", ""):
            with self.subTest(nilai=nilai):
                self.assertTrue(self.modul.prep_enabled(nilai))

    def test_value_off(self):
        for nilai in ("0", "false", "no", "off"):
            with self.subTest(nilai=nilai):
                self.assertFalse(self.modul.prep_enabled(nilai))

    def test_value_tidak_peka_huruf_large_small(self):
        self.assertTrue(self.modul.prep_enabled(" TRUE "))
        self.assertFalse(self.modul.prep_enabled(" Off "))

    def test_message_count_word(self):
        pesan = self.modul.word_count_message

        level, teks = pesan(149)
        self.assertEqual(level, "warn")
        self.assertIn("di bawah target 150", teks)

        level, teks = pesan(158)
        self.assertEqual(level, "info")
        self.assertIn("di dalam target", teks)

        level, teks = pesan(160)
        self.assertEqual(level, "info")
        self.assertIn("di atas target", teks)
        self.assertIn("hard fail 165", teks)

        level, teks = pesan(166)
        self.assertEqual(level, "warn")
        self.assertIn("hard fail 165", teks)
        self.assertIn("persetujuan manusia", teks)

    def test_default_read_job_env(self):
        # Tanpa override environment, AUDIO_PREP=1 di job.env fixture
        # yang dipakai lewat jobcfg.
        with mock.patch.dict(os.environ, {"AUDIO_PREP": ""}, clear=False):
            self.assertTrue(self.modul.audio_prep_enabled())

    def test_environment_menang_top_job_env(self):
        with mock.patch.dict(os.environ, {"AUDIO_PREP": "0"}, clear=False):
            self.assertFalse(self.modul.audio_prep_enabled())

    def test_jobcfg_gagal_keep_default_active(self):
        with mock.patch.object(
            self.modul, "load_jobcfg", side_effect=SystemExit("rusak")
        ):
            with mock.patch.dict(os.environ, {"AUDIO_PREP": ""}, clear=False):
                self.assertTrue(self.modul.audio_prep_enabled())


if __name__ == "__main__":
    unittest.main()
