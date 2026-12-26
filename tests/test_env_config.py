"""Unit tests for scripts/envfile.py (strict `.env` config).

Run from the repo root:
    .venv/bin/python -m unittest tests.test_env_config -v
"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(ROOT / "scripts"))

from envfile import (  # noqa: E402
    MACHINE_KEYS,
    TTS_KEYS,
    load_machine_env,
    read_env_file,
    tts_config,
)


class EnvFileTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.env = self.dir / ".env"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_env(self, text: str) -> Path:
        self.env.write_text(text, encoding="utf-8")
        return self.env

    def test_parser_handles_comments_quotes_and_export(self) -> None:
        self.write_env(
            "# a comment\n"
            "\n"
            "export TTS_ENGINE=edge\n"
            "OPENROUTER_VOICE='bram stok'\n"
            'PIPER_MODEL="id_ID-voice.onnx"\n'
            "EMPTY=\n"
        )
        value = read_env_file(self.env)
        self.assertEqual(value["TTS_ENGINE"], "edge")
        self.assertEqual(value["OPENROUTER_VOICE"], "bram stok")
        self.assertEqual(value["PIPER_MODEL"], "id_ID-voice.onnx")
        self.assertEqual(value["EMPTY"], "")

    def test_missing_file_is_empty(self) -> None:
        self.assertEqual(read_env_file(self.dir / "absent.env"), {})

    def test_tts_config_reads_file_and_ignores_environment(self) -> None:
        self.write_env(
            "TTS_ENGINE=piper\n"
            "OPENROUTER_MODEL=from-file/model\n"
            "PIPER_MODEL=file.onnx\n"
        )
        with mock.patch.dict(
            os.environ,
            {"TTS_ENGINE": "edge", "OPENROUTER_MODEL": "from-env/model"},
            clear=False,
        ):
            cfg = tts_config(self.dir)
        self.assertEqual(cfg["TTS_ENGINE"], "piper")
        self.assertEqual(cfg["OPENROUTER_MODEL"], "from-file/model")
        self.assertEqual(cfg["PIPER_MODEL"], "file.onnx")

    def test_tts_config_defaults(self) -> None:
        cfg = tts_config(self.dir)  # no .env at all
        self.assertEqual(cfg["TTS_ENGINE"], "openrouter")
        self.assertEqual(cfg["OPENROUTER_MODEL"], "fish-audio/s3-pro:free")
        self.assertEqual(cfg["OPENROUTER_VOICE"], "248cf6d6ff744c2ba09d379de5c118ae")
        self.assertEqual(cfg["OPENROUTER_LANGUAGE"], "id")
        self.assertEqual(cfg["OPENROUTER_REFERENCE_AUDIO"], "")
        self.assertEqual(cfg["PIPER_MODEL"], "id_ID-voice.onnx")
        self.assertEqual(cfg["OPENROUTER_API_KEY"], "")
        self.assertEqual(set(cfg), set(TTS_KEYS))

    def test_tts_config_reports_missing_openrouter_key(self) -> None:
        self.write_env("TTS_ENGINE=openrouter\n")
        cfg = tts_config(self.dir)
        self.assertEqual(cfg["TTS_ENGINE"], "openrouter")
        self.assertEqual(cfg["OPENROUTER_API_KEY"], "")

    def test_tts_config_keeps_api_key_from_file(self) -> None:
        self.write_env("OPENROUTER_API_KEY=test-key\n")
        self.assertEqual(tts_config(self.dir)["OPENROUTER_API_KEY"], "test-key")

    def test_load_machine_env_does_not_override_existing_chrome(self) -> None:
        self.write_env("CHROME=/from/dot-env\nPORT=9000\nTTS_ENGINE=edge\n")
        with mock.patch.dict(os.environ, {"CHROME": "/already/set"}, clear=False):
            os.environ.pop("PORT", None)
            applied = load_machine_env(self.dir)
            self.assertEqual(os.environ["CHROME"], "/already/set")
            self.assertEqual(os.environ["PORT"], "9000")
        self.assertEqual(applied, {"PORT": "9000"})

    def test_load_machine_env_ignores_empty_values(self) -> None:
        self.write_env("CHROME=\nPORT=\n")
        with mock.patch.dict(os.environ, {}, clear=False):
            for key in MACHINE_KEYS:
                os.environ.pop(key, None)
            applied = load_machine_env(self.dir)
            self.assertNotIn("CHROME", os.environ)
            self.assertNotIn("PORT", os.environ)
        self.assertEqual(applied, {})

    def test_load_machine_env_does_not_load_tts_keys(self) -> None:
        self.write_env("TTS_ENGINE=edge\nOPENROUTER_API_KEY=test-key\n")
        with mock.patch.dict(os.environ, {}, clear=False):
            for key in TTS_KEYS:
                os.environ.pop(key, None)
            load_machine_env(self.dir)
            for key in TTS_KEYS:
                self.assertNotIn(key, os.environ)


class EnvExampleTest(unittest.TestCase):
    def setUp(self) -> None:
        self.path = ROOT / ".env.example"
        self.text = self.path.read_text(encoding="utf-8")

    def test_example_has_required_keys(self) -> None:
        for key in (
            "TTS_ENGINE",
            "OPENROUTER_API_KEY",
            "OPENROUTER_MODEL",
            "OPENROUTER_VOICE",
            "OPENROUTER_LANGUAGE",
            "OPENROUTER_REFERENCE_AUDIO",
            "PIPER_MODEL",
        ):
            with self.subTest(key=key):
                self.assertIn(f"{key}=", self.text)

    def test_example_has_no_real_key(self) -> None:
        values = read_env_file(self.path)
        self.assertEqual(values.get("OPENROUTER_API_KEY", ""), "")
        self.assertNotIn("sk-or-v1-", self.text)
        self.assertNotIn("sk-", self.text)


if __name__ == "__main__":
    unittest.main()
