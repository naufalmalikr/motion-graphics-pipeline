"""Functional tests for the `render.mjs --resume` gate.

Run from the repo root:
    .venv/bin/python -m unittest tests.test_render_resume -v

The gate exists so a resume can never splice two rasterisations into one plate.
It used to accept:
  - a non-empty but truncated PNG (a 400-byte file still has a valid IHDR), and
  - a frame rendered at another width/height/antialias, because only the frame
    count, fps, supersample and scene hash were compared.

These tests drive the real renderer with `--dry-run`, which resolves the gate
and exits before Chrome starts, so they need `node` but no GPU.
"""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RENDER = ROOT / "scripts" / "three" / "render.mjs"
PROD = ROOT / "production" / "kenapa-belakang-ac-jendela-panas-3js"
SCENE = PROD / "02-three"
PLATE = PROD / "03-plate"

FIRST, LAST = 30, 39


def have_fixture() -> bool:
    # `production/` is ignored on main; a stale 03-plate output folder can
    # survive a branch switch while the tracked scene sources are absent.
    # Require a tracked scene file so the test skips on a pipeline-only
    # checkout instead of failing on a half-present fixture.
    return (
        RENDER.is_file()
        and (SCENE / "index.html").is_file()
        and all(
            (PLATE / f"f_{n:04d}.png").is_file() for n in (FIRST, 30, LAST)
        )
    )


@unittest.skipUnless(shutil.which("node") and have_fixture(),
                     "needs node and the production fixture")
class ResumeGateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="resume-gate-"))
        self.plate = self.tmp / "03-plate"
        self.plate.mkdir()
        for n in range(FIRST, LAST + 1):
            shutil.copy2(PLATE / f"f_{n:04d}.png", self.plate / f"f_{n:04d}.png")
        manifest = json.loads((PLATE / "manifest.json").read_text())
        manifest.update(first=FIRST, last=LAST, frames=LAST - FIRST + 1)
        (self.plate / "manifest.json").write_text(json.dumps(manifest, indent=1))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_resume(self, *extra):
        """Resolve the gate only: --dry-run exits before Chrome is launched."""
        return subprocess.run(
            ["node", str(RENDER), "--scene", str(SCENE),
             "--out", str(self.plate), "--first", str(FIRST),
             "--last", str(LAST), "--resume", "--dry-run", *extra],
            cwd=ROOT, capture_output=True, text=True, timeout=180,
        )

    def test_complete_plate_resumes_without_rendering(self):
        proc = self.run_resume()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Nothing rendered", proc.stdout)

    def test_truncated_frame_is_rejected(self):
        # A 400-byte prefix keeps a valid IHDR and non-zero size, which is
        # exactly what the old `exists()` check accepted.
        target = self.plate / f"f_{FIRST + 2:04d}.png"
        data = target.read_bytes()[:400]
        target.write_bytes(data)
        proc = self.run_resume()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(f"({FIRST + 2})", proc.stdout,
                      "the truncated frame must be re-rendered")
        self.assertNotIn("Nothing rendered", proc.stdout)

    def test_frame_of_another_size_is_rejected(self):
        target = self.plate / f"f_{FIRST + 3:04d}.png"
        Image = __import__("PIL.Image", fromlist=["Image"])
        Image.open(target).resize((540, 960)).save(target)
        proc = self.run_resume()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(f"({FIRST + 3})", proc.stdout,
                      "the wrong-size frame must be re-rendered")
        self.assertNotIn("Nothing rendered", proc.stdout)

    def test_width_mismatch_refuses_to_resume(self):
        proc = self.run_resume("--width", "540", "--height", "960")
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("width 1080", proc.stderr)

    def test_antialias_mismatch_refuses_to_resume(self):
        proc = self.run_resume("--antialias", "0")
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("antialias", proc.stderr)

    def test_last_mismatch_refuses_to_resume(self):
        proc = self.run_resume("--last", str(LAST + 1))
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("last", proc.stderr)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(shutil.which("node") and have_fixture(),
                     "needs node and the production fixture")
class GuardFieldTest(unittest.TestCase):
    """The manifest must not call an arbitrary last frame the guard.

    `guard_frame: LAST` labelled a 30-39 fixture's frame 39 as the seam frame,
    which reads as a verified loop that was never rendered. The guard is only
    part of a render that starts at 1 and ends at VIDEO_LAST + 1.
    """

    def manifest_line(self, *args):
        proc = subprocess.run(
            ["node", str(RENDER), "--scene", str(SCENE), "--out",
             "/tmp/opencode/guard-field-test", "--dry-run", *args],
            cwd=ROOT, capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        line = [l for l in proc.stdout.splitlines() if "guard_frame" in l]
        self.assertTrue(line, proc.stdout)
        return line[0]

    def test_full_range_reports_the_guard(self):
        line = self.manifest_line("--first", "1", "--last", "1813")
        self.assertIn("guard_frame=1813", line)
        self.assertIn("video_frames=1812", line)

    def test_partial_range_has_no_guard(self):
        line = self.manifest_line("--first", str(FIRST), "--last", str(LAST))
        self.assertIn("guard_frame=null", line)
        self.assertIn(f"video_frames={LAST - FIRST + 1}", line)

    def test_video_only_range_has_no_guard(self):
        line = self.manifest_line("--first", "1", "--last", "1812")
        self.assertIn("guard_frame=null", line)
        self.assertIn("video_frames=1812", line)
