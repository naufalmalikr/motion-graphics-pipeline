"""Unit tests for `scripts/author_kit.py` and the authoring template.

Run from the repo root (without Blender):
    .venv/bin/python -m unittest tests.test_author_kit -v

The kit must import cleanly without `bpy`; anything that needs Blender is a
clear SystemExit, not an ImportError. Axis conversion is tested as a pure
function because that is the contract `check_parts.py` validates.
"""

import ast
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
AUTHOR_TPL = ROOT / "template" / "02-blender" / "author.py.example"

sys.path.insert(0, str(SCRIPTS))

import author_kit as ak  # noqa: E402

# Kept surface: names Phase 4 production code calls.
KEPT = {
    "find_repo", "Kit", "Context", "ModelRef", "run", "author_parser",
    "gltf_point", "gltf_bbox", "MODE_AUTHOR", "ROLES",
}

# Removed surface: render/camera/animation code must not creep back in.
REMOVED = {
    "camera", "lamp", "marker", "visibility", "scale_key", "fade", "pop",
    "shift_repeated", "setup_render", "apply_override_render", "render_frame",
    "path_still_default", "save_blend", "anim_range", "write_dump",
    "frame_list", "visibility_schedule", "frame_from_time",
}


def tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def functions(path: Path) -> set[str]:
    return {n.name for n in ast.walk(tree(path))
            if isinstance(n, ast.FunctionDef)}


class TestModuleSurface(unittest.TestCase):
    def test_imports_without_bpy(self):
        self.assertTrue(hasattr(ak, "Kit"))
        if ak.bpy is not None:  # running inside Blender
            self.skipTest("bpy available; non-Blender import not exercised")

    def test_kept_helpers_exist(self):
        for name in KEPT:
            self.assertTrue(hasattr(ak, name), name)
        for name in ("reset", "world", "material", "emission", "cube", "plane",
                     "cylinder", "torus", "sphere", "text", "empty",
                     "parent_all", "join", "cut", "bevel", "shape_key",
                     "origin_to", "bbox_center", "bake_modifiers", "export_glb",
                     "write_parts", "parts_document", "model",
                     "model_objects", "has_model",
                     "list_models", "path_asset", "require", "role", "anchor"):
            self.assertTrue(hasattr(ak.Kit, name), name)

    def test_removed_helpers_absent(self):
        for name in REMOVED:
            self.assertFalse(hasattr(ak, name), f"module still has {name}")
            self.assertFalse(hasattr(ak.Kit, name), f"Kit still has {name}")

    def test_no_render_modes(self):
        self.assertEqual(ak.MODE_AUTHOR, ("build", "none"))
        for mode in ("anim", "still", "list", "blend"):
            self.assertNotIn(mode, ak.MODE_AUTHOR)

    def test_roles_are_the_runtime_contract(self):
        self.assertEqual(ak.ROLES, ("hide", "ghost", "static", "morph"))

    def test_contract_matches_check_parts(self):
        import check_parts

        self.assertEqual(ak.ROLES, check_parts.ROLES)
        self.assertEqual(ak.NAME_PATTERN, check_parts.NAME_PATTERN.pattern)
        for name in ("write_parts", "parts_document", "export_glb"):
            self.assertTrue(hasattr(ak.Kit, name), name)


class BlenderVersionGuardTest(unittest.TestCase):
    """Direct `blender -b --python author.py` must enforce the 5.3.1 pin."""

    def test_old_blender_is_rejected(self):
        fake = SimpleNamespace(app=SimpleNamespace(version=(4, 5, 16)))
        with mock.patch.object(ak, "bpy", fake):
            with self.assertRaises(SystemExit) as ctx:
                ak._check_blender_version()
        self.assertIn("5.3.1+ is required", str(ctx.exception))
        self.assertIn("4.5.16", str(ctx.exception))

    def test_531_is_accepted(self):
        fake = SimpleNamespace(app=SimpleNamespace(version=(5, 3, 1)))
        with mock.patch.object(ak, "bpy", fake):
            self.assertIsNone(ak._check_blender_version())


class TestAxisConversion(unittest.TestCase):
    def test_point(self):
        self.assertEqual(ak.gltf_point((1.0, 2.0, 3.0)), [1.0, 3.0, -2.0])
        # Normalise -0.0 so parts.json never carries a signed zero.
        self.assertEqual(ak.gltf_point([0, 0, 0]), [0.0, 0.0, 0.0])
        self.assertNotIn("-0.0", repr(ak.gltf_point([0, 0, 0])))

    def test_bbox_keeps_min_le_max(self):
        low, high = ak.gltf_bbox((-1, -2, -3), (4, 5, 6))
        self.assertEqual(low, [-1.0, -3.0, -5.0])
        self.assertEqual(high, [4.0, 6.0, 2.0])
        for axis in range(3):
            self.assertLessEqual(low[axis], high[axis])

    def test_bbox_is_a_rectangle(self):
        # A rotated box converts corners independently; the axis-aligned
        # result must still contain the converted original corners.
        low, high = ak.gltf_bbox((-1, -2, -3), (1, 2, 3))
        self.assertEqual(low, [-1.0, -3.0, -2.0])
        self.assertEqual(high, [1.0, 3.0, 2.0])


