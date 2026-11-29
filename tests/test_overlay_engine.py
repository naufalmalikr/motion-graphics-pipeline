"""Unit test untuk scripts/overlay_engine.py.

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_overlay_engine -v
"""

import ast
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ENTRY = SCRIPTS / "05_build_overlay.py"

sys.path.insert(0, str(SCRIPTS))

import overlay_engine as oe  # noqa: E402


def load_module(nama: str, path: Path):
    spec = importlib.util.spec_from_file_location(nama, path)
    assert spec is not None and spec.loader is not None
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def test_words(jumlah=40):
    """Kata sintetis pendek: 0,4 detik per kata."""
    return [
        {"word": f"k{i}", "start": i * 0.4, "end": i * 0.4 + 0.35}
        for i in range(jumlah)
    ]


class TestEngineImpor(unittest.TestCase):
    def test_can_imported_without_production(self):
        """Engine tidak boleh memanggil production_root() saat diimpor."""
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items()
                   if k != "MGP_PRODUCTION"}
            hasil = subprocess.run(
                [sys.executable, "-c",
                 "import sys; "
                 f"sys.path.insert(0, {str(SCRIPTS)!r}); "
                 "import overlay_engine as oe; "
                 "print(oe.WIDTH, oe.HEIGHT)"],
                cwd=tmp, env=env, capture_output=True, text=True,
            )
        self.assertEqual(hasil.returncode, 0, hasil.stderr)
        self.assertEqual(hasil.stdout.strip(), "1080 1920")


class TestCaption(unittest.TestCase):
    def test_max_6_word_34_karakter(self):
        chunks = oe.make_chunks(test_words(40), max_kata=6, max_char=34)
        self.assertTrue(chunks)
        all = [w["word"] for ch in chunks for w in ch]
        self.assertEqual(all, [w["word"] for w in test_words(40)])
        for ch in chunks:
            teks = " ".join(w["word"] for w in ch)
            self.assertLessEqual(len(ch), 6, teks)
            self.assertLessEqual(len(teks), 34, teks)

    def test_caption_html_karaoke_per_word(self):
        chunks = oe.make_chunks(test_words(9), max_kata=6, max_char=34)
        caps = oe.caption_clips(chunks, 4.0)
        tl = oe.Timeline()
        html = oe.caption_html(caps, tl, warna=oe.HL)
        self.assertIn('class="clip caption"', html)
        self.assertIn('data-t="', html)
        self.assertTrue(any("querySelectorAll" in baris for baris in tl.baris))
        self.assertTrue(any(oe.HL in baris for baris in tl.baris))


class TestLabels(unittest.TestCase):
    def test_load_labels_default_gagal_without_file(self):
        """labels.json yang hilang harus gagal keras."""
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                oe.load_labels(None, Path(tmp))


class TestDispatch(unittest.TestCase):
    def test_find_build_production(self):
        entry = load_module("entry_overlay", ENTRY)
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp)
            build = produksi / "05-overlay" / "build.py"
            build.parent.mkdir(parents=True)
            build.write_text("# build\n", encoding="utf-8")
            self.assertEqual(entry.find_build(produksi), build)
            with tempfile.TemporaryDirectory() as kosong:
                self.assertIsNone(entry.find_build(Path(kosong)))
class TestBerkasScene(unittest.TestCase):
    def test_scene_and_template_sintaks_valid(self):
        berkas = [
            ROOT / "template" / "02-blender" / "scene.py.example",
            ROOT / "template" / "05-overlay" / "build.py.example",
        ]
        for path in berkas:
            with self.subTest(path=path.name):
                ast.parse(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
