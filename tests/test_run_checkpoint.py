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
    def test_list_stage(self):
        self.assertEqual(run.parse_pause("2,3,6,8"), {2, 3, 6, 8})

    def test_spasi_duplicate_order_bebas(self):
        self.assertEqual(run.parse_pause(" 8, 2,2 , 6 "), {2, 6, 8})

    def test_all(self):
        self.assertEqual(run.parse_pause("all"), set(range(2, 9)))

    def test_none(self):
        self.assertEqual(run.parse_pause("none"), set())
        self.assertEqual(run.parse_pause(""), set())

    def test_number_at_outer_range(self):
        for value in ("1", "9", "2,10", "0"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    run.parse_pause(value)

    def test_not_number(self):
        for value in ("dua", "2,abc", "2,,3"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    run.parse_pause(value)


class UjiTentukanPause(unittest.TestCase):
    def test_default_tty(self):
        self.assertEqual(
            run.resolve_pause_stages(None, False, True), set(run.PAUSE_GATE)
        )

    def test_default_non_tty(self):
        self.assertEqual(run.resolve_pause_stages(None, False, False), set())

    def test_eksplisit_non_tty_rejected_and_sebut_yes(self):
        with self.assertRaises(SystemExit) as ctx:
            run.resolve_pause_stages("8", False, False)
        message = str(ctx.exception)
        self.assertIn("--yes", message)
        self.assertIn("non-interaktif", message)

    def test_none_eksplisit_allowed_at_non_tty(self):
        self.assertEqual(run.resolve_pause_stages("none", False, False), set())

    def test_yes_overwrite_pause(self):
        self.assertEqual(run.resolve_pause_stages("2,3,6,8", True, True), set())
        self.assertEqual(run.resolve_pause_stages("2", True, False), set())

    def test_pause_tidak_valid_gagal(self):
        with self.assertRaises(SystemExit):
            run.resolve_pause_stages("99", False, True)


class UjiChecklist(unittest.TestCase):
    def test_read_gate_from_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp)
            (production / "CHECKPOINTS.md").write_text(
                "# Titik periksa\n\n"
                "## Gate 1 — setelah tahap 2\n\n"
                "- [ ] dengar di HP\n"
                "- [ ] cek pace\n\n"
                "## Gate 2 — setelah tahap 3\n\n"
                "- [ ] buka preview\n",
                encoding="utf-8",
            )
            self.assertEqual(
                run.read_gate_checklist(production, 2),
                ["- [ ] dengar di HP", "- [ ] cek pace"],
            )
            self.assertEqual(
                run.read_gate_checklist(production, 3),
                ["- [ ] buka preview"],
            )
            self.assertIsNone(run.read_gate_checklist(production, 6))

    def test_template_punya_four_gate_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp)
            source = run.TEMPLATE / "CHECKPOINTS.md.example"
            (production / "CHECKPOINTS.md").write_text(
                source.read_text(encoding="utf-8"), encoding="utf-8"
            )
            for stage in (2, 3, 6, 8):
                with self.subTest(stage=stage):
                    line = run.read_gate_checklist(production, stage)
                    self.assertTrue(line)
                    self.assertTrue(all(b.startswith("- [") for b in line))
            self.assertIsNone(run.read_gate_checklist(production, 4))

            # Gate 0 memakai frasa "sebelum tahap 2"; jangan sampai terambil
            # sebagai checklist setelah tahap 2 (Gate 1).
            gate_2 = run.read_gate_checklist(production, 2)
            self.assertTrue(any("Dengarkan narasi di HP" in b for b in gate_2))
            self.assertFalse(any("Naskah 115" in b for b in gate_2))

    def test_file_tidak_ada_use_bawaan(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp)
            self.assertIsNone(run.read_gate_checklist(production, 2))
            self.assertTrue(run.default_checklist(2))
            self.assertTrue(run.default_checklist(8))


