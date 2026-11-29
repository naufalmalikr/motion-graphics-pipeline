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
        for name in MAIN_DOCS:
            text = self._read(ROOT / name)
            for phrase in STALE_PHRASES:
                with self.subTest(doc=name, phrase=phrase):
                    self.assertNotIn(phrase, text, f"{name} masih memuat: {phrase!r}")

    def test_tutorial_mention_decision_when_ini(self) -> None:
        text = self._read(ROOT / "TUTORIAL.md")
        self.assertIn("6+5", text)
        self.assertIn("bottom: 300px", text)
        self.assertIn("CHECKPOINTS.md", text)

    def test_docs_mention_script_json(self) -> None:
        for name in ("README.md", "TUTORIAL.md", "AGENTS.md"):
            with self.subTest(doc=name):
                self.assertIn("script.json", self._read(ROOT / name))

    def test_template_gitignore_menyimpan_script_json(self) -> None:
        name = ROOT / "template" / ".gitignore"
        self.assertIn(
            "!04-audio/script.json",
            self._read(name),
            "script.json harus dikecualikan dari pola ignore audio",
        )

    def test_template_storyboard_mewajibkan_detail(self) -> None:
        text = self._read(ROOT / "template" / "01-research" / "storyboard.md.example")
        for word in ("kamera", "ilustrasi", "bergerak", "sekitarnya"):
            with self.subTest(word=word):
                self.assertIn(word, text)

    def test_point_check_menagih_detail_storyboard(self) -> None:
        for path in CHECKPOINT_FILES:
            text = self._read(path)
            name = str(path.relative_to(ROOT))
            with self.subTest(file=name):
                self.assertIn("di mana", text)
                self.assertIn("sekitarnya", text)

    def test_point_check_use_command_nyata(self) -> None:
        for path in CHECKPOINT_FILES:
            text = self._read(path)
            name = str(path.relative_to(ROOT))
            with self.subTest(file=name):
                self.assertNotIn("kalau tersedia", text)
                self.assertIn(
                    "scripts/check_narration.py --production production/<slug> --strict",
                    text,
                )
                self.assertIn(
                    "scripts/check_storyboard.py --production production/<slug> "
                    "--strict",
                    text,
                )
                self.assertIn(
                    "scripts/check_labels.py --production production/<slug> --strict",
                    text,
                )
                self.assertIn(
                    "scripts/qa_frames.py --production production/<slug>",
                    text,
                )
                self.assertIn(
                    "scripts/check_loop.py --production production/<slug>",
                    text,
                )
                self.assertIn(
                    "scripts/qa_final.py --production production/<slug> "
                    "--sync --colour",
                    text,
                )
                self.assertIn("PASS (partial)", text)

    def test_docs_tidak_menjanjikan_still_loop(self) -> None:
        """Still loop sudah diganti guard N+1; dokumen arus utama harus ikut."""
        for name in MAIN_DOCS:
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertNotIn("loop-frame.png", text)
                self.assertNotIn("loop_frame(", text)

    def test_docs_menjelaskan_contract_guard(self) -> None:
        for name in ("README.md", "TUTORIAL.md", "AGENTS.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("N+1", text)
                self.assertIn("guard", text.lower())

    def test_docs_mention_cek_loop(self) -> None:
        for name in ("README.md", "TUTORIAL.md", "AGENTS.md", "docs/RUNBOOK.md"):
            text = self._read(ROOT / name)
            with self.subTest(doc=name):
                self.assertIn("check_loop.py", text)


if __name__ == "__main__":
    unittest.main()
