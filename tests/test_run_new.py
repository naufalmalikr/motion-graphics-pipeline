"""Unit tests for `run.py --new`, gate labels, and prerequisite messages.

Run from the repo root:
    python3 -m unittest tests.test_run_new -v

Does not run TTS, Blender, HyperFrames, or ffmpeg.
"""

import io
import tempfile
import unittest
import contextlib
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
                "02-blender/author.py",
                "02-three/index.html",
                "02-three/scene.js",
                "02-three/shots/s1.js",
                "02-three/beats.json",
                "05-overlay/build.py",
                "01-research/labels.json",
                "01-research/storyboard.md",
                "01-research/models.json",
            ):
                with self.subTest(rel=rel):
                    self.assertTrue((target / rel).is_file(), rel)

            # The retired Blender render path must not be copied back in.
            for rel in ("02-blender/scene.py",
                        "02-blender/scene.py.example",
                        "template/02-blender/scene.py.example"):
                with self.subTest(rel=rel):
                    self.assertFalse((target / rel).exists(), rel)

            # build residue is never part of a production
            self.assertEqual(list(target.rglob("__pycache__")), [],
                             "a new production must not carry __pycache__")

            job_env = (target / "job.env").read_text(encoding="utf-8")
            self.assertIn("NAME=tes-judul", job_env)
            self.assertNotIn("NAME=production-title", job_env)
            # Only the NAME line is replaced; other values stay from the template.
            self.assertIn("AUTHOR=02-blender/author.py", job_env)
            self.assertNotIn("SCENE=", job_env)
            self.assertNotIn("SPP=", job_env)
            self.assertIn("PLATE_WIDTH=1080", job_env)
            self.assertIn("PLATE_HEIGHT=1920", job_env)
            self.assertIn("SUPERSAMPLE=1", job_env)
            self.assertIn("ANTIALIAS=1", job_env)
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
        (production / "02-blender" / "author.py").write_text(
            "# author\n", encoding="utf-8")
        three = production / "02-three"
        three.mkdir()
        for name in ("index.html", "scene.js", "beats.json"):
            (three / name).write_text("// x\n", encoding="utf-8")
        return production

    def test_stage_4_hint_is_the_webgl_path(self):
        """A missing GLB must point at stage 3 / Blender authoring, not a blend."""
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
            self.assertIn("02-three/assets/scene.glb", message)
            self.assertIn("blender -b --python 02-blender/author.py", message)
            self.assertNotIn("scene.blend", message)

    def test_missing_node_deps_name_npm_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            output = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), mock.patch.object(run, "node_module", return_value=None), \
                    redirect_stdout(output):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(production, [4], False)

            message = output.getvalue()
            self.assertIn("npm install", message)
            self.assertIn("node_modules/three", message)
            self.assertIn("node_modules/puppeteer-core", message)
            self.assertNotIn("scene.blend", message)

    def test_stage_4_requires_chrome_and_three_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)

            def which(name):
                # node is there, Chrome is not: the plate needs Chrome.
                return "/usr/bin/node" if name == "node" else None

            output = io.StringIO()
            with mock.patch.object(run.shutil, "which", side_effect=which), \
                    redirect_stdout(output):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(production, [4], False)

            message = output.getvalue()
            self.assertIn("google-chrome", message)
            self.assertIn("WebGL2", message)
            self.assertNotIn("scene.blend", message)

    def test_stage_3_warning_mentions_target_dur(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            output = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), mock.patch.object(
                run, "blender_version_problem", return_value=None
            ), redirect_stdout(output):
                run.check_prerequisites(production, [3], False)

            message = output.getvalue()
            self.assertIn("TARGET_DUR", message)
            self.assertIn("job.env", message)
            self.assertNotIn("8 detik", message)

    def test_stage_3_requires_author_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            (production / "02-blender" / "author.py").unlink()
            output = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), mock.patch.object(
                run, "blender_version_problem", return_value=None
            ), redirect_stdout(output):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(production, [3], False)

            message = output.getvalue()
            self.assertIn("02-blender/author.py", message)
            self.assertNotIn("scene.blend", message)

    def test_stage_3_rejects_an_old_blender(self):
        """Stage 3 authoring pins Blender >= 5.3.1."""
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            output = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), mock.patch.object(
                run, "blender_version_problem",
                return_value="  - Blender 5.3.1+ is required (found 4.5.16)",
            ), redirect_stdout(output):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(production, [3], False)

            message = output.getvalue()
            self.assertIn("Blender 5.3.1+ is required", message)
            self.assertIn("4.5.16", message)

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


