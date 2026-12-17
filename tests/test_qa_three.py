"""Unit tests for `scripts/qa_three.py` — pure functions only.

Run from the repo root:
    .venv/bin/python -m unittest tests.test_qa_three -v

No Chrome, no three, no Blender: these tests cover the still plan (framing
from the timeline), the near-black threshold that must match `qa_frames.py`,
the 3×4 colour grid, and the critical/advisory classification on generated
PNGs.
"""

import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import qa_frames  # noqa: E402
import qa_three  # noqa: E402


def timeline() -> dict:
    return {
        "schema": 1,
        "total": 6.0,
        "fps": 30,
        "shots": [
            {
                "shot": "s1", "start": 0.0, "dur": 3.0,
                "sids": [
                    {"sid": "S01", "start": 0.0, "end": 1.4, "offset": 0.0},
                    {"sid": "S02", "start": 1.4, "end": 3.0, "offset": 1.4},
                ],
            },
            {
                "shot": "s2", "start": 3.0, "dur": 3.0,
                "sids": [
                    {"sid": "S03", "start": 3.0, "end": 4.4, "offset": 0.0},
                    {"sid": "S04", "start": 4.4, "end": 6.0, "offset": 1.4},
                ],
            },
        ],
    }


class TestThresholds(unittest.TestCase):
    def test_near_black_matches_qa_frames(self):
        self.assertEqual(qa_three.NEAR_BLACK_MEAN, qa_frames.NEAR_BLACK_MEAN)
        self.assertEqual(qa_three.NEAR_BLACK_DARK_RATIO,
                         qa_frames.NEAR_BLACK_DARK_RATIO)
        self.assertEqual(qa_three.NEAR_BLACK_MEAN, 16.0)
        self.assertEqual(qa_three.NEAR_BLACK_DARK_RATIO, 0.98)

    def test_near_black_boundary(self):
        self.assertTrue(qa_three._is_near_black(
            {"mean": 16.0, "dark_ratio": 0.98}))
        self.assertFalse(qa_three._is_near_black(
            {"mean": 16.1, "dark_ratio": 0.98}))
        self.assertFalse(qa_three._is_near_black(
            {"mean": 16.0, "dark_ratio": 0.97}))


class TestStillPlan(unittest.TestCase):
    def plan(self, **kwargs):
        return qa_three.build_still_plan(
            timeline(), frames=180, render_frames=181, fps=30, **kwargs)

    def test_frame_from_time_matches_renderer(self):
        # render.mjs: t = (frame - 1) / fps
        self.assertEqual(qa_three.frame_from_time(0.0, 30), 1)
        self.assertEqual(qa_three.frame_from_time(1.0, 30), 31)
        self.assertEqual(qa_three.frame_from_time(3.0, 30), 91)

    def test_contains_frame_one_last_and_guard(self):
        frames = [item["frame"] for item in self.plan()]
        self.assertIn(1, frames)
        self.assertIn(180, frames)
        self.assertIn(181, frames)

    def test_every_sid_start_is_a_still(self):
        by_sid = {item["sid"]: item for item in self.plan() if item["sid"]}
        self.assertEqual(set(by_sid), {"S01", "S02", "S03", "S04"})
        self.assertEqual(by_sid["S01"]["frame"], 1)
        self.assertEqual(by_sid["S02"]["frame"], 43)   # 1.4 s
        self.assertEqual(by_sid["S03"]["frame"], 91)   # 3.0 s
        self.assertEqual(by_sid["S04"]["frame"], 133)  # 4.4 s

    def test_sid_start_between_frames_lands_inside_the_beat(self):
        # A cut at 1.413 s: frame 43 is 1.4 s (before the beat), frame 44 is
        # 1.4333 s (inside it). The still must not sample the previous shot.
        data = timeline()
        data["shots"][0]["sids"][1].update(start=1.413, offset=1.413)
        items = qa_three.build_still_plan(data, 180, 181, 30)
        by_sid = {item["sid"]: item for item in items if item["sid"]}

        self.assertEqual(by_sid["S02"]["frame"], 44)
        self.assertGreaterEqual(by_sid["S02"]["time"], 1.413)

    def test_sorted_and_deduplicated_within_one_frame(self):
        items = self.plan()
        frames = [item["frame"] for item in items]
        self.assertEqual(frames, sorted(frames))
        # The last video frame N and the guard N+1 are both mandatory and are
        # always adjacent; every other pair must be more than 1 frame apart.
        mandatory = {1, 180, 181}
        for a, b in zip(frames, frames[1:]):
            if {a, b} == {180, 181}:
                self.assertEqual(b, 181)
                continue
            self.assertGreater(b - a, 1, f"{a} and {b} are within 1 frame")
        self.assertTrue(mandatory.issubset(set(frames)))

    def test_hook_label_wins_over_generic_frame_one(self):
        first = self.plan()[0]
        self.assertEqual(first["frame"], 1)
        self.assertEqual(first["label"], "S01")
        self.assertEqual(first["sid"], "S01")

    def test_preview_frame_added(self):
        items = qa_three.build_still_plan(timeline(), 180, 181, 30,
                                         preview_frame=61)
        self.assertIn(61, [item["frame"] for item in items])

    def test_time_is_frame_minus_one_over_fps(self):
        for item in self.plan():
            self.assertAlmostEqual(item["time"],
                                   (item["frame"] - 1) / 30, places=3)


