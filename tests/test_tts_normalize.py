"""Spoken-form normalization for the winner OpenRouter TTS (Fish S3 Pro).

Run from the repo root:
    .venv/bin/python -m unittest tests.test_tts_normalize -v
"""

import base64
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
    spec = importlib.util.spec_from_file_location("tts_align_04_norm", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestTtsNormalize(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patch_mgp = mock.patch.dict(
            os.environ, {"MGP_PRODUCTION": str(FIXTURE)}, clear=False
        )
        cls.patch_mgp.start()
        cls.module = load_tts_module()

    @classmethod
    def tearDownClass(cls):
        cls.patch_mgp.stop()

    def test_numbers_and_dash_become_spoken(self):
        out = self.module.normalize_tts_text(
            "Harga 12,5 persen dari Rp4.750.000 - murah."
        )
        self.assertEqual(
            out,
            "Harga dua belas koma lima persen dari empat juta tujuh ratus "
            "lima puluh ribu rupiah, murah.",
        )

    def test_email_and_inline_tags_are_kept(self):
        out = self.module.normalize_tts_text(
            "[serious] Kirim ke admin@nusantara.co.id [pause] sekarang ."
        )
        self.assertEqual(
            out,
            "[serious] Kirim ke admin at nusantara titik co titik id "
            "[pause] sekarang.",
        )

    def test_plain_text_is_unchanged(self):
        self.assertEqual(
            self.module.normalize_tts_text("Titiknya cuma merah, hijau, biru."),
            "Titiknya cuma merah, hijau, biru.",
        )

    def test_inline_tag_routing(self):
        supports = self.module.inline_tags_supported
        self.assertTrue(supports("openrouter", "fish-audio/s3-pro:free"))
        self.assertTrue(supports("openrouter", "heygen/v2"))
        self.assertFalse(supports("edge", "fish-audio/s3-pro:free"))
        self.assertFalse(supports("openrouter", "openai/gpt-4o-mini-tts"))

    def test_reference_audio_payload_replaces_voice(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            audio = root / "sample.wav"
            audio.write_bytes(b"RIFF-sample")
            (root / "sample.txt").write_text(
                "Halo, ini contoh.\n", encoding="utf-8"
            )
            refs = self.module.load_reference_audio(str(audio), root=root)
            self.assertEqual(
                refs[0]["input_audio"]["data"],
                "data:audio/wav;base64,"
                + base64.b64encode(b"RIFF-sample").decode("ascii"),
            )
            self.assertEqual(
                refs[1], {"type": "text", "text": "Halo, ini contoh."}
            )
            payload = self.module.openrouter_payload(
                "Teks baru", "fish-audio/s3-pro:free", "toren",
                {"OPENROUTER_REFERENCE_AUDIO": str(audio)}, "id",
            )
            self.assertEqual(payload["input_references"], refs)
            self.assertNotIn("voice", payload)
            plain = self.module.openrouter_payload(
                "Teks baru", "fish-audio/s3-pro:free", "toren",
                {"OPENROUTER_REFERENCE_AUDIO": ""}, "id",
            )
            self.assertEqual(plain["voice"], "toren")
            self.assertNotIn("input_references", plain)

    def test_reference_audio_requires_sibling_transcript(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "sample.wav").write_bytes(b"RIFF-sample")
            with self.assertRaises(SystemExit):
                self.module.load_reference_audio("sample.wav", root=root)


if __name__ == "__main__":
    unittest.main()
