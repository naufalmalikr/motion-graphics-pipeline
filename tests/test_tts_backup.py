"""Backup behaviour for stage-2 audio in scripts/04_tts_align.py.

Stage 2 must not overwrite an existing take: old narration audio is renamed
to *.backup-N.wav first. These tests exercise the helper only; no TTS or
ffmpeg runs.

The file name starts with a digit, so the module cannot be imported with a
plain `import`; use importlib.util.spec_from_file_location.
"""

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT / "scripts" / "04_tts_align.py"
FIXTURE = ROOT / "tests" / "fixtures" / "selftest"


def load_tts_module():
    spec = importlib.util.spec_from_file_location("tts_align_04_backup", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestAudioBackup(unittest.TestCase):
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

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.raw = self.dir / "narration.wav"
        self.clean = self.dir / "narration-clean.wav"

    def tearDown(self):
        self._tmp.cleanup()

    def test_renames_pair_and_preserves_content(self):
        self.raw.write_bytes(b"raw-take")
        self.clean.write_bytes(b"clean-take")

        backups = self.module.backup_audio([self.raw, self.clean])

        self.assertEqual(
            [path.name for path in backups],
            ["narration.backup-1.wav", "narration-clean.backup-1.wav"],
        )
        self.assertFalse(self.raw.exists())
        self.assertFalse(self.clean.exists())
        self.assertEqual(
            (self.dir / "narration.backup-1.wav").read_bytes(), b"raw-take"
        )
        self.assertEqual(
            (self.dir / "narration-clean.backup-1.wav").read_bytes(),
            b"clean-take",
        )

    def test_existing_backup_is_never_overwritten(self):
        self.raw.write_bytes(b"raw-take-2")
        self.clean.write_bytes(b"clean-take-2")
        (self.dir / "narration.backup-1.wav").write_bytes(b"raw-take-1")
        (self.dir / "narration-clean.backup-1.wav").write_bytes(b"clean-take-1")

        backups = self.module.backup_audio([self.raw, self.clean])

        self.assertEqual(
            [path.name for path in backups],
            ["narration.backup-2.wav", "narration-clean.backup-2.wav"],
        )
        self.assertEqual(
            (self.dir / "narration.backup-1.wav").read_bytes(), b"raw-take-1"
        )
        self.assertEqual(
            (self.dir / "narration-clean.backup-1.wav").read_bytes(),
            b"clean-take-1",
        )

    def test_number_follows_highest_existing_backup(self):
        self.raw.write_bytes(b"raw-take")
        self.clean.write_bytes(b"clean-take")
        (self.dir / "narration.backup-2.wav").write_bytes(b"raw-take-1")

        backups = self.module.backup_audio([self.raw, self.clean])

        self.assertEqual(
            [path.name for path in backups],
            ["narration.backup-3.wav", "narration-clean.backup-3.wav"],
        )
        self.assertEqual(
            (self.dir / "narration.backup-2.wav").read_bytes(), b"raw-take-1"
        )

    def test_single_existing_file_is_backed_up(self):
        self.clean.write_bytes(b"clean-take")

        backups = self.module.backup_audio([self.raw, self.clean])

        self.assertEqual(
            [path.name for path in backups],
            ["narration-clean.backup-1.wav"],
        )
        self.assertFalse(self.raw.exists())

    def test_no_audio_is_a_no_op(self):
        self.assertEqual(self.module.backup_audio([self.raw, self.clean]), [])
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_unrelated_file_is_left_alone(self):
        other = self.dir / "music.wav"
        other.write_bytes(b"music")
        self.raw.write_bytes(b"raw-take")

        self.module.backup_audio([self.raw, self.clean])

        self.assertEqual(other.read_bytes(), b"music")


if __name__ == "__main__":
    unittest.main()
