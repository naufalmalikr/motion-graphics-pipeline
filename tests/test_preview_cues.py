"""Unit test pemilihan cue `scripts/preview_cues.py` (tanpa Blender).

Jalankan dari root repo:
    python3 -m unittest tests.test_preview_cues -v
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    import PIL  # noqa: F401

    ADA_PIL = True
except ImportError:  # pragma: no cover - lingkungan tanpa Pillow
    ADA_PIL = False

if ADA_PIL:
    from scripts import preview_cues
    from scripts.cues import Cues


def _cues_contoh():
    kalimat = [
        ("S01", "satu dua", 0.0, 2.0),
        ("S02", "tiga empat", 2.0, 4.0),
        ("S03", "lima enam", 4.0, 5.9),
    ]
    words = []
    for sid, teks, start, end in kalimat:
        daftar = teks.split()
        langkah = (end - start) / len(daftar)
        for i, kata in enumerate(daftar):
            words.append({
                "sid": sid,
                "word": kata,
                "start": round(start + i * langkah, 3),
                "end": round(start + (i + 1) * langkah, 3),
            })
    return Cues(words={
        "dur": 6.0,
        "sentences": [
            {"sid": sid, "text": teks, "start": start, "end": end}
            for sid, teks, start, end in kalimat
        ],
        "words": words,
    })


@unittest.skipUnless(ADA_PIL, "Pillow tidak terpasang")
class CuePentingTest(unittest.TestCase):
    def setUp(self):
        self.cues = _cues_contoh()

    def test_max_stills_0_semua_cue(self):
        hasil = preview_cues.cue_penting(self.cues, 180, 30, 0)

        self.assertEqual(
            [item["label"] for item in hasil],
            ["hook", "section S02", "finale", "loop"],
        )
        self.assertEqual([item["frame"] for item in hasil], [1, 60, 120, 180])
        self.assertEqual(hasil[-1]["sid"], "loop")

    def test_max_stills_2_memotong(self):
        hasil = preview_cues.cue_penting(self.cues, 180, 30, 2)

        self.assertEqual(len(hasil), 2)
        self.assertEqual([item["label"] for item in hasil], ["hook", "loop"])


if __name__ == "__main__":
    unittest.main()
