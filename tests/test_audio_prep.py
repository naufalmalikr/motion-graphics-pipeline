"""Unit tests for the AUDIO_PREP helper in scripts/04_tts_align.py.

The file name starts with a digit, so the module cannot be imported with a
plain `import`; use importlib.util.spec_from_file_location. These tests do not
run ffmpeg/TTS.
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
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestAudioPrep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 04_tts_align.py calls production_root() at import time; point it at
        # the selftest fixture so the import does not stop.
        cls.patch_mgp = mock.patch.dict(
            os.environ, {"MGP_PRODUCTION": str(FIXTURE)}, clear=False
        )
        cls.patch_mgp.start()
        cls.module = load_tts_module()

    @classmethod
    def tearDownClass(cls):
        cls.patch_mgp.stop()

    def test_value_active(self):
        for value in ("1", "true", "yes", "on", ""):
            with self.subTest(value=value):
                self.assertTrue(self.module.prep_enabled(value))

    def test_value_off(self):
        for value in ("0", "false", "no", "off"):
            with self.subTest(value=value):
                self.assertFalse(self.module.prep_enabled(value))

    def test_value_case_insensitive(self):
        self.assertTrue(self.module.prep_enabled(" TRUE "))
        self.assertFalse(self.module.prep_enabled(" Off "))

    def test_message_count_word(self):
        message = self.module.word_count_message

        level, text = message(149)
        self.assertEqual(level, "warn")
        self.assertIn("di bawah target 150", text)

        level, text = message(158)
        self.assertEqual(level, "info")
        self.assertIn("di dalam target", text)

        level, text = message(160)
        self.assertEqual(level, "info")
        self.assertIn("di atas target", text)
        self.assertIn("hard fail 165", text)

        level, text = message(166)
        self.assertEqual(level, "warn")
        self.assertIn("hard fail 165", text)
        self.assertIn("persetujuan manusia", text)

    def test_default_read_job_env(self):
        # Without an environment override, AUDIO_PREP=1 in the fixture job.env
        # is used through jobcfg.
        with mock.patch.dict(os.environ, {"AUDIO_PREP": ""}, clear=False):
            self.assertTrue(self.module.audio_prep_enabled())

    def test_environment_wins_over_job_env(self):
        with mock.patch.dict(os.environ, {"AUDIO_PREP": "0"}, clear=False):
            self.assertFalse(self.module.audio_prep_enabled())

    def test_jobcfg_failure_keeps_default_active(self):
        with mock.patch.object(
            self.module, "load_jobcfg", side_effect=SystemExit("rusak")
        ):
            with mock.patch.dict(os.environ, {"AUDIO_PREP": ""}, clear=False):
                self.assertTrue(self.module.audio_prep_enabled())


if __name__ == "__main__":
    unittest.main()
