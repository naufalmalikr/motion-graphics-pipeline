"""Konsistensi dokumen utama dengan arsitektur pipeline saat ini.

Test ini sengaja hanya memindai dokumen arus utama (README, TUTORIAL, AGENTS,
template/README). Catatan historis di `laporan.md` tidak dipindai karena angka
lama di sana memang bagian dari riwayat produksi.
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
PRODUCTION = ROOT / "production" / "kenapa-layar-rgb-printer-cmy"
TITIK_FILES = (
    ROOT / "template" / "TITIK_PERIKSA.md.example",
    PRODUCTION / "TITIK_PERIKSA.md",
)

# Frasa yang sudah tidak benar setelah P0-8/P1-2/P0-5 mendarat.
STALE_PHRASES = (
    "Sampai itu mendarat",
    "bottom: 220px",
    "naskah 95-130",
    "Threshold: kalau rata-rata < 7",
    "Setelah semua branch P0 digabung",
    "Jalankan `../../scripts/01_scene_template.py`",
)


class DocsConsistencyTest(unittest.TestCase):
    def _read(self, path: Path) -> str:
        return path.read_text(encoding="utf-8")

    def test_docs_tidak_memuat_frasa_basi(self) -> None:
        for nama in MAIN_DOCS:
            teks = self._read(ROOT / nama)
            for frasa in STALE_PHRASES:
                with self.subTest(doc=nama, frasa=frasa):
                    self.assertNotIn(frasa, teks, f"{nama} masih memuat: {frasa!r}")

    def test_tutorial_menyebut_keputusan_saat_ini(self) -> None:
        teks = self._read(ROOT / "TUTORIAL.md")
        self.assertIn("6+5", teks)
        self.assertIn("bottom: 300px", teks)
        self.assertIn("TITIK_PERIKSA.md", teks)

    def test_docs_menyebut_script_json(self) -> None:
        for nama in ("README.md", "TUTORIAL.md", "AGENTS.md"):
            with self.subTest(doc=nama):
                self.assertIn("script.json", self._read(ROOT / nama))

    def test_artefak_produksi_dan_gitignore(self) -> None:
        self.assertTrue(
            (PRODUCTION / "04-audio" / "script.json").is_file(),
            "04-audio/script.json harus ada dan committed",
        )
        self.assertTrue(
            (PRODUCTION / "TITIK_PERIKSA.md").is_file(),
            "TITIK_PERIKSA.md produksi harus ada",
        )

        for nama in (
            PRODUCTION / ".gitignore",
            ROOT / "template" / ".gitignore",
        ):
            with self.subTest(gitignore=str(nama.relative_to(ROOT))):
                self.assertIn(
                    "!04-audio/script.json",
                    self._read(nama),
                    "script.json harus dikecualikan dari pola ignore audio",
                )

    def test_titik_periksa_memakai_perintah_nyata(self) -> None:
        for path in TITIK_FILES:
            teks = self._read(path)
            nama = str(path.relative_to(ROOT))
            with self.subTest(file=nama):
                self.assertNotIn("kalau tersedia", teks)
                self.assertIn(
                    "scripts/cek_naskah.py --production production/<slug> --strict",
                    teks,
                )
                self.assertIn(
                    "scripts/cek_label.py --production production/<slug> --strict",
                    teks,
                )
                self.assertIn(
                    "scripts/qa_frames.py --production production/<slug>",
                    teks,
                )
                self.assertIn(
                    "scripts/qa_final.py --production production/<slug> "
                    "--sync --colour",
                    teks,
                )
                self.assertIn("PASS (partial)", teks)


if __name__ == "__main__":
    unittest.main()
