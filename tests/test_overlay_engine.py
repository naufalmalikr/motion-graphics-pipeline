"""Unit test untuk scripts/overlay_engine.py dan konten produksi (P1-2).

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_overlay_engine -v
"""

import ast
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
RGB = ROOT / "production" / "kenapa-layar-rgb-printer-cmy"
BUILD_RGB = RGB / "05-overlay" / "build.py"
INDEX_RGB = RGB / "05-overlay" / "index.html"
PLATE_RGB = RGB / "05-overlay" / "assets" / "plate.mp4"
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
        """Tanpa fallback eksplisit, labels.json hilang harus gagal keras."""
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                oe.muat_labels(None, Path(tmp))

    def test_muat_labels_fallback_eksplisit_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stderr(io.StringIO()) as err:
                data = oe.muat_labels(None, Path(tmp), fallback=True)
        self.assertTrue(data["fallback"])
        self.assertEqual(len(data["labels"]), len(oe.LABEL_FALLBACK))
        self.assertIn("labels.json belum ada", err.getvalue())

    def test_label_clips_meneruskan_fallback(self):
        cues = mock.Mock()
        cues.dur = 3.0
        with mock.patch.object(
            oe, "muat_labels", autospec=True,
            return_value={"labels": [], "path": None, "fallback": False},
        ) as spy:
            oe.label_clips(None, cues, 3.0, produksi=Path("/tmp/none"))
            self.assertFalse(spy.call_args.kwargs["fallback"])
            oe.label_clips(None, cues, 3.0, produksi=Path("/tmp/none"),
                           fallback=True)
            self.assertTrue(spy.call_args.kwargs["fallback"])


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
        self.assertIn('data-start="1.95"', html)
        self.assertIn('data-duration="0.25"', html)
        self.assertNotIn("59.75", html)
        self.assertTrue(any("1.95" in baris for baris in tl.baris))

    def test_mulai_eksplisit_dipakai(self):
        with tempfile.TemporaryDirectory() as tmp:
            overlay = self._overlay_dengan_png(tmp)
            html = oe.loop_frame(overlay, 60.13, oe.Timeline(),
                                 mulai=60.13 - 0.65)
        self.assertIn('data-start="59.48"', html)


class TestKontenProduksiRGB(unittest.TestCase):
    def test_build_memanggil_api_engine(self):
        build = muat_modul("build_rgb", BUILD_RGB)
        with mock.patch.object(oe, "jalankan", autospec=True) as spy:
            build.main([])
        spy.assert_called_once()
        self.assertIs(spy.call_args.args[0], build.bangun)

    @unittest.skipUnless(PLATE_RGB.exists(),
                         "butuh plate.mp4 produksi RGB (tidak di-commit)")
    def test_output_byte_identik_dengan_index_html(self):
        build = muat_modul("build_rgb", BUILD_RGB)
        konfigurasi = oe.muat_jobcfg(RGB)
        kata, naskah = oe.muat_konten(RGB)
        total = max(oe.durasi_plate(PLATE_RGB) or 0.0, konfigurasi["DUR"])
        konteks = oe.Konteks(
            produksi=RGB,
            overlay_dir=RGB / "05-overlay",
            konfigurasi=konfigurasi,
            kata=kata,
            naskah=naskah,
            total=total,
            caption_bottom=konfigurasi["CAPTION_BOTTOM"],
            topbar_top=konfigurasi["TOPBAR_TOP"],
            max_kata=konfigurasi["CAPTION_MAX_WORDS"],
            max_char=konfigurasi["CAPTION_MAX_CHARS"],
        )
        hasil = build.bangun(konteks)
        self.assertEqual(hasil.html, INDEX_RGB.read_text(encoding="utf-8"))


class TestDispatch(unittest.TestCase):
    def test_flag_allow_fallback_hanya_opsional(self):
        parser = oe.parser_cli()
        self.assertFalse(parser.parse_args([]).allow_fallback)
        self.assertTrue(parser.parse_args(["--allow-fallback"]).allow_fallback)

    def test_pilih_build_produksi(self):
        entry = muat_modul("entry_overlay", ENTRY)
        self.assertEqual(entry.cari_build(RGB), BUILD_RGB)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(entry.cari_build(Path(tmp)))

    def test_fallback_legacy_tanpa_build_py(self):
        """Produksi tanpa build.py tetap menghasilkan overlay (konten RGB)."""
        with tempfile.TemporaryDirectory() as tmp:
            produk = Path(tmp) / "produksi-baru"
            (produk / "01-riset").mkdir(parents=True)
            (produk / "04-audio").mkdir()
            (produk / "05-overlay").mkdir()
            (produk / "01-riset" / "naskah.txt").write_text(
                "Coba dekatkan mata ke layar.\n", encoding="utf-8")
            (produk / "04-audio" / "words.json").write_text(json.dumps([
                {"word": "Coba", "start": 0.0, "end": 0.4},
                {"word": "dekatkan", "start": 0.4, "end": 0.8},
                {"word": "mata", "start": 0.8, "end": 1.1},
                {"word": "ke", "start": 1.1, "end": 1.3},
                {"word": "layar.", "start": 1.3, "end": 1.7},
            ]), encoding="utf-8")

            env = {k: v for k, v in os.environ.items()
                   if k != "MGP_PRODUCTION"}
            # Fallback legacy sekarang eksplisit: tanpa --allow-fallback,
            # words.json schema lama gagal keras (bukan mode legacy diam-diam).
            hasil = subprocess.run(
                [sys.executable, str(ENTRY), "--production", str(produk),
                 "--allow-fallback"],
                cwd=tmp, env=env, capture_output=True, text=True,
            )
            self.assertEqual(hasil.returncode, 0, hasil.stderr)
            self.assertIn("legacy RGB", hasil.stdout)
            self.assertIn("allow-fallback", hasil.stderr)
            index = (produk / "05-overlay" / "index.html").read_text(
                encoding="utf-8")
            self.assertIn("BEDAH WARNA", index)
            self.assertIn('class="clip caption"', index)


class TestBerkasScene(unittest.TestCase):
    def test_scene_dan_template_sintaks_valid(self):
        berkas = [
            RGB / "02-blender" / "scene.py",
            ROOT / "template" / "02-blender" / "scene.py.example",
            ROOT / "template" / "05-overlay" / "build.py.example",
        ]
        for path in berkas:
            with self.subTest(path=path.name):
                ast.parse(path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
