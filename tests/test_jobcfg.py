"""Unit test untuk scripts/jobcfg.py (tanpa dependensi baru).

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_jobcfg -v
"""

import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import jobcfg  # noqa: E402

SCRIPT_PATH = ROOT / "scripts" / "jobcfg.py"


class BasisJobCfg(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "04-audio").mkdir()

        # Jangan biarkan environment mesin mengubah hasil tes.
        self.patch_env = mock.patch.dict(os.environ, {}, clear=False)
        self.patch_env.start()
        for kunci in jobcfg.JOB_KEYS:
            os.environ.pop(kunci, None)

    def tearDown(self):
        self.patch_env.stop()
        self.tmp.cleanup()

    def write_job_env(self, **nilai) -> Path:
        path = self.dir / "job.env"
        path.write_text(
            "\n".join(f"{k}={v}" for k, v in nilai.items()) + "\n",
            encoding="utf-8",
        )
        return path

    def write_words(self, data) -> Path:
        path = self.dir / "04-audio" / "words.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


class TestPrioritas(BasisJobCfg):
    def test_environment_menang_top_file(self):
        self.write_job_env(FPS=30, TAIL="0.4", OFFSET="0.0")
        os.environ["FPS"] = "24"
        os.environ["TAIL"] = "1.25"

        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["FPS"], 24)
        self.assertEqual(cfg["TAIL"], 1.25)
        self.assertEqual(cfg["OFFSET"], 0.0)

    def test_file_menang_top_default(self):
        self.write_job_env(FPS=25, SPP=32, CAPTION_MAX_WORDS=7)

        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["FPS"], 25)
        self.assertEqual(cfg["SPP"], 32)
        self.assertEqual(cfg["CAPTION_MAX_WORDS"], 7)
        # Yang tidak ada di file tetap default.
        self.assertEqual(cfg["CAPTION_MAX_CHARS"], 34)

    def test_brand_guard_and_sfx_default_active(self):
        self.assertIn("BRAND_GUARD", jobcfg.JOB_KEYS)
        self.assertEqual(jobcfg.DEFAULTS["BRAND_GUARD"], "1")
        self.assertIn("SFX_DEFAULT", jobcfg.JOB_KEYS)
        self.assertEqual(jobcfg.DEFAULTS["SFX_DEFAULT"], "1")

    def test_audio_prep_ada_at_order_and_default_active(self):
        self.assertIn("AUDIO_PREP", jobcfg.JOB_KEYS)
        self.assertEqual(jobcfg.DEFAULTS["AUDIO_PREP"], "1")

        # Temp production tanpa job.env: default harus tetap aktif.
        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["AUDIO_PREP"], "1")
        self.assertIsInstance(cfg["AUDIO_PREP"], str)

    def test_comment_and_kutip_ignored(self):
        (self.dir / "job.env").write_text(
            "# komentar\n"
            "\n"
            "FPS='25'\n"
            'NAME="judul dua kata"\n'
            "SPP=8  \n",
            encoding="utf-8",
        )

        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["FPS"], 25)
        self.assertEqual(cfg["NAME"], "judul dua kata")
        self.assertEqual(cfg["SPP"], 8)


class TestShell(BasisJobCfg):
    def test_shell_safe_at_quote(self):
        nama = "judul 'aneh' $HOME ; rm -rf /"
        self.write_job_env(NAME=nama, FPS=30)

        cfg = jobcfg.load(self.dir)
        keluaran = "\n".join(jobcfg.shell_lines(cfg))

        hasil = {}
        for baris in keluaran.splitlines():
            potongan = shlex.split(baris)
            self.assertEqual(len(potongan), 1, baris)
            kunci, nilai = potongan[0].split("=", 1)
            hasil[kunci] = nilai

        self.assertEqual(hasil["NAME"], nama)
        self.assertEqual(hasil["FPS"], "30")
        self.assertEqual(hasil["DUR"], "60.0")
        self.assertEqual(hasil["FRAMES"], "1800")
        self.assertEqual(hasil["RENDER_FRAMES"], "1801")

    def test_cli_shell_and_key(self):
        self.write_job_env(NAME="dua kata", TARGET_DUR=45)

        shell = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--production", str(self.dir),
             "--shell"],
            capture_output=True, text=True, check=True, cwd=str(ROOT),
        ).stdout
        nilai = {}
        for baris in shell.splitlines():
            kunci, isi = shlex.split(baris)[0].split("=", 1)
            nilai[kunci] = isi

        self.assertEqual(nilai["NAME"], "dua kata")
        self.assertEqual(nilai["TARGET_DUR"], "45.0")

        kunci_dur = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--production", str(self.dir),
             "--key", "DUR"],
            capture_output=True, text=True, check=True, cwd=str(ROOT),
        ).stdout.strip()
        self.assertEqual(kunci_dur, "45.0")


class TestSchemaWords(BasisJobCfg):
    def test_schema_new_dur_from_meta(self):
        self.write_job_env(TAIL="0.4")
        self.write_words({
            "dur": 10.0,
            "offset": 0.0,
            "tail": 0.4,
            "sentences": [{"sid": "S01", "text": "Halo.", "start": 0.0,
                           "end": 10.0}],
            "words": [{"sid": "S01", "word": "Halo", "start": 0.0,
                       "end": 0.5}],
        })

        cfg = jobcfg.load(self.dir)

        self.assertAlmostEqual(cfg["DUR"], 10.4)
        self.assertEqual(cfg["FRAMES"], 312)
        self.assertEqual(cfg["RENDER_FRAMES"], 313)
        self.assertEqual(cfg["words"]["count"], 1)

    def test_without_words_json_use_target_dur(self):
        self.write_job_env(TARGET_DUR=45, FPS=30)

        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["DUR"], 45.0)
        self.assertEqual(cfg["FRAMES"], 1350)
        self.assertIsNone(cfg["words"])

    def test_frames_pembulatan(self):
        self.write_job_env(FPS=30, OFFSET="0.0", TAIL="0.0")
        self.write_words({
            "dur": 2.517,
            "sentences": [{"sid": "S01", "text": "a", "start": 0.0,
                           "end": 2.517}],
            "words": [{"sid": "S01", "word": "a", "start": 0.0,
                       "end": 2.517}],
        })

        cfg = jobcfg.load(self.dir)

        self.assertAlmostEqual(cfg["DUR"], 2.517)
        # 2.517 * 30 = 75.51 → 76
        self.assertEqual(cfg["FRAMES"], 76)


class TestNilaiCaptionDisetujui(unittest.TestCase):
    """Selftest dan template harus memakai 300 yang disetujui manusia."""

    def test_caption_bottom_300(self):
        berkas = (
            ROOT / "tests" / "fixtures" / "selftest" / "job.env",
            ROOT / "template" / "job.env.example",
        )
        for path in berkas:
            with self.subTest(path=str(path.relative_to(ROOT))):
                nilai = jobcfg.read_env_file(path)
                self.assertEqual(nilai["CAPTION_BOTTOM"], "300")


if __name__ == "__main__":
    unittest.main()
