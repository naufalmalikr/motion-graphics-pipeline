"""Tests for `scripts/performance.py` with three synthetic productions.

Run from the repo root:
    python3 -m unittest tests.test_performance -v
"""

import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "performance.py"
FIXTURES = REPO_ROOT / "tests" / "fixtures" / "performance"
TEMPLATE = REPO_ROOT / "template" / "performance.md.example"


def load_module():
    spec = importlib.util.spec_from_file_location("performance_module", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_performance(*args, cwd=REPO_ROOT):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
    )


def run_json(*args):
    proc = run_performance(*args, "--json")
    if proc.returncode != 0:
        raise AssertionError(
            f"performance.py failed (exit {proc.returncode}):\n{proc.stderr}\n{proc.stdout}"
        )
    return json.loads(proc.stdout)


class PerformanceFixtureTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = run_json("--root", FIXTURES)
        cls.records = {
            (record["slug"], record["platform"]): record
            for record in cls.result["records"]
        }

    def test_scan_three_productions_and_ignore_dot_folder(self):
        self.assertEqual(self.result["file_count"], 3)
        self.assertEqual(self.result["record_count"], 4)
        slugs = {record["slug"] for record in self.result["records"]}
        self.assertEqual(
            slugs, {"alpha-sintetis", "beta-sintetis", "gamma-sintetis"}
        )
        platforms = {record["platform"] for record in self.result["records"]}
        self.assertNotIn("HiddenTikTok", platforms)
        self.assertEqual(
            len([r for r in self.result["records"] if r["slug"] == "gamma-sintetis"]),
            2,
        )

    def test_mixed_numbers_parsed(self):
        alpha = self.records[("alpha-sintetis", "TikTok")]
        self.assertEqual(alpha["views_24h"], 1200)
        self.assertEqual(alpha["views_24h_raw"], "1.2k")
        self.assertEqual(alpha["retention"], 95.0)
        self.assertEqual(alpha["avg_watch_raw"], "34 s")
        self.assertAlmostEqual(alpha["avg_watch_sec"], 34.0, places=2)
        # 34 seconds / 60 second duration from words.json = 56.67%.
        self.assertAlmostEqual(alpha["avg_watch_pct"], 56.67, places=2)
        self.assertEqual(alpha["duration_source"], "words.json")

        beta = self.records[("beta-sintetis", "Instagram Reels")]
        self.assertEqual(beta["views_24h"], 4500)
        self.assertEqual(beta["views_7d"], 12300)
        self.assertEqual(beta["retention"], 110.0)
        self.assertEqual(beta["avg_watch_pct"], 78.0)
        self.assertEqual(beta["saves"], 1200)
        self.assertEqual(beta["saves_raw"], "1,2k")
        self.assertEqual(beta["shares"], 320)
        self.assertEqual(beta["comments"], 64)

        gamma = self.records[("gamma-sintetis", "YouTube Shorts")]
        self.assertEqual(gamma["views_30d"], 1500000)
        self.assertEqual(gamma["views_30d_raw"], "1,5jt")
        self.assertEqual(gamma["saves"], 3400)
        self.assertEqual(gamma["retention"], 45.0)
        self.assertAlmostEqual(gamma["avg_watch_pct"], 20.0, places=2)
        self.assertIsNone(gamma["avg_watch_sec"])  # film duration is missing

        facebook = self.records[("gamma-sintetis", "Facebook")]
        self.assertIsNone(facebook["retention"])
        self.assertIsNone(facebook["avg_watch_pct"])
        self.assertEqual(facebook["notes"], "no retention data")

    def test_shuffled_headers_recognized(self):
        beta = self.records[("beta-sintetis", "Instagram Reels")]
        self.assertEqual(beta["published"], "2026-11-20")
        self.assertEqual(beta["views_7d"], 12300)

    def test_age_and_bucket_separated(self):
        alpha = self.records[("alpha-sintetis", "TikTok")]
        beta = self.records[("beta-sintetis", "Instagram Reels")]
        gamma = self.records[("gamma-sintetis", "YouTube Shorts")]
        self.assertEqual(alpha["age_days"], 1)
        self.assertEqual(alpha["age_bucket"], "24 hours")
        self.assertEqual(beta["age_days"], 7)
        self.assertEqual(beta["age_bucket"], "7 days")
        self.assertEqual(gamma["age_days"], 30)
        self.assertEqual(gamma["age_bucket"], "30 days")

        buckets = [ranking["bucket"] for ranking in self.result["rankings"]]
        self.assertEqual(buckets, ["24 hours", "7 days", "30 days"])
        for ranking in self.result["rankings"]:
            self.assertTrue(
                all(row["age_bucket"] == ranking["bucket"] for row in ranking["rows"])
            )
        self.assertTrue(
            any("Data ages differ" in warning for warning in self.result["warnings"])
        )

    def test_ranking_retention_then_avg_watch(self):
        by_bucket = {
            ranking["bucket"]: ranking["rows"] for ranking in self.result["rankings"]
        }
        self.assertEqual(by_bucket["24 hours"][0]["platform"], "TikTok")
        self.assertEqual(by_bucket["7 days"][0]["platform"], "Instagram Reels")
        self.assertEqual(by_bucket["30 days"][0]["platform"], "YouTube Shorts")
        self.assertEqual(by_bucket["30 days"][1]["platform"], "Facebook")
        self.assertEqual(by_bucket["7 days"][0]["rank"], 1)

    def test_min_views_filters_small_rows(self):
        result = run_json("--root", FIXTURES, "--min-views", "10000")
        self.assertEqual(result["record_count"], 3)
        slugs = {record["slug"] for record in result["records"]}
        self.assertNotIn("alpha-sintetis", slugs)
        self.assertEqual(len(result["excluded_by_min_views"]), 1)
        excluded = result["excluded_by_min_views"][0]
        self.assertEqual(excluded["slug"], "alpha-sintetis")
        self.assertEqual(excluded["reference_views"], 1200)
        self.assertEqual(result["record_count"] + len(result["excluded_by_min_views"]), 4)

    def test_output_text_contains_warning_and_table(self):
        proc = run_performance("--root", FIXTURES)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Production performance", proc.stdout)
        self.assertIn("Data ages differ", proc.stdout)
        self.assertIn("Retention >100%", proc.stdout)
        self.assertIn("alpha-sintetis", proc.stdout)
        self.assertIn("Views 24h", proc.stdout)
        self.assertIn("Notes", proc.stdout)
        self.assertNotIn("999%", proc.stdout)


