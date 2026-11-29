"""Unit test check_loop.py dengan frame sintetis (tanpa Blender)."""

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


class TestCekLoop(unittest.TestCase):
    def _production(self, tmp: str, guard_sama=True) -> Path:
        prod = Path(tmp)
        (prod / "03-plate").mkdir(parents=True)
        (prod / "04-audio").mkdir()
        (prod / "job.env").write_text(
            "TARGET_DUR=4\nFPS=30\n", encoding="utf-8")
        # N=120, guard=121.
        for n, warna in ((1, (10, 20, 30)), (2, (12, 20, 30)),
                         (119, (200, 20, 30)), (120, (220, 20, 30)),
                         (121, (10, 20, 30) if guard_sama else (90, 20, 30))):
            arr = np.full((24, 32, 3), warna, dtype=np.uint8)
            Image.fromarray(arr).save(prod / "03-plate" / f"f_{n:04d}.png")
        return prod

    def _jalan(self, prod: Path, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            kode = check_loop.main(["--production", str(prod), *args])
        return kode, buf.getvalue()

    def test_guard_identik_lulus(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp)
            kode, _ = self._jalan(prod)
            laporan = json.loads(
                (prod / "06-output" / "qa" / "seam.json").read_text())
        self.assertEqual(kode, 0)
        self.assertTrue(laporan["ok"])
        self.assertEqual(laporan["identity"]["max"], 0)

    def test_guard_diff_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp, guard_sama=False)
            kode, _ = self._jalan(prod)
            laporan = json.loads(
                (prod / "06-output" / "qa" / "seam.json").read_text())
        self.assertEqual(kode, 1)
        self.assertFalse(laporan["ok"])
        self.assertEqual(laporan["defects"][0]["code"], "guard_beda")

    def test_guard_hilang_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = self._production(tmp)
            (prod / "03-plate" / "f_0121.png").unlink()
            kode, _ = self._jalan(prod)
        self.assertEqual(kode, 1)


if __name__ == "__main__":
    unittest.main()
