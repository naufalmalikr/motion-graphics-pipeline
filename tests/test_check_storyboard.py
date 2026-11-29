"""Unit test untuk scripts/cek_adegan.py (rencana adegan Gate 0).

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

import cek_adegan  # noqa: E402

NASKAH = (
    "S01|Klik tombol daya, lampu langsung menyala.\n"
    "S02|Arus lima volt mengalir lewat kabel tipis.\n"
    "S03|Filamen memanas sampai berpijar.\n"
)

TABEL = """# Rencana adegan

| SID | Objek | Aksi | Peran |
|---|---|---|---|
| S01 | lampu | Close-up dari samping kanan; lampu kuning di meja kayu, tangan menekan tombol, lampu menyala; kamera menahan | Hook |
| S02 | lampu, kabel | Kamera turun ke bawah meja; kabel tipis menuju stopkontak, ilustrasi arus biru mengalir di dalam kabel | Mekanisme |
| S03 | lampu | Kamera kembali ke posisi awal; filamen berpijar lalu meredup, lampu utuh seperti frame pertama | Loop |
"""


def buat_produksi(tmp: str, adegan: str | None = TABEL,
                  naskah: str = NASKAH) -> Path:
    prod = Path(tmp) / "produksi"
    (prod / "01-research").mkdir(parents=True)
    (prod / "01-research" / "narration.txt").write_text(naskah, encoding="utf-8")
    if adegan is not None:
        (prod / "01-research" / "storyboard.md").write_text(adegan, encoding="utf-8")
    return prod


class TestParseSidSel(unittest.TestCase):
    def test_sid_tunggal_dan_rentang(self):
        sids, salah = cek_adegan.parse_sid_sel("S01, S03–S05")
        self.assertEqual(sids, ["S01", "S03", "S04", "S05"])
        self.assertEqual(salah, [])

    def test_sid_tanpa_angka_nol_dinormalkan(self):
        sids, salah = cek_adegan.parse_sid_sel("s1")
        self.assertEqual(sids, ["S01"])
        self.assertEqual(salah, [])

    def test_rentang_terbalik_dilaporkan(self):
        sids, salah = cek_adegan.parse_sid_sel("S05–S02")
        self.assertEqual(sids, [])
        self.assertTrue(salah)

    def test_token_bukan_sid_dilaporkan(self):
        sids, salah = cek_adegan.parse_sid_sel("S01, hook")
        self.assertEqual(sids, ["S01"])
        self.assertEqual(salah, ["hook"])


class TestSplitObjek(unittest.TestCase):
    def test_koma_dan_titik_koma(self):
        self.assertEqual(
            cek_adegan.split_objek("lampu, kabel; panel"),
            ["lampu", "kabel", "panel"],
        )

    def test_duplikat_dibuang(self):
        self.assertEqual(cek_adegan.split_objek("lampu, Lampu"), ["lampu", "Lampu"])


class TestCekAdegan(unittest.TestCase):
    def _lint(self, adegan=TABEL, naskah=NASKAH, strict=False):
        with tempfile.TemporaryDirectory() as tmp:
            prod = buat_produksi(tmp, adegan=adegan, naskah=naskah)
            return cek_adegan.lint_adegan(prod, strict=strict)

    def _kode(self, laporan, status=None):
        return {
            c["id"] for c in laporan["checks"]
            if status is None or c["status"] == status
        }

    def test_tabel_lengkap_pass(self):
        laporan = self._lint(strict=True)
        self.assertEqual(laporan["verdict"], "PASS", laporan["checks"])
        self.assertEqual(laporan["exit_code"], 0)
        self.assertEqual(laporan["jumlah_beat"], 3)

    def test_adegan_hilang_warn_lalu_fail_strict(self):
        with tempfile.TemporaryDirectory() as tmp:
            prod = buat_produksi(tmp, adegan=None)
            normal = cek_adegan.lint_adegan(prod, strict=False)
            keras = cek_adegan.lint_adegan(prod, strict=True)
        self.assertEqual(normal["verdict"], "PASS")
        self.assertIn("adegan_ada", self._kode(normal, "warn"))
        self.assertEqual(keras["verdict"], "FAIL")
        self.assertIn("adegan_ada", self._kode(keras, "fail"))

    def test_tabel_tanpa_kolom_wajib_fail(self):
        laporan = self._lint("| SID | Objek |\n|---|---|\n| S01 | lampu |\n")
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertIn("adegan_tabel", self._kode(laporan, "fail"))

    def test_tabel_kosong_fail(self):
        laporan = self._lint(
            "| SID | Objek | Aksi | Peran |\n|---|---|---|---|\n"
        )
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertIn("adegan_baris", self._kode(laporan, "fail"))

    def test_sel_kosong_fail(self):
        adegan = TABEL.replace(
            "| S02 | lampu, kabel | Kamera turun ke bawah meja; kabel tipis "
            "menuju stopkontak, ilustrasi arus biru mengalir di dalam kabel "
            "| Mekanisme |",
            "| S02 | lampu, kabel |  | Mekanisme |",
        )
        laporan = self._lint(adegan)
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertIn("beat_lengkap", self._kode(laporan, "fail"))

    def test_sid_tidak_ada_di_naskah_fail(self):
        adegan = TABEL.replace("| S03 | lampu |", "| S09 | lampu |")
        laporan = self._lint(adegan)
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertIn("sid_beat", self._kode(laporan, "fail"))

    def test_sid_naskah_tidak_tercakup_warn_lalu_fail_strict(self):
        adegan = (
            "| SID | Objek | Aksi | Peran |\n|---|---|---|---|\n"
            "| S01 | lampu | Objek utuh | Hook |\n"
            "| S03 | lampu | Objek utuh lagi | Loop |\n"
        )
        normal = self._lint(adegan, strict=False)
        keras = self._lint(adegan, strict=True)
        self.assertIn("sid_tercakup", self._kode(normal, "warn"))
        self.assertEqual(keras["verdict"], "FAIL")

    def test_peran_awal_bukan_hook_warn(self):
        adegan = TABEL.replace("| Hook |", "| Mekanisme |")
        laporan = self._lint(adegan)
        self.assertIn("peran_awal", self._kode(laporan, "warn"))
        self.assertIn("peran_akhir", self._kode(laporan, "ok"))

    def test_peran_akhir_bukan_loop_warn(self):
        adegan = TABEL.replace("| Loop |", "| Akibat |")
        laporan = self._lint(adegan)
        self.assertIn("peran_akhir", self._kode(laporan, "warn"))

    def test_objek_hook_tidak_kembali_warn(self):
        adegan = TABEL.replace(
            "| S03 | lampu | Kamera kembali ke posisi awal; filamen berpijar "
            "lalu meredup, lampu utuh seperti frame pertama | Loop |",
            "| S03 | filamen | Berpijar lalu padam | Loop |",
        )
        laporan = self._lint(adegan)
        self.assertIn("loop_visual", self._kode(laporan, "warn"))

    def test_objek_hook_kembali_pass(self):
        laporan = self._lint()
        self.assertIn("loop_visual", self._kode(laporan, "ok"))
        self.assertIn("loop_pose", self._kode(laporan, "ok"))

    def test_pose_loop_tidak_kembali_warn(self):
        adegan = TABEL.replace(
            "Kamera kembali ke posisi awal; filamen berpijar "
            "lalu meredup, lampu utuh seperti frame pertama",
            "Kamera menahan di sudut kanan; filamen berpijar "
            "lalu meredup, lampu tetap di tempat",
        )
        laporan = self._lint(adegan)
        self.assertIn("loop_pose", self._kode(laporan, "warn"))

    def test_aksi_ringkas_warn(self):
        adegan = TABEL.replace(
            "Kamera kembali ke posisi awal; filamen berpijar lalu meredup, "
            "lampu utuh seperti frame pertama",
            "Objek utuh lagi",
        )
        laporan = self._lint(adegan)
        self.assertIn("beat_detail", self._kode(laporan, "warn"))

    def test_tanpa_kamera_warn(self):
        adegan = (
            "| SID | Objek | Aksi | Peran |\n|---|---|---|---|\n"
            "| S01 | lampu | Objek utuh di tengah meja kayu, tombol ditekan, "
            "lampu menyala terang | Hook |\n"
            "| S02 | lampu | Panel dibuka dan bagian dalam terlihat, lalu "
            "objek ditutup kembali utuh | Loop |\n"
        )
        laporan = self._lint(adegan, naskah=(
            "S01|Klik tombol daya, lampu menyala.\n"
            "S02|Filamen memanas sampai berpijar.\n"
        ))
        self.assertIn("beat_kamera", self._kode(laporan, "warn"))

    def test_kolom_tambahan_dihitung_sebagai_detail(self):
        adegan = (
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
        laporan = self._lint(adegan, naskah=(
            "S01|Klik tombol daya, lampu menyala.\n"
            "S02|Panel dibuka dan filamen terlihat.\n"
            "S03|Lampu kembali utuh.\n"
        ))
        self.assertIn("beat_kamera", self._kode(laporan, "ok"))
        self.assertIn("beat_detail", self._kode(laporan, "ok"))

    def test_urutan_mundur_warn(self):
        adegan = (
            "| SID | Objek | Aksi | Peran |\n|---|---|---|---|\n"
            "| S01 | lampu | Objek utuh | Hook |\n"
            "| S03 | lampu | Filamen berpijar | Mekanisme |\n"
            "| S02 | kabel | Arus mengalir | Akibat |\n"
        )
        laporan = self._lint(adegan)
        self.assertIn("urutan_beat", self._kode(laporan, "warn"))

    def test_naskah_tanpa_prefix_dibaca_per_kalimat(self):
        naskah = (
            "Klik tombol daya, lampu menyala. "
            "Arus lima volt mengalir. "
            "Filamen memanas.\n"
        )
        laporan = self._lint(naskah=naskah, strict=True)
        self.assertEqual(laporan["verdict"], "PASS", laporan["checks"])
        self.assertIn("naskah_sid", self._kode(laporan, "ok"))

    def test_naskah_campuran_prefix_fail(self):
        naskah = "S01|Lampu menyala.\nArus mengalir lewat kabel.\n"
        laporan = self._lint(naskah=naskah)
        self.assertEqual(laporan["verdict"], "FAIL")
        self.assertIn("naskah_sid", self._kode(laporan, "fail"))

    def test_json_aman_di_simpan(self):
        import json
        import tempfile as tf

        laporan = self._lint(strict=True)
        with tf.TemporaryDirectory() as tmp:
            path = Path(tmp) / "adegan.json"
            path.write_text(
                json.dumps(laporan, ensure_ascii=False), encoding="utf-8"
            )
            ulang = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(ulang["jumlah_beat"], 3)
        self.assertEqual(ulang["verdict"], "PASS")


if __name__ == "__main__":
    unittest.main()
