#!/usr/bin/env python3
"""brand_guard.py — satu tempat untuk kata yang dilarang di konten.

Kata "bedah" (dan turunannya: dibedah, membedah, bedahwarna) tidak boleh
muncul di naskah, caption, label overlay, cover, atau teks 3D. Modul ini
murni string: tidak membaca file dan tidak butuh Blender.

Dipakai oleh:
- `check_narration.py` (naskah + caption produksi);
- `check_brand.py` (scan file aktif produksi);
- label overlay dan teks 3D di produksi.
"""

from __future__ import annotations

# casefold: "BEDAH", "Bedah", "dibedah", "bedahwarna" semuanya tertangkap.
WORD_TERLARANG = ("bedah",)


def temukan(teks: str) -> list[str]:
    """Kembalikan kata terlarang yang ditemukan (tanpa duplikat)."""
    if not teks:
        return []
    lipat = teks.casefold()
    return [word for word in WORD_TERLARANG if word in lipat]


def ensure_clean(teks: str, konteks: str = "teks") -> None:
    """Naikkan ValueError kalau `teks` memuat kata terlarang."""
    ketemu = temukan(teks)
    if ketemu:
        raise ValueError(
            f"{konteks} memuat kata terlarang: {', '.join(ketemu)}. "
            "Ganti dengan kata netral (mis. dibongkar, dibuka, dijelaskan)."
        )
