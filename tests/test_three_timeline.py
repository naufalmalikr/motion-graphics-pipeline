"""Unit tests for `scripts/three_timeline.py` (no Blender, no Chrome).

Run from the repo root:
    .venv/bin/python -m unittest tests.test_three_timeline -v

Fixture: 5 SIDs over 3 beats, 10.0 s of speech + a 0.4 s tail → DUR 10.4 s.
Shot starts come from the first SID of each beat; the last shot ends at DUR.
"""

import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

from scripts import jobcfg, three_timeline  # noqa: E402

SIDS = ["S01", "S02", "S03", "S04", "S05"]

# (sid, start, end, words)
SENTENCES = [
    ("S01", 0.0, 2.0, ["Satu", "dua"]),
    ("S02", 2.4, 4.0, ["Tiga", "empat"]),
    ("S03", 4.6, 6.0, ["Lima", "enam"]),
    ("S04", 6.4, 8.0, ["Tujuh", "delapan"]),
    ("S05", 8.4, 10.0, ["Sembilan", "sepuluh"]),
]

WORDS = {
    "dur": 10.0,
    "offset": 0.0,
    "tail": 0.4,
    "sentences": [
        {"sid": sid, "text": " ".join(words), "start": start, "end": end}
        for sid, start, end, words in SENTENCES
    ],
    "words": [
        {"sid": sid, "word": word, "start": start, "end": end}
        for sid, start, end, words in SENTENCES
        for word in words
    ],
}

BEATS = {
    "schema": 1,
    "beats": [
        {"shot": "s1", "sids": ["S01", "S02"]},
        {"shot": "s2", "sids": ["S03", "S04"]},
        {"shot": "s3", "sids": ["S05"]},
    ],
}


class TimelineCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "01-research").mkdir()
        (self.root / "04-audio").mkdir()
        (self.root / "05-overlay").mkdir()
        (self.root / "02-three").mkdir()
        (self.root / "job.env").write_text(
            "FPS=30\nOFFSET=0.0\nTAIL=0.4\n", encoding="utf-8")
        self.write_words(WORDS)
        self.write_beats(BEATS)

        self.patch_env = mock.patch.dict(os.environ, {}, clear=False)
        self.patch_env.start()
        for key in jobcfg.JOB_KEYS:
            os.environ.pop(key, None)

    def tearDown(self):
        self.patch_env.stop()
        self.tmp.cleanup()

    def write_words(self, data: dict) -> Path:
        path = self.root / "04-audio" / "words.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def write_beats(self, data: dict) -> Path:
        path = self.root / "02-three" / "beats.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def beats(self, *shots: tuple[str, list[str]]) -> dict:
        return {"schema": 1,
                "beats": [{"shot": shot, "sids": sids}
                          for shot, sids in shots]}

    def run_cli(self, argv) -> int:
        with contextlib.redirect_stdout(io.StringIO()):
            return three_timeline.main(argv)

    def build(self, data: dict | None = None) -> dict:
        if data is not None:
            self.write_beats(data)
        cfg = jobcfg.load(self.root)
        return three_timeline.build_timeline(
            self.root / "04-audio" / "words.json",
            self.root / "02-three" / "beats.json",
            cfg,
        )

    def error(self, data: dict | None = None) -> str:
        with self.assertRaises(ValueError) as ctx:
            self.build(data)
        return str(ctx.exception)


class TestHappyPath(TimelineCase):
    def test_shots_starts_and_durs(self):
        timeline = self.build()
        self.assertEqual(timeline["schema"], 1)
        self.assertEqual(timeline["fps"], 30)
        self.assertEqual([s["shot"] for s in timeline["shots"]],
                         ["s1", "s2", "s3"])
        self.assertEqual([s["start"] for s in timeline["shots"]],
                         [0.0, 4.6, 8.4])
        self.assertEqual([s["dur"] for s in timeline["shots"]],
                         [4.6, 3.8, 2.0])

    def test_offsets_are_local_to_the_shot(self):
        timeline = self.build()
        first = timeline["shots"][0]
        self.assertEqual([s["sid"] for s in first["sids"]], ["S01", "S02"])
        self.assertEqual([s["offset"] for s in first["sids"]], [0.0, 2.4])
        second = timeline["shots"][1]
        self.assertEqual([s["offset"] for s in second["sids"]], [0.0, 1.8])
        self.assertEqual(second["sids"][1]["start"], 6.4)
        self.assertEqual(second["sids"][1]["end"], 8.0)

    def test_total_is_dur_and_shots_end_at_dur(self):
        timeline = self.build()
        last = timeline["shots"][-1]
        dur = jobcfg.load(self.root)["DUR"]
        self.assertEqual(timeline["total"], dur)
        self.assertAlmostEqual(last["start"] + last["dur"], dur, places=6)
        self.assertAlmostEqual(sum(s["dur"] for s in timeline["shots"]),
                               dur, places=3)

    def test_hashes_are_sha256(self):
        timeline = self.build()
        for key in ("words_sha256", "beats_sha256"):
            self.assertRegex(timeline[key], re.compile(r"^[0-9a-f]{64}$"))

    def test_single_shot_covers_everything(self):
        timeline = self.build(self.beats(("s1", SIDS)))
        self.assertEqual(len(timeline["shots"]), 1)
        self.assertAlmostEqual(timeline["shots"][0]["dur"], 10.4, places=3)


