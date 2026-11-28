"""Uji unit `run.py --new`, Gate label, dan pesan prasyarat.

Jalankan dari root repo:
    python3 -m unittest tests.test_run_new -v

Tidak menjalankan TTS, Blender, HyperFrames, atau ffmpeg.
"""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import run


class UjiBuatProduksi(unittest.TestCase):
    def test_template_disalin_lengkap_dan_name_diisi(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            produksi = root / "production"
            with mock.patch.object(run, "ROOT", root), \
                    mock.patch.object(run, "PRODUCTIONS", produksi), \
                    redirect_stdout(io.StringIO()):
                tujuan = run.buat_produksi("tes judul")

            self.assertEqual(tujuan, produksi / "tes-judul")
            self.assertTrue(tujuan.is_dir())

            for rel in (
                "TITIK_PERIKSA.md",
                "laporan.md",
                "job.env",
                "02-blender/scene.py",
                "05-overlay/build.py",
                "01-riset/labels.json",
                "01-riset/models.json",
            ):
                with self.subTest(rel=rel):
                    self.assertTrue((tujuan / rel).is_file(), rel)

            job_env = (tujuan / "job.env").read_text(encoding="utf-8")
            self.assertIn("NAME=tes-judul", job_env)
            self.assertNotIn("NAME=judul-produksi", job_env)
            # Hanya baris NAME yang diganti; nilai lain tetap dari template.
            self.assertIn("SCENE=02-blender/scene.py", job_env)
            self.assertIn("TARGET_DUR=60", job_env)
            self.assertIn("AUDIO_PREP=1", job_env)
            self.assertIn("BRAND_GUARD=1", job_env)
            self.assertIn("SFX_DEFAULT=1", job_env)
            self.assertIn("TOPBAR_LABEL=SAINS", job_env)

            # Kit SFX lokal ikut tersalin; cue musik.json baru dibuat nanti.
            self.assertTrue(
                (tujuan / "05-overlay" / "assets" / "sfx"
                 / "tick-label.wav").is_file()
            )
            self.assertTrue(
                (tujuan / "05-overlay" / "assets" / "sfx"
                 / "thump-punch.wav").is_file()
            )

            # musik.json.example tetap contoh, tidak di-rename jadi musik.json.
            self.assertTrue(
                (tujuan / "05-overlay" / "musik.json.example").is_file()
            )
            self.assertFalse((tujuan / "05-overlay" / "musik.json").exists())


class UjiCekLabelOverlay(unittest.TestCase):
    def _produksi(self, tmp: str) -> Path:
        produksi = Path(tmp) / "produksi"
        (produksi / "01-riset").mkdir(parents=True)
        return produksi

    def test_non_legacy_tanpa_labels_gagal(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            keluaran = io.StringIO()
            with redirect_stdout(keluaran):
                with self.assertRaises(SystemExit) as ctx:
                    run.cek_label_overlay(produksi, "python")

            self.assertEqual(ctx.exception.code, 1)
            pesan = keluaran.getvalue()
            self.assertIn("labels.json", pesan)
            self.assertIn("--strict", pesan)
            self.assertIn("non-legacy", pesan)

    def test_legacy_tanpa_labels_cukup_peringatan(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            keluaran = io.StringIO()
            with redirect_stdout(keluaran):
                hasil = run.cek_label_overlay(produksi, "python", legacy=True)

            self.assertIsNone(hasil)
            pesan = keluaran.getvalue()
            self.assertIn("labels.json", pesan)
            self.assertIn("legacy", pesan)

    def test_labels_ada_tetap_jalankan_cek_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            (produksi / "01-riset" / "labels.json").write_text(
                "{}\n", encoding="utf-8"
            )
            palsu = SimpleNamespace(returncode=0)
            with mock.patch.object(
                run.subprocess, "run", return_value=palsu
            ) as panggil, redirect_stdout(io.StringIO()):
                run.cek_label_overlay(produksi, "python")

            cmd = panggil.call_args.args[0]
            self.assertEqual(cmd[:2], ["python", str(run.SCRIPTS / "cek_label.py")])
            self.assertIn("--production", cmd)
            self.assertIn("--strict", cmd)


class UjiCekPrasyarat(unittest.TestCase):
    def _produksi(self, tmp: str) -> Path:
        produksi = Path(tmp) / "produksi"
        (produksi / "02-blender").mkdir(parents=True)
        return produksi

    def test_hint_tahap_4_pakai_scene_produksi(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            keluaran = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(keluaran):
                with self.assertRaises(SystemExit) as ctx:
                    run.cek_prasyarat(produksi, [4], False)

            self.assertEqual(ctx.exception.code, 1)
            pesan = keluaran.getvalue()
            self.assertIn("blender -b --python 02-blender/scene.py", pesan)
            self.assertNotIn("01_scene_template.py", pesan)

    def test_hint_tahap_4_mengikuti_scene_rel(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            keluaran = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(keluaran):
                with self.assertRaises(SystemExit):
                    run.cek_prasyarat(
                        produksi, [4], False,
                        scene_rel="02-blender/scene-khusus.py",
                    )

            self.assertIn(
                "blender -b --python 02-blender/scene-khusus.py",
                keluaran.getvalue(),
            )

    def test_peringatan_tahap_3_sebut_target_dur(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            keluaran = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(keluaran):
                run.cek_prasyarat(produksi, [3], False)

            pesan = keluaran.getvalue()
            self.assertIn("TARGET_DUR", pesan)
            self.assertIn("job.env", pesan)
            self.assertNotIn("8 detik", pesan)

    def test_pesan_tahap_2_pakai_150_158_kata(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            keluaran = io.StringIO()
            with mock.patch.object(
                run.shutil, "which", return_value="/usr/bin/tool"
            ), redirect_stdout(keluaran):
                with self.assertRaises(SystemExit):
                    run.cek_prasyarat(produksi, [2], False)

            pesan = keluaran.getvalue()
            self.assertIn("150-158 kata", pesan)
            self.assertNotIn("95-130", pesan)


class UjiAlurMainLegacy(unittest.TestCase):
    """Pastikan `--legacy` diteruskan ke Gate label dan build overlay."""

    def _jalankan_main(self, argumen):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        produksi = root / "production" / "uji"
        for sub in ("01-riset", "05-overlay", "06-output"):
            (produksi / sub).mkdir(parents=True)

        tahap = []
        gate_label = []

        def jalankan_palsu(nomor, nama, cmd, cwd, env, rekaman):
            tahap.append((nomor, list(cmd)))
            return rekaman.tambah_tahap(
                nomor, nama, cmd, run.sekarang(), run.sekarang(), 0.01,
            )

        def cek_label_palsu(production, py, legacy=False):
            gate_label.append(legacy)

        with mock.patch.object(run, "pakai_venv"), \
                mock.patch.object(run, "pilih_produksi",
                                  return_value=produksi), \
                mock.patch.object(run, "pastikan_aset_overlay"), \
                mock.patch.object(run, "cek_prasyarat"), \
                mock.patch.object(run, "cek_label_overlay",
                                  side_effect=cek_label_palsu), \
                mock.patch.object(run, "jalankan", side_effect=jalankan_palsu), \
                mock.patch.object(run, "ROOT", root), \
                mock.patch.object(run.sys, "argv", ["run.py", *argumen]), \
                mock.patch.object(run.sys.stdin, "isatty",
                                  return_value=True), \
                redirect_stdout(io.StringIO()):
            run.main()

        return tahap, gate_label

    def test_legacy_pakai_allow_fallback(self):
        tahap, gate_label = self._jalankan_main(
            ["uji", "--only", "6", "--yes", "--legacy"]
        )
        self.assertEqual(gate_label, [True])
        self.assertEqual(len(tahap), 1)
        self.assertEqual(tahap[0][0], 6)
        self.assertIn("--allow-fallback", tahap[0][1])

    def test_non_legacy_tanpa_allow_fallback(self):
        tahap, gate_label = self._jalankan_main(
            ["uji", "--only", "6", "--yes"]
        )
        self.assertEqual(gate_label, [False])
        self.assertEqual(len(tahap), 1)
        self.assertEqual(tahap[0][0], 6)
        self.assertNotIn("--allow-fallback", tahap[0][1])


if __name__ == "__main__":
    unittest.main()
