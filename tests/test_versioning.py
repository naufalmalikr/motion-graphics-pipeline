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

from scripts import jobcfg, riwayat  # noqa: E402


class Basis(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

        self.patch_env = mock.patch.dict(os.environ, {}, clear=False)
        self.patch_env.start()
        os.environ.pop("VERSION", None)

    def tearDown(self):
        self.patch_env.stop()
        self.tmp.cleanup()

    def tulis_riwayat(self, isi: str) -> Path:
        path = self.root / "history.md"
        path.write_text(isi, encoding="utf-8")
        return path

    def baris_data(self) -> list[str]:
        path = self.root / "history.md"
        if not path.exists():
            return []
        return [
            b for b in path.read_text(encoding="utf-8").splitlines()
            if jobcfg.parse_baris_riwayat(b) is not None
        ]


class TestVersiBerikut(Basis):
    def test_mulai_satu_tanpa_riwayat(self):
        self.assertEqual(jobcfg.versi_berikut(self.root), 1)
        self.assertEqual(jobcfg.versi_terakhir(self.root), 0)

    def test_versi_dari_job_env(self):
        (self.root / "job.env").write_text("VERSION=4\n", encoding="utf-8")
        self.assertEqual(jobcfg.versi_berikut(self.root), 4)

    def test_environment_menang_atas_job_env(self):
        (self.root / "job.env").write_text("VERSION=4\n", encoding="utf-8")
        os.environ["VERSION"] = "9"
        self.assertEqual(jobcfg.versi_berikut(self.root), 9)

    def test_auto_increment_dari_versi_tertinggi(self):
        self.tulis_riwayat(
            "# Riwayat\n\n"
            "| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |\n"
            "|---:|---|---:|---:|---|---|---|---|\n"
            "| 1 | 2026-11-27 | 60,13 dtk | 124 | finalisasi | | film-final.mp4 | |\n"
            "| 3 | 2026-11-28 | 60,10 dtk | 125 | ganti caption | | film-final.mp4 | |\n"
        )
        self.assertEqual(jobcfg.versi_terakhir(self.root), 3)
        self.assertEqual(jobcfg.versi_berikut(self.root), 4)

    def test_versi_tidak_valid_ditolak(self):
        for nilai in ("abc", "0", "-2", "1.5"):
            (self.root / "job.env").write_text(
                f"VERSION={nilai}\n", encoding="utf-8")
            with self.subTest(nilai=nilai):
                with self.assertRaises(ValueError):
                    jobcfg.versi_berikut(self.root)

    def test_jumlah_kata_dari_words_json(self):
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
        self.assertEqual(jobcfg.jumlah_kata(self.root), 2)
        self.assertIsNone(jobcfg.jumlah_kata(self.root / "kosong"))

    def test_jumlah_kata_none_kalau_tidak_ada(self):
        self.assertIsNone(jobcfg.jumlah_kata(self.root))


class TestParseRiwayat(Basis):
    def test_parse_satu_baris(self):
        baris = (
            "| 2 | 2026-11-27 | 60,13 dtk | 124 | finalisasi | "
            "8,0 / 7,9 (TAYANG) | film-final.mp4, x-v2.mp4 | I=-16,2 |"
        )
        data = jobcfg.parse_baris_riwayat(baris)
        self.assertIsNotNone(data)
        self.assertEqual(data["versi"], 2)
        self.assertEqual(data["tanggal"], "2026-11-27")
        self.assertEqual(data["durasi"], "60,13 dtk")
        self.assertEqual(data["kata"], "124")
        self.assertEqual(data["skor"], "8,0 / 7,9 (TAYANG)")
        self.assertEqual(data["output"], "film-final.mp4, x-v2.mp4")
        self.assertEqual(data["catatan"], "I=-16,2")

    def test_header_dan_pemisah_diabaikan(self):
        for baris in (
            "| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |",
            "|---:|---|---:|---:|---|---|---|---|",
            "| - | 2026-11-27 | | | | | | |",
            "| 0 | 2026-11-27 | | | | | | |",
            "| 1 | cuma | empat | kolom |",
            "bukan tabel",
        ):
            with self.subTest(baris=baris):
                self.assertIsNone(jobcfg.parse_baris_riwayat(baris))

    def test_baca_riwayat_hanya_baris_data(self):
        self.tulis_riwayat(
            "# Riwayat\n\n"
            "| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |\n"
            "|---:|---|---:|---:|---|---|---|---|\n"
            "| 1 | 2026-11-27 | 60,13 dtk | 124 | finalisasi | | a | |\n"
            "\n"
            "| 2 | 2026-11-28 | 60,10 dtk | 125 | perbaikan | | b | |\n"
        )
        data = jobcfg.baca_riwayat(self.root)
        self.assertEqual([d["versi"] for d in data], [1, 2])
        self.assertEqual(data[1]["perubahan"], "perbaikan")


class TestTulisRiwayat(Basis):
    def test_idempoten_versi_sama_diperbarui(self):
        jobcfg.tulis_baris_riwayat(self.root, {
            "versi": 1, "tanggal": "2026-11-27", "durasi": "60,13 dtk",
            "kata": 124, "perubahan": "finalisasi", "skor": "",
            "output": "film-final.mp4", "catatan": "awal",
        })
        jobcfg.tulis_baris_riwayat(self.root, {
            "versi": 1, "tanggal": "2026-11-27", "durasi": "60,13 dtk",
            "kata": 124, "perubahan": "ganti caption", "skor": "",
            "output": "film-final.mp4, x-v1.mp4", "catatan": "revisi",
        })
        baris = self.baris_data()
        self.assertEqual(len(baris), 1)
        data = jobcfg.parse_baris_riwayat(baris[0])
        self.assertEqual(data["perubahan"], "ganti caption")
        self.assertEqual(data["output"], "film-final.mp4, x-v1.mp4")
        self.assertEqual(data["catatan"], "revisi")

    def test_versi_baru_ditambah_tanpa_menimpa(self):
        for versi in (1, 2, 1):
            jobcfg.tulis_baris_riwayat(self.root, {
                "versi": versi, "tanggal": "2026-11-27",
                "durasi": "60,00 dtk", "kata": 120,
                "perubahan": f"v{versi}", "skor": "", "output": "",
                "catatan": "",
            })
        data = [jobcfg.parse_baris_riwayat(b) for b in self.baris_data()]
        self.assertEqual([d["versi"] for d in data], [1, 2])
        self.assertEqual(data[0]["perubahan"], "v1")

    def test_memakai_template_baru(self):
        template = self.root / "riwayat.example"
        template.write_text(
            "# Riwayat khusus\n\n"
            "| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |\n"
            "|---:|---|---:|---:|---|---|---|---|\n",
            encoding="utf-8",
        )
        jobcfg.tulis_baris_riwayat(
            self.root,
            {"versi": 1, "tanggal": "2026-11-27", "durasi": "1,00 dtk",
             "kata": 1, "perubahan": "tes", "skor": "", "output": "",
             "catatan": ""},
            template=template,
        )
        teks = (self.root / "history.md").read_text(encoding="utf-8")
        self.assertIn("# Riwayat khusus", teks)
        self.assertEqual(len(self.baris_data()), 1)

    def test_pipe_dan_newline_dibersihkan(self):
        baris = jobcfg.format_baris_riwayat({
            "versi": 1, "tanggal": "2026-11-27", "durasi": "1,00 dtk",
            "kata": 1, "perubahan": "a | b", "skor": "",
            "output": "x\ny", "catatan": "",
        })
        self.assertEqual(baris.count("|"), len(jobcfg.RIWAYAT_KOLOM) + 1)
        self.assertNotIn("\n", baris)
        self.assertIn("a / b", baris)


class TestSkorJuri(Basis):
    def tulis_juri(self, nomor: int, konten, teknis, putusan):
        folder = self.root / "06-output" / "juri"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"judge-v{nomor}.json").write_text(json.dumps({
            "konten": {f"d{i}": v for i, v in enumerate(konten)},
            "teknis": {f"d{i}": v for i, v in enumerate(teknis)},
            "putusan": putusan,
        }), encoding="utf-8")

    def test_memilih_nomor_terbaru_secara_numerik(self):
        self.tulis_juri(2, [8] * 6, [8] * 5, "TAYANG")
        self.tulis_juri(10, [7] * 6, [6] * 5, "PERBAIKI")
        self.assertEqual(
            riwayat.skor_juri(self.root), "7,0 / 6,0 (PERBAIKI)")

    def test_kosong_kalau_belum_ada_juri(self):
        self.assertEqual(riwayat.skor_juri(self.root), "")

    def test_file_rusak_dilewati(self):
        self.tulis_juri(1, [8] * 6, [8] * 5, "TAYANG")
        folder = self.root / "06-output" / "juri"
        (folder / "judge-v2.json").write_text("{rusak", encoding="utf-8")
        self.assertEqual(
            riwayat.skor_juri(self.root), "8,0 / 8,0 (TAYANG)")

    def test_durasi_diformat_koma(self):
        self.assertEqual(riwayat.format_durasi("60.1333"), "60,13 dtk")
        self.assertEqual(riwayat.format_durasi("sudah teks"), "sudah teks")
        self.assertEqual(riwayat.format_durasi(None), "")

    def test_tulis_riwayat_lengkap(self):
        self.tulis_juri(1, [8] * 6, [9] * 5, "TAYANG")
        path, versi = riwayat.tulis(
            self.root, versi=1, tanggal="2026-11-27", durasi="60.1333",
            kata=124, perubahan="finalisasi", output="film-final.mp4",
            catatan="I=-16,2 LUFS",
        )
        self.assertEqual(versi, 1)
        self.assertTrue(path.exists())
        data = jobcfg.parse_baris_riwayat(self.baris_data()[0])
        self.assertEqual(data["durasi"], "60,13 dtk")
        self.assertEqual(data["kata"], "124")
        self.assertEqual(data["skor"], "8,0 / 9,0 (TAYANG)")
        self.assertEqual(data["catatan"], "I=-16,2 LUFS")


if __name__ == "__main__":
    unittest.main()