class PerformanceWithoutDataTest(unittest.TestCase):
    def test_without_file_exit_zero(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "kosong").mkdir()
            proc = run_performance("--root", temp)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("No performance data yet", proc.stdout)

    def test_missing_root_exit_two(self):
        proc = run_performance("--root", REPO_ROOT / "tests" / "does-not-exist")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("folder not found", proc.stderr)


class PerformanceParserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_module()

    def test_mixed_units(self):
        parse_count = self.module.parse_count
        self.assertEqual(parse_count("1.2k"), 1200)
        self.assertEqual(parse_count("12,3k"), 12300)
        self.assertEqual(parse_count("1,5jt"), 1_500_000)
        self.assertEqual(parse_count("2M"), 2_000_000)
        self.assertEqual(parse_count("3.400"), 3400)
        self.assertEqual(parse_count("1,5 rb"), 1500)
        self.assertIsNone(parse_count("-"))

    def test_percent_and_seconds(self):
        self.assertEqual(self.module.parse_percent("12,3%"), 12.3)
        self.assertEqual(self.module.parse_percent("110%"), 110.0)
        self.assertEqual(self.module.parse_seconds("1:30"), 90)
        self.assertEqual(self.module.parse_seconds("1,5 menit"), 90)
        self.assertEqual(self.module.parse_seconds("42 s"), 42)

    def test_avg_watch_without_unit_assumed_seconds(self):
        self.assertEqual(self.module.parse_avg_watch("42"), (None, 42.0))
        self.assertEqual(self.module.parse_avg_watch("70%"), (70.0, None))

    def test_header_with_description_in_parentheses(self):
        fields, unknown = self.module.map_headers(
            ["Avg. Watch (detik)", "Views (24h)"]
        )
        self.assertEqual(set(fields.values()), {"avg_watch", "views_24h"})
        self.assertEqual(unknown, [])

    def test_duration_from_job_env_and_words(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "job.env").write_text("DUR=42\n", encoding="utf-8")
            self.assertEqual(
                self.module.film_duration(folder), (42.0, "job.env:DUR")
            )

        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "job.env").write_text(
                "OFFSET=0.2\nTAIL=0.5\n", encoding="utf-8"
            )
            audio = folder / "04-audio"
            audio.mkdir()
            (audio / "words.json").write_text(
                '[{"word": "akhir", "start": 9.0, "end": 10.0}]',
                encoding="utf-8",
            )
            self.assertEqual(
                self.module.film_duration(folder), (10.7, "job.env+words.json")
            )


class PerformanceTemplateTest(unittest.TestCase):
    def test_header_table_exact(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        header = (
            "| Platform | Published | Views 24h | Views 7d | Views 30d | "
            "Avg watch | Retention | Saves | Shares | Comments | Notes |"
        )
        self.assertIn(header, text)
        empty = "|  |  |  |  |  |  |  |  |  |  |  |"
        self.assertEqual(
            len([line for line in text.splitlines() if line.strip() == empty]),
            2,
        )

    def test_how_to_read(self):
        text = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("## How to read it", text)
        self.assertIn("100%", text)
        self.assertIn("loop", text)
        self.assertIn("24 hours with 24 hours", text)
        self.assertIn("seconds", text)
        self.assertIn("percent", text)


if __name__ == "__main__":
    unittest.main()
