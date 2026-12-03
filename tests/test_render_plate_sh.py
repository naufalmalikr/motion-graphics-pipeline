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
