"""Konsistensi dokumen utama dengan arsitektur pipeline saat ini.

Test ini sengaja hanya memindai dokumen arus utama (README, TUTORIAL, AGENTS,
template/README). Catatan historis di `report.md` tidak dipindai karena angka
di sana memang bagian dari riwayat produksi.
"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN_DOCS = (
    "README.md",
    "TUTORIAL.md",
    "AGENTS.md",
    "template/README.md",
)
CHECKPOINT_FILES = (
    ROOT / "template" / "CHECKPOINTS.md.example",
)

# Frasa yang sudah tidak benar setelah P0-8/P1-2/P0-5 mendarat.
STALE_PHRASES = (
    "Sampai itu mendarat",
    "bottom: 220px",
    "naskah 95-130",
    "Threshold: kalau rata-rata < 7",
    "Setelah semua branch P0 digabung",
)


class DocsConsistencyTest(unittest.TestCase):
    def _read(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def test_docs_tidak_memuat_phrase_basi(self) -> None:
        for nama in MAIN_DOCS:
            teks = self._read(ROOT / nama)
            for phrase in STALE_PHRASES:
                with self.subTest(doc=nama, phrase=phrase):
                    self.assertNotIn(phrase, teks, f"{nama} masih memuat: {phrase!r}")

    def test_tutorial_mention_decision_when_ini(self) -> None:
        teks = self._read(ROOT / "TUTORIAL.md")
        self.assertIn("6+5", teks)
        self.assertIn("bottom: 300px", teks)
        self.assertIn("CHECKPOINTS.md", teks)

    def test_docs_mention_script_json(self) -> None:
        for nama in ("README.md", "TUTORIAL.md", "AGENTS.md"):
            with self.subTest(doc=nama):
                self.assertIn("script.json", self._read(ROOT / nama))

    def test_template_gitignore_menyimpan_script_json(self) -> None:
        nama = ROOT / "template" / ".gitignore"
        self.assertIn(
            "!04-audio/script.json",
            self._read(nama),
            "script.json harus dikecualikan dari pola ignore audio",
        )

    def test_template_storyboard_mewajibkan_detail(self) -> None:
        teks = self._read(ROOT / "template" / "01-research" / "storyboard.md.example")
        for word in ("kamera", "ilustrasi", "bergerak", "sekitarnya"):
            with self.subTest(word=word):
                self.assertIn(word, teks)

    def test_point_check_menagih_detail_storyboard(self) -> None:
        for path in CHECKPOINT_FILES:
            teks = self._read(path)
            nama = str(path.relative_to(ROOT))
            with self.subTest(file=nama):
                self.assertIn("di mana", teks)
                self.assertIn("sekitarnya", teks)

    def test_point_check_use_command_nyata(self) -> None:
        for path in CHECKPOINT_FILES:
            teks = self._read(path)
            nama = str(path.relative_to(ROOT))
            with self.subTest(file=nama):
                self.assertNotIn("kalau tersedia", teks)
                self.assertIn(
                    "scripts/check_narration.py --production production/<slug> --strict",
                    teks,
                )
                self.assertIn(
                    "scripts/check_storyboard.py --production production/<slug> "
                    "--strict",
                    teks,
                )
                self.assertIn(
                    "scripts/check_labels.py --production production/<slug> --strict",
                    teks,
                )
                self.assertIn(
                    "scripts/qa_frames.py --production production/<slug>",
                    teks,
                )
                self.assertIn(
                    "scripts/check_loop.py --production production/<slug>",
                    teks,
                )
                self.assertIn(
                    "scripts/qa_final.py --production production/<slug> "
                    "--sync --colour",
                    teks,
                )
                self.assertIn("PASS (partial)", teks)

    def test_docs_tidak_menjanjikan_still_loop(self) -> None:
        """Still loop sudah diganti guard N+1; dokumen arus utama harus ikut."""
        for nama in MAIN_DOCS:
            teks = self._read(ROOT / nama)
            with self.subTest(doc=nama):
                self.assertNotIn("loop-frame.png", teks)
                self.assertNotIn("loop_frame(", teks)

    def test_docs_menjelaskan_contract_guard(self) -> None:
        for nama in ("README.md", "TUTORIAL.md", "AGENTS.md"):
            teks = self._read(ROOT / nama)
            with self.subTest(doc=nama):
                self.assertIn("N+1", teks)
                self.assertIn("guard", teks.lower())

    def test_docs_mention_cek_loop(self) -> None:
        for nama in ("README.md", "TUTORIAL.md", "AGENTS.md", "docs/RUNBOOK.md"):
            teks = self._read(ROOT / nama)
            with self.subTest(doc=nama):
                self.assertIn("check_loop.py", teks)


if __name__ == "__main__":
    unittest.main()
