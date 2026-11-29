"""Unit test versioning output + history.md (P2-1).

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_versioning -v

Tidak menjalankan TTS, Blender, HyperFrames, atau ffmpeg.
"""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts import jobcfg, history  # noqa: E402


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.patch_env = mock.patch.dict(os.environ, {}, clear=False)
        self.patch_env.start()
        os.environ.pop("VERSION", None)

    def tearDown(self):
        self.patch_env.stop()
        self.tmp.cleanup()

    def write_history(self, content: str) -> Path:
        path = self.root / "history.md"
        path.write_text(content, encoding="utf-8")
        return path

    def line_data(self) -> list[str]:
        path = self.root / "history.md"
        if not path.exists():
            return []
        return [
            b for b in path.read_text(encoding="utf-8").splitlines()
            if jobcfg.parse_history_row(b) is not None
        ]


class TestVersiBerikut(Base):
    def test_start_one_without_history(self):
        self.assertEqual(jobcfg.next_version(self.root), 1)
        self.assertEqual(jobcfg.last_version(self.root), 0)

    def test_version_from_job_env(self):
        (self.root / "job.env").write_text("VERSION=4\n", encoding="utf-8")
        self.assertEqual(jobcfg.next_version(self.root), 4)

    def test_environment_menang_top_job_env(self):
        (self.root / "job.env").write_text("VERSION=4\n", encoding="utf-8")
        os.environ["VERSION"] = "9"
        self.assertEqual(jobcfg.next_version(self.root), 9)

    def test_auto_increment_from_version_tertinggi(self):
        self.write_history(
            "# Riwayat\n\n"
            "| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |\n"
            "|---:|---|---:|---:|---|---|---|---|\n"
            "| 1 | 2026-11-27 | 60,13 dtk | 124 | finalisasi | | film-final.mp4 | |\n"
            "| 3 | 2026-11-28 | 60,10 dtk | 125 | ganti caption | | film-final.mp4 | |\n"
        )
        self.assertEqual(jobcfg.last_version(self.root), 3)
        self.assertEqual(jobcfg.next_version(self.root), 4)

    def test_version_tidak_valid_rejected(self):
        for value in ("abc", "0", "-2", "1.5"):
            (self.root / "job.env").write_text(
                f"VERSION={value}\n", encoding="utf-8")
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    jobcfg.next_version(self.root)

    def test_count_word_from_words_json(self):
        audio = self.root / "04-audio"
        audio.mkdir()
        words = {
            "dur": 1.0,
            "sentences": [{"sid": "S01", "text": "satu dua",
                           "start": 0.0, "end": 1.0}],
            "words": [
                {"sid": "S01", "word": "satu", "start": 0.0, "end": 0.5},
                {"sid": "S01", "word": "dua", "start": 0.5, "end": 1.0},
            ],
        }
        (audio / "words.json").write_text(json.dumps(words), encoding="utf-8")
        self.assertEqual(jobcfg.word_count(self.root), 2)
        self.assertIsNone(jobcfg.word_count(self.root / "kosong"))

    def test_count_word_none_if_tidak_ada(self):
        self.assertIsNone(jobcfg.word_count(self.root))


class TestParseRiwayat(Base):
    def test_parse_one_line(self):
        line = (
            "| 2 | 2026-11-27 | 60,13 dtk | 124 | finalisasi | "
            "8,0 / 7,9 (TAYANG) | film-final.mp4, x-v2.mp4 | I=-16,2 |"
        )
        data = jobcfg.parse_history_row(line)
        self.assertIsNotNone(data)
        self.assertEqual(data["version"], 2)
        self.assertEqual(data["date"], "2026-11-27")
        self.assertEqual(data["duration"], "60,13 dtk")
        self.assertEqual(data["words"], "124")
        self.assertEqual(data["score"], "8,0 / 7,9 (TAYANG)")
        self.assertEqual(data["output"], "film-final.mp4, x-v2.mp4")
        self.assertEqual(data["notes"], "I=-16,2")

    def test_header_and_pemisah_ignored(self):
        for line in (
            "| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |",
            "|---:|---|---:|---:|---|---|---|---|",
            "| - | 2026-11-27 | | | | | | |",
            "| 0 | 2026-11-27 | | | | | | |",
            "| 1 | cuma | empat | kolom |",
            "bukan tabel",
        ):
            with self.subTest(line=line):
                self.assertIsNone(jobcfg.parse_history_row(line))

    def test_read_history_only_line_data(self):
        self.write_history(
            "# Riwayat\n\n"
            "| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |\n"
            "|---:|---|---:|---:|---|---|---|---|\n"
            "| 1 | 2026-11-27 | 60,13 dtk | 124 | finalisasi | | a | |\n"
            "\n"
            "| 2 | 2026-11-28 | 60,10 dtk | 125 | perbaikan | | b | |\n"
        )
        data = jobcfg.read_history(self.root)
        self.assertEqual([d["version"] for d in data], [1, 2])
        self.assertEqual(data[1]["changes"], "perbaikan")


