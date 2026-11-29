"""Unit test untuk scripts/model_kit.py (tanpa Blender/jaringan)."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import model_kit as mk  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class BasisModel(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "01-research").mkdir()
        (self.root / "02-blender").mkdir()
        self.sumber = self.root / "sumber"
        (self.sumber / "textures").mkdir(parents=True)
        self.model = self.sumber / "cube.gltf"
        self.model.write_text('{"asset":{"version":"2.0"}}', encoding="utf-8")
        self.tekstur = self.sumber / "textures" / "tex.txt"
        self.tekstur.write_text("tekstur contoh", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def tulis_manifest(self, models=None, **tambahan):
        data = {"schema": 1, "models": models if models is not None else []}
        data.update(tambahan)
        path = self.root / "01-research" / "models.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def entri(self, **ubah):
        data = {
            "id": "kubus",
            "title": "Kubus CC0",
            "author": "Seniman Uji",
            "license": "CC0-1.0",
            "source": "https://example.com/aset/kubus",
            "url": self.model.as_uri(),
            "file": "cube.gltf",
            "sha256": sha256(self.model),
            "includes": {"textures/tex.txt": self.tekstur.as_uri()},
            "changes": "Diskalakan untuk uji.",
            "usage": "Benda utama.",
        }
        data.update(ubah)
        return data


class TestManifest(BasisModel):
    def test_tanpa_manifest_kosong(self):
        self.assertEqual(mk.muat(self.root), [])

    def test_muat_dan_path_cache(self):
        self.tulis_manifest([self.entri()])
        models = mk.muat(self.root)
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].id, "kubus")
        self.assertEqual(models[0].license_name, "CC0 1.0")
        self.assertEqual(
            models[0].path(self.root),
            self.root / "02-blender" / "assets" / "models" / "kubus"
            / "cube.gltf",
        )

    def test_lisensi_nc_ditolak(self):
        self.tulis_manifest([self.entri(license="CC-BY-NC-4.0")])
        with self.assertRaises(mk.ModelError):
            mk.muat(self.root)

    def test_cc_by_tidak_boleh_credit_false(self):
        self.tulis_manifest([self.entri(license="CC-BY-4.0", credit=False)])
        with self.assertRaises(mk.ModelError):
            mk.muat(self.root)

    def test_id_duplikat_ditolak(self):
        self.tulis_manifest([self.entri(), self.entri()])
        with self.assertRaises(mk.ModelError):
            mk.muat(self.root)

    def test_include_path_traversal_ditolak(self):
        self.tulis_manifest([
            self.entri(includes={"../keluar.bin": self.tekstur.as_uri()})
        ])
        with self.assertRaises(mk.ModelError):
            mk.muat(self.root)

    def test_schema_asing_ditolak(self):
        self.tulis_manifest([], schema=2)
        with self.assertRaises(mk.ModelError):
            mk.muat(self.root)


class TestSiapkan(BasisModel):
    def test_unduh_ke_cache_dan_lock(self):
        self.tulis_manifest([self.entri()])
        models = mk.siapkan(self.root)
        self.assertEqual(len(models), 1)
        cache = self.root / "02-blender" / "assets" / "models" / "kubus"
        self.assertEqual((cache / "cube.gltf").read_text(), self.model.read_text())
        self.assertEqual((cache / "textures" / "tex.txt").read_text(),
                         self.tekstur.read_text())
        lock = json.loads((cache.parent / "manifest.lock.json").read_text())
        self.assertEqual(lock["models"][0]["id"], "kubus")
        self.assertEqual(lock["models"][0]["file"], "cube.gltf")

    def test_offline_gagal_kalau_cache_belum_ada(self):
        self.tulis_manifest([self.entri()])
        with self.assertRaises(mk.ModelError):
            mk.siapkan(self.root, offline=True)

    def test_checksum_beda_gagal(self):
        self.tulis_manifest([self.entri(sha256="0" * 64)])
        with self.assertRaises(mk.ModelError):
            mk.siapkan(self.root)


class TestKredit(BasisModel):
    def test_kredit_memuat_lisensi_sumber_dan_perubahan(self):
        self.tulis_manifest([self.entri()])
        teks = mk.kredit_teks(self.root)
        self.assertIn("Kredit model 3D:", teks)
        self.assertIn('"Kubus CC0" oleh Seniman Uji', teks)
        self.assertIn("CC0 1.0", teks)
        self.assertIn("https://example.com/aset/kubus", teks)
        self.assertIn("Diskalakan untuk uji", teks)
        self.assertNotIn("bedah", teks.casefold())

    def test_sisip_sebelum_hashtag_dan_tidak_duplikat(self):
        self.tulis_manifest([self.entri()])
        caption = self.root / "caption.txt"
        caption.write_text(
            "Hook pertanyaan?\n\nPenjelasan singkat.\n\n#sains #fyp\n",
            encoding="utf-8",
        )

        self.assertTrue(mk.sisipkan_kredit(self.root, caption))
        teks = caption.read_text(encoding="utf-8")
        self.assertLess(teks.index("Kredit model 3D:"), teks.index("#sains"))
        self.assertTrue((self.root / "model-credits.txt").is_file())

        self.assertFalse(mk.sisipkan_kredit(self.root, caption))
        self.assertEqual(teks.count("Kredit model 3D:"), 1)

    def test_tanpa_model_tidak_mengubah_caption(self):
        caption = self.root / "caption.txt"
        asli = "Hook?\n\n#fyp\n"
        caption.write_text(asli, encoding="utf-8")
        self.assertFalse(mk.sisipkan_kredit(self.root, caption))
        self.assertEqual(caption.read_text(encoding="utf-8"), asli)


class TestPolyHaven(BasisModel):
    def test_tambah_polyhaven_dari_api_mock(self):
        info = {
            "name": "Kettle Uji",
            "authors": {"Seniman A": "All", "Seniman B": "Texturing"},
        }
        files = {
            "gltf": {
                "1k": {
                    "gltf": {
                        "url": "https://example.com/kettle.gltf",
                        "include": {
                            "kettle.bin": {"url": "https://example.com/kettle.bin"},
                            "textures/kettle.jpg": {
                                "url": "https://example.com/textures/kettle.jpg"
                            },
                        },
                    }
                }
            }
        }

        def fake_get(url):
            return info if "/info/" in url else files

        with mock.patch.object(mk, "_get_json", side_effect=fake_get):
            model = mk.tambah_polyhaven(self.root, "kettle", model_id="kettle-uji")

        self.assertEqual(model.id, "kettle-uji")
        self.assertEqual(model.title, "Kettle Uji")
        self.assertEqual(model.author, "Seniman A, Seniman B")
        self.assertEqual(model.license, "CC0-1.0")
        self.assertIn("kettle.bin", model.includes)
        self.assertIn("textures/kettle.jpg", model.includes)

        data = json.loads((self.root / "01-research" / "models.json").read_text())
        self.assertEqual(data["schema"], 1)
        self.assertEqual(data["models"][0]["id"], "kettle-uji")


if __name__ == "__main__":
    unittest.main()
