"""Report keys emitted by the Gate-0 checker scripts must stay consistent.

Every checker builds a report dict and its own `print_human_report` reads that
dict by key. A half-finished rename can leave a read pointing at a key nothing
writes; that only shows up when the human report actually prints. These tests
run the real CLI on the selftest fixtures so a dict-key mismatch fails here
instead of during a production run.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "selftest"
PYTHON = sys.executable


def run_checker(script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [PYTHON, str(ROOT / "scripts" / script), *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


class CheckerReportTest(unittest.TestCase):
    """Each checker must print its human report without a KeyError."""

    def assert_report_ok(self, proc: subprocess.CompletedProcess) -> None:
        self.assertNotIn(
            "Traceback", proc.stderr,
            f"checker crashed:\n{proc.stderr[-2000:]}",
        )
        self.assertNotIn("KeyError", proc.stderr)
        self.assertTrue(
            proc.stdout.strip(),
            f"checker printed no report:\n{proc.stderr[-2000:]}",
        )

    def test_check_narration_human_report(self) -> None:
        proc = run_checker(
            "check_narration.py", "--production", str(FIXTURES)
        )
        self.assert_report_ok(proc)
        self.assertIn("Measure", proc.stdout)
        self.assertIn("Summary", proc.stdout)

    def test_check_narration_json_metrics(self) -> None:
        proc = run_checker(
            "check_narration.py", "--production", str(FIXTURES), "--json"
        )
        self.assert_report_ok(proc)
        report = json.loads(proc.stdout)
        for key in ("metrics", "summary", "verdict", "checks"):
            self.assertIn(key, report)
        for key in ("word", "syllables", "estimated_seconds", "tail_seconds"):
            self.assertIn(key, report["metrics"])

    def test_check_storyboard_human_report(self) -> None:
        proc = run_checker(
            "check_storyboard.py", "--production", str(FIXTURES)
        )
        self.assert_report_ok(proc)
        self.assertIn("Measure", proc.stdout)
        self.assertIn("beats", proc.stdout)
        self.assertIn("Summary", proc.stdout)

    def test_check_storyboard_json_keys(self) -> None:
        proc = run_checker(
            "check_storyboard.py", "--production", str(FIXTURES), "--json"
        )
        self.assert_report_ok(proc)
        report = json.loads(proc.stdout)
        for key in ("storyboard_path", "narration_path", "beat_count",
                    "summary", "checks", "verdict"):
            self.assertIn(key, report)

    def test_check_labels_human_report(self) -> None:
        proc = run_checker(
            "check_labels.py", "--production", str(FIXTURES)
        )
        self.assert_report_ok(proc)
        self.assertIn("Measure", proc.stdout)
        self.assertIn("Summary", proc.stdout)

    def test_check_labels_json_keys(self) -> None:
        proc = run_checker(
            "check_labels.py", "--production", str(FIXTURES), "--json"
        )
        self.assert_report_ok(proc)
        report = json.loads(proc.stdout)
        for key in ("facts_path", "label_count", "label_valid",
                    "summary", "checks", "verdict"):
            self.assertIn(key, report)


if __name__ == "__main__":
    unittest.main()
