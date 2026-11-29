"""Unit test untuk scripts/check_labels.py (P1-5).

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_cek_label -v

Fixture kecil: dua kalimat, satu fakta angka. Setiap test menulis
`01-research/labels.json` sendiri ke folder sementara.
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

FACTS_TEXT = "# Fakta\n\n| Fakta | Angka |\n|---|---|\n| Subpiksel | 3 subpiksel |\n"


def create_production(tmp: str, labels, fakta: str = FACTS_TEXT) -> Path:
    prod = Path(tmp) / "produksi"
    (prod / "01-research").mkdir(parents=True)
    (prod / "04-audio").mkdir()
    (prod / "01-research" / "narration.txt").write_text(
        "Buka printer sekarang. Tiga subpiksel per piksel.\n", encoding="utf-8")
    (prod / "01-research" / "facts.md").write_text(fakta, encoding="utf-8")
    (prod / "04-audio" / "words.json").write_text(
        json.dumps(WORDS_FIXTURE), encoding="utf-8")
    (prod / "01-research" / "labels.json").write_text(
        json.dumps({"labels": labels}), encoding="utf-8")
    return prod


def label(**ubah):
    data = {"text": "PRINTER", "anchor": "S01 printer",
            "offset": 0.0, "duration": 0.6, "style": "chip"}
    data.update(ubah)
    return data


class TestCekLabel(unittest.TestCase):
    def _lint(self, labels, fakta=FACTS_TEXT, strict=False):
        with tempfile.TemporaryDirectory() as tmp:
            prod = create_production(tmp, labels, fakta=fakta)
            return check_labels.lint_labels(prod, strict=strict)

    def test_anchor_ditemukan_pass(self):
        laporan = self._lint([label()])
        self.assertEqual(laporan["verdict"], "PASS", laporan["checks"])
        self.assertEqual(laporan["exit_code"], 0)
        self.assertTrue(any(
            c["id"] == "label_0_anchor" and c["status"] == "ok"
            for c in laporan["checks"]))

    def test_anchor_hilang_fail(self):
        laporan = self._lint([label(anchor="S01 ungu")])
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertEqual(laporan["exit_code"], 1)
        gagal = [c for c in laporan["checks"] if c["status"] == "fail"]
        self.assertTrue(any("ungu" in c["detail"] for c in gagal))

    def test_duration_too_short_fail(self):
        laporan = self._lint([label(duration=0.2)])
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "label_0_durasi" and c["status"] == "fail"
            for c in laporan["checks"]))

    def test_label_menutupi_cue_berikutnya_fail(self):
        laporan = self._lint([
            label(anchor="S01", anchor_end="S02", duration=5.0),
        ])
        self.assertEqual(laporan["verdict"], "FAIL")
        gagal = [c for c in laporan["checks"] if c["status"] == "fail"]
        self.assertTrue(any("melewati cue berikutnya" in c["detail"]
                            for c in gagal))

    def test_overlap_style_same_fail(self):
        laporan = self._lint([
            label(text="A", anchor="S01 printer", duration=1.0),
            label(text="B", anchor="S01 sekarang", duration=1.0),
        ])
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "overlap" and c["status"] == "fail"
            for c in laporan["checks"]))

    def test_overlap_style_diff_tidak_fail(self):
        laporan = self._lint([
            label(text="A", anchor="S01 printer", duration=1.0),
            label(text="B", anchor="S01 sekarang", duration=1.0,
                  style="headline"),
        ])
        self.assertEqual(laporan["verdict"], "PASS", laporan["checks"])

    def test_overlap_style_diff_area_same_fail(self):
        laporan = self._lint([
            label(text="A", anchor="S01 printer", duration=1.0,
                  style="chip", area="kanan-atas"),
            label(text="B", anchor="S01 sekarang", duration=1.0,
                  style="headline", area="kanan-atas"),
        ])
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "overlap" and c["status"] == "fail"
            for c in laporan["checks"]))

    def test_overlap_style_diff_area_diff_tidak_fail(self):
        laporan = self._lint([
            label(text="A", anchor="S01 printer", duration=1.0,
                  style="chip", area="kanan-atas"),
            label(text="B", anchor="S01 sekarang", duration=1.0,
                  style="headline", area="tengah"),
        ])
        self.assertEqual(laporan["verdict"], "PASS", laporan["checks"])

    def test_number_without_facts_fail(self):
        laporan = self._lint([
            label(text="6220800 SUBPIKSEL", duration=0.6),
        ])
        self.assertEqual(laporan["verdict"], "FAIL")
        gagal = [c for c in laporan["checks"] if c["status"] == "fail"]
        self.assertTrue(any("6220800" in c["detail"] for c in gagal))

    def test_number_ada_at_facts_pass(self):
        laporan = self._lint([
            label(text="3 SUBPIKSEL", duration=0.6),
        ])
        self.assertEqual(laporan["verdict"], "PASS", laporan["checks"])

    def test_number_start_required_ada_at_facts(self):
        laporan = self._lint([label(text="01 LAYAR", duration=0.6)])
        self.assertEqual(laporan["verdict"], "FAIL")
        gagal = [c for c in laporan["checks"] if c["status"] == "fail"]
        self.assertTrue(any("01" in c["detail"] for c in gagal))

    def test_offset_at_outer_tolerance_fail(self):
        laporan = self._lint([label(offset=0.4)])
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertTrue(any(
            c["id"] == "label_0_offset" and c["status"] == "fail"
            for c in laporan["checks"]))

    def test_labels_json_hilang_warn_then_fail_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = create_production(tmp, [label()])
            (prod / "01-research" / "labels.json").unlink()
            normal = check_labels.lint_labels(prod)
            ketat = check_labels.lint_labels(prod, strict=True)
        self.assertEqual(normal["verdict"], "PASS")
        self.assertEqual(normal["ringkasan"]["warn"], 1)
        self.assertEqual(ketat["verdict"], "FAIL")


if __name__ == "__main__":
    unittest.main()
