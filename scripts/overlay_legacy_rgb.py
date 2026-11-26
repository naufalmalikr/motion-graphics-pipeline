#!/usr/bin/env python3
"""overlay_legacy_rgb.py — fallback konten overlay film RGB (legacy).

Sejak P1-2 konten film tinggal di
`production/kenapa-layar-rgb-printer-cmy/05-overlay/build.py`. Kalau sebuah
produksi belum punya `05-overlay/build.py`, `scripts/05_build_overlay.py`
memakai modul ini supaya produksi lama tetap menghasilkan film yang sama
seperti sebelum P1-2 (konten RGB).

Modul ini sengaja **tidak** menyalin konten: satu sumber kebenaran ada di
folder produksi RGB. Kalau produksi itu dihapus (butuh izin manusia), fallback
ini juga tidak bisa dipakai — hapus modul ini saat semua produksi punya
`build.py` sendiri.

Cue produksi adalah kanonik di `production/.../05-overlay/build.py` lewat
`scripts/cues.py`; fallback ini hanya dispatcher legacy dan tidak boleh
menduplikasi logika cue baru.
"""

import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlay_engine as oe  # noqa: E402
from prodpaths import PRODUCTION_DIR  # noqa: E402

LEGACY_PRODUKSI = PRODUCTION_DIR / "kenapa-layar-rgb-printer-cmy"
LEGACY_BUILD = LEGACY_PRODUKSI / "05-overlay" / "build.py"


def muat_bangun():
    """Impor `bangun(konteks)` dari konten RGB tanpa menjalankan `main()`."""
    if not LEGACY_BUILD.is_file():
        sys.exit(
            "ERROR: produksi ini belum punya 05-overlay/build.py dan konten\n"
            f"       legacy RGB tidak ditemukan di {LEGACY_BUILD}.\n"
            "       Buat 05-overlay/build.py untuk produksi ini."
        )
    spec = importlib.util.spec_from_file_location(
        "mgp_overlay_legacy_rgb", LEGACY_BUILD)
    if spec is None or spec.loader is None:
        sys.exit(f"ERROR: gagal memuat {LEGACY_BUILD}.")
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul.bangun


def jalankan_legacy(produksi=None, argv=None):
    print("→ 05-overlay/build.py tidak ada; memakai konten legacy RGB.")
    return oe.jalankan(muat_bangun(), produksi=produksi, argv=argv,
                       deskripsi=__doc__)
