"""Tests for run.py config plumbing (strict `.env`, CHROME, production list)."""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import run  # noqa: E402


def make_production(root: Path) -> Path:
    (root / "01-research").mkdir(parents=True)
    (root / "05-overlay").mkdir(parents=True)
    (root / "01-research" / "narration.txt").write_text(
        "S01|Halo.", encoding="utf-8",
    )
    return root


class CheckPrerequisitesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.production = make_production(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run(self, cfg: dict, skip_tts: bool = False) -> tuple[int | None, str]:
        output = io.StringIO()
        code = None
        with mock.patch.object(run, "tts_config", return_value=cfg), \
                contextlib.redirect_stdout(output):
            try:
                run.check_prerequisites(
                    self.production, [2], skip_tts=skip_tts,
                )
            except SystemExit as exc:
                code = exc.code
        return code, output.getvalue()

    def test_missing_openrouter_key_is_reported(self) -> None:
        code, text = self._run(
            {"TTS_ENGINE": "openrouter", "OPENROUTER_API_KEY": ""},
        )
        self.assertEqual(code, 1)
        self.assertIn("OPENROUTER_API_KEY is empty", text)
        self.assertIn(".env", text)

    def test_invalid_engine_is_reported(self) -> None:
        code, text = self._run(
            {"TTS_ENGINE": "mystery", "OPENROUTER_API_KEY": "x"},
        )
        self.assertEqual(code, 1)
        self.assertIn("TTS_ENGINE='mystery' is not valid", text)

    def test_skip_tts_does_not_require_a_key(self) -> None:
        (self.production / "04-audio").mkdir()
        (self.production / "04-audio" / "narration.wav").write_bytes(b"")
        code, text = self._run(
            {"TTS_ENGINE": "openrouter", "OPENROUTER_API_KEY": ""},
            skip_tts=True,
        )
        self.assertIsNone(code)
        self.assertNotIn("OPENROUTER_API_KEY is empty", text)


class ChromeBinaryTest(unittest.TestCase):
    def test_chrome_env_accepts_a_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            exe = Path(tmp) / "my-chrome"
            exe.write_text("#!/bin/sh\n", encoding="utf-8")
            exe.chmod(0o755)
            with mock.patch.dict(os.environ, {"CHROME": str(exe)}):
                self.assertEqual(run.chrome_binary(), str(exe))

    def test_chrome_env_accepts_a_command_name(self) -> None:
        with mock.patch.dict(os.environ, {"CHROME": "sh"}), \
                mock.patch("run.shutil.which", return_value="/usr/bin/sh"):
            self.assertEqual(run.chrome_binary(), "/usr/bin/sh")

    def test_chrome_env_missing_returns_none(self) -> None:
        with mock.patch.dict(os.environ, {"CHROME": "no-such-chrome-xyz"}):
            self.assertIsNone(run.chrome_binary())


class ListProductionsTest(unittest.TestCase):
    def test_only_folders_with_research_and_overlay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            make_production(base / "real-film")
            (base / "stale-output").mkdir()
            (base / "stale-output" / "03-plate").mkdir()
            with mock.patch.object(run, "PRODUCTIONS", base):
                names = [p.name for p in run.list_productions()]
        self.assertEqual(names, ["real-film"])


if __name__ == "__main__":
    unittest.main()