class TestColourGrid(unittest.TestCase):
    def test_grid_is_3x4_with_mean_rgb(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "still.png"
            Image.new("RGB", (270, 480), (233, 235, 238)).save(path)

            samples = qa_three.color_sample(path)
            summary = qa_three.summarize_color(samples)

        self.assertEqual(len(samples), 12)
        self.assertEqual(summary["count"], 12)
        self.assertEqual(summary["mean_rgb"], [233.0, 235.0, 238.0])
        self.assertAlmostEqual(summary["mean_saturation"], 0.0210, places=3)
        for sample in samples:
            self.assertEqual(sample["rgb"], [233.0, 235.0, 238.0])

    def test_black_image_has_zero_luminance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "black.png"
            Image.new("RGB", (60, 80), (0, 0, 0)).save(path)
            summary = qa_three.summarize_color(qa_three.color_sample(path))

        self.assertEqual(summary["mean_rgb"], [0.0, 0.0, 0.0])
        self.assertEqual(summary["max_luminance"], 0.0)

    def test_median_of_odd_and_even(self):
        self.assertEqual(qa_three._median([1, 2, 3]), 2)
        self.assertEqual(qa_three._median([1, 2, 3, 4]), 2.5)
        self.assertEqual(qa_three._median([]), 0.0)


class TestAnalyse(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def still(self, name: str, colour=(233, 235, 238), size=(270, 480)) -> dict:
        path = self.dir / name
        Image.new("RGB", size, colour).save(path)
        return {"frame": 1, "time": 0.0, "label": "S01", "path": str(path)}

    def test_black_still_is_critical(self):
        still = self.still("black.png", (0, 0, 0))
        still["mean_rgb"] = [0.0, 0.0, 0.0]
        still["mean_saturation"] = 0.0
        critical, _ = qa_three.analyse([still], 270, 480)
        kinds = {item["kind"] for item in critical}
        self.assertIn("near_black", kinds)

    def test_missing_still_is_critical(self):
        still = {"frame": 7, "time": 0.2, "label": "S02",
                 "path": str(self.dir / "nope.png")}
        critical, _ = qa_three.analyse([still], 270, 480)
        self.assertEqual(critical[0]["kind"], "missing_still")
        self.assertEqual(critical[0]["frame"], 7)

    def test_wrong_size_is_critical(self):
        still = self.still("small.png", size=(100, 100))
        still["mean_rgb"] = [233.0, 235.0, 238.0]
        still["mean_saturation"] = 0.02
        critical, _ = qa_three.analyse([still], 270, 480)
        self.assertIn("bad_size", {item["kind"] for item in critical})

    def test_flat_colour_is_advisory(self):
        still = self.still("flat.png", (128, 128, 128))
        still["mean_rgb"] = [128.0, 128.0, 128.0]
        still["mean_saturation"] = 0.0
        critical, advisory = qa_three.analyse([still], 270, 480)
        self.assertEqual(critical, [])
        self.assertIn("flat_colour", {item["kind"] for item in advisory})

    def test_normal_plate_is_clean(self):
        still = self.still("plate.png")
        still["mean_rgb"] = [233.0, 235.0, 238.0]
        still["mean_saturation"] = 0.02
        critical, advisory = qa_three.analyse([still], 270, 480)
        self.assertEqual(critical, [])
        self.assertEqual(advisory, [])

    def test_colour_outlier_is_advisory(self):
        base = {
            "time": 0.0, "label": "x", "mean_saturation": 0.2,
        }
        first = self.still("a.png", (200, 200, 200))
        first.update(base, frame=1, mean_rgb=[200.0, 200.0, 200.0])
        second = self.still("b.png", (200, 200, 200))
        second.update(base, frame=31, mean_rgb=[200.0, 200.0, 200.0])
        red = self.still("c.png", (255, 0, 0))
        red.update(base, frame=61, mean_rgb=[255.0, 0.0, 0.0])

        critical, advisory = qa_three.analyse([first, second, red], 270, 480)
        self.assertEqual(critical, [])
        self.assertIn("colour_outlier", {item["kind"] for item in advisory})


class TestContactSheet(unittest.TestCase):
    def test_sheet_written_and_counts_stills(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            stills = []
            for i in range(3):
                image = path / f"s{i}.png"
                Image.new("RGB", (270, 480), (200, 210, 220)).save(image)
                stills.append({"frame": i + 1, "time": 0.0, "label": "S01",
                               "sid": "S01", "shot": "s1", "path": str(image)})

            out = path / "contact-sheet.jpg"
            placed = qa_three.make_contact_sheet(stills, out)

            self.assertEqual(placed, 3)
            self.assertTrue(out.is_file())
            with Image.open(out) as sheet:
                self.assertEqual(sheet.format, "JPEG")
                self.assertGreater(sheet.width, 270)


if __name__ == "__main__":
    unittest.main()