class UjiCheckpoint(unittest.TestCase):
    def _production(self, tmp):
        production = Path(tmp) / "production" / "uji"
        (production / "06-output").mkdir(parents=True)
        return production

    def test_write_checkpoint_continue(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            recording = run.Recording(production, "uji")
            recording.add_stage(
                2, "Suara + alignment", ["python", "tts.py"],
                "2026-11-26T10:00:00+07:00",
                "2026-11-26T10:02:10+07:00", 130.0,
            )

            run.wait_at_checkpoint(
                2, "Suara + alignment", production, recording,
                stage_start="2026-11-26T10:00:00+07:00",
                input_fn=lambda _: "",
                cetak=lambda *a, **k: None,
            )

            path = production / "06-output" / ".checkpoint-2.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(data["stage"], 2)
            self.assertEqual(data["name"], "Suara + alignment")
            self.assertEqual(data["decision"], "lanjut")
            self.assertGreaterEqual(data["wait_seconds"], 0)
            self.assertEqual(data["note"], "")
            self.assertEqual(data["started_at"], "2026-11-26T10:00:00+07:00")
            self.assertIn("T", data["finished_at"])

            time = json.loads(
                (production / "06-output" / "timing.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(time["checkpoints"][0]["stage"], 2)
            self.assertEqual(time["checkpoints"][0]["decision"], "lanjut")
            self.assertGreaterEqual(time["total_human_seconds"], 0)

    def test_cancel_exit_non_zero_and_checkpoint_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            recording = run.Recording(production, "uji")
            with self.assertRaises(SystemExit) as ctx:
                run.wait_at_checkpoint(
                    8, "Finalisasi", production, recording,
                    stage_start="2026-11-26T10:00:00+07:00",
                    input_fn=lambda _: "n",
                    cetak=lambda *a, **k: None,
                )
            self.assertNotEqual(ctx.exception.code, 0)
            data = json.loads(
                (production / "06-output" / ".checkpoint-8.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(data["decision"], "batal")

    def test_answer_tidak_dikenal_ditanya_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            recording = run.Recording(production, "uji")
            answer = iter(["mungkin", "y"])
            run.wait_at_checkpoint(
                3, "Model 3D", production, recording,
                stage_start="2026-11-26T10:00:00+07:00",
                input_fn=lambda _: next(answer),
                cetak=lambda *a, **k: None,
            )
            data = json.loads(
                (production / "06-output" / ".checkpoint-3.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(data["decision"], "lanjut")

    def test_eof_assumed_cancel(self):
        def input_eof(_):
            raise EOFError

        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            recording = run.Recording(production, "uji")
            with self.assertRaises(SystemExit):
                run.wait_at_checkpoint(
                    6, "Build overlay", production, recording,
                    stage_start="2026-11-26T10:00:00+07:00",
                    input_fn=input_eof,
                    cetak=lambda *a, **k: None,
                )


class UjiWaktu(unittest.TestCase):
    def test_structure_and_total(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp) / "production" / "uji"
            (production / "06-output").mkdir(parents=True)
            recording = run.Recording(production, "uji")
            recording.add_stage(
                2, "Suara + alignment", ["python", "tts.py"],
                "2026-11-26T10:00:00+07:00",
                "2026-11-26T10:00:01+07:00", 1.5,
            )
            recording.add_stage(
                3, "Model 3D", ["blender", "-b"],
                "2026-11-26T10:00:02+07:00",
                "2026-11-26T10:00:04+07:00", 2.25,
            )
            recording.add_checkpoint(2, 45.2, "lanjut")
            recording.add_checkpoint(3, 10.0, "lanjut")

            # Inkremental: file sudah ada sebelum run selesai.
            temporary = json.loads(
                recording.path.read_text(encoding="utf-8")
            )
            self.assertIsNone(temporary["finished_at"])

            recording.finished()
            recording.write()
            data = json.loads(recording.path.read_text(encoding="utf-8"))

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
                (production / "06-output" / "timing.json.tmp").exists()
            )

    def test_stage_gagal_keep_dicatat(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp) / "production" / "uji"
            (production / "06-output").mkdir(parents=True)
            recording = run.Recording(production, "uji")

            fake = SimpleNamespace(returncode=7)
            with mock.patch.object(run.subprocess, "run", return_value=fake):
                with redirect_stdout(io.StringIO()):
                    with self.assertRaises(SystemExit) as ctx:
                        run.run(
                            4, "Render plat", ["bash", "render.sh"],
                            cwd=production, env={}, recording=recording,
                        )
            self.assertEqual(ctx.exception.code, 7)

            data = json.loads(recording.path.read_text(encoding="utf-8"))
            self.assertEqual(data["stages"][0]["status"], "gagal")
            self.assertEqual(data["stages"][0]["stage"], 4)
            self.assertGreaterEqual(data["stages"][0]["seconds"], 0)


class UjiAlurMain(unittest.TestCase):
    """Uji wiring main() tanpa menjalankan TTS/Blender/ffmpeg sungguhan."""

    def _run_main(self, argument):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        production = root / "production" / "uji"
        for sub in ("01-research", "05-overlay", "06-output"):
            (production / sub).mkdir(parents=True)
        panggilan = []

        def fake_run(number, name, cmd, cwd, env, recording):
            panggilan.append(("mesin", number))
            return recording.add_stage(
                number, name, cmd, run.now_iso(), run.now_iso(), 0.01,
            )

        def fake_wait(number, name, production, recording, stage_start):
            panggilan.append(("manusia", number))

        with mock.patch.object(run, "use_venv"), \
                mock.patch.object(run, "select_production",
                                  return_value=production), \
                mock.patch.object(run, "ensure_overlay_assets"), \
                mock.patch.object(run, "check_prerequisites"), \
                mock.patch.object(run, "check_overlay_labels"), \
                mock.patch.object(run, "run", side_effect=fake_run), \
                mock.patch.object(run, "wait_at_checkpoint",
                                  side_effect=fake_wait), \
                mock.patch.object(run, "ROOT", root), \
                mock.patch.object(run.sys, "argv", ["run.py", *argument]), \
                mock.patch.object(run.sys.stdin, "isatty",
                                  return_value=True), \
                redirect_stdout(io.StringIO()):
            run.main()

        data = json.loads(
            (production / "06-output" / "timing.json").read_text(
                encoding="utf-8"
            )
        )
        return panggilan, data

    def test_pause_correct_correct_called_after_stage(self):
        panggilan, data = self._run_main(
            ["uji", "--only", "6", "--pause", "6"]
        )
        self.assertEqual(panggilan, [("mesin", 6), ("manusia", 6)])
        self.assertEqual(len(data["stages"]), 1)
        self.assertEqual(data["stages"][0]["stage"], 6)
        self.assertEqual(data["total_machine_seconds"], 0.01)

    def test_yes_melewati_point_check(self):
        panggilan, data = self._run_main(
            ["uji", "--only", "6", "--yes"]
        )
        self.assertEqual(panggilan, [("mesin", 6)])
        self.assertEqual(data["checkpoints"], [])


class UjiRekamanAkumulatif(unittest.TestCase):
    """`timing.json` tidak boleh terhapus oleh run parsial/ulang."""

    def _production(self, tmp):
        production = Path(tmp) / "production" / "uji"
        (production / "06-output").mkdir(parents=True)
        return production

    def test_stage_lintas_run_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            run.Recording(production, "uji").add_stage(
                3, "Model 3D", ["blender"], "a", "b", 3.0,
            )
            run.Recording(production, "uji").add_stage(
                8, "Finalisasi", ["bash"], "c", "d", 20.0,
            )

            data = json.loads(
                (production / "06-output" / "timing.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual([s["stage"] for s in data["stages"]], [3, 8])
            self.assertAlmostEqual(data["total_machine_seconds"], 23.0)

    def test_stage_yang_diulang_diganti_not_diduplikasi(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            run.Recording(production, "uji").add_stage(
                3, "Model 3D", ["blender"], "a", "b", 3.0,
            )
            run.Recording(production, "uji").add_stage(
                3, "Model 3D", ["blender"], "c", "d", 9.5,
            )

            data = json.loads(
                (production / "06-output" / "timing.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(len(data["stages"]), 1)
            self.assertAlmostEqual(data["stages"][0]["seconds"], 9.5)

    def test_checkpoint_lintas_run_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            production = self._production(tmp)
            run.Recording(production, "uji").add_checkpoint(2, 4.0, "lanjut")
            run.Recording(production, "uji").add_checkpoint(8, 1.0, "lanjut")

            data = json.loads(
                (production / "06-output" / "timing.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual([c["stage"] for c in data["checkpoints"]], [2, 8])
            self.assertAlmostEqual(data["total_human_seconds"], 5.0)


if __name__ == "__main__":
    unittest.main()
