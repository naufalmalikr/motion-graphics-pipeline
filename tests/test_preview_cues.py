"""Unit tests for cue selection in `scripts/preview_cues.py` (without Blender).

Run from the repo root:
    python3 -m unittest tests.test_preview_cues -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import PIL  # noqa: F401

    HAS_PIL = True
except ImportError:  # pragma: no cover - environment without Pillow
    HAS_PIL = False

if HAS_PIL:
    from scripts import preview_cues
    from scripts.cues import Cues


def _cues_example():
    sentences = [
        ("S01", "satu dua", 0.0, 2.0),
        ("S02", "tiga empat", 2.0, 4.0),
        ("S03", "lima enam", 4.0, 5.9),
    ]
    words = []
    for sid, text, start, end in sentences:
        parts = text.split()
        step = (end - start) / len(parts)
        for i, word in enumerate(parts):
            words.append({
                "sid": sid,
                "word": word,
                "start": round(start + i * step, 3),
                "end": round(start + (i + 1) * step, 3),
            })
    return Cues(words={
        "dur": 6.0,
        "sentences": [
            {"sid": sid, "text": text, "start": start, "end": end}
            for sid, text, start, end in sentences
        ],
        "words": words,
    })


@unittest.skipUnless(HAS_PIL, "Pillow is not installed")
class ImportantCueTest(unittest.TestCase):
    def setUp(self):
        self.cues = _cues_example()

    def test_max_stills_0_all_cues(self):
        result = preview_cues.cue_important(self.cues, 180, 30, 0)

        self.assertEqual(
            [item["label"] for item in result],
            ["hook", "section S02", "finale", "loop"],
        )
        self.assertEqual([item["frame"] for item in result], [1, 60, 120, 180])
        self.assertEqual(result[-1]["sid"], "loop")

    def test_max_stills_2_cut(self):
        result = preview_cues.cue_important(self.cues, 180, 30, 2)

        self.assertEqual(len(result), 2)
        self.assertEqual([item["label"] for item in result], ["hook", "loop"])


if __name__ == "__main__":
    unittest.main()
