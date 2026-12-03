"""Static tests for `scripts/02_render_plate.sh` after the WebGL migration.

Run from the repo root:
    .venv/bin/python -m unittest tests.test_render_plate_sh -v

The script itself needs Chrome + GPU, so it is not executed here. These tests
guard the wiring that the plan requires: the Blender renderer is gone, and the
GPU preflight, server, and render.mjs delegation are present.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "02_render_plate.sh"


class RenderPlateScriptTest(unittest.TestCase):
    def setUp(self):
        self.text = SCRIPT.read_text(encoding="utf-8")

    def test_uses_the_three_js_pieces(self):
        for piece in ("probe.mjs", "render.mjs", "server.mjs"):
            with self.subTest(piece=piece):
                self.assertIn(piece, self.text)

    def test_does_not_invoke_blender(self):
        # A comment may mention the authoring command; an invocation may not.
        invocations = re.findall(r"(?m)^\s*(?:\S+/)?blender\b", self.text)
        self.assertEqual(invocations, [], invocations)
        self.assertNotIn("scene.blend", self.text)
        self.assertNotIn("--python-expr", self.text)

    def test_reads_plate_numbers_from_jobcfg(self):
        for key in ("FPS", "FRAMES", "RENDER_FRAMES", "PLATE_WIDTH",
                    "PLATE_HEIGHT", "SUPERSAMPLE", "ANTIALIAS"):
            with self.subTest(key=key):
                self.assertIn(f'--key "$key"', self.text)

    def test_keeps_the_cli(self):
        for flag in ("--resume", "--range", "--dry-run", "--force",
                     "--clean-old", "-h|--help"):
            with self.subTest(flag=flag):
                self.assertIn(flag, self.text)

    def test_preflight_fails_hard(self):
        self.assertIn("SOFTWARE renderer", self.text)
        self.assertIn("10–50× slower", self.text)

    def test_server_reuse_verifies_the_loader(self):
        self.assertIn("thin plate loader", self.text)
        self.assertIn("--check", self.text)
        self.assertIn("trap", self.text)

    def test_forwards_the_manifest_keys(self):
        # The scene hash is computed by render.mjs itself (one implementation,
        # no drift with --resume); the shell forwards the render settings.
        for flag in ("--supersample", "--antialias", "--fps", "--width",
                     "--height", "--first", "--last"):
            with self.subTest(flag=flag):
                self.assertIn(flag, self.text)


if __name__ == "__main__":
    unittest.main()


class RenderRangePartialTest(unittest.TestCase):
    """A same-scene --range repair must stay encodable.

    `partial=true` means "two different scenes are mixed", which is why run.py
    refuses to encode it. Marking every --range render partial made a single
    repaired frame impossible to encode: the only way out was a full re-render.
    """

    def setUp(self):
        self.mjs = (ROOT / "scripts" / "three" / "render.mjs").read_text(
            encoding="utf-8")

    def test_range_partial_depends_on_a_matching_manifest(self):
        self.assertIn("sameScene", self.mjs)
        # partial must be derived, not hardcoded to true.
        self.assertNotIn("partial = true;\n  ranges = [[a, b]];", self.mjs)
        self.assertIn("partial = !sameScene;", self.mjs)

    def test_same_scene_check_covers_hash_frames_fps_samples(self):
        for field in ("scene_sha256", "frames", "fps", "samples"):
            with self.subTest(field=field):
                self.assertIn(f"prev.{field}", self.mjs)

    def test_shell_no_longer_claims_every_range_is_partial(self):
        text = (ROOT / "scripts" / "02_render_plate.sh").read_text(
            encoding="utf-8")
        self.assertNotIn(
            "The\n#                 result is marked partial", text)
        self.assertIn("Same scene: the rest of the plate is still valid.", text)
