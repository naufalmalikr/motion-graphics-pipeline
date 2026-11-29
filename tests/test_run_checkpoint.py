"""Uji unit titik periksa (P0-2) dan timing.json (P0-3) di run.py.

Jalankan dari root repo:
    .venv/bin/python -m unittest tests.test_run_checkpoint -v

Tidak menjalankan TTS, Blender, HyperFrames, atau ffmpeg.
"""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import run


class UjiParsePause(unittest.TestCase):
    def test_daftar_tahap(self):
        self.assertEqual(run.parse_pause("2,3,6,8"), {2, 3, 6, 8})

    def test_spasi_duplikat_urutan_bebas(self):
        self.assertEqual(run.parse_pause(" 8, 2,2 , 6 "), {2, 6, 8})

    def test_all(self):
        self.assertEqual(run.parse_pause("all"), set(range(2, 9)))

    def test_none(self):
        self.assertEqual(run.parse_pause("none"), set())
        self.assertEqual(run.parse_pause(""), set())

    def test_nomor_di_luar_rentang(self):
        for nilai in ("1", "9", "2,10", "0"):
            with self.subTest(nilai=nilai):
                with self.assertRaises(ValueError):
                    run.parse_pause(nilai)

    def test_bukan_angka(self):
        for nilai in ("dua", "2,abc", "2,,3"):
            with self.subTest(nilai=nilai):
                with self.assertRaises(ValueError):
                    run.parse_pause(nilai)


class UjiTentukanPause(unittest.TestCase):
    def test_default_tty(self):
        self.assertEqual(
            run.tentukan_pause(None, False, True), set(run.PAUSE_GATE)
        )

    def test_default_non_tty(self):
        self.assertEqual(run.tentukan_pause(None, False, False), set())

    def test_eksplisit_non_tty_ditolak_dan_sebut_yes(self):
        with self.assertRaises(SystemExit) as ctx:
            run.tentukan_pause("8", False, False)
        pesan = str(ctx.exception)
        self.assertIn("--yes", pesan)
        self.assertIn("non-interaktif", pesan)

    def test_none_eksplisit_boleh_di_non_tty(self):
        self.assertEqual(run.tentukan_pause("none", False, False), set())

    def test_yes_menimpa_pause(self):
        self.assertEqual(run.tentukan_pause("2,3,6,8", True, True), set())
        self.assertEqual(run.tentukan_pause("2", True, False), set())

    def test_pause_tidak_valid_gagal(self):
        with self.assertRaises(SystemExit):
            run.tentukan_pause("99", False, True)


class UjiChecklist(unittest.TestCase):
    def test_baca_gate_dari_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp)
            (produksi / "CHECKPOINTS.md").write_text(
                "# Titik periksa\n\n"
                "## Gate 1 — setelah tahap 2\n\n"
                "- [ ] dengar di HP\n"
                "- [ ] cek pace\n\n"
                "## Gate 2 — setelah tahap 3\n\n"
                "- [ ] buka preview\n",
                encoding="utf-8",
            )
            self.assertEqual(
                run.baca_checklist_gate(produksi, 2),
                ["- [ ] dengar di HP", "- [ ] cek pace"],
            )
            self.assertEqual(
                run.baca_checklist_gate(produksi, 3),
                ["- [ ] buka preview"],
            )
            self.assertIsNone(run.baca_checklist_gate(produksi, 6))

    def test_template_punya_empat_gate_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp)
            sumber = run.TEMPLATE / "CHECKPOINTS.md.example"
            (produksi / "CHECKPOINTS.md").write_text(
                sumber.read_text(encoding="utf-8"), encoding="utf-8"
            )
            for tahap in (2, 3, 6, 8):
                with self.subTest(tahap=tahap):
                    baris = run.baca_checklist_gate(produksi, tahap)
                    self.assertTrue(baris)
                    self.assertTrue(all(b.startswith("- [") for b in baris))
            self.assertIsNone(run.baca_checklist_gate(produksi, 4))

            # Gate 0 memakai frasa "sebelum tahap 2"; jangan sampai terambil
            # sebagai checklist setelah tahap 2 (Gate 1).
            gate_2 = run.baca_checklist_gate(produksi, 2)
            self.assertTrue(any("Dengarkan narasi di HP" in b for b in gate_2))
            self.assertFalse(any("Naskah 115" in b for b in gate_2))

    def test_file_tidak_ada_pakai_bawaan(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp)
            self.assertIsNone(run.baca_checklist_gate(produksi, 2))
            self.assertTrue(run.checklist_bawaan(2))
            self.assertTrue(run.checklist_bawaan(8))


