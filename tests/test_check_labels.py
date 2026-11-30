"""Unit tests for scripts/check_labels.py (P1-5).

Run from the repo root:
    .venv/bin/python -m unittest tests.test_check_labels -v

Small fixture: two sentences, one numeric fact. Each test writes its own
`01-research/labels.json` into a temporary folder.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_labels  # noqa: E402

WORDS_FIXTURE = {
    "dur": 3.0,
    "offset": 0.0,
    "tail": 0.4,
    "sentences": [
        {"sid": "S01", "text": "Buka printer sekarang.",
         "start": 0.0, "end": 1.4},
        {"sid": "S02", "text": "Tiga subpiksel per piksel.",
         "start": 1.6, "end": 3.0},
    ],
    "words": [
        {"sid": "S01", "word": "Buka", "start": 0.0, "end": 0.4},
        {"sid": "S01", "word": "printer", "start": 0.4, "end": 0.9},
        {"sid": "S01", "word": "sekarang.", "start": 0.9, "end": 1.4},
        {"sid": "S02", "word": "Tiga", "start": 1.6, "end": 1.9},
        {"sid": "S02", "word": "subpiksel", "start": 1.9, "end": 2.4},
        {"sid": "S02", "word": "per", "start": 2.4, "end": 2.6},
        {"sid": "S02", "word": "piksel.", "start": 2.6, "end": 3.0},
    ],
}

FACTS_TEXT = "# Facts\n\n| Fact | Number / value |\n|---|---|\n| Subpixel | 3 subpixels |\n"


def create_production(tmp: str, labels, facts: str = FACTS_TEXT) -> Path:
    prod = Path(tmp) / "produksi"
    (prod / "01-research").mkdir(parents=True)
    (prod / "04-audio").mkdir()
    (prod / "01-research" / "narration.txt").write_text(
        "Buka printer sekarang. Tiga subpiksel per piksel.\n", encoding="utf-8")
    (prod / "01-research" / "facts.md").write_text(facts, encoding="utf-8")
    (prod / "04-audio" / "words.json").write_text(
        json.dumps(WORDS_FIXTURE), encoding="utf-8")
    (prod / "01-research" / "labels.json").write_text(
        json.dumps({"labels": labels}), encoding="utf-8")
    return prod


def label(**change):
    data = {"text": "PRINTER", "anchor": "S01 printer",
            "offset": 0.0, "duration": 0.6, "style": "chip"}
    data.update(change)
    return data


class TestLabelCheck(unittest.TestCase):
    def _lint(self, labels, facts=FACTS_TEXT, strict=False):
        with tempfile.TemporaryDirectory() as tmp:
            prod = create_production(tmp, labels, facts=facts)
            return check_labels.lint_labels(prod, strict=strict)

    def test_anchor_found_pass(self):
        report = self._lint([label()])
        self.assertEqual(report["verdict"], "PASS", report["checks"])
        self.assertEqual(report["exit_code"], 0)
        self.assertTrue(any(
            c["id"] == "label_0_anchor" and c["status"] == "ok"
            for c in report["checks"]))

    def test_anchor_missing_fail(self):
        report = self._lint([label(anchor="S01 ungu")])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(report["exit_code"], 1)
        failed = [c for c in report["checks"] if c["status"] == "fail"]
        self.assertTrue(any("ungu" in c["detail"] for c in failed))

    def test_duration_too_short_fail(self):
        report = self._lint([label(duration=0.2)])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "label_0_durasi" and c["status"] == "fail"
            for c in report["checks"]))

    def test_label_covers_next_cue_fail(self):
        report = self._lint([
            label(anchor="S01", anchor_end="S02", duration=5.0),
        ])
        self.assertEqual(report["verdict"], "FAIL")
        failed = [c for c in report["checks"] if c["status"] == "fail"]
        self.assertTrue(any("past the next cue" in c["detail"]
                            for c in failed))

    def test_overlap_style_same_fail(self):
        report = self._lint([
            label(text="A", anchor="S01 printer", duration=1.0),
            label(text="B", anchor="S01 sekarang", duration=1.0),
        ])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "overlap" and c["status"] == "fail"
            for c in report["checks"]))

    def test_overlap_style_diff_not_fail(self):
        report = self._lint([
            label(text="A", anchor="S01 printer", duration=1.0),
            label(text="B", anchor="S01 sekarang", duration=1.0,
                  style="headline"),
        ])
        self.assertEqual(report["verdict"], "PASS", report["checks"])

    def test_overlap_style_diff_same_area_fail(self):
        report = self._lint([
            label(text="A", anchor="S01 printer", duration=1.0,
                  style="chip", area="kanan-atas"),
            label(text="B", anchor="S01 sekarang", duration=1.0,
                  style="headline", area="kanan-atas"),
        ])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "overlap" and c["status"] == "fail"
            for c in report["checks"]))

    def test_overlap_style_diff_area_diff_not_fail(self):
        report = self._lint([
            label(text="A", anchor="S01 printer", duration=1.0,
                  style="chip", area="kanan-atas"),
            label(text="B", anchor="S01 sekarang", duration=1.0,
                  style="headline", area="tengah"),
        ])
        self.assertEqual(report["verdict"], "PASS", report["checks"])

    def test_number_without_facts_fail(self):
        report = self._lint([
            label(text="6220800 SUBPIKSEL", duration=0.6),
        ])
        self.assertEqual(report["verdict"], "FAIL")
        failed = [c for c in report["checks"] if c["status"] == "fail"]
        self.assertTrue(any("6220800" in c["detail"] for c in failed))

    def test_number_present_in_facts_pass(self):
        report = self._lint([
            label(text="3 SUBPIKSEL", duration=0.6),
        ])
        self.assertEqual(report["verdict"], "PASS", report["checks"])

    def test_number_start_required_present_in_facts(self):
        report = self._lint([label(text="01 LAYAR", duration=0.6)])
        self.assertEqual(report["verdict"], "FAIL")
        failed = [c for c in report["checks"] if c["status"] == "fail"]
        self.assertTrue(any("01" in c["detail"] for c in failed))

    def test_offset_at_outer_tolerance_fail(self):
        report = self._lint([label(offset=0.4)])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "label_0_offset" and c["status"] == "fail"
            for c in report["checks"]))

    def test_labels_json_missing_warn_then_fail_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = create_production(tmp, [label()])
            (prod / "01-research" / "labels.json").unlink()
            normal = check_labels.lint_labels(prod)
            strict_report = check_labels.lint_labels(prod, strict=True)
        self.assertEqual(normal["verdict"], "PASS")
        self.assertEqual(normal["summary"]["warn"], 1)
        self.assertEqual(strict_report["verdict"], "FAIL")


class TestChipWholeWord(unittest.TestCase):
    """A chip shows the whole word; an invented abbreviation is a failure."""

    def _lint(self, labels, strict=False):
        with tempfile.TemporaryDirectory() as tmp:
            prod = create_production(tmp, labels)
            return check_labels.lint_labels(prod, strict=strict)

    def test_letter_is_rejected(self):
        report = self._lint([label(letter="PR")])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "label_0_letter" and c["status"] == "fail"
            for c in report["checks"]), report["checks"])

    def test_name_must_equal_text(self):
        report = self._lint([label(name="PRINTER X")])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "label_0_name" and c["status"] == "fail"
            for c in report["checks"]), report["checks"])

    def test_name_equal_text_passes(self):
        report = self._lint([label(name="PRINTER")])
        self.assertEqual(report["verdict"], "PASS", report["checks"])

    def test_production_style_chip_passes(self):
        # The fixed AC-window shape: text/name/color/ink, no letter.
        report = self._lint([label(
            text="KATUP EKSPANSI", anchor="S01 printer",
            name="KATUP EKSPANSI", color="#5aa8e0", ink="#10202e",
        )])
        self.assertEqual(report["verdict"], "PASS", report["checks"])

    def test_size_must_be_positive_int(self):
        report = self._lint([label(size="big")])
        self.assertEqual(report["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "label_0_size" and c["status"] == "fail"
            for c in report["checks"]), report["checks"])


if __name__ == "__main__":
    unittest.main()