class TestRejections(TimelineCase):
    def test_missing_sid(self):
        message = self.error(self.beats(("s1", ["S01", "S02"]),
                                        ("s2", ["S03", "S99"]),
                                        ("s3", ["S05"])))
        self.assertIn("S99", message)
        self.assertIn("not in words.json", message)

    def test_duplicate_sid(self):
        message = self.error(self.beats(("s1", ["S01", "S02", "S02"]),
                                        ("s2", ["S03", "S04", "S05"])))
        self.assertIn("S02", message)
        self.assertIn("more than once", message)

    def test_out_of_order_sid(self):
        message = self.error(self.beats(("s1", ["S02", "S01"]),
                                        ("s2", ["S03", "S04", "S05"])))
        self.assertIn("expected S01", message)
        self.assertIn("S02", message)

    def test_uncovered_sid(self):
        message = self.error(self.beats(("s1", ["S01", "S02"]),
                                        ("s2", ["S03", "S04"])))
        self.assertIn("S05", message)
        self.assertIn("not covered", message)

    def test_non_contiguous_beats(self):
        message = self.error(self.beats(("s1", ["S01", "S02"]),
                                        ("s2", ["S04", "S05"]),
                                        ("s3", ["S03"])))
        self.assertIn("not contiguous", message)
        self.assertIn("S03", message)

    def test_shot_id_must_be_s_number(self):
        message = self.error(self.beats(("shot1", ["S01", "S02"]),
                                        ("s2", ["S03", "S04", "S05"])))
        self.assertIn("shot1", message)
        self.assertIn("^s[0-9]+$", message)

    def test_duplicate_shot_id(self):
        message = self.error(self.beats(("s1", ["S01", "S02"]),
                                        ("s1", ["S03", "S04", "S05"])))
        self.assertIn("duplicated", message)
        self.assertIn("s1", message)

    def test_total_must_match_dur(self):
        # The first SID starts at 1.0 s (leading silence), so the shots span
        # 9.4 s while DUR is 10.4 s: abs(sum(dur) - DUR) > one frame.
        words = dict(WORDS)
        words["sentences"] = [dict(s) for s in WORDS["sentences"]]
        words["sentences"][0]["start"] = 1.0
        words["words"] = [dict(w) for w in WORDS["words"]]
        words["words"][0]["start"] = 1.0
        self.write_words(words)
        message = self.error()
        self.assertIn("shot durations sum to 9.400s", message)
        self.assertIn("DUR is 10.400s", message)
        self.assertIn("difference 1.000s", message)
        self.assertIn("one frame 0.033333s", message)

    def test_dur_too_small_for_narration(self):
        # words.dur is shorter than the last sentence, so DUR (offset + dur +
        # tail) cannot cover the narration the beats describe.
        bad = dict(WORDS)
        bad["dur"] = 8.4
        self.write_words(bad)
        cfg = jobcfg.load(self.root)
        with self.assertRaises(ValueError) as ctx:
            three_timeline.build_timeline(
                self.root / "04-audio" / "words.json",
                self.root / "02-three" / "beats.json",
                cfg,
            )
        message = str(ctx.exception)
        self.assertIn("DUR 8.800", message)
        self.assertIn("too small", message)

    def test_tail_must_reach_into_the_last_sentence(self):
        # Same guard through job.env: a negative tail shrinks DUR below the
        # narration the beats cover.
        (self.root / "job.env").write_text(
            "FPS=30\nOFFSET=0.0\nTAIL=-2.0\n", encoding="utf-8")
        message = self.error()
        self.assertIn("DUR 8.000", message)
        self.assertIn("too small", message)

    def test_all_violations_are_listed(self):
        message = self.error(self.beats(("x", ["S99", "S02"]),
                                        ("x", ["S01", "S05"])))
        self.assertIn("S99", message)
        self.assertIn("S01", message)
        self.assertIn("shot 'x'", message)


class TestCli(TimelineCase):
    def test_check_writes_nothing(self):
        out = self.root / "02-three" / "timeline.json"
        self.assertEqual(
            self.run_cli(["--production", str(self.root), "--check"]), 0)
        self.assertFalse(out.exists())

    def test_writes_timeline(self):
        out = self.root / "02-three" / "timeline.json"
        self.assertEqual(
            self.run_cli(["--production", str(self.root)]), 0)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["total"], 10.4)
        self.assertEqual(len(data["shots"]), 3)

    def test_custom_output(self):
        out = self.root / "scratch" / "timeline.json"
        self.assertEqual(
            self.run_cli(["--production", str(self.root), "--out", str(out)]),
            0,
        )
        self.assertTrue(out.is_file())

    def test_bad_beats_exit_one(self):
        self.write_beats(self.beats(("s1", ["S01", "S99"])))
        self.assertEqual(
            self.run_cli(["--production", str(self.root)]), 1)


if __name__ == "__main__":
    unittest.main()
