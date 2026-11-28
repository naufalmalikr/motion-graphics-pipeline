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
RGB = ROOT / "production" / "kenapa-layar-rgb-printer-cmy"
SCENE_RGB = RGB / "02-blender" / "scene.py"
SCENE_TPL = ROOT / "template" / "02-blender" / "scene.py.example"

sys.path.insert(0, str(SCRIPTS))

import scene_kit as sk  # noqa: E402


def pohon(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def fungsi(path: Path) -> set[str]:
    return {n.name for n in ast.walk(pohon(path))
            if isinstance(n, ast.FunctionDef)}


class TestKonfigurasiMurni(unittest.TestCase):
    def test_cari_repo(self):
        self.assertEqual(sk.cari_repo(RGB / "02-blender"), ROOT)

    def test_daftar_frame_urut_unik_dan_clamp(self):
        self.assertEqual(sk.daftar_frame("1,5-7,3,99", 10),
                         [1, 3, 5, 6, 7, 10])
        self.assertEqual(sk.daftar_frame("", 10), [])

    def test_frame_dari_waktu(self):
        self.assertEqual(sk.frame_dari_waktu(0.0, 30, 1804), 1)
        self.assertEqual(sk.frame_dari_waktu(12.5, 30, 1804), 375)
        self.assertEqual(sk.frame_dari_waktu(999, 30, 1804), 1804)

    def test_rentang_anim(self):
        self.assertEqual(sk.rentang_anim("10-20", None, None, 100), (10, 20))
        self.assertEqual(sk.rentang_anim("20:10", None, None, 100), (10, 20))
        self.assertEqual(sk.rentang_anim("", 5, 8, 100), (5, 8))
        with self.assertRaises(SystemExit):
            sk.rentang_anim("x", None, None, 100)
        with self.assertRaises(ValueError):
            sk.rentang_anim("bukan-angka", None, None, 100)


class TestVisibilitas(unittest.TestCase):
    def test_dua_shot(self):
        jadwal = sk.jadwal_visibilitas([(1.0, 2.0), (3.0, 4.0)],
                                       fps=10, frame_end=50, durasi=5.0)
        self.assertEqual(jadwal, [(1, False), (10, True), (20, False),
                                  (30, True), (40, False)])

    def test_shot_terakhir_sampai_akhir_film_tetap_terlihat(self):
        jadwal = sk.jadwal_visibilitas([(3.0, 5.0)],
                                       fps=10, frame_end=50, durasi=5.0)
        self.assertEqual(jadwal, [(1, False), (30, True)])

    def test_rentang_setelah_frame_end_dilewati(self):
        jadwal = sk.jadwal_visibilitas([(9.0, 10.0)],
                                       fps=10, frame_end=50, durasi=20.0)
        self.assertEqual(jadwal, [(1, False)])

    def test_akhir_dibatasi_frame_end(self):
        jadwal = sk.jadwal_visibilitas([(1.0, 99.0)],
                                       fps=10, frame_end=50, durasi=100.0)
        self.assertEqual(jadwal, [(1, False), (10, True), (50, False)])


class TestKitTanpaBlender(unittest.TestCase):
    def test_kit_baca_produksi(self):
        kit = sk.Kit(SCENE_RGB, argv=[])
        self.assertEqual(kit.root, RGB)
        self.assertEqual(kit.fps, 30)
        self.assertEqual((kit.res_x, kit.res_y), (1080, 1920))
        self.assertEqual(kit.path_aset("04-audio", "words.json"),
                         RGB / "04-audio" / "words.json")

    def test_tanpa_bpy_gagal_jelas(self):
        kit = sk.Kit(SCENE_RGB, argv=[])
        if sk.bpy is not None:  # test dijalankan di dalam Blender
            self.skipTest("bpy tersedia; jalur non-Blender tidak diuji")
        with self.assertRaises(SystemExit):
            kit.reset()


class TestProduksiMemakaiKit(unittest.TestCase):
    def test_scene_rgb_impor_kit(self):
        sumber = SCENE_RGB.read_text(encoding="utf-8")
        self.assertIn("from scene_kit import", sumber)
        self.assertIn("jalankan(bangun", sumber)

    def test_scene_rgb_tidak_menyalin_helper(self):
        nama = fungsi(SCENE_RGB)
        dilarang = {
            "reset_scene", "make_material", "make_emissive", "add_cube",
            "add_cylinder", "add_torus", "add_sphere", "add_camera",
            "setup_render", "animate_visibility", "tulis_dump",
            "daftar_frame", "frame_dari_waktu", "simpan_blend",
            "render_frame", "parser_scene",
        }
        self.assertEqual(nama & dilarang, set())
        self.assertLess(len(SCENE_RGB.read_text().splitlines()), 600)

    def test_template_scene_impor_kit(self):
        sumber = SCENE_TPL.read_text(encoding="utf-8")
        self.assertIn("from scene_kit import", sumber)
        self.assertIn("jalankan(bangun", sumber)
        self.assertIn("kit.model(", sumber)
        self.assertNotIn("primitive_cube_add", sumber)
        self.assertNotIn("read_factory_settings", sumber)

    def test_kit_bisa_diimpor_tanpa_bpy(self):
        # Modul sudah diimpor di atas; pastikan permukaan publik ada.
        for nama in ("Kit", "jalankan", "jadwal_visibilitas", "tulis_dump",
                     "parser_scene", "MODE_SCENE", "ModelRef"):
            self.assertTrue(hasattr(sk, nama), nama)
        for nama in ("model", "ada_model", "daftar_model"):
            self.assertTrue(hasattr(sk.Kit, nama), nama)


if __name__ == "__main__":
    unittest.main()
