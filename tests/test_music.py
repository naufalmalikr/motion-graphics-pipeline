#!/usr/bin/env python3
"""test_music.py — schema music.json, mixer, dan perilaku `-nomusic` (P2-3).

Tidak butuh ffmpeg/file audio sungguhan: aset diganti file kosong, dan
filter graph diperiksa sebagai string. Uji ffmpeg nyata ada di verifikasi
manual (dan tests/selftest.sh tetap tidak diubah).
"""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))

import music  # noqa: E402


def _write(path: Path, text: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _production(tmp: Path, *, bed: bool = True, sfx: bool = True) -> Path:
    """Folder produksi minimal: 05-overlay/assets/music|sfx berisi file kosong."""
    overlay = tmp / "05-overlay"
    if bed:
        (overlay / "assets" / "music").mkdir(parents=True, exist_ok=True)
        (overlay / "assets" / "music" / "bed.mp3").write_bytes(b"")
    if sfx:
        (overlay / "assets" / "sfx").mkdir(parents=True, exist_ok=True)
        (overlay / "assets" / "sfx" / "klik.wav").write_bytes(b"")
    (overlay / "assets").mkdir(parents=True, exist_ok=True)
    return tmp


def _cues():
    """Cues kecil: 2 kalimat, kata 'printer' di 0.5s."""
    sys.path.insert(0, str(REPO / "scripts"))
    from cues import Cues

    data = {
        "dur": 4.0,
        "sentences": [
            {"sid": "S01", "text": "halo printer", "start": 0.0, "end": 1.5},
            {"sid": "S02", "text": "tes klik", "start": 2.2, "end": 3.6},
        ],
        "words": [
            {"sid": "S01", "word": "halo", "start": 0.0, "end": 0.5},
            {"sid": "S01", "word": "printer", "start": 0.5, "end": 1.5},
            {"sid": "S02", "word": "tes", "start": 2.2, "end": 2.8},
            {"sid": "S02", "word": "klik", "start": 2.8, "end": 3.6},
        ],
    }
    return Cues(words=data)


class TestSchema(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = _production(Path(self._tmp.name))

    def tearDown(self):
        self._tmp.cleanup()

    def load(self, data) -> dict:
        path = _write(self.root / "05-overlay" / "music.json",
                      json.dumps(data))
        return music.load(path)

    def test_without_file_none(self):
        self.assertIsNone(music.load(self.root / "05-overlay" / "music.json"))

    def test_json_broken_gagal_clear(self):
        path = _write(self.root / "05-overlay" / "music.json", "{rusak")
        with self.assertRaises(music.MusikError):
            music.load(path)

    def test_valid_default(self):
        norm = music.validate(self.load({
            "music": {"file": "assets/music/bed.mp3"},
            "sfx": [{"file": "assets/sfx/klik.wav", "at": 0.4}],
        }), self.root)

        music_data = norm["music"]
        self.assertEqual(music_data["gain_db"], -18.0)
        self.assertEqual(music_data["ducking_db"], -8.0)
        self.assertEqual(music_data["fade_in"], 0.5)
        self.assertEqual(music_data["fade_out"], 1.0)
        self.assertTrue(music_data["loop"])
        self.assertTrue(Path(music_data["path"]).is_file())
        self.assertEqual(norm["sfx"][0]["gain_db"], -6.0)
        self.assertEqual(norm["sfx"][0]["at"], 0.4)

    def test_music_gain_too_hard_rejected(self):
        with self.assertRaises(music.MusikError) as ctx:
            music.validate(self.load({
                "music": {"file": "assets/music/bed.mp3", "gain_db": -12},
            }), self.root)
        self.assertIn("gain_db", str(ctx.exception))

    def test_file_hilang_gagal_without_allow_missing(self):
        with self.assertRaises(music.MusikError) as ctx:
            music.validate(self.load({
                "music": {"file": "assets/music/tidak-ada.mp3"},
            }), self.root)
        self.assertIn("tidak ditemukan", str(ctx.exception))

    def test_file_hilang_allow_missing(self):
        data = self.load({"music": {"file": "assets/music/tidak-ada.mp3"}})
        with contextlib.redirect_stderr(io.StringIO()):
            norm = music.validate(data, self.root, allow_missing=True)
        self.assertEqual(norm["music"]["file"], "assets/music/tidak-ada.mp3")

    def test_sfx_at_and_anchor_keduanya_rejected(self):
        with self.assertRaises(music.MusikError) as ctx:
            music.validate(self.load({
                "sfx": [{"file": "assets/sfx/klik.wav",
                         "at": 1.0, "anchor": "S01 printer"}],
            }), self.root)
        self.assertIn("tepat satu", str(ctx.exception))

    def test_sfx_without_time_rejected(self):
        with self.assertRaises(music.MusikError):
            music.validate(self.load({
                "sfx": [{"file": "assets/sfx/klik.wav"}],
            }), self.root)

    def test_anchor_format_wrong_rejected(self):
        with self.assertRaises(music.MusikError):
            music.validate(self.load({
                "sfx": [{"file": "assets/sfx/klik.wav", "anchor": "printer"}],
            }), self.root)

    def test_key_typo_rejected(self):
        with self.assertRaises(music.MusikError) as ctx:
            music.validate(self.load({
                "music": {"file": "assets/music/bed.mp3", "gain": -18},
            }), self.root)
        self.assertIn("tidak dikenal", str(ctx.exception))

    def test_path_absolut_and_dotdot_rejected(self):
        for buruk in ("/etc/passwd.mp3", "../rahasia.mp3"):
            with self.subTest(file=buruk):
                with self.assertRaises(music.MusikError):
                    music.validate(self.load({
                        "music": {"file": buruk},
                    }), self.root)

    def test_empty_rejected(self):
        with self.assertRaises(music.MusikError):
            music.validate(self.load({"sfx": []}), self.root)

    def test_key_note_ignored(self):
        norm = music.validate(self.load({
            "_catatan": "lisensi: contoh",
            "music": {"file": "assets/music/bed.mp3", "_catatan": "x"},
        }), self.root)
        self.assertIsNotNone(norm["music"])


class TestResolusiSfx(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = _production(Path(self._tmp.name))
        self.data = music.validate({
            "music": {"file": "assets/music/bed.mp3"},
            "sfx": [
                {"file": "assets/sfx/klik.wav", "at": 0.4, "gain_db": -6},
                {"file": "assets/sfx/klik.wav", "anchor": "S01 printer",
                 "offset": 0.25, "gain_db": -8},
            ],
        }, self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_at_and_anchor(self):
        result = music.resolve_sfx(self.data, _cues())
        self.assertAlmostEqual(result[0]["start"], 0.4)
        self.assertAlmostEqual(result[1]["start"], 0.75)  # 0.5 + offset 0.25

    def test_anchor_sid_sentence(self):
        # Anchor tanpa kata memakai awal kalimat; dipakai SFX label default.
        data = music.validate({
            "sfx": [{"file": "assets/sfx/klik.wav", "anchor": "S02"}],
        }, self.root)
        result = music.resolve_sfx(data, _cues())
        self.assertAlmostEqual(result[0]["start"], 2.2)

    def test_anchor_hilang_gagal_hard(self):
        data = music.validate({
            "sfx": [{"file": "assets/sfx/klik.wav", "anchor": "S09 hantu"}],
        }, self.root)
        with self.assertRaises(KeyError):
            music.resolve_sfx(data, _cues())

    def test_anchor_without_cues_gagal(self):
        with self.assertRaises(music.MusikError):
            music.resolve_sfx(self.data, None)

    def test_at_negatif_gagal(self):
        data = music.validate({
            "sfx": [{"file": "assets/sfx/klik.wav", "at": 0.2,
                     "offset": -1.0}],
        }, self.root)
        with self.assertRaises(music.MusikError):
            music.resolve_sfx(data, _cues())

    def test_interval_speech_menggabung_pause_short(self):
        # Jeda 0.7s (1.5 → 2.2) lebih besar dari gabung 0.2 → dua interval.
        iv = music.speech_intervals(_cues(), 4.0)
        self.assertEqual(len(iv), 2)
        # Jeda 0.2s dilebur jadi satu interval.
        cues = _cues()
        cues.sentences["S02"]["start"] = 1.6
        iv = music.speech_intervals(cues, 4.0, padding=0.0, join=0.2)
        self.assertEqual(len(iv), 1)


class TestFilterGraph(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = _production(Path(self._tmp.name))
        self.data = music.validate({
            "music": {"file": "assets/music/bed.mp3"},
            "sfx": [{"file": "assets/sfx/klik.wav", "at": 0.4}],
        }, self.root)
        self.sfx = music.resolve_sfx(self.data, _cues())

    def tearDown(self):
        self._tmp.cleanup()

    _DEFAULT = object()

    def graph(self, music_spec=_DEFAULT, sfx=_DEFAULT, **kw):
        return music.filter_graph(
            self.data["music"] if music_spec is self._DEFAULT else music_spec,
            self.sfx if sfx is self._DEFAULT else sfx,
            4.0, duck_intervals=[(0.0, 1.5), (2.2, 3.6)], **kw)

    def test_without_music_and_sfx_none(self):
        self.assertIsNone(music.filter_graph(None, [], 4.0))

    def test_graph_berisi_atrim_fade_adelay_amix(self):
        g = self.graph()
        f = g["filter_complex"]
        self.assertIn("atrim=duration=4.000", f)
        self.assertIn("afade=t=in:st=0", f)
        self.assertIn("afade=t=out:st=3.000", f)
        self.assertIn("adelay=400|400", f)
        self.assertIn("amix=inputs=3:duration=first:normalize=0", f)
        self.assertEqual(g["label"], "mix")
        self.assertEqual(g["inputs"][0][:2], ["-stream_loop", "-1"])

    def test_ducking_use_volume_ekspresi(self):
        f = self.graph()["filter_complex"]
        self.assertIn("volume=eval=frame:volume='pow(10,", f)
        self.assertIn("(-8.0000)", f)      # ducking_db
        self.assertIn("(-18.0000", f)      # gain dasar
        # ducking ikut turun lagi setelah interval selesai
        self.assertIn("max(0,(3.750-t)/0.150)", f)

    def test_gain_statistics_without_interval(self):
        g = music.filter_graph(self.data["music"], [], 4.0)
        f = g["filter_complex"]
        self.assertIn("volume=eval=frame:volume='pow(10,-18.0000/20)'", f)
        self.assertNotIn("max(", f)

    def test_nomusic_membuang_bed(self):
        g = self.graph(music_spec=None)
        f = g["filter_complex"]
        self.assertNotIn("[musik]", f)
        self.assertNotIn("-stream_loop", (g["inputs"][0] or [""])[0])
        self.assertIn("[sfx0]", f)

    def test_nomusic_without_sfx_tidak_ada_graph(self):
        self.assertIsNone(self.graph(music_spec=None, sfx=[]))

    def test_loop_false_without_stream_loop(self):
        music_data = dict(self.data["music"], loop=False)
        g = self.graph(music_spec=music_data)
        self.assertEqual(g["inputs"][0][0], "-i")

    def test_post_filter_label_out(self):
        g = music.filter_graph(self.data["music"], [], 4.0,
                               post_filter="loudnorm,alimiter,apad")
        self.assertEqual(g["label"], "out")
        self.assertIn("[mix]loudnorm,alimiter,apad[out]", g["filter_complex"])


class TestMusikAda(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, data) -> None:
        _write(self.root / "05-overlay" / "music.json", json.dumps(data))

    def test_without_music_json(self):
        self.assertFalse(music.music_present(self.root))
        self.assertEqual(music.mode(self.root), "tidak")

    def test_only_sfx_not_music(self):
        _production(self.root, bed=False, sfx=True)
        self.write({"sfx": [{"file": "assets/sfx/klik.wav", "at": 0.1}]})
        self.assertFalse(music.music_present(self.root))
        self.assertEqual(music.mode(self.root), "sfx")

    def test_ada_music_bed(self):
        _production(self.root)
        self.write({"music": {"file": "assets/music/bed.mp3"}})
        self.assertTrue(music.music_present(self.root))
        self.assertEqual(music.mode(self.root), "music")

    def test_cli_ada_konsisten(self):
        _production(self.root)
        self.write({"music": {"file": "assets/music/bed.mp3"}})
        out = subprocess.run(
            [sys.executable, str(REPO / "scripts" / "music.py"), "present",
             "--production", str(self.root)],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(out.stdout.strip(),
                         "1" if music.music_present(self.root) else "0")

    def test_finalize_use_definisi_python(self):
        """06_finalize.sh tidak boleh punya salinan musik_ada() sendiri."""
        text = (REPO / "scripts" / "06_finalize.sh").read_text(encoding="utf-8")
        self.assertNotIn("musik_ada() {", text)
        self.assertIn("music.py\" mode", text)


class TestOverlayAudio(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = _production(Path(self._tmp.name), bed=False, sfx=False)
        # words.json schema baru, cukup untuk Cues.
        _write(self.root / "04-audio" / "words.json", json.dumps({
            "dur": 4.0,
            "offset": 0.0,
            "tail": 0.2,
            "sentences": [
                {"sid": "S01", "text": "halo printer", "start": 0.0,
                 "end": 1.5},
            ],
            "words": [
                {"sid": "S01", "word": "halo", "start": 0.0, "end": 0.5},
                {"sid": "S01", "word": "printer", "start": 0.5,
                 "end": 1.5},
            ],
        }))
        (self.root / "05-overlay" / "assets" / "music").mkdir(
            parents=True, exist_ok=True)
        (self.root / "05-overlay" / "assets" / "music" / "bed.mp3").write_bytes(b"")
        (self.root / "05-overlay" / "assets" / "sfx").mkdir(
            parents=True, exist_ok=True)
        (self.root / "05-overlay" / "assets" / "sfx" / "klik.wav").write_bytes(b"")

    def tearDown(self):
        self._tmp.cleanup()

    def test_without_music_json_tidak_change_html(self):
        import overlay_engine as oe

        self.assertIsNone(oe.audio_overlay(self.root / "05-overlay", 4.0))
        html = "muted playsinline></video>\nwindow.__timelines"
        self.assertEqual(oe.insert_audio(html, "", ""), html)

    def test_with_music_menambah_audio_and_ducking(self):
        import overlay_engine as oe

        _write(self.root / "05-overlay" / "music.json", json.dumps({
            "music": {"file": "assets/music/bed.mp3"},
            "sfx": [{"file": "assets/sfx/klik.wav", "anchor": "S01 printer"}],
        }))
        audio = oe.audio_overlay(self.root / "05-overlay", 4.0)
        self.assertIsNotNone(audio)
        audio_html, audio_js = audio
        self.assertIn('id="musik-bed"', audio_html)
        self.assertIn('src="assets/music/bed.mp3"', audio_html)
        self.assertIn('id="sfx-1"', audio_html)
        self.assertIn('data-start="0.50"', audio_html)
        self.assertIn("bed.volume", audio_js)
        self.assertIn("tl.to(bed", audio_js)

        dokumen = ("<video class=\"plate clip\" id=\"plate\" "
                   "muted playsinline></video>\n"
                   '      window.__timelines["main"] = tl;\n')
        result = oe.insert_audio(dokumen, audio_html, audio_js)
        self.assertIn('id="musik-bed"', result)
        self.assertLess(result.index("musik-bed"),
                        result.index("window.__timelines"))


if __name__ == "__main__":
    unittest.main()
