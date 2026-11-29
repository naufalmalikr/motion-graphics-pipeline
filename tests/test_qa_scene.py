"""Unit test analisis qa_scene.py dengan dump sintetis (tanpa Blender)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import qa_scene  # noqa: E402


def _camera_linear(n=100, step=0.01):
    return {
        "name": "cam_uji",
        "location": [[i * step, 0.0, 0.0] for i in range(n)],
        "ortho": [5.0] * n,
    }


class TestKamera(unittest.TestCase):
    def test_motion_linear_clean(self):
        result = qa_scene.analyze_camera([_camera_linear()], fps=30)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["jumps"], [])
        self.assertAlmostEqual(result["max_step"]["step"], 0.01, places=6)

    def test_step_tunggal_more_from_4x_tetangga(self):
        cam = _camera_linear()
        # Lompatan permanen satu kali: frame 51 bergeser 5 unit.
        for i in range(51, len(cam["location"])):
            cam["location"][i] = [cam["location"][i][0] + 5.0, 0.0, 0.0]
        result = qa_scene.analyze_camera([cam], fps=30)
        lompat = [j for j in result["jumps"] if j["type"] == "step"]
        self.assertEqual(len(lompat), 1)
        self.assertEqual(lompat[0]["frame"], 52)
        self.assertGreater(lompat[0]["step"], 4.9)

    def test_position_one_frame_menyimpang(self):
        cam = _camera_linear()
        # Hanya frame 51 yang salah lalu kembali: dua step besar bersebelahan,
        # jadi harus tertangkap sebagai excursion, bukan step.
        cam["location"][51] = [9.0, 0.0, 0.0]
        result = qa_scene.analyze_camera([cam], fps=30)
        lompat = [j for j in result["jumps"] if j["type"] == "excursion"]
        self.assertEqual(len(lompat), 1)
        self.assertEqual(lompat[0]["frame"], 52)

    def test_cut_antar_camera_tidak_computed(self):
        a = _camera_linear()
        b = {
            "name": "cam_lain",
            "location": [[100.0 + i * 0.01, 0.0, 0.0] for i in range(100)],
            "ortho": [5.0] * 100,
        }
        result = qa_scene.analyze_camera([a, b], fps=30)
        self.assertEqual(result["jumps"], [])
        self.assertEqual(len(result["per_camera"]), 2)


class TestSeam(unittest.TestCase):
    def _dump(self, end=(0.0, 0.0, 0.0)):
        n = 31
        loc = [[i * 0.01, 0.0, 0.0] for i in range(n)]
        loc[0] = [0.0, 0.0, 0.0]
        loc[-1] = list(end)
        return {
            "fps": 30,
            "frame_end": n,
            "video_frames": n - 1,
            "cameras": [{
                "name": "cam",
                "location": loc,
                "ortho": [5.0] * n,
                "rotation": [[0.0, 0.0, 0.0, 1.0]] * n,
            }],
            "loop": {"samples": []},
        }

    def test_endpoint_same_lulus(self):
        result = qa_scene.analyze_seam(self._dump(), fps=30)
        self.assertEqual(result["defects"], [])
        self.assertTrue(result["cameras"][0]["endpoint_ok"])

    def test_endpoint_diff_defect(self):
        result = qa_scene.analyze_seam(self._dump(end=(0.5, 0.0, 0.0)),
                                       fps=30)
        self.assertEqual([d["code"] for d in result["defects"]],
                         ["loop_kamera"])

    def test_speed_back_warning(self):
        # Frame 30 -> 31 kembali ke 0; arah berlawanan dari 1 -> 2.
        result = qa_scene.analyze_seam(self._dump(), fps=30)
        code = [w["code"] for w in result["warnings"]]
        self.assertIn("loop_kecepatan_kamera", code)

    def test_dump_without_block_loop_skipped(self):
        dump = self._dump()
        del dump["loop"]
        result = qa_scene.analyze_seam(dump, fps=30)
        self.assertIn("skipped", result)
        self.assertEqual(result["defects"], [])
        self.assertEqual(result["warnings"], [])

    def test_dump_old_without_video_frames(self):
        # Dump lama: frame_end = N, tidak ada video_frames/loop. Jangan
        # memotong satu frame terakhir sebagai "guard" palsu.
        dump = self._dump()
        del dump["loop"]
        del dump["video_frames"]
        report = qa_scene.build_report(dump, "uji", "scene.py")
        self.assertEqual(report["video_frames"], 31)
        self.assertIn("skipped", report["seam"])
        self.assertEqual(report["hud"]["count"], 0)
        self.assertEqual(report["defects"], [])

    def test_camera_analyze_only_video_frames(self):
        # Guard N+1 tidak boleh muncul sebagai lompatan satu frame di max_step.
        dump = self._dump()
        dump["cameras"][0]["location"][-1] = [9.0, 0.0, 0.0]
        report = qa_scene.build_report(dump, "uji", "scene.py")
        self.assertEqual(report["camera"]["jumps"], [])
        self.assertAlmostEqual(report["camera"]["max_step"]["step"], 0.01,
                               places=6)


class TestHUD(unittest.TestCase):
    def test_range_three_block(self):
        vis = [True] * 10 + [False] * 10 + [True] * 10
        rentang = qa_scene._range_visibilitas(vis)
        self.assertEqual(
            rentang,
            [{"start": 1, "end": 10}, {"start": 21, "end": 30}],
        )

    def test_hud_back_after_hilang(self):
        obj = {
            "name": "hud_1",
            "hud": True,
            "visibility": [True] * 8 + [False] * 8 + [True] * 6 + [False] * 8,
        }
        result = qa_scene.analyze_hud([obj], frame_end=30, fps=30)
        self.assertEqual(result["comes_back"], ["hud_1"])
        self.assertTrue(result["objects"][0]["COMES_BACK"])
        self.assertFalse(result["objects"][0]["STAYS_TO_END"])

    def test_hud_until_end(self):
        obj = {"name": "hud_2", "hud": True, "visibility": [True] * 30}
        result = qa_scene.analyze_hud([obj], frame_end=30, fps=30)
        self.assertEqual(result["stays_to_end"], ["hud_2"])
        self.assertEqual(result["comes_back"], [])

    def test_hud_hilang_before_end_lulus(self):
        vis = [True] * 10 + [False] * 20
        obj = {"name": "hud_3", "hud": True, "visibility": vis}
        result = qa_scene.analyze_hud([obj], frame_end=30, fps=30)
        self.assertEqual(result["comes_back"], [])
        self.assertEqual(result["stays_to_end"], [])
        self.assertFalse(result["objects"][0]["never_visible"])

    def test_not_hud_ignored(self):
        obj = {"name": "biasa", "hud": False, "visibility": [True] * 30}
        result = qa_scene.analyze_hud([obj], frame_end=30, fps=30)
        self.assertEqual(result["count"], 0)


class TestFlash(unittest.TestCase):
    def _object(self, value):
        return {
            "name": "lampu",
            "scale": [[v, v, v] for v in value],
            "scale_keyed": True,
        }

    def test_flash_one_frame_detected_without_registri(self):
        value = [1.0] * 10
        value[5] = 3.0
        result = qa_scene.analyze_flash([self._object(value)], fps=30)
        self.assertEqual(len(result["peaks"]), 1)
        p = result["peaks"][0]
        self.assertEqual(p["frame"], 6)
        self.assertEqual(p["width"], 1)
        self.assertAlmostEqual(p["time"], 5 / 30, places=3)
        self.assertFalse(p["registered"])
        self.assertEqual(len(result["unregistered"]), 1)

    def test_flash_terdaftar_lulus(self):
        value = [1.0] * 10
        value[5] = 3.0
        result = qa_scene.analyze_flash(
            [self._object(value)], fps=30,
            registri=[{"object": "lampu", "frame": 6}],
        )
        self.assertTrue(result["peaks"][0]["registered"])
        self.assertEqual(result["unregistered"], [])
        self.assertEqual(result["registered_missing"], [])

    def test_scale_bertahan_not_flash(self):
        value = [1.0] * 12
        for i in range(3, 8):
            value[i] = 2.0
        result = qa_scene.analyze_flash([self._object(value)], fps=30)
        self.assertEqual(result["peaks"], [])

    def test_registri_tapi_peak_hilang(self):
        result = qa_scene.analyze_flash(
            [self._object([1.0] * 10)], fps=30,
            registri=[{"object": "lampu", "frame": 6}],
        )
        self.assertEqual(len(result["registered_missing"]), 1)


class TestLaporan(unittest.TestCase):
    def _dump(self):
        cam = _camera_linear(n=30)
        cam["location"][10] = [8.0, 0.0, 0.0]
        value = [1.0] * 30
        value[20] = 3.0
        return {
            "ok": True,
            "fps": 30,
            "dur": 1.0,
            "frame_start": 1,
            "frame_end": 30,
            "counts": {"objects": 4, "materials": 2, "keyframes": 9,
                       "cameras": 1, "meshes": 3, "lights": 1,
                       "animated_objects": 2},
            "cameras": [cam],
            "objects": [
                {"name": "hud_uji", "hud": True,
                 "visibility": [True] * 8 + [False] * 8 + [True] * 14},
                {"name": "lampu", "scale": [[v, v, v] for v in value],
                 "scale_keyed": True,
                 "visibility_events": [{"frame": 10, "visible": True}]},
            ],
            "flash_peaks_registered": [],
        }

    def test_defect_critical_terkumpul(self):
        report = qa_scene.build_report(
            self._dump(), "uji", "/tmp/scene.py", blender="Blender test")
        code = {d["code"] for d in report["defects"]}
        self.assertEqual(code, {"kamera_lompat", "hud_kembali",
                                "flash_tanpa_peak"})
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["events"]), 1)

    def test_stays_to_end_only_warning(self):
        dump = self._dump()
        dump["cameras"] = [_camera_linear(n=30)]
        dump["objects"][0]["visibility"] = [True] * 30
        dump["objects"][1]["scale"] = [[1.0] * 3 for _ in range(30)]
        report = qa_scene.build_report(dump, "uji", "/tmp/scene.py")
        self.assertTrue(report["ok"])
        self.assertEqual([w["code"] for w in report["warnings"]],
                         ["hud_sampai_akhir"])

    def test_without_camera_critical(self):
        dump = self._dump()
        dump["cameras"] = []
        dump["objects"] = []
        report = qa_scene.build_report(dump, "uji", "/tmp/scene.py")
        self.assertIn("tanpa_kamera", {d["code"] for d in report["defects"]})


if __name__ == "__main__":
    unittest.main()
