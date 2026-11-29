"""Unit tests for `run.py --new`, gate labels, and prerequisite messages.

Run from the repo root:
    python3 -m unittest tests.test_run_new -v

Does not run TTS, Blender, HyperFrames, or ffmpeg.
"""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import run


class CreateProductionTest(unittest.TestCase):
    def test_template_copied_complete_and_name_filled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            production = root / "production"
            with mock.patch.object(run, "ROOT", root), \
                    mock.patch.object(run, "PRODUCTIONS", production), \
                    redirect_stdout(io.StringIO()):
                target = run.create_production("tes judul")

            self.assertEqual(target, production / "tes-judul")
            self.assertTrue(target.is_dir())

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
                    self.assertTrue((target / rel).is_file(), rel)

            job_env = (target / "job.env").read_text(encoding="utf-8")
            self.assertIn("NAME=tes-judul", job_env)
            self.assertNotIn("NAME=production-title", job_env)
            # Only the NAME line is replaced; other values stay from the template.
            self.assertIn("SCENE=02-blender/scene.py", job_env)
            self.assertIn("TARGET_DUR=60", job_env)
            self.assertIn("AUDIO_PREP=1", job_env)
            self.assertIn("BRAND_GUARD=1", job_env)
            self.assertIn("SFX_DEFAULT=1", job_env)

            # The local SFX kit is copied too; a new music.json cue comes later.
            self.assertTrue(
                (target / "05-overlay" / "assets" / "sfx"
                 / "tick-label.wav").is_file()
            )
            self.assertTrue(
                (target / "05-overlay" / "assets" / "sfx"
                 / "thump-punch.wav").is_file()
            )

            # music.json.example stays an example, not renamed to music.json.
            self.assertTrue(
                (target / "05-overlay" / "music.json.example").is_file()
            )
            self.assertFalse((target / "05-overlay" / "music.json").exists())


class CheckOverlayLabelsTest(unittest.TestCase):
    def _production(self, tmp: str) -> Path:
        production = Path(tmp) / "produksi"
        (production / "01-research").mkdir(parents=True)
        return production

    def test_without_labels_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            output = io.StringIO()
            with redirect_stdout(output):
                with self.assertRaises(SystemExit) as ctx:
                    run.check_overlay_labels(production, "python")

            self.assertEqual(ctx.exception.code, 1)
            message = output.getvalue()
            self.assertIn("labels.json", message)
            self.assertIn("--strict", message)
            self.assertIn("required", message)

    def test_labels_present_still_runs_strict_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            (production / "01-research" / "labels.json").write_text(
                "{}\n", encoding="utf-8"
            )
            fake = SimpleNamespace(returncode=0)
            with mock.patch.object(
                run.subprocess, "run", return_value=fake
            ) as called, redirect_stdout(io.StringIO()):
                run.check_overlay_labels(production, "python")

            cmd = called.call_args.args[0]
            self.assertEqual(cmd[:2], ["python", str(run.SCRIPTS / "check_labels.py")])
            self.assertIn("--production", cmd)
            self.assertIn("--strict", cmd)


class CheckPrerequisitesTest(unittest.TestCase):
    def _production(self, tmp: str) -> Path:
        production = Path(tmp) / "produksi"
        (production / "02-blender").mkdir(parents=True)
        (production / "02-blender" / "scene.py").write_text(
            "# scene\n", encoding="utf-8")
        return production

    def test_stage_4_hint_uses_production_scene(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            output = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(output):
                with self.assertRaises(SystemExit) as ctx:
                    run.check_prerequisites(production, [4], False)

            self.assertEqual(ctx.exception.code, 1)
            message = output.getvalue()
            self.assertIn("blender -b --python 02-blender/scene.py", message)

    def test_stage_4_hint_follows_scene_rel(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            output = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(output):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(
                        production, [4], False,
                        scene_rel="02-blender/scene-khusus.py",
                    )

            self.assertIn(
                "blender -b --python 02-blender/scene-khusus.py",
                output.getvalue(),
            )

    def test_stage_3_warning_mentions_target_dur(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            output = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(output):
                run.check_prerequisites(production, [3], False)

            message = output.getvalue()
            self.assertIn("TARGET_DUR", message)
            self.assertIn("job.env", message)
            self.assertNotIn("8 detik", message)

    def test_stage_2_message_uses_150_158_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            output = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(output):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(production, [2], False)

            message = output.getvalue()
            self.assertIn("150-158 words", message)
            self.assertNotIn("95-130", message)


class MainBuildFlowTest(unittest.TestCase):
    """Ensure stage 6 uses the production build.py, not fallback content."""

    def test_production_overlay_build_called(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        production = root / "production" / "uji"
        for sub in ("01-research", "05-overlay", "06-output"):
            (production / sub).mkdir(parents=True)
        build = production / "05-overlay" / "build.py"
        build.write_text("# build\n", encoding="utf-8")

        stage = []
        gate_label = []

        def fake_run(number, name, cmd, cwd, env, recording):
            stage.append((number, list(cmd)))
            return recording.add_stage(
                number, name, cmd, run.now_iso(), run.now_iso(), 0.01,
            )

        def fake_check_labels(production, py):
            gate_label.append(True)

        with mock.patch.object(run, "use_venv"), \
                mock.patch.object(run, "select_production",
                                  return_value=production), \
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
        self.assertEqual(len(stage), 1)
        self.assertEqual(stage[0][0], 6)
        self.assertEqual(stage[0][1][1], str(build))


if __name__ == "__main__":
    unittest.main()
