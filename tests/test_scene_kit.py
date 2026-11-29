"""Unit test untuk `scripts/scene_kit.py` dan scene produksi (P2-7).

Jalankan dari akar repo (tanpa Blender):
    .venv/bin/python -m unittest tests.test_scene_kit -v
"""

import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SCENE_TPL = ROOT / "template" / "02-blender" / "scene.py.example"

sys.path.insert(0, str(SCRIPTS))

import scene_kit as sk  # noqa: E402


def tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def function(path: Path) -> set[str]:
    return {n.name for n in ast.walk(tree(path))
            if isinstance(n, ast.FunctionDef)}


class TestKonfigurasiMurni(unittest.TestCase):
    def test_find_repo(self):
        self.assertEqual(sk.find_repo(SCENE_TPL.parent), ROOT)

    def test_list_frame_urut_unique_and_clamp(self):
        self.assertEqual(sk.frame_list("1,5-7,3,99", 10),
                         [1, 3, 5, 6, 7, 10])
        self.assertEqual(sk.frame_list("", 10), [])

    def test_frame_from_time(self):
        self.assertEqual(sk.frame_from_time(0.0, 30, 1804), 1)
        self.assertEqual(sk.frame_from_time(12.5, 30, 1804), 375)
        self.assertEqual(sk.frame_from_time(999, 30, 1804), 1804)

    def test_range_anim(self):
        self.assertEqual(sk.anim_range("10-20", None, None, 100), (10, 20))
        self.assertEqual(sk.anim_range("20:10", None, None, 100), (10, 20))
        self.assertEqual(sk.anim_range("", 5, 8, 100), (5, 8))
        with self.assertRaises(SystemExit):
            sk.anim_range("x", None, None, 100)
        with self.assertRaises(ValueError):
            sk.anim_range("bukan-angka", None, None, 100)


class TestVisibilitas(unittest.TestCase):
    def test_two_shot(self):
        schedule = sk.visibility_schedule([(1.0, 2.0), (3.0, 4.0)],
                                       fps=10, frame_end=50, duration=5.0)
        self.assertEqual(schedule, [(1, False), (10, True), (20, False),
                                  (30, True), (40, False)])

    def test_shot_last_until_end_film_keep_visible(self):
        schedule = sk.visibility_schedule([(3.0, 5.0)],
                                       fps=10, frame_end=50, duration=5.0)
        self.assertEqual(schedule, [(1, False), (30, True)])

    def test_range_after_frame_end_skipped(self):
        schedule = sk.visibility_schedule([(9.0, 10.0)],
                                       fps=10, frame_end=50, duration=20.0)
        self.assertEqual(schedule, [(1, False)])

    def test_end_clamped_frame_end(self):
        schedule = sk.visibility_schedule([(1.0, 99.0)],
                                       fps=10, frame_end=50, duration=100.0)
        self.assertEqual(schedule, [(1, False), (10, True), (50, False)])


class TestKitTanpaBlender(unittest.TestCase):
    def test_kit_read_production(self):
        kit = sk.Kit(SCENE_TPL, argv=[])
        self.assertEqual(kit.root, ROOT / "template")
        self.assertEqual(kit.fps, 30)
        self.assertEqual((kit.res_x, kit.res_y), (1080, 1920))
        self.assertEqual(kit.path_asset("04-audio", "words.json"),
                         ROOT / "template" / "04-audio" / "words.json")

    def test_without_bpy_gagal_clear(self):
        kit = sk.Kit(SCENE_TPL, argv=[])
        if sk.bpy is not None:  # test dijalankan di dalam Blender
            self.skipTest("bpy tersedia; jalur non-Blender tidak diuji")
        with self.assertRaises(SystemExit):
            kit.reset()


class TestTemplateMemakaiKit(unittest.TestCase):
    def test_template_scene_impor_kit(self):
        source = SCENE_TPL.read_text(encoding="utf-8")
        self.assertIn("from scene_kit import", source)
        self.assertIn("run(bangun", source)
        self.assertIn("kit.model(", source)
        self.assertNotIn("primitive_cube_add", source)
        self.assertNotIn("read_factory_settings", source)

    def test_template_scene_tidak_copy_helper(self):
        name = function(SCENE_TPL)
        dilarang = {
            "reset_scene", "make_material", "make_emissive", "add_cube",
            "add_cylinder", "add_torus", "add_sphere", "add_camera",
            "setup_render", "animate_visibility", "write_dump",
            "frame_list", "frame_from_time", "save_blend",
            "render_frame", "scene_parser",
        }
        self.assertEqual(name & dilarang, set())

    def test_kit_can_imported_without_bpy(self):
        # Modul sudah diimpor di atas; pastikan permukaan publik ada.
        for name in ("Kit", "run", "visibility_schedule", "write_dump",
                     "scene_parser", "MODE_SCENE", "ModelRef"):
            self.assertTrue(hasattr(sk, name), name)
        for name in ("model", "has_model", "list_models"):
            self.assertTrue(hasattr(sk.Kit, name), name)


if __name__ == "__main__":
    unittest.main()
