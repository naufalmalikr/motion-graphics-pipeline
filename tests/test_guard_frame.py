"""Regression test: the guard frame is rendered from t=0, not past the end.

`render.mjs` used `t = (frame - 1) / FPS` for every frame, so the guard frame
(N+1) landed one frame *after* the last video frame instead of at t=0. The plan
(§3.1) requires the guard to be identical to frame 1 *by construction*, and
`check_loop.py` fails the film when it is not. This was found on a real render:
frame 1 vs guard `max 36`; rendered from t=0 it is `max 0`.

`render.mjs` is an ESM CLI, so it cannot be imported here; this test reads the
source and asserts the mapping it implements. The behaviour itself is covered
end-to-end by the render + `check_loop.py` step in the phase acceptance.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RENDER = ROOT / "scripts" / "three" / "render.mjs"


class GuardFrameTest(unittest.TestCase):
    def setUp(self):
        self.text = RENDER.read_text(encoding="utf-8")

    def test_has_a_frame_time_function(self):
        self.assertIn("function frameTime(frame)", self.text)

    def test_guard_maps_to_zero(self):
        # The guard is LAST; VIDEO_LAST is total*fps. The function must return
        # 0 for the guard and (frame-1)/FPS otherwise.
        self.assertRegex(
            self.text,
            r"if \(frame === LAST && LAST > VIDEO_LAST\) return 0;",
        )
        self.assertRegex(self.text, r"return \(frame - 1\) / FPS;")

    def test_loop_uses_frame_time(self):
        # The render loop must not reintroduce the old inline mapping.
        self.assertIn("const t = frameTime(frame);", self.text)
        self.assertNotIn("const t = (frame - 1) / FPS;", self.text)

    def test_last_defaults_to_video_last_plus_guard(self):
        self.assertIn("const VIDEO_LAST = Math.round(Number(timeline.total) * FPS);",
                      self.text)
        self.assertIn("const LAST = Math.round(args.last ?? (VIDEO_LAST + 1));",
                      self.text)


if __name__ == "__main__":
    unittest.main()
