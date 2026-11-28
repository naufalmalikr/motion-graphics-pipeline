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

RGB = ROOT / "production" / "kenapa-layar-rgb-printer-cmy"
SKRIP = ROOT / "scripts" / "jobcfg.py"


class BasisJobCfg(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "04-audio").mkdir()

        # Jangan biarkan environment mesin mengubah hasil tes.
        self.patch_env = mock.patch.dict(os.environ, {}, clear=False)
        self.patch_env.start()
        for kunci in jobcfg.URUTAN:
            os.environ.pop(kunci, None)

    def tearDown(self):
        self.patch_env.stop()
        self.tmp.cleanup()

    def tulis_job_env(self, **nilai) -> Path:
        path = self.dir / "job.env"
        path.write_text(
            "\n".join(f"{k}={v}" for k, v in nilai.items()) + "\n",
            encoding="utf-8",
        )
        return path

    def tulis_words(self, data) -> Path:
        path = self.dir / "04-audio" / "words.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


class TestPrioritas(BasisJobCfg):
    def test_environment_menang_atas_file(self):
        self.tulis_job_env(FPS=30, TAIL="0.4", OFFSET="0.0")
        os.environ["FPS"] = "24"
        os.environ["TAIL"] = "1.25"

        cfg = jobcfg.muat(self.dir)

        self.assertEqual(cfg["FPS"], 24)
        self.assertEqual(cfg["TAIL"], 1.25)
        self.assertEqual(cfg["OFFSET"], 0.0)

    def test_file_menang_atas_default(self):
        self.tulis_job_env(FPS=25, SPP=32, CAPTION_MAX_WORDS=7)

        cfg = jobcfg.muat(self.dir)

        self.assertEqual(cfg["FPS"], 25)
        self.assertEqual(cfg["SPP"], 32)
        self.assertEqual(cfg["CAPTION_MAX_WORDS"], 7)
        # Yang tidak ada di file tetap default.
        self.assertEqual(cfg["CAPTION_MAX_CHARS"], 34)

    def test_brand_guard_default_lama_nonaktif(self):
        # Produksi lama harus tetap bisa direproduksi; template baru set 1.
        self.assertIn("BRAND_GUARD", jobcfg.URUTAN)
        self.assertEqual(jobcfg.DEFAULTS["BRAND_GUARD"], "0")
        self.assertIn("SFX_DEFAULT", jobcfg.URUTAN)
        self.assertEqual(jobcfg.DEFAULTS["SFX_DEFAULT"], "0")
        self.assertEqual(jobcfg.DEFAULTS["TOPBAR_LABEL"], "SAINS")

    def test_audio_prep_ada_di_urutan_dan_default_aktif(self):
        self.assertIn("AUDIO_PREP", jobcfg.URUTAN)
        self.assertEqual(jobcfg.DEFAULTS["AUDIO_PREP"], "1")

        # Temp production tanpa job.env: default harus tetap aktif.
        cfg = jobcfg.muat(self.dir)

        self.assertEqual(cfg["AUDIO_PREP"], "1")
        self.assertIsInstance(cfg["AUDIO_PREP"], str)

    def test_komentar_dan_kutip_diabaikan(self):
        (self.dir / "job.env").write_text(
            "# komentar\n"
            "\n"
            "FPS='25'\n"
            'NAME="judul dua kata"\n'
            "SPP=8  \n",
            encoding="utf-8",
        )

        cfg = jobcfg.muat(self.dir)

        self.assertEqual(cfg["FPS"], 25)
        self.assertEqual(cfg["NAME"], "judul dua kata")
        self.assertEqual(cfg["SPP"], 8)