class TestKitWithoutBlender(unittest.TestCase):
    def test_find_repo(self):
        self.assertEqual(ak.find_repo(AUTHOR_TPL.parent), ROOT)

    def test_kit_reads_template_numbers(self):
        kit = ak.Kit(AUTHOR_TPL, argv=[])
        self.assertEqual(kit.root, ROOT / "template")
        self.assertEqual(kit.fps, 30)
        self.assertEqual((kit.res_x, kit.res_y), (1080, 1920))
        self.assertEqual(kit.path_asset("04-audio", "words.json"),
                         ROOT / "template" / "04-audio" / "words.json")
        self.assertEqual(
            kit.glb_out,
            ROOT / "template" / "02-three" / "assets" / "scene.glb",
        )
        self.assertEqual(kit.parts_out,
                         ROOT / "template" / "02-three" / "parts.json")
        self.assertEqual(kit.mode, "build")
        self.assertFalse(kit.cli.preview)

    def test_kit_does_not_need_words(self):
        kit = ak.Kit(AUTHOR_TPL, argv=[])
        self.assertFalse(hasattr(kit, "cues"))
        self.assertFalse(hasattr(kit, "words_json"))

    def test_required_names_from_cli(self):
        kit = ak.Kit(AUTHOR_TPL, argv=["--", "build", "--required", "A,B"])
        self.assertEqual(kit.required, ["A", "B"])

    def test_require_is_idempotent(self):
        kit = ak.Kit(AUTHOR_TPL, argv=["--", "build", "--required", "A"])
        kit.require("A", "B", "B")
        self.assertEqual(kit.required, ["A", "B"])

    def test_role_validates(self):
        kit = ak.Kit(AUTHOR_TPL, argv=[])
        kit.role("Body", "morph")
        self.assertEqual(kit.roles["Body"], "morph")
        with self.assertRaises(SystemExit):
            kit.role("Body", "spin")

    def test_anchor_records_points(self):
        kit = ak.Kit(AUTHOR_TPL, argv=[])
        kit.anchor("Body", "front", (0, 0, 1))
        self.assertEqual(kit.anchors["Body"]["front"], (0.0, 0.0, 1.0))

    def test_without_bpy_fails_clearly(self):
        kit = ak.Kit(AUTHOR_TPL, argv=[])
        if ak.bpy is not None:
            self.skipTest("bpy is available; non-Blender path not tested")
        with self.assertRaises(SystemExit) as ctx:
            kit.reset()
        self.assertIn("needs Blender", str(ctx.exception))


class TestTemplate(unittest.TestCase):
    def test_template_imports_author_kit(self):
        source = AUTHOR_TPL.read_text(encoding="utf-8")
        self.assertIn("from author_kit import", source)
        self.assertIn("run(build", source)
        self.assertIn("kit.require(", source)
        self.assertIn("kit.model_objects(", source)
        self.assertNotIn("scene_kit", source)
        self.assertNotIn("primitive_cube_add", source)
        self.assertNotIn("read_factory_settings", source)

    def test_template_has_no_render_or_camera_code(self):
        name = functions(AUTHOR_TPL)
        forbidden = {
            "reset_scene", "make_material", "add_cube", "add_cylinder",
            "add_camera", "camera", "lamp", "setup_render",
            "animate_visibility", "write_dump", "frame_list",
            "frame_from_time", "save_blend", "render_frame", "scene_parser",
            "marker", "visibility", "fade", "pop", "scale_key",
        }
        self.assertEqual(name & forbidden, set())
        source = AUTHOR_TPL.read_text(encoding="utf-8")
        for token in ("EEVEE", "bpy.ops.render", "camera_add", "light_add",
                      "keyframe_insert", "ortho_scale", "import bpy"):
            self.assertNotIn(token, source)

    def test_template_is_a_documented_example(self):
        doc = tree(AUTHOR_TPL).body[0]
        self.assertIsInstance(doc, ast.Expr)
        text = AUTHOR_TPL.read_text(encoding="utf-8").lower()
        for word in ("authoring", "no camera", "no render", "timeline.json"):
            self.assertIn(word, text)


if __name__ == "__main__":
    unittest.main()
