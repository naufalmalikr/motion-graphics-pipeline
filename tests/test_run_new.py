"""Uji unit `run.py --new`, Gate label, dan pesan prasyarat.

Jalankan dari root repo:
    python3 -m unittest tests.test_run_new -v

Tidak menjalankan TTS, Blender, HyperFrames, atau ffmpeg.
"""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import run


class UjiBuatProduksi(unittest.TestCase):
    def test_template_disalin_complete_and_name_diisi(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            produksi = root / "production"
            with mock.patch.object(run, "ROOT", root), \
                    mock.patch.object(run, "PRODUCTIONS", produksi), \
                    redirect_stdout(io.StringIO()):
                tujuan = run.create_production("tes judul")

            self.assertEqual(tujuan, produksi / "tes-judul")
            self.assertTrue(tujuan.is_dir())

            for rel in (
                "CHECKPOINTS.md",
                "report.md",
                "job.env",
                "02-blender/scene.py",
                "05-overlay/build.py",
                "01-research/labels.json",
                "01-research/storyboard.md",
                "01-research/models.json",
            ):
                with self.subTest(rel=rel):
                    self.assertTrue((tujuan / rel).is_file(), rel)

            job_env = (tujuan / "job.env").read_text(encoding="utf-8")
            self.assertIn("NAME=tes-judul", job_env)
            self.assertNotIn("NAME=judul-produksi", job_env)
            # Hanya baris NAME yang diganti; nilai lain tetap dari template.
            self.assertIn("SCENE=02-blender/scene.py", job_env)
            self.assertIn("TARGET_DUR=60", job_env)
            self.assertIn("AUDIO_PREP=1", job_env)
            self.assertIn("BRAND_GUARD=1", job_env)
            self.assertIn("SFX_DEFAULT=1", job_env)

            # Kit SFX lokal ikut tersalin; cue music.json baru dibuat nanti.
            self.assertTrue(
                (tujuan / "05-overlay" / "assets" / "sfx"
                 / "tick-label.wav").is_file()
            )
            self.assertTrue(
                (tujuan / "05-overlay" / "assets" / "sfx"
                 / "thump-punch.wav").is_file()
            )

            # music.json.example tetap contoh, tidak di-rename jadi music.json.
            self.assertTrue(
                (tujuan / "05-overlay" / "music.json.example").is_file()
            )
            self.assertFalse((tujuan / "05-overlay" / "music.json").exists())


class UjiCekLabelOverlay(unittest.TestCase):
    def _production(self, tmp: str) -> Path:
        produksi = Path(tmp) / "produksi"
        (produksi / "01-research").mkdir(parents=True)
        return produksi

    def test_without_labels_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._production(tmp)
            keluaran = io.StringIO()
            with redirect_stdout(keluaran):
                with self.assertRaises(SystemExit) as ctx:
                    run.check_overlay_labels(produksi, "python")

            self.assertEqual(ctx.exception.code, 1)
            pesan = keluaran.getvalue()
            self.assertIn("labels.json", pesan)
            self.assertIn("--strict", pesan)
            self.assertIn("wajib", pesan)

    def test_labels_ada_keep_run_cek_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._production(tmp)
            (produksi / "01-research" / "labels.json").write_text(
                "{}\n", encoding="utf-8"
            )
            palsu = SimpleNamespace(returncode=0)
            with mock.patch.object(
                run.subprocess, "run", return_value=palsu
            ) as panggil, redirect_stdout(io.StringIO()):
                run.check_overlay_labels(produksi, "python")

            cmd = panggil.call_args.args[0]
            self.assertEqual(cmd[:2], ["python", str(run.SCRIPTS / "check_labels.py")])
            self.assertIn("--production", cmd)
            self.assertIn("--strict", cmd)


class UjiCekPrasyarat(unittest.TestCase):
    def _production(self, tmp: str) -> Path:
        produksi = Path(tmp) / "produksi"
        (produksi / "02-blender").mkdir(parents=True)
        (produksi / "02-blender" / "scene.py").write_text(
            "# scene\n", encoding="utf-8")
        return produksi

    def test_hint_stage_4_use_scene_production(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._production(tmp)
            keluaran = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(keluaran):
                with self.assertRaises(SystemExit) as ctx:
                    run.check_prerequisites(produksi, [4], False)

            self.assertEqual(ctx.exception.code, 1)
            pesan = keluaran.getvalue()
            self.assertIn("blender -b --python 02-blender/scene.py", pesan)

    def test_hint_stage_4_mengikuti_scene_rel(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._production(tmp)
            keluaran = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(keluaran):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(
                        produksi, [4], False,
                        scene_rel="02-blender/scene-khusus.py",
                    )

            self.assertIn(
                "blender -b --python 02-blender/scene-khusus.py",
                keluaran.getvalue(),
            )

    def test_warning_stage_3_sebut_target_dur(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._production(tmp)
            keluaran = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(keluaran):
                run.check_prerequisites(produksi, [3], False)

            pesan = keluaran.getvalue()
            self.assertIn("TARGET_DUR", pesan)
            self.assertIn("job.env", pesan)
            self.assertNotIn("8 detik", pesan)

    def test_message_stage_2_use_150_158_word(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._production(tmp)
            keluaran = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(keluaran):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(produksi, [2], False)

            pesan = keluaran.getvalue()
            self.assertIn("150-158 kata", pesan)
            self.assertNotIn("95-130", pesan)


class UjiAlurMainBuild(unittest.TestCase):
    """Pastikan tahap 6 memakai build.py produksi, bukan konten cadangan."""

    def test_build_overlay_production_called(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        produksi = root / "production" / "uji"
        for sub in ("01-research", "05-overlay", "06-output"):
            (produksi / sub).mkdir(parents=True)
        build = produksi / "05-overlay" / "build.py"
        build.write_text("# build\n", encoding="utf-8")

        tahap = []
        gate_label = []

        def fake_run(nomor, nama, cmd, cwd, env, rekaman):
            tahap.append((nomor, list(cmd)))
            return rekaman.add_stage(
                nomor, nama, cmd, run.now_iso(), run.now_iso(), 0.01,
            )

        def fake_check_labels(production, py):
            gate_label.append(True)

        with mock.patch.object(run, "use_venv"), \
                mock.patch.object(run, "select_production",
                                  return_value=produksi), \
                mock.patch.object(run, "ensure_overlay_assets"), \
                mock.patch.object(run, "check_prerequisites"), \
                mock.patch.object(run, "check_production_brand"), \
                mock.patch.object(run, "prepare_default_sfx"), \
                mock.patch.object(run, "check_overlay_labels",
                                  side_effect=fake_check_labels), \
                mock.patch.object(run, "run", side_effect=fake_run), \
                mock.patch.object(run, "ROOT", root), \
                mock.patch.object(run.sys, "argv",
                                  ["run.py", "uji", "--only", "6", "--yes"]), \
                mock.patch.object(run.sys.stdin, "isatty",
                                  return_value=True), \
                redirect_stdout(io.StringIO()):
            run.main()

        self.assertEqual(gate_label, [True])
        self.assertEqual(len(tahap), 1)
        self.assertEqual(tahap[0][0], 6)
        self.assertEqual(tahap[0][1][1], str(build))


if __name__ == "__main__":
    unittest.main()