class TestShell(BasisJobCfg):
    def test_shell_aman_di_quote(self):
        nama = "judul 'aneh' $HOME ; rm -rf /"
        self.tulis_job_env(NAME=nama, FPS=30)

        cfg = jobcfg.muat(self.dir)
        keluaran = "\n".join(jobcfg.baris_shell(cfg))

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

    def test_cli_shell_dan_key(self):
        self.tulis_job_env(NAME="dua kata", TARGET_DUR=45)

        shell = subprocess.run(
            [sys.executable, str(SKRIP), "--production", str(self.dir),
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
            [sys.executable, str(SKRIP), "--production", str(self.dir),
             "--key", "DUR"],
            capture_output=True, text=True, check=True, cwd=str(ROOT),
        ).stdout.strip()
        self.assertEqual(kunci_dur, "45.0")


class TestSchemaWords(BasisJobCfg):
    def test_schema_lama_dur_dari_kata_terakhir(self):
        self.tulis_job_env(OFFSET="0.2", TAIL="0.4")
        self.tulis_words([
            {"word": "satu", "start": 0.0, "end": 1.0},
            {"word": "dua", "start": 1.0, "end": 2.5},
        ])

        cfg = jobcfg.muat(self.dir)

        self.assertAlmostEqual(cfg["DUR"], 3.1)
        self.assertEqual(cfg["FRAMES"], 93)
        self.assertEqual(cfg["words"]["schema"], "lama")
        self.assertEqual(cfg["words"]["count"], 2)
        self.assertAlmostEqual(cfg["words"]["dur"], 2.5)

    def test_schema_baru_dur_dari_meta(self):
        self.tulis_job_env(TAIL="0.4")
        self.tulis_words({
            "dur": 10.0,
            "offset": 0.0,
            "tail": 0.4,
            "sentences": [{"sid": "S01", "text": "Halo.", "start": 0.0,
                           "end": 10.0}],
            "words": [{"sid": "S01", "word": "Halo", "start": 0.0,
                       "end": 0.5}],
        })

        cfg = jobcfg.muat(self.dir)

        self.assertAlmostEqual(cfg["DUR"], 10.4)
        self.assertEqual(cfg["FRAMES"], 312)
        self.assertEqual(cfg["words"]["schema"], "baru")
        self.assertEqual(cfg["words"]["count"], 1)

    def test_tanpa_words_json_pakai_target_dur(self):
        self.tulis_job_env(TARGET_DUR=45, FPS=30)

        cfg = jobcfg.muat(self.dir)

        self.assertEqual(cfg["DUR"], 45.0)
        self.assertEqual(cfg["FRAMES"], 1350)
        self.assertIsNone(cfg["words"])

    def test_frames_pembulatan(self):
        self.tulis_job_env(FPS=30, OFFSET="0.0", TAIL="0.0")
        self.tulis_words([
            {"word": "a", "start": 0.0, "end": 2.517},
        ])

        cfg = jobcfg.muat(self.dir)

        self.assertAlmostEqual(cfg["DUR"], 2.517)
        # 2.517 * 30 = 75.51 → 76
        self.assertEqual(cfg["FRAMES"], 76)


class TestNilaiCaptionDisetujui(unittest.TestCase):
    """Selftest dan template harus memakai 300/54 yang disetujui manusia."""

    def test_caption_bottom_dan_topbar_300_54(self):
        berkas = (
            ROOT / "tests" / "fixtures" / "selftest" / "job.env",
            ROOT / "template" / "job.env.example",
        )
        for path in berkas:
            with self.subTest(path=str(path.relative_to(ROOT))):
                nilai = jobcfg.baca_env_file(path)
                self.assertEqual(nilai["CAPTION_BOTTOM"], "300")
                self.assertEqual(nilai["TOPBAR_TOP"], "54")


class TestProduksiRgb(unittest.TestCase):
    def setUp(self):
        self.patch_env = mock.patch.dict(os.environ, {}, clear=False)
        self.patch_env.start()
        for kunci in jobcfg.URUTAN:
            os.environ.pop(kunci, None)

    def tearDown(self):
        self.patch_env.stop()

    def test_angka_produksi_rgb(self):
        cfg = jobcfg.muat(RGB)

        self.assertEqual(cfg["FPS"], 30)
        # Produksi RGB memakai TAIL=0.134 (bukan default 0.4) supaya DUR
        # tetap cocok dengan plate 1804 frame yang sudah dirender:
        #   0.0 + 59.999 + 0.134 = 60.133 dtk -> 1804 frame.
        self.assertAlmostEqual(cfg["TAIL"], 0.134)
        self.assertAlmostEqual(cfg["DUR"], 60.133, places=3)
        self.assertEqual(cfg["FRAMES"], 1804)
        self.assertEqual(cfg["CAPTION_MAX_WORDS"], 6)
        self.assertEqual(cfg["CAPTION_MAX_CHARS"], 34)
        self.assertEqual(cfg["CAPTION_BOTTOM"], 300)
        self.assertEqual(cfg["TOPBAR_TOP"], 54)
        self.assertEqual(cfg["SPP"], 16)
        self.assertEqual(cfg["AUDIO_PREP"], "1")
        self.assertEqual(cfg["words"]["count"], 124)

    def test_tail_words_json_selaras_job_env(self):
        cfg = jobcfg.muat(RGB)
        words = json.loads(
            (RGB / "04-audio" / "words.json").read_text(encoding="utf-8")
        )

        self.assertAlmostEqual(words["tail"], cfg["TAIL"])
        self.assertAlmostEqual(words["tail"], 0.134)


if __name__ == "__main__":
    unittest.main()