class PlateCommandTest(unittest.TestCase):
    """`run.py --only 4 --range A-B` must not pass --range and --resume together.

    `02_render_plate.sh` hard-errors on that pair (they mean different things:
    continue a full plate vs replace a window), so the documented repair
    command used to fail with exit 1 before Chrome started.
    """

    def _cmd(self, frame_range):
        return run.plate_command(frame_range)

    def test_full_render_resumes(self):
        cmd = self._cmd(None)
        self.assertIn("--resume", cmd)
        self.assertNotIn("--range", cmd)

    def test_range_drops_resume(self):
        cmd = self._cmd("900-900")
        self.assertIn("--range", cmd)
        self.assertIn("900-900", cmd)
        self.assertNotIn("--resume", cmd)

    def test_never_both(self):
        for arg in (None, "1-60", "900-900"):
            with self.subTest(arg=arg):
                cmd = self._cmd(arg)
                self.assertFalse("--range" in cmd and "--resume" in cmd, cmd)


class Gate2CannotEvaluateTest(unittest.TestCase):
    """A Gate 2 that could not run must not exit 0.

    `check_qa_three` treated qa_three's exit 2 ("still.mjs/Chrome failed") as a
    warning and returned, so `run.py --only 3 --yes` printed DONE with a green
    Gate 2 after rendering no stills at all - the gate that exists to catch a
    broken scene before the expensive render silently passed.
    """

    def test_exit_2_is_a_hard_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp)
            fake = mock.patch.object(run.subprocess, "run",
                                     return_value=SimpleNamespace(returncode=2))
            with fake, contextlib.redirect_stdout(io.StringIO()), \
                    self.assertRaises(SystemExit) as caught:
                run.check_qa_three(production, "python", strict=False)
        self.assertEqual(caught.exception.code, 2)

    def test_exit_0_still_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(run.subprocess, "run",
                                   return_value=SimpleNamespace(returncode=0)), \
                    contextlib.redirect_stdout(io.StringIO()):
                run.check_qa_three(Path(tmp), "python", strict=False)


class StageThreeNeedsChromeTest(unittest.TestCase):
    """Stage 3 ends with Gate 2 stills, so it needs Chrome like stage 4 does.

    `check_prerequisites` only demanded Chrome when stage 4 was scheduled, so
    `--only 3` on a machine without it reached the renderer and failed late
    (and, before the Gate 2 fix, silently).
    """

    def test_only_3_requires_chrome(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp)
            (production / "02-blender").mkdir()
            (production / "02-blender" / "author.py").write_text("")
            # Everything except Chrome is present, so the exit must be about
            # Chrome and nothing else. (Returning None for node too would make
            # the test pass for the wrong reason.)
            present = {"blender": "/usr/bin/blender", "node": "/usr/bin/node"}
            with mock.patch.object(run.shutil, "which",
                                   side_effect=lambda n: present.get(n)), \
                    mock.patch.object(run, "blender_version_problem",
                                      return_value=None), \
                    mock.patch.object(run, "node_dependency_problems",
                                      return_value=[]), \
                    mock.patch.object(run, "chrome_binary",
                                      return_value=None), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit):
                    run.check_prerequisites(production, [3], skip_tts=False)
