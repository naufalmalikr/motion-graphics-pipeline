"""Unit test untuk scripts/check_storyboard.py (rencana adegan Gate 0).

Jalankan dari akar repo:
    .venv/bin/python -m unittest tests.test_cek_adegan -v

Setiap test menulis `01-research/storyboard.md` sendiri ke folder sementara.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_storyboard  # noqa: E402

NARRATION_TEXT = (
    "S01|Klik tombol daya, lampu langsung menyala.\n"
    "S02|Arus lima volt mengalir lewat kabel tipis.\n"
    "S03|Filamen memanas sampai berpijar.\n"
)

STORYBOARD_TABLE = """# Rencana adegan

| SID | Objek | Aksi | Peran |
|---|---|---|---|
| S01 | lampu | Close-up dari samping kanan; lampu kuning di meja kayu, tangan menekan tombol, lampu menyala; kamera menahan | Hook |
| S02 | lampu, kabel | Kamera turun ke bawah meja; kabel tipis menuju stopkontak, ilustrasi arus biru mengalir di dalam kabel | Mekanisme |
| S03 | lampu | Kamera kembali ke posisi awal; filamen berpijar lalu meredup, lampu utuh seperti frame pertama | Loop |
"""


def create_production(tmp: str, storyboard: str | None = STORYBOARD_TABLE,
                  narration: str = NARRATION_TEXT) -> Path:
    prod = Path(tmp) / "produksi"
    (prod / "01-research").mkdir(parents=True)
    (prod / "01-research" / "narration.txt").write_text(narration, encoding="utf-8")
    if storyboard is not None:
        (prod / "01-research" / "storyboard.md").write_text(storyboard, encoding="utf-8")
    return prod


class TestParseSidSel(unittest.TestCase):
    def test_sid_tunggal_and_range(self):
        sids, wrong = check_storyboard.parse_sid_cell("S01, S03–S05")
        self.assertEqual(sids, ["S01", "S03", "S04", "S05"])
        self.assertEqual(wrong, [])

    def test_sid_without_number_zero_dinormalkan(self):
        sids, wrong = check_storyboard.parse_sid_cell("s1")
        self.assertEqual(sids, ["S01"])
        self.assertEqual(wrong, [])

    def test_range_terbalik_reported(self):
        sids, wrong = check_storyboard.parse_sid_cell("S05–S02")
        self.assertEqual(sids, [])
        self.assertTrue(wrong)

    def test_token_not_sid_reported(self):
        sids, wrong = check_storyboard.parse_sid_cell("S01, hook")
        self.assertEqual(sids, ["S01"])
        self.assertEqual(wrong, ["hook"])


class TestSplitObjek(unittest.TestCase):
    def test_koma_and_point_koma(self):
        self.assertEqual(
            check_storyboard.split_objects("lampu, kabel; panel"),
            ["lampu", "kabel", "panel"],
        )

    def test_duplicate_dibuang(self):
        self.assertEqual(check_storyboard.split_objects("lampu, Lampu"), ["lampu", "Lampu"])


class TestCekAdegan(unittest.TestCase):
    def _lint(self, storyboard=STORYBOARD_TABLE, narration=NARRATION_TEXT, strict=False):
        with tempfile.TemporaryDirectory() as tmp:
            prod = create_production(tmp, storyboard=storyboard, narration=narration)
            return check_storyboard.lint_storyboard(prod, strict=strict)

    def _code(self, report, status=None):
        return {
            c["id"] for c in report["checks"]
            if status is None or c["status"] == status
        }

    def test_table_complete_pass(self):
        report = self._lint(strict=True)
        self.assertEqual(report["verdict"], "PASS", report["checks"])
        self.assertEqual(report["exit_code"], 0)
        self.assertEqual(report["jumlah_beat"], 3)

    def test_storyboard_hilang_warn_then_fail_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = create_production(tmp, storyboard=None)
            normal = check_storyboard.lint_storyboard(prod, strict=False)
            hard = check_storyboard.lint_storyboard(prod, strict=True)
        self.assertEqual(normal["verdict"], "PASS")
        self.assertIn("adegan_ada", self._code(normal, "warn"))
        self.assertEqual(hard["verdict"], "FAIL")
        self.assertIn("adegan_ada", self._code(hard, "fail"))

    def test_table_without_column_required_fail(self):
        report = self._lint("| SID | Objek |\n|---|---|\n| S01 | lampu |\n")
        self.assertEqual(report["verdict"], "FAIL")
        self.assertIn("adegan_tabel", self._code(report, "fail"))

    def test_table_empty_fail(self):
        report = self._lint(
            "| SID | Objek | Aksi | Peran |\n|---|---|---|---|\n"
        )
        self.assertEqual(report["verdict"], "FAIL")
        self.assertIn("adegan_baris", self._code(report, "fail"))

    def test_cell_empty_fail(self):
        storyboard = STORYBOARD_TABLE.replace(
            "| S02 | lampu, kabel | Kamera turun ke bawah meja; kabel tipis "
            "menuju stopkontak, ilustrasi arus biru mengalir di dalam kabel "
            "| Mekanisme |",
            "| S02 | lampu, kabel |  | Mekanisme |",
        )
        report = self._lint(storyboard)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertIn("beat_lengkap", self._code(report, "fail"))

    def test_sid_tidak_ada_at_narration_fail(self):
        storyboard = STORYBOARD_TABLE.replace("| S03 | lampu |", "| S09 | lampu |")
        report = self._lint(storyboard)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertIn("sid_beat", self._code(report, "fail"))

    def test_sid_narration_tidak_tercakup_warn_then_fail_strict(self):
        storyboard = (
            "| SID | Objek | Aksi | Peran |\n|---|---|---|---|\n"
            "| S01 | lampu | Objek utuh | Hook |\n"
            "| S03 | lampu | Objek utuh lagi | Loop |\n"
        )
        normal = self._lint(storyboard, strict=False)
        hard = self._lint(storyboard, strict=True)
        self.assertIn("sid_tercakup", self._code(normal, "warn"))
        self.assertEqual(hard["verdict"], "FAIL")

    def test_role_start_not_hook_warn(self):
        storyboard = STORYBOARD_TABLE.replace("| Hook |", "| Mekanisme |")
        report = self._lint(storyboard)
        self.assertIn("peran_awal", self._code(report, "warn"))
        self.assertIn("peran_akhir", self._code(report, "ok"))

    def test_role_end_not_loop_warn(self):
        storyboard = STORYBOARD_TABLE.replace("| Loop |", "| Akibat |")
        report = self._lint(storyboard)
        self.assertIn("peran_akhir", self._code(report, "warn"))

    def test_object_hook_tidak_back_warn(self):
        storyboard = STORYBOARD_TABLE.replace(
            "| S03 | lampu | Kamera kembali ke posisi awal; filamen berpijar "
            "lalu meredup, lampu utuh seperti frame pertama | Loop |",
            "| S03 | filamen | Berpijar lalu padam | Loop |",
        )
        report = self._lint(storyboard)
        self.assertIn("loop_visual", self._code(report, "warn"))

    def test_object_hook_back_pass(self):
        report = self._lint()
        self.assertIn("loop_visual", self._code(report, "ok"))
        self.assertIn("loop_pose", self._code(report, "ok"))

    def test_pose_loop_tidak_back_warn(self):
        storyboard = STORYBOARD_TABLE.replace(
            "Kamera kembali ke posisi awal; filamen berpijar "
            "lalu meredup, lampu utuh seperti frame pertama",
            "Kamera menahan di sudut kanan; filamen berpijar "
            "lalu meredup, lampu tetap di tempat",
        )
        report = self._lint(storyboard)
        self.assertIn("loop_pose", self._code(report, "warn"))

    def test_action_summarize_warn(self):
        storyboard = STORYBOARD_TABLE.replace(
            "Kamera kembali ke posisi awal; filamen berpijar lalu meredup, "
            "lampu utuh seperti frame pertama",
            "Objek utuh lagi",
        )
        report = self._lint(storyboard)
        self.assertIn("beat_detail", self._code(report, "warn"))

    def test_without_camera_warn(self):
        storyboard = (
            "| SID | Objek | Aksi | Peran |\n|---|---|---|---|\n"
            "| S01 | lampu | Objek utuh di tengah meja kayu, tombol ditekan, "
            "lampu menyala terang | Hook |\n"
            "| S02 | lampu | Panel dibuka dan bagian dalam terlihat, lalu "
            "objek ditutup kembali utuh | Loop |\n"
        )
        report = self._lint(storyboard, narration=(
            "S01|Klik tombol daya, lampu menyala.\n"
            "S02|Filamen memanas sampai berpijar.\n"
        ))
        self.assertIn("beat_kamera", self._code(report, "warn"))

    def test_column_tambahan_computed_sebagai_detail(self):
        storyboard = (
            "| SID | Objek | Aksi | Kamera | Latar | Peran |\n"
            "|---|---|---|---|---|---|\n"
            "| S01 | lampu | Tombol ditekan sampai lampu menyala | "
            "Close-up dari kanan | meja kayu, kabel di belakang | Hook |\n"
            "| S02 | lampu | Panel dibuka dan filamen terlihat jelas | "
            "Orbit pelan setengah lingkaran | meja kayu, latar gelap | "
            "Mekanisme |\n"
            "| S03 | lampu | Objek utuh kembali seperti frame awal | "
            "Kamera kembali ke posisi awal | meja kayu, kabel di belakang | "
            "Loop |\n"
        )
        report = self._lint(storyboard, narration=(
            "S01|Klik tombol daya, lampu menyala.\n"
            "S02|Panel dibuka dan filamen terlihat.\n"
            "S03|Lampu kembali utuh.\n"
        ))
        self.assertIn("beat_kamera", self._code(report, "ok"))
        self.assertIn("beat_detail", self._code(report, "ok"))

    def test_order_backward_warn(self):
        storyboard = (
            "| SID | Objek | Aksi | Peran |\n|---|---|---|---|\n"
            "| S01 | lampu | Objek utuh | Hook |\n"
            "| S03 | lampu | Filamen berpijar | Mekanisme |\n"
            "| S02 | kabel | Arus mengalir | Akibat |\n"
        )
        report = self._lint(storyboard)
        self.assertIn("urutan_beat", self._code(report, "warn"))

    def test_narration_without_prefix_read_per_sentence(self):
        narration = (
            "Klik tombol daya, lampu menyala. "
            "Arus lima volt mengalir. "
            "Filamen memanas.\n"
        )
        report = self._lint(narration=narration, strict=True)
        self.assertEqual(report["verdict"], "PASS", report["checks"])
        self.assertIn("naskah_sid", self._code(report, "ok"))

    def test_narration_campuran_prefix_fail(self):
        narration = "S01|Lampu menyala.\nArus mengalir lewat kabel.\n"
        report = self._lint(narration=narration)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertIn("naskah_sid", self._code(report, "fail"))

    def test_json_safe_at_save(self):
        import json
        import tempfile as tf

        report = self._lint(strict=True)
        with tf.TemporaryDirectory() as tmp:
            path = Path(tmp) / "adegan.json"
            path.write_text(
                json.dumps(report, ensure_ascii=False), encoding="utf-8"
            )
            repeat = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(repeat["jumlah_beat"], 3)
        self.assertEqual(repeat["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
