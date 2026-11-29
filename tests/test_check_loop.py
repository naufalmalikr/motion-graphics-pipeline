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


if __name__ == "__main__":
    unittest.main()