class TestTulisRiwayat(Base):
    def test_idempoten_version_same_diperbarui(self):
        jobcfg.write_history_row(self.root, {
            "version": 1, "date": "2026-11-27", "duration": "60,13 dtk",
            "words": 124, "changes": "finalisasi", "score": "",
            "output": "film-final.mp4", "notes": "awal",
        })
        jobcfg.write_history_row(self.root, {
            "version": 1, "date": "2026-11-27", "duration": "60,13 dtk",
            "words": 124, "changes": "ganti caption", "score": "",
            "output": "film-final.mp4, x-v1.mp4", "notes": "revisi",
        })
        line = self.line_data()
        self.assertEqual(len(line), 1)
        data = jobcfg.parse_history_row(line[0])
        self.assertEqual(data["changes"], "ganti caption")
        self.assertEqual(data["output"], "film-final.mp4, x-v1.mp4")
        self.assertEqual(data["notes"], "revisi")

    def test_version_new_ditambah_without_overwrite(self):
        for version_2 in (1, 2, 1):
            jobcfg.write_history_row(self.root, {
                "version": version_2, "date": "2026-11-27",
                "duration": "60,00 dtk", "words": 120,
                "changes": f"v{version_2}", "score": "", "output": "",
                "notes": "",
            })
        data = [jobcfg.parse_history_row(b) for b in self.line_data()]
        self.assertEqual([d["version"] for d in data], [1, 2])
        self.assertEqual(data[0]["changes"], "v1")

    def test_use_template_new(self):
        template = self.root / "riwayat.example"
        template.write_text(
            "# Riwayat khusus\n\n"
            "| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |\n"
            "|---:|---|---:|---:|---|---|---|---|\n",
            encoding="utf-8",
        )
        jobcfg.write_history_row(
            self.root,
            {"version": 1, "date": "2026-11-27", "duration": "1,00 dtk",
             "words": 1, "changes": "tes", "score": "", "output": "",
             "notes": ""},
            template=template,
        )
        text = (self.root / "history.md").read_text(encoding="utf-8")
        self.assertIn("# Riwayat khusus", text)
        self.assertEqual(len(self.line_data()), 1)

    def test_pipe_and_newline_dibersihkan(self):
        line = jobcfg.format_history_row({
            "version": 1, "date": "2026-11-27", "duration": "1,00 dtk",
            "words": 1, "changes": "a | b", "score": "",
            "output": "x\ny", "notes": "",
        })
        self.assertEqual(line.count("|"), len(jobcfg.HISTORY_COLUMNS) + 1)
        self.assertNotIn("\n", line)
        self.assertIn("a / b", line)


class TestSkorJuri(Base):
    def write_judge_score(self, number: int, content, technical, verdict):
        folder = self.root / "06-output" / "juri"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"judge-v{number}.json").write_text(json.dumps({
            "konten": {f"d{i}": v for i, v in enumerate(content)},
            "teknis": {f"d{i}": v for i, v in enumerate(technical)},
            "putusan": verdict,
        }), encoding="utf-8")

    def test_memilih_number_terbaru_secara_numerik(self):
        self.write_judge_score(2, [8] * 6, [8] * 5, "TAYANG")
        self.write_judge_score(10, [7] * 6, [6] * 5, "PERBAIKI")
        self.assertEqual(
            history.judge_score(self.root), "7,0 / 6,0 (PERBAIKI)")

    def test_empty_if_not_yet_ada_judge(self):
        self.assertEqual(history.judge_score(self.root), "")

    def test_file_broken_skipped(self):
        self.write_judge_score(1, [8] * 6, [8] * 5, "TAYANG")
        folder = self.root / "06-output" / "juri"
        (folder / "judge-v2.json").write_text("{rusak", encoding="utf-8")
        self.assertEqual(
            history.judge_score(self.root), "8,0 / 8,0 (TAYANG)")

    def test_duration_diformat_koma(self):
        self.assertEqual(history.format_duration("60.1333"), "60,13 dtk")
        self.assertEqual(history.format_duration("sudah teks"), "sudah teks")
        self.assertEqual(history.format_duration(None), "")

    def test_write_history_complete(self):
        self.write_judge_score(1, [8] * 6, [9] * 5, "TAYANG")
        path, version = history.write(
            self.root, version=1, date="2026-11-27", duration="60.1333",
            words=124, changes="finalize", output="film-final.mp4",
            notes="I=-16,2 LUFS",
        )
        self.assertEqual(version, 1)
        self.assertTrue(path.exists())
        data = jobcfg.parse_history_row(self.line_data()[0])
        self.assertEqual(data["duration"], "60,13 dtk")
        self.assertEqual(data["words"], "124")
        self.assertEqual(data["score"], "8,0 / 9,0 (TAYANG)")
        self.assertEqual(data["notes"], "I=-16,2 LUFS")


if __name__ == "__main__":
    unittest.main()
