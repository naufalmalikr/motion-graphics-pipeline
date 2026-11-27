"""Test `scripts/qa_frames.py` dengan fixture PNG sintetis.

Jalankan dari root repo:
    .venv/bin/python -m unittest tests.test_qa_frames -v
"""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "qa_frames.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "frames"


class QaFramesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.production = Path(self.tmp.name) / "produksi"
        self.plate = self.production / "03-plate"
        self.plate.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def copy_fixture(self, variant):
        for source in sorted((FIXTURES / variant).glob("f_*.png")):
            shutil.copy2(source, self.plate / source.name)

    def copy_frame_gelap(self, *names):
        """Salin frame hitam fixture `dark` (f_0004) ke nama lain."""
        source = FIXTURES / "dark" / "f_0004.png"
        for name in names:
            shutil.copy2(source, self.plate / name)

    def run_qa(self, *args):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--production", str(self.production), "--json", *args],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def test_frame_normal_tidak_suspect(self):
        self.copy_fixture("normal")
        data = self.run_qa()

        self.assertEqual(data["frame_count"], 6)
        self.assertEqual(data["suspect_count"], 0)
        self.assertEqual(data["critical_count"], 0)
        self.assertEqual(data["advisory_count"], 0)
        self.assertEqual(data["suspects"], [])
        self.assertEqual(data["crops"], [])

    def test_frame_gelap_terdeteksi(self):
        self.copy_fixture("dark")
        data = self.run_qa()

        self.assertEqual(data["suspect_count"], 1)
        self.assertEqual(data["critical_count"], 1)
        self.assertEqual(data["advisory_count"], 0)
        suspect = data["suspects"][0]
        self.assertEqual(suspect["frame"], "f_0004.png")
        self.assertEqual(suspect["kind"], "near_black")
        self.assertEqual(suspect["severity"], "critical")
        self.assertLess(suspect["mean"], 1.0)
        self.assertGreater(suspect["score"], data["threshold"])
        self.assertEqual(len(data["crops"]), 1)
        crop = Path(data["crops"][0]["path"])
        self.assertTrue(crop.is_file())
        self.assertTrue(crop.name.startswith("frame-suspect-"))

        scan = self.production / "06-output" / "qa" / "scan.json"
        self.assertTrue(scan.is_file())
        with scan.open(encoding="utf-8") as handle:
            laporan = json.load(handle)
        self.assertEqual(laporan["suspect_count"], 1)
        self.assertEqual(laporan["critical_count"], 1)
        self.assertEqual(laporan["advisory_count"], 0)

    def test_rangkaian_frame_hitam_terdeteksi(self):
        self.copy_fixture("dark")
        self.copy_frame_gelap("f_0003.png", "f_0005.png")
        data = self.run_qa()

        # Tiga frame hitam berurutan; tetangganya sama, jadi deteksi delta
        # tidak mungkin menemukannya. near-black harus tetap menangkap semua.
        self.assertEqual(data["critical_count"], 3)
        self.assertEqual(data["advisory_count"], 0)
        self.assertEqual(data["suspect_count"], 3)
        frames = sorted(item["frame"] for item in data["suspects"])
        self.assertEqual(frames, ["f_0003.png", "f_0004.png", "f_0005.png"])
        for item in data["suspects"]:
            self.assertEqual(item["kind"], "near_black")
            self.assertEqual(item["severity"], "critical")

    def test_frame_hitam_pertama_terdeteksi(self):
        self.copy_fixture("normal")
        self.copy_frame_gelap("f_0001.png")
        data = self.run_qa()

        # Frame tepi tidak punya dua tetangga, jadi hanya near-black yang bisa
        # menangkapnya.
        self.assertEqual(data["critical_count"], 1)
        self.assertEqual(data["suspect_count"], 1)
        suspect = data["suspects"][0]
        self.assertEqual(suspect["frame"], "f_0001.png")
        self.assertEqual(suspect["kind"], "near_black")
        self.assertIsNone(suspect["diff_left"])

    def test_delta_tetangga_hanya_advisory(self):
        from PIL import Image  # qa_frames sendiri butuh Pillow

        self.copy_fixture("normal")
        path = self.plate / "f_0004.png"
        with Image.open(path) as image:
            terang = Image.eval(image.convert("L"), lambda v: min(255, v + 100))
        terang.save(path)

        data = self.run_qa()

        # Cerah, bukan near-black: hanya delta tetangga yang menandai.
        self.assertEqual(data["critical_count"], 0)
        self.assertEqual(data["advisory_count"], 1)
        self.assertEqual(data["suspect_count"], 1)
        suspect = data["suspects"][0]
        self.assertEqual(suspect["frame"], "f_0004.png")
        self.assertEqual(suspect["kind"], "delta")
        self.assertEqual(suspect["severity"], "advisory")

    def test_cache_dipakai_ulang(self):
        self.copy_fixture("normal")
        first = self.run_qa()
        self.assertEqual(first["cache"]["computed"], 6)
        self.assertEqual(first["cache"]["reused"], 0)

        second = self.run_qa()
        self.assertEqual(second["cache"]["computed"], 0)
        self.assertEqual(second["cache"]["reused"], 6)
        self.assertEqual(second["suspect_count"], 0)

    def test_frame_tidak_ada_exit_1(self):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--production", str(self.production), "--json"],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 1)
        self.assertIn("tidak ada frame", proc.stderr)


if __name__ == "__main__":
    unittest.main()
