"""Unit tests for scripts/check_narration.py (no new dependencies)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import check_narration  # noqa: E402


def check(report, check_id):
    return next(c for c in report["checks"] if c["id"] == check_id)


class TestNarrationCheck(unittest.TestCase):
    def test_narration_150_word_not_fail(self):
        text = " ".join(["word"] * 150)
        report = check_narration.lint_text(text, mode="normal")

        self.assertEqual(report["metrics"]["word"], 150)
        self.assertEqual(check(report, "word_count")["status"], "ok")
        self.assertEqual(report["exit_code"], 0)

    def test_narration_more_165_word_fail(self):
        text = " ".join(["word"] * 180)
        report = check_narration.lint_text(text, mode="strict")

        self.assertEqual(report["metrics"]["word"], 180)
        self.assertEqual(check(report, "word_count")["status"], "fail")
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(report["exit_code"], 1)

    def test_limit_word_new_150_until_158(self):
        for n in (150, 158):
            with self.subTest(n=n):
                report = check_narration.lint_text(
                    " ".join(["word"] * n), mode="normal"
                )
                self.assertEqual(
                    check(report, "word_count")["status"], "ok"
                )

        report = check_narration.lint_text(
            " ".join(["word"] * 159), mode="normal"
        )
        self.assertEqual(
            check(report, "word_count")["status"], "warn"
        )

    def test_duration_bands_use_the_shared_contract(self):
        text = " ".join(["word"] * 150)
        cases = (
            (2.5, 60.0, "ok"),
            (2.0, 75.0, "warn"),
            (1.9, 78.95, "warn"),
            (1.6, 93.75, "fail"),
        )
        for pace, expected_seconds, expected_status in cases:
            with self.subTest(pace=pace):
                report = check_narration.lint_text(
                    text, pace=pace, tail=0.0
                )
                duration = check(report, "estimasi_durasi")
                self.assertEqual(
                    report["metrics"]["estimated_seconds"], expected_seconds
                )
                self.assertEqual(duration["status"], expected_status)

    def test_long_band_is_pass_but_asks_for_human_approval(self):
        report = check_narration.lint_text(
            " ".join(["word"] * 150), pace=1.9, tail=0.0
        )
        duration = check(report, "estimasi_durasi")

        self.assertEqual(duration["status"], "warn")
        self.assertIn("human approval", duration["detail"])
        self.assertEqual(report["verdict"], "PASS")

    def test_syllable_rate_scales_with_duration(self):
        text = " ".join(["kompresornya"] * 75)
        fast = check_narration.lint_text(text, pace=2.57, tail=0.0)
        slow = check_narration.lint_text(text, pace=1.0, tail=0.0)

        self.assertEqual(check(fast, "syllables")["status"], "warn")
        self.assertEqual(check(slow, "syllables")["status"], "ok")

    def test_duration_over_90_fails(self):
        report = check_narration.lint_text(
            " ".join(["word"] * 150), pace=1.6, tail=0.0
        )

        self.assertEqual(check(report, "estimasi_durasi")["status"], "fail")
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(report["exit_code"], 1)

    def test_cta_and_opening_fail_at_strict(self):
        text = (
            "Hai guys, jangan lupa follow dan like video ini. "
            + " ".join(["word"] * 120)
        )
        report = check_narration.lint_text(text, mode="strict")

        self.assertEqual(check(report, "cta")["status"], "fail")
        self.assertEqual(check(report, "pembuka")["status"], "fail")
        self.assertEqual(report["verdict"], "FAIL")

    def test_cta_and_opening_warn_at_mode_normal(self):
        text = (
            "Hai guys, jangan lupa follow dan like video ini. "
            + " ".join(["word"] * 120)
        )
        report = check_narration.lint_text(text, mode="normal")

        self.assertEqual(check(report, "cta")["status"], "warn")
        self.assertEqual(check(report, "pembuka")["status"], "warn")

    def test_sentence_split_does_not_split_abbreviations(self):
        text = (
            "Beli kertas, tinta, dll. lalu cetak. "
            "No. 5 ada di rak. Ini kalimat."
        )
        sentence = check_narration.split_sentences(text)

        self.assertEqual(len(sentence), 3)
        self.assertIn("dll.", sentence[0])
        self.assertTrue(sentence[1].startswith("No. 5"))
        self.assertEqual(sentence[2], "Ini kalimat")

    def test_number_extraction_finds_1920_and_60(self):
        number = check_narration.extract_numbers("Layar 1.920 piksel dan 60 detik.")
        token = [n["text"] for n in number]

        self.assertIn("1.920", token)
        self.assertIn("60", token)
        self.assertTrue(
            check_narration._number_in_facts("1.920", "1920 x 1080", "digit")
        )
        unit_60 = next(n for n in number if n["text"] == "60")["unit"]
        self.assertEqual(unit_60, "detik")

    def test_number_with_unit_without_source_fail_at_strict(self):
        text = "Daya lampu ini 500 watt."
        report = check_narration.lint_text(text, facts="Tidak ada angka.", mode="strict")

        self.assertEqual(check(report, "number")["status"], "fail")

    def test_prefix_s01_ignored_when_counting_words(self):
        text, prefix = check_narration.parse_narration(
            "S01|Satu dua tiga.\nS02|Empat lima."
        )

        self.assertTrue(prefix)
        self.assertEqual(check_narration.word_list(text), ["Satu", "dua", "tiga", "Empat", "lima"])

    def test_inline_tags_are_not_counted_as_words(self):
        text, prefix = check_narration.parse_narration(
            "S01|[serious] Satu dua [pause] tiga.\n"
            "S02|Empat lima."
        )

        self.assertTrue(prefix)
        self.assertEqual(
            check_narration.word_list(text),
            ["Satu", "dua", "tiga", "Empat", "lima"],
        )

    def test_valid_inline_tags_are_reported_and_ignored_for_word_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp) / "produksi"
            (production / "01-research").mkdir(parents=True)
            (production / "01-research" / "narration.txt").write_text(
                "S01|[serious] AC biasa boros listrik [pause] karena "
                "kompresornya mati.\n"
                "S02|Ini pertanyaan?\n"
                "S03|Ini penutup...\n",
                encoding="utf-8",
            )
            report = check_narration.analyze(production, mode="strict")
        self.assertEqual(check(report, "tts_tags")["status"], "ok")
        self.assertEqual(report["metrics"]["word"], 11)
        self.assertEqual(report["metrics"]["inline_tags"], 2)

    def test_malformed_inline_tag_fails_gate_0(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp) / "produksi"
            (production / "01-research").mkdir(parents=True)
            (production / "01-research" / "narration.txt").write_text(
                "S01|[serious]AC biasa [pause] karena kompresornya mati.\n"
                "S02|Ini pertanyaan?\n"
                "S03|Ini penutup...\n",
                encoding="utf-8",
            )
            report = check_narration.analyze(production, mode="strict")
        tags = check(report, "tts_tags")
        self.assertEqual(tags["status"], "fail")
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(report["metrics"]["inline_tags"], 2)

    def test_cli_tail_read_from_job_env(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp) / "produksi"
            (production / "01-research").mkdir(parents=True)
            (production / "01-research" / "narration.txt").write_text(
                " ".join(["word"] * 150) + "\n", encoding="utf-8"
            )
            (production / "job.env").write_text(
                "TAIL=0.134\n", encoding="utf-8"
            )
            env = {
                key: value
                for key, value in os.environ.items()
                if key not in ("TAIL", "MGP_PRODUCTION")
            }
            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "scripts" / "check_narration.py"),
                    "--production",
                    str(production),
                    "--json",
                ],
                capture_output=True,
                text=True,
                cwd=str(ROOT),
                env=env,
            )

        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["metrics"]["tail_seconds"], 0.134)

    def test_number_word_without_unit_not_warning(self):
        report = check_narration.lint_text(
            "Satu piksel berisi tiga subpiksel.",
            facts="Tidak ada angka di fakta ini.",
            mode="normal",
        )

        self.assertEqual(check(report, "number")["status"], "info")
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["metrics"]["important_numbers_missing"], 0)
        self.assertEqual(report["important_numbers_missing"], [])

    def test_number_500_watt_without_source_fail_at_strict(self):
        report = check_narration.lint_text(
            "Daya lampu 500 watt.",
            facts="Tidak ada angka.",
            mode="strict",
        )

        self.assertEqual(check(report, "number")["status"], "fail")
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(report["exit_code"], 1)

    def test_warning_only_mentions_important_number(self):
        report = check_narration.lint_text(
            "Satu piksel, daya 500 watt.",
            facts="Tidak ada angka.",
            mode="normal",
        )
        detail = check(report, "number")["detail"]

        self.assertEqual(check(report, "number")["status"], "warn")
        self.assertIn("500", detail)
        self.assertNotIn("Satu", detail)
        self.assertEqual(report["metrics"]["important_numbers_missing"], 1)

    def test_structure_fact_question_hanging_loop_ok(self):
        text = (
            "HP low batt bikin kita panik nyari charger. "
            "Tapi kenapa HP butuh charger, gak bisa dicolok langsung kayak lampu? "
            "Baterai butuh arus DC, listrik rumah arus AC. "
            "Kalau charger dan powerbank sama-sama gak ada, siap-siap..."
        )
        report = check_narration.lint_text(
            text, mode="strict", use_prefix=True
        )

        self.assertEqual(check(report, "struktur_narasi")["status"], "ok")
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["exit_code"], 0)

    def test_structure_question_first_is_warning_not_fail(self):
        text = (
            "Kenapa HP butuh charger? "
            "Baterai butuh arus DC, listrik rumah arus AC. "
            "Charger mengubah arus, lalu baterai terisi."
        )
        report = check_narration.lint_text(
            text, mode="strict", use_prefix=True
        )
        structure = check(report, "struktur_narasi")

        self.assertEqual(structure["status"], "warn")
        self.assertIn("sentence 1 is a question", structure["detail"])
        self.assertIn("sentence 2 is not a question", structure["detail"])
        self.assertIn("does not hang", structure["detail"])
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual(report["exit_code"], 0)

    def test_comment_lines_are_ignored(self):
        text, prefix = check_narration.parse_narration(
            "# a comment that must not be spoken\n"
            "S01|Satu dua.\n"
            "# another comment\n"
            "S02|Tiga empat."
        )

        self.assertTrue(prefix)
        self.assertEqual(
            check_narration.word_list(text), ["Satu", "dua", "Tiga", "empat"]
        )


if __name__ == "__main__":
    unittest.main()
