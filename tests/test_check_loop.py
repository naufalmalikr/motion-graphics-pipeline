"""Unit tests for check_loop.py with synthetic frames (without Blender)."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_loop  # noqa: E402


class TestLoopCheck(unittest.TestCase):
    def _production(self, tmp: str, guard_same=True) -> Path:
        prod = Path(tmp)
        (prod / "03-plate").mkdir(parents=True)
        (prod / "04-audio").mkdir()
        (prod / "job.env").write_text(
            "TARGET_DUR=4\nFPS=30\n", encoding="utf-8")
        # N=120, guard=121.
        for n, color in ((1, (10, 20, 30)), (2, (12, 20, 30)),
                         (119, (200, 20, 30)), (120, (220, 20, 30)),
                         (121, (10, 20, 30) if guard_same else (90, 20, 30))):
            arr = np.full((24, 32, 3), color, dtype=np.uint8)
            Image.fromarray(arr).save(prod / "03-plate" / f"f_{n:04d}.png")
        return prod

    def _run(self, prod: Path, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = check_loop.main(["--production", str(prod), *args])
        return code, buf.getvalue()

    def test_identical_guard_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp)
            code, _ = self._run(prod)
            report = json.loads(
                (prod / "06-output" / "qa" / "seam.json").read_text())
        self.assertEqual(code, 0)
        self.assertTrue(report["ok"])
        self.assertEqual(report["identity"]["max"], 0)

    def test_different_guard_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp, guard_same=False)
            code, _ = self._run(prod)
            report = json.loads(
                (prod / "06-output" / "qa" / "seam.json").read_text())
        self.assertEqual(code, 1)
        self.assertFalse(report["ok"])
        self.assertEqual(report["defects"][0]["code"], "guard_beda")

    def test_missing_guard_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp)
            (prod / "03-plate" / "f_0121.png").unlink()
            code, _ = self._run(prod)
        self.assertEqual(code, 1)

    def test_range_sample_checks_guard_but_skips_seam_steps(self):
        """Gate 2 renders only A..B; the guard identity still decides."""
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp)
            # Sample range: only 1..2 exist among the video frames.
            for n in (119, 120):
                (prod / "03-plate" / f"f_{n:04d}.png").unlink()
            code, out = self._run(prod, "--range", "1-2")
            report = json.loads(
                (prod / "06-output" / "qa" / "seam.json").read_text())
        self.assertEqual(code, 0)
        self.assertTrue(report["ok"])
        # The guard is rendered at t=0, so its reference is always frame 1.
        self.assertEqual(report["guard_source_frame"], 1)
        self.assertEqual(report["sample_range"], [1, 2])
        self.assertEqual(report["identity"]["max"], 0)
        self.assertIsNone(report["steps"]["seam_N_1"])
        self.assertEqual(report["warnings"], [])
        self.assertIn("sample range: 1-2", out)

    def test_range_without_frame_1_cannot_prove_guard_identity(self):
        """A sample excluding frame 1 must fail loudly, not compare A with the guard."""
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp)
            (prod / "03-plate" / "f_0001.png").unlink()
            code, out = self._run(prod, "--range", "100-120")
        self.assertEqual(code, 1)
        self.assertIn("cannot prove guard identity", out)

    def test_bad_range_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp)
            code, _ = self._run(prod, "--range", "9-3")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