class UjiCheckpoint(unittest.TestCase):
    def _produksi(self, tmp):
        produksi = Path(tmp) / "production" / "uji"
        (produksi / "06-output").mkdir(parents=True)
        return produksi

    def test_tulis_checkpoint_lanjut(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            rekaman = run.Rekaman(produksi, "uji")
            rekaman.tambah_tahap(
                2, "Suara + alignment", ["python", "tts.py"],
                "2026-11-26T10:00:00+07:00",
                "2026-11-26T10:02:10+07:00", 130.0,
            )

            run.tunggu_checkpoint(
                2, "Suara + alignment", produksi, rekaman,
                mulai_tahap="2026-11-26T10:00:00+07:00",
                input_fn=lambda _: "",
                cetak=lambda *a, **k: None,
            )

            path = produksi / "06-output" / ".checkpoint-2.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["stage"], 2)
            self.assertEqual(data["name"], "Suara + alignment")
            self.assertEqual(data["decision"], "lanjut")
            self.assertGreaterEqual(data["wait_seconds"], 0)
            self.assertEqual(data["note"], "")
            self.assertEqual(data["started_at"], "2026-11-26T10:00:00+07:00")
            self.assertIn("T", data["finished_at"])

            waktu = json.loads(
                (produksi / "06-output" / "timing.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(waktu["checkpoints"][0]["stage"], 2)
            self.assertEqual(waktu["checkpoints"][0]["decision"], "lanjut")
            self.assertGreaterEqual(waktu["total_human_seconds"], 0)

    def test_batal_exit_non_nol_dan_checkpoint_batal(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            rekaman = run.Rekaman(produksi, "uji")
            with self.assertRaises(SystemExit) as ctx:
                run.tunggu_checkpoint(
                    8, "Finalisasi", produksi, rekaman,
                    mulai_tahap="2026-11-26T10:00:00+07:00",
                    input_fn=lambda _: "n",
                    cetak=lambda *a, **k: None,
                )
            self.assertNotEqual(ctx.exception.code, 0)
            data = json.loads(
                (produksi / "06-output" / ".checkpoint-8.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(data["decision"], "batal")

    def test_jawaban_tidak_dikenal_ditanya_ulang(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            rekaman = run.Rekaman(produksi, "uji")
            jawaban = iter(["mungkin", "y"])
            run.tunggu_checkpoint(
                3, "Model 3D", produksi, rekaman,
                mulai_tahap="2026-11-26T10:00:00+07:00",
                input_fn=lambda _: next(jawaban),
                cetak=lambda *a, **k: None,
            )
            data = json.loads(
                (produksi / "06-output" / ".checkpoint-3.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(data["decision"], "lanjut")

    def test_eof_dianggap_batal(self):
        def input_eof(_):
            raise EOFError

        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            rekaman = run.Rekaman(produksi, "uji")
            with self.assertRaises(SystemExit):
                run.tunggu_checkpoint(
                    6, "Build overlay", produksi, rekaman,
                    mulai_tahap="2026-11-26T10:00:00+07:00",
                    input_fn=input_eof,
                    cetak=lambda *a, **k: None,
                )


class UjiWaktu(unittest.TestCase):
    def test_struktur_dan_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp) / "production" / "uji"
            (produksi / "06-output").mkdir(parents=True)
            rekaman = run.Rekaman(produksi, "uji")
            rekaman.tambah_tahap(
                2, "Suara + alignment", ["python", "tts.py"],
                "2026-11-26T10:00:00+07:00",
                "2026-11-26T10:00:01+07:00", 1.5,
            )
            rekaman.tambah_tahap(
                3, "Model 3D", ["blender", "-b"],
                "2026-11-26T10:00:02+07:00",
                "2026-11-26T10:00:04+07:00", 2.25,
            )
            rekaman.tambah_checkpoint(2, 45.2, "lanjut")
            rekaman.tambah_checkpoint(3, 10.0, "lanjut")

            # Inkremental: file sudah ada sebelum run selesai.
            sementara = json.loads(
                rekaman.path.read_text(encoding="utf-8")
            )
            self.assertIsNone(sementara["finished_at"])

            rekaman.selesai()
            rekaman.tulis()
            data = json.loads(rekaman.path.read_text(encoding="utf-8"))

            self.assertEqual(data["production"], "uji")
            self.assertEqual(len(data["stages"]), 2)
            self.assertEqual(data["stages"][0]["stage"], 2)
            self.assertEqual(data["stages"][0]["name"], "Suara + alignment")
            self.assertEqual(data["stages"][0]["seconds"], 1.5)
            self.assertIn("tts.py", data["stages"][0]["command"])
            self.assertEqual(len(data["checkpoints"]), 2)
            self.assertEqual(data["total_machine_seconds"], 3.75)
            self.assertEqual(data["total_human_seconds"], 55.2)
            self.assertIsNotNone(data["finished_at"])
            self.assertFalse(
                (produksi / "06-output" / "timing.json.tmp").exists()
            )

    def test_tahap_gagal_tetap_dicatat(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = Path(tmp) / "production" / "uji"
            (produksi / "06-output").mkdir(parents=True)
            rekaman = run.Rekaman(produksi, "uji")

            palsu = SimpleNamespace(returncode=7)
            with mock.patch.object(run.subprocess, "run", return_value=palsu):
                with redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as ctx:
                        run.jalankan(
                            4, "Render plat", ["bash", "render.sh"],
                            cwd=produksi, env={}, rekaman=rekaman,
                        )
            self.assertEqual(ctx.exception.code, 7)

            data = json.loads(rekaman.path.read_text(encoding="utf-8"))
            self.assertEqual(data["stages"][0]["status"], "gagal")
            self.assertEqual(data["stages"][0]["stage"], 4)
            self.assertGreaterEqual(data["stages"][0]["seconds"], 0)


class UjiAlurMain(unittest.TestCase):
    """Uji wiring main() tanpa menjalankan TTS/Blender/ffmpeg sungguhan."""

    def _jalankan_main(self, argumen):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        produksi = root / "production" / "uji"
        for sub in ("01-research", "05-overlay", "06-output"):
            (produksi / sub).mkdir(parents=True)
        panggilan = []

        def jalankan_palsu(nomor, nama, cmd, cwd, env, rekaman):
            panggilan.append(("mesin", nomor))
            return rekaman.tambah_tahap(
                nomor, nama, cmd, run.sekarang(), run.sekarang(), 0.01,
            )

        def tunggu_palsu(nomor, nama, production, rekaman, mulai_tahap):
            panggilan.append(("manusia", nomor))

        with mock.patch.object(run, "pakai_venv"), \
                mock.patch.object(run, "pilih_produksi",
                                  return_value=produksi), \
                mock.patch.object(run, "pastikan_aset_overlay"), \
                mock.patch.object(run, "cek_prasyarat"), \
                mock.patch.object(run, "cek_label_overlay"), \
                mock.patch.object(run, "jalankan", side_effect=jalankan_palsu), \
                mock.patch.object(run, "tunggu_checkpoint",
                                  side_effect=tunggu_palsu), \
                mock.patch.object(run, "ROOT", root), \
                mock.patch.object(run.sys, "argv", ["run.py", *argumen]), \
                mock.patch.object(run.sys.stdin, "isatty",
                                  return_value=True), \
                redirect_stdout(io.StringIO()):
            run.main()

        data = json.loads(
            (produksi / "06-output" / "timing.json").read_text(
                encoding="utf-8"
            )
        )
        return panggilan, data

    def test_pause_benar_benar_dipanggil_setelah_tahap(self):
        panggilan, data = self._jalankan_main(
            ["uji", "--only", "6", "--pause", "6"]
        )
        self.assertEqual(panggilan, [("mesin", 6), ("manusia", 6)])
        self.assertEqual(len(data["stages"]), 1)
        self.assertEqual(data["stages"][0]["stage"], 6)
        self.assertEqual(data["total_machine_seconds"], 0.01)

    def test_yes_melewati_titik_periksa(self):
        panggilan, data = self._jalankan_main(
            ["uji", "--only", "6", "--yes"]
        )
        self.assertEqual(panggilan, [("mesin", 6)])
        self.assertEqual(data["checkpoints"], [])


class UjiRekamanAkumulatif(unittest.TestCase):
    """`timing.json` tidak boleh terhapus oleh run parsial/ulang."""

    def _produksi(self, tmp):
        produksi = Path(tmp) / "production" / "uji"
        (produksi / "06-output").mkdir(parents=True)
        return produksi

    def test_tahap_lintas_run_dipertahankan(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            run.Rekaman(produksi, "uji").tambah_tahap(
                3, "Model 3D", ["blender"], "a", "b", 3.0,
            )
            run.Rekaman(produksi, "uji").tambah_tahap(
                8, "Finalisasi", ["bash"], "c", "d", 20.0,
            )

            data = json.loads(
                (produksi / "06-output" / "timing.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual([s["stage"] for s in data["stages"]], [3, 8])
            self.assertAlmostEqual(data["total_machine_seconds"], 23.0)

    def test_tahap_yang_diulang_diganti_bukan_diduplikasi(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            run.Rekaman(produksi, "uji").tambah_tahap(
                3, "Model 3D", ["blender"], "a", "b", 3.0,
            )
            run.Rekaman(produksi, "uji").tambah_tahap(
                3, "Model 3D", ["blender"], "c", "d", 9.5,
            )

            data = json.loads(
                (produksi / "06-output" / "timing.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(len(data["stages"]), 1)
            self.assertAlmostEqual(data["stages"][0]["seconds"], 9.5)

    def test_checkpoint_lintas_run_dipertahankan(self):
        with tempfile.TemporaryDirectory() as tmp:
            produksi = self._produksi(tmp)
            run.Rekaman(produksi, "uji").tambah_checkpoint(2, 4.0, "lanjut")
            run.Rekaman(produksi, "uji").tambah_checkpoint(8, 1.0, "lanjut")

            data = json.loads(
                (produksi / "06-output" / "timing.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual([c["stage"] for c in data["checkpoints"]], [2, 8])
            self.assertAlmostEqual(data["total_human_seconds"], 5.0)


if __name__ == "__main__":
    unittest.main()
