"""Unit tests for scripts/jobcfg.py (no new dependencies).

Run from the repo root:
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


class JobCfgBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "04-audio").mkdir()

        # Do not let the machine environment change the test result.
        self.patch_env = mock.patch.dict(os.environ, {}, clear=False)
        self.patch_env.start()
        for key in jobcfg.JOB_KEYS:
            os.environ.pop(key, None)

    def tearDown(self):
        self.patch_env.stop()
        self.tmp.cleanup()

    def write_job_env(self, **value) -> Path:
        path = self.dir / "job.env"
        path.write_text(
            "\n".join(f"{k}={v}" for k, v in value.items()) + "\n",
            encoding="utf-8",
        )
        return path

    def write_words(self, data) -> Path:
        path = self.dir / "04-audio" / "words.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


class TestPriority(JobCfgBase):
    def test_environment_wins_over_file(self):
        self.write_job_env(FPS=30, TAIL="0.4", OFFSET="0.0")
        os.environ["FPS"] = "24"
        os.environ["TAIL"] = "1.25"

        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["FPS"], 24)
        self.assertEqual(cfg["TAIL"], 1.25)
        self.assertEqual(cfg["OFFSET"], 0.0)

    def test_file_wins_over_default(self):
        self.write_job_env(FPS=25, SUPERSAMPLE=2, CAPTION_MAX_WORDS=7)

        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["FPS"], 25)
        self.assertEqual(cfg["SUPERSAMPLE"], 2)
        self.assertEqual(cfg["CAPTION_MAX_WORDS"], 7)
        # Values not in the file stay at the default.
        self.assertEqual(cfg["CAPTION_MAX_CHARS"], 34)

    def test_brand_guard_and_sfx_default_active(self):
        self.assertIn("BRAND_GUARD", jobcfg.JOB_KEYS)
        self.assertEqual(jobcfg.DEFAULTS["BRAND_GUARD"], "1")
        self.assertIn("SFX_DEFAULT", jobcfg.JOB_KEYS)
        self.assertEqual(jobcfg.DEFAULTS["SFX_DEFAULT"], "1")

    def test_audio_prep_in_order_and_default_active(self):
        self.assertIn("AUDIO_PREP", jobcfg.JOB_KEYS)
        self.assertEqual(jobcfg.DEFAULTS["AUDIO_PREP"], "1")

        # Temp production without job.env: the default must stay active.
        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["AUDIO_PREP"], "1")
        self.assertIsInstance(cfg["AUDIO_PREP"], str)

    def test_comment_and_quotes_ignored(self):
        (self.dir / "job.env").write_text(
            "# komentar\n"
            "\n"
            "FPS='25'\n"
            'NAME="judul dua kata"\n'
            "SUPERSAMPLE=2  \n",
            encoding="utf-8",
        )

        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["FPS"], 25)
        self.assertEqual(cfg["NAME"], "judul dua kata")
        self.assertEqual(cfg["SUPERSAMPLE"], 2)


class TestShell(JobCfgBase):
    def test_shell_safe_with_quotes(self):
        name = "judul 'aneh' $HOME ; rm -rf /"
        self.write_job_env(NAME=name, FPS=30)

        cfg = jobcfg.load(self.dir)
        output = "\n".join(jobcfg.shell_lines(cfg))

        result = {}
        for line in output.splitlines():
            clip = shlex.split(line)
            self.assertEqual(len(clip), 1, line)
            key, value = clip[0].split("=", 1)
            result[key] = value

        self.assertEqual(result["NAME"], name)
        self.assertEqual(result["FPS"], "30")
        self.assertEqual(result["DUR"], "60.0")
        self.assertEqual(result["FRAMES"], "1800")
        self.assertEqual(result["RENDER_FRAMES"], "1801")

    def test_cli_shell_and_key(self):
        self.write_job_env(NAME="dua kata", TARGET_DUR=45)

        shell = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--production", str(self.dir),
             "--shell"],
            capture_output=True, text=True, check=True, cwd=str(ROOT),
        ).stdout
        value = {}
        for line in shell.splitlines():
            key, content = shlex.split(line)[0].split("=", 1)
            value[key] = content

        self.assertEqual(value["NAME"], "dua kata")
        self.assertEqual(value["TARGET_DUR"], "45.0")

        key_dur = subprocess.run(
            [sys.executable, str(SCRIPT_PATH), "--production", str(self.dir),
             "--key", "DUR"],
            capture_output=True, text=True, check=True, cwd=str(ROOT),
        ).stdout.strip()
        self.assertEqual(key_dur, "45.0")


class TestPlateKeys(JobCfgBase):
    """AUTHOR replaces SCENE; plate size/quality are job.env numbers."""

    def test_author_defined_and_scene_gone(self):
        self.assertIn("AUTHOR", jobcfg.JOB_KEYS)
        self.assertEqual(jobcfg.DEFAULTS["AUTHOR"], "02-blender/author.py")
        self.assertNotIn("SCENE", jobcfg.DEFAULTS)
        self.assertNotIn("SCENE", jobcfg.JOB_KEYS)
        self.assertNotIn("SPP", jobcfg.DEFAULTS)
        self.assertNotIn("SPP", jobcfg.JOB_KEYS)

    def test_template_job_env_uses_the_new_keys_only(self):
        value = jobcfg.read_env_file(ROOT / "template" / "job.env.example")
        self.assertEqual(value["AUTHOR"], "02-blender/author.py")
        self.assertEqual(value["PLATE_WIDTH"], "1080")
        self.assertEqual(value["PLATE_HEIGHT"], "1920")
        self.assertEqual(value["SUPERSAMPLE"], "1")
        self.assertEqual(value["ANTIALIAS"], "1")
        self.assertNotIn("SCENE", value)
        self.assertNotIn("SPP", value)

    def test_shell_exports_the_plate_keys(self):
        # 02_render_plate.sh reads these with `jobcfg --key`; they must exist
        # for every production, including one with no job.env yet.
        cfg = jobcfg.load(self.dir)
        result = {}
        for line in jobcfg.shell_lines(cfg):
            key, content = shlex.split(line)[0].split("=", 1)
            result[key] = content
        for key in ("AUTHOR", "PLATE_WIDTH", "PLATE_HEIGHT",
                    "SUPERSAMPLE", "ANTIALIAS"):
            with self.subTest(key=key):
                self.assertIn(key, result)
        self.assertNotIn("SCENE", result)
        self.assertNotIn("SPP", result)

    def test_plate_defaults_are_ints(self):
        cfg = jobcfg.load(self.dir)

        self.assertEqual(cfg["PLATE_WIDTH"], 1080)
        self.assertEqual(cfg["PLATE_HEIGHT"], 1920)
        self.assertEqual(cfg["SUPERSAMPLE"], 1)
        self.assertEqual(cfg["ANTIALIAS"], 1)
        for key in ("PLATE_WIDTH", "PLATE_HEIGHT", "SUPERSAMPLE",
                    "ANTIALIAS"):
            self.assertIsInstance(cfg[key], int, key)

    def test_plate_values_from_file(self):
        self.write_job_env(PLATE_WIDTH=270, PLATE_HEIGHT=480,
                           SUPERSAMPLE=2, ANTIALIAS=0)

        cfg = jobcfg.load(self.dir)

        self.assertEqual((cfg["PLATE_WIDTH"], cfg["PLATE_HEIGHT"]),
                         (270, 480))
        self.assertEqual(cfg["SUPERSAMPLE"], 2)
        self.assertEqual(cfg["ANTIALIAS"], 0)

    def test_supersample_zero_rejected(self):
        self.write_job_env(SUPERSAMPLE=0)
        with self.assertRaises(ValueError) as ctx:
            jobcfg.load(self.dir)
        self.assertIn("SUPERSAMPLE", str(ctx.exception))

    def test_antialias_other_than_0_or_1_rejected(self):
        self.write_job_env(ANTIALIAS=2)
        with self.assertRaises(ValueError) as ctx:
            jobcfg.load(self.dir)
        self.assertIn("ANTIALIAS", str(ctx.exception))

    def test_plate_size_must_be_positive(self):
        self.write_job_env(PLATE_WIDTH=0)
        with self.assertRaises(ValueError) as ctx:
            jobcfg.load(self.dir)
        self.assertIn("PLATE_WIDTH", str(ctx.exception))


class TestWordsSchema(JobCfgBase):
    def test_new_schema_dur_from_meta(self):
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

    def test_frames_rounding(self):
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
        # 2.517 * 30 = 75.51 -> 76
        self.assertEqual(cfg["FRAMES"], 76)


class TestApprovedCaptionValue(unittest.TestCase):
    """The selftest and template must use the human-approved 300."""

    def test_caption_bottom_300(self):
        file = (
            ROOT / "tests" / "fixtures" / "selftest" / "job.env",
            ROOT / "template" / "job.env.example",
        )
        for path in file:
            with self.subTest(path=str(path.relative_to(ROOT))):
                value = jobcfg.read_env_file(path)
                self.assertEqual(value["CAPTION_BOTTOM"], "300")


if __name__ == "__main__":
    unittest.main()
