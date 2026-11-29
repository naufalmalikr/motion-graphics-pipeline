"""Unit tests for scripts/model_kit.py (without Blender/network)."""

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


class ModelBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "01-research").mkdir()
        (self.root / "02-blender").mkdir()
        self.source = self.root / "sumber"
        (self.source / "textures").mkdir(parents=True)
        self.model = self.source / "cube.gltf"
        self.model.write_text('{"asset":{"version":"2.0"}}', encoding="utf-8")
        self.texture = self.source / "textures" / "tex.txt"
        self.texture.write_text("tekstur contoh", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def write_manifest(self, models=None, **extra):
        data = {"schema": 1, "models": models if models is not None else []}
        data.update(extra)
        path = self.root / "01-research" / "models.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def entri(self, **change):
        data = {
            "id": "kubus",
            "title": "Kubus CC0",
            "author": "Seniman Uji",
            "license": "CC0-1.0",
            "source": "https://example.com/aset/kubus",
            "url": self.model.as_uri(),
            "file": "cube.gltf",
            "sha256": sha256(self.model),
            "includes": {"textures/tex.txt": self.texture.as_uri()},
            "changes": "Diskalakan untuk uji.",
            "usage": "Benda utama.",
        }
        data.update(change)
        return data


class TestManifest(ModelBase):
    def test_without_manifest_empty(self):
        self.assertEqual(mk.load(self.root), [])

    def test_load_and_path_cache(self):
        self.write_manifest([self.entri()])
        models = mk.load(self.root)
        self.assertEqual(len(models), 1)
        self.assertEqual(models[0].id, "kubus")
        self.assertEqual(models[0].license_name, "CC0 1.0")
        self.assertEqual(
            models[0].path(self.root),
            self.root / "02-blender" / "assets" / "models" / "kubus"
            / "cube.gltf",
        )

    def test_license_nc_rejected(self):
        self.write_manifest([self.entri(license="CC-BY-NC-4.0")])
        with self.assertRaises(mk.ModelError):
            mk.load(self.root)

    def test_cc_by_without_credit_not_allowed(self):
        self.write_manifest([self.entri(license="CC-BY-4.0", credit=False)])
        with self.assertRaises(mk.ModelError):
            mk.load(self.root)

    def test_duplicate_id_rejected(self):
        self.write_manifest([self.entri(), self.entri()])
        with self.assertRaises(mk.ModelError):
            mk.load(self.root)

    def test_include_path_traversal_rejected(self):
        self.write_manifest([
            self.entri(includes={"../keluar.bin": self.texture.as_uri()})
        ])
        with self.assertRaises(mk.ModelError):
            mk.load(self.root)

    def test_foreign_schema_rejected(self):
        self.write_manifest([], schema=2)
        with self.assertRaises(mk.ModelError):
            mk.load(self.root)


class TestPrepare(ModelBase):
    def test_download_to_cache_and_lock(self):
        self.write_manifest([self.entri()])
        models = mk.prepare(self.root)
        self.assertEqual(len(models), 1)
        cache = self.root / "02-blender" / "assets" / "models" / "kubus"
        self.assertEqual((cache / "cube.gltf").read_text(), self.model.read_text())
        self.assertEqual((cache / "textures" / "tex.txt").read_text(),
                         self.texture.read_text())
        lock = json.loads((cache.parent / "manifest.lock.json").read_text())
        self.assertEqual(lock["models"][0]["id"], "kubus")
        self.assertEqual(lock["models"][0]["file"], "cube.gltf")

    def test_offline_fails_if_cache_not_yet_present(self):
        self.write_manifest([self.entri()])
        with self.assertRaises(mk.ModelError):
            mk.prepare(self.root, offline=True)

    def test_checksum_mismatch_fails(self):
        self.write_manifest([self.entri(sha256="0" * 64)])
        with self.assertRaises(mk.ModelError):
            mk.prepare(self.root)


class TestCredit(ModelBase):
    def test_credit_contains_license_source_and_changes(self):
        self.write_manifest([self.entri()])
        text = mk.credit_text(self.root)
        self.assertIn("Kredit model 3D:", text)
        self.assertIn('"Kubus CC0" oleh Seniman Uji', text)
        self.assertIn("CC0 1.0", text)
        self.assertIn("https://example.com/aset/kubus", text)
        self.assertIn("Diskalakan untuk uji", text)
        self.assertNotIn("bedah", text.casefold())

    def test_insert_before_hashtag_and_no_duplicate(self):
        self.write_manifest([self.entri()])
        caption = self.root / "caption.txt"
        caption.write_text(
            "Hook pertanyaan?\n\nPenjelasan singkat.\n\n#sains #fyp\n",
            encoding="utf-8",
        )

        self.assertTrue(mk.insert_credit(self.root, caption))
        text = caption.read_text(encoding="utf-8")
        self.assertLess(text.index("Kredit model 3D:"), text.index("#sains"))
        self.assertTrue((self.root / "model-credits.txt").is_file())

        self.assertFalse(mk.insert_credit(self.root, caption))
        self.assertEqual(text.count("Kredit model 3D:"), 1)

    def test_without_model_does_not_change_caption(self):
        caption = self.root / "caption.txt"
        original = "Hook?\n\n#fyp\n"
        caption.write_text(original, encoding="utf-8")
        self.assertFalse(mk.insert_credit(self.root, caption))
        self.assertEqual(caption.read_text(encoding="utf-8"), original)


class TestPolyHaven(ModelBase):
    def test_add_polyhaven_from_api_mock(self):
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
            model = mk.add_polyhaven(self.root, "kettle", model_id="kettle-uji")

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
