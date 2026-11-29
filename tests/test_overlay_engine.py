"""Unit test untuk scripts/overlay_engine.py.

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_overlay_engine -v
"""

import ast
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ENTRY = SCRIPTS / "05_build_overlay.py"

sys.path.insert(0, str(SCRIPTS))

import overlay_engine as oe  # noqa: E402


def muat_modul(nama: str, path: Path):
    spec = importlib.util.spec_from_file_location(nama, path)
    assert spec is not None and spec.loader is not None
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def kata_uji(jumlah=40):
    """Kata sintetis pendek: 0,4 detik per kata."""
    return [
        {"word": f"k{i}", "start": i * 0.4, "end": i * 0.4 + 0.35}
        for i in range(jumlah)
    ]


def png_1x1() -> bytes:
    """PNG 1x1 transparan; loop_frame hanya memeriksa keberadaan file."""
    buf = io.BytesIO()
    Image.new("RGBA", (1, 1), (0, 0, 0, 0)).save(buf, "PNG")
    return buf.getvalue()


class TestEngineImpor(unittest.TestCase):
    def test_bisa_diimpor_tanpa_produksi(self):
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
    def test_maks_6_kata_34_karakter(self):
        chunks = oe.buat_chunks(kata_uji(40), max_kata=6, max_char=34)
        self.assertTrue(chunks)
        semua = [w["word"] for ch in chunks for w in ch]
        self.assertEqual(semua, [w["word"] for w in kata_uji(40)])
        for ch in chunks:
            teks = " ".join(w["word"] for w in ch)
            self.assertLessEqual(len(ch), 6, teks)
            self.assertLessEqual(len(teks), 34, teks)

    def test_caption_html_karaoke_per_kata(self):
        chunks = oe.buat_chunks(kata_uji(9), max_kata=6, max_char=34)
        caps = oe.caption_clips(chunks, 4.0)
        tl = oe.Timeline()
        html = oe.caption_html(caps, tl, warna=oe.HL)
        self.assertIn('class="clip caption"', html)
        self.assertIn('data-t="', html)
        self.assertTrue(any("querySelectorAll" in baris for baris in tl.baris))
        self.assertTrue(any(oe.HL in baris for baris in tl.baris))


class TestLabels(unittest.TestCase):
    def test_muat_labels_default_gagal_tanpa_file(self):
        """labels.json yang hilang harus gagal keras."""
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                oe.muat_labels(None, Path(tmp))


class TestLoopFrame(unittest.TestCase):
    def _overlay_dengan_png(self, tmp: str) -> Path:
        overlay = Path(tmp)
        (overlay / "assets").mkdir()
        (overlay / "assets" / "loop-frame.png").write_bytes(png_1x1())
        return overlay

    def test_mulai_default_ikut_total_bukan_59_75(self):
        with tempfile.TemporaryDirectory() as tmp:
            overlay = self._overlay_dengan_png(tmp)
            tl = oe.Timeline()
            html = oe.loop_frame(overlay, 2.2, tl)
        self.assertIn('data-start="2.15"', html)
        self.assertIn('data-duration="0.05"', html)
        self.assertNotIn("59.75", html)
        self.assertTrue(any("2.15" in baris for baris in tl.baris))

    def test_mulai_eksplisit_dipakai(self):
        with tempfile.TemporaryDirectory() as tmp:
            overlay = self._overlay_dengan_png(tmp)
            html = oe.loop_frame(overlay, 60.13, oe.Timeline(),
                                 mulai=60.13 - 0.65)
        self.assertIn('data-start="59.48"', html)


class TestDispatch(unittest.TestCase):
    def test_cari_build_produksi(self):
        entry = muat_modul("entry_overlay", ENTRY)
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp)
            build = produksi / "05-overlay" / "build.py"
            build.parent.mkdir(parents=True)
            build.write_text("# build\n", encoding="utf-8")
            self.assertEqual(entry.cari_build(produksi), build)
            with tempfile.TemporaryDirectory() as kosong:
                self.assertIsNone(entry.cari_build(Path(kosong)))
class TestBerkasScene(unittest.TestCase):
    def test_scene_dan_template_sintaks_valid(self):
        berkas = [
            ROOT / "template" / "02-blender" / "scene.py.example",
            ROOT / "template" / "05-overlay" / "build.py.example",
        ]
        for path in berkas:
            with self.subTest(path=path.name):
                ast.parse(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
