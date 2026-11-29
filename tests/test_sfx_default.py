#!/usr/bin/env python3
"""test_sfx_default.py — default SFX cues (label tick + punchline thump)."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import sfx_default  # noqa: E402


def _words() -> dict:
    return {
        "dur": 6.0,
        "sentences": [
            {"sid": "S01", "text": "halo printer", "start": 0.0, "end": 1.5},
            {"sid": "S02", "text": "tes klik mesin", "start": 2.2, "end": 3.6},
            {"sid": "S03", "text": "akhir cerita", "start": 4.0, "end": 5.5},
        ],
        "words": [
            {"sid": "S01", "word": "halo", "start": 0.0, "end": 0.5},
            {"sid": "S01", "word": "printer", "start": 0.5, "end": 1.5},
            {"sid": "S02", "word": "tes", "start": 2.2, "end": 2.8},
            {"sid": "S02", "word": "klik", "start": 2.8, "end": 3.2},
            {"sid": "S02", "word": "mesin", "start": 3.2, "end": 3.6},
            {"sid": "S03", "word": "akhir", "start": 4.0, "end": 4.8},
            {"sid": "S03", "word": "cerita", "start": 4.8, "end": 5.5},
        ],
    }


def _production(tmp: Path, labels: list[dict] | None = None,
              *, asset: bool = True) -> Path:
    (tmp / "01-research").mkdir(parents=True, exist_ok=True)
    (tmp / "04-audio").mkdir(parents=True, exist_ok=True)
    (tmp / "05-overlay" / "assets" / "sfx").mkdir(parents=True, exist_ok=True)
    (tmp / "04-audio" / "words.json").write_text(
        json.dumps(_words()), encoding="utf-8")
    if labels is None:
        labels = [
            {"text": "MULAI", "anchor": "S01"},
            {"text": "MESIN", "anchor": "S02 klik", "offset": 0.1},
            {"text": "AKHIR", "anchor": "S03"},
            {"text": "akhir film", "anchor": "END"},
        ]
    (tmp / "01-research" / "labels.json").write_text(
        json.dumps({"labels": labels}), encoding="utf-8")
    if asset:
        for name in ("tick-label.wav", "thump-punch.wav"):
            (tmp / "05-overlay" / "assets" / "sfx" / name).write_bytes(b"")
    return tmp


class SfxDefaultTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = _production(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def test_tick_label_and_thump_punchline(self):
        cue = sfx_default.build_cues(self.root)
        self.assertIsNotNone(cue)
        self.assertEqual(len(cue), 3)
        self.assertEqual(cue[0]["file"], sfx_default.TICK_FILE)
        self.assertEqual(cue[0]["anchor"], "S01")
        self.assertEqual(cue[0]["gain_db"], sfx_default.TICK_GAIN_DB)
        self.assertEqual(cue[1]["anchor"], "S02 klik")
        self.assertEqual(cue[1]["offset"], 0.1)
        self.assertEqual(cue[2]["file"], sfx_default.THUMP_FILE)
        self.assertEqual(cue[2]["anchor"], "S03")
        self.assertEqual(cue[2]["gain_db"], sfx_default.THUMP_GAIN_DB)

        self.assertTrue(sfx_default.write(self.root, cue))
        path = self.root / "05-overlay" / "music.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(data["sfx"]), 3)
        self.assertNotIn("music", data)
        self.assertEqual(data["sfx"][0]["anchor"], "S01")
        self.assertEqual(data["sfx"][2]["anchor"], "S03")

    def test_label_near_punchline_not_stacked(self):
        # The S03 label sits exactly at the start of the last sentence: its
        # tick is dropped, the thump stays.
        cue = sfx_default.build_cues(self.root)
        anchors = [c.get("anchor") for c in cue]
        self.assertEqual(anchors, ["S01", "S02 klik", "S03"])
        self.assertEqual(cue[-1]["file"], sfx_default.THUMP_FILE)

    def test_phrase_becomes_at(self):
        labels = [{"text": "PRINTER", "anchor": "halo printer"}]
        root = _production(Path(self._tmp.name) / "phrase", labels)
        cue = sfx_default.build_cues(root)
        self.assertEqual(len(cue), 2)
        self.assertEqual(cue[0]["at"], 0.0)
        self.assertNotIn("anchor", cue[0])
        self.assertEqual(cue[1]["anchor"], "S03")

    def test_negative_offset_clamped_to_zero(self):
        labels = [{"text": "AWAL", "anchor": "S01", "offset": -0.3}]
        root = _production(Path(self._tmp.name) / "offset", labels)
        cue = sfx_default.build_cues(root)
        self.assertEqual(cue[0]["offset"], 0.0)
        self.assertEqual(cue[0]["anchor"], "S01")

    def test_missing_anchor_only_skips_label(self):
        labels = [
            {"text": "HANTU", "anchor": "S09 hantu"},
            {"text": "MULAI", "anchor": "S01"},
        ]
        root = _production(Path(self._tmp.name) / "hantu", labels)
        with contextlib.redirect_stderr(io.StringIO()):
            cue = sfx_default.build_cues(root)
        anchors = [c.get("anchor") for c in cue]
        self.assertIn("S01", anchors)
        self.assertNotIn("S09 hantu", anchors)
        self.assertEqual(cue[-1]["anchor"], "S03")

    def test_music_json_not_overwritten(self):
        path = self.root / "05-overlay" / "music.json"
        path.write_text('{"sfx": [{"file": "x.wav", "at": 1.0}]}\n',
                        encoding="utf-8")
        cue = sfx_default.build_cues(self.root)
        self.assertFalse(sfx_default.write(self.root, cue))
        self.assertEqual(path.read_text(encoding="utf-8"),
                         '{"sfx": [{"file": "x.wav", "at": 1.0}]}\n')

    def test_without_asset_skipped(self):
        root = _production(Path(self._tmp.name) / "tanpa-aset", asset=False)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            cue = sfx_default.build_cues(root)
        self.assertIsNone(cue)
        self.assertIn("does not exist", err.getvalue())

    def test_without_words_skipped(self):
        (self.root / "04-audio" / "words.json").unlink()
        with contextlib.redirect_stderr(io.StringIO()) as err:
            cue = sfx_default.build_cues(self.root)
        self.assertIsNone(cue)
        self.assertIn("words.json", err.getvalue())

    def test_force_overwrite(self):
        path = self.root / "05-overlay" / "music.json"
        path.write_text("{}", encoding="utf-8")
        cue = sfx_default.build_cues(self.root)
        self.assertTrue(sfx_default.write(self.root, cue, force=True))
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(len(data["sfx"]), 3)


if __name__ == "__main__":
    unittest.main()
