#!/usr/bin/env python3
"""brand_guard.py — satu tempat untuk kata yang dilarang di konten.

Kata "bedah" (dan turunannya: dibedah, membedah, bedahwarna) tidak boleh
muncul di naskah, caption, label overlay, cover, atau teks 3D. Modul ini
murni string: tidak membaca file dan tidak butuh Blender.

Dipakai oleh:
- `cek_naskah.py` (naskah + caption produksi);
- `cek_brand.py` (scan file aktif produksi);
- `overlay_engine.topbar` (label overlay tidak bisa lolos).
"""

from __future__ import annotations

# casefold: "BEDAH", "Bedah", "dibedah", "bedahwarna" semuanya tertangkap.
KATA_TERLARANG = ("bedah",)


def temukan(teks: str) -> list[str]:
    """Kembalikan kata terlarang yang ditemukan (tanpa duplikat)."""
    if not teks:
        return []
    lipat = teks.casefold()
    return [kata for kata in KATA_TERLARANG if kata in lipat]


def pastikan_bersih(teks: str, konteks: str = "teks") -> None:
    """Naikkan ValueError kalau `teks` memuat kata terlarang."""
    ketemu = temukan(teks)
    if ketemu:
        raise ValueError(
            f"{konteks} memuat kata terlarang: {', '.join(ketemu)}. "
            "Ganti dengan kata netral (mis. dibongkar, dibuka, dijelaskan)."
        )
