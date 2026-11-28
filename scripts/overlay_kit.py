#!/usr/bin/env python3
"""overlay_kit.py — primitif overlay yang belum ada di `overlay_engine.py`.

Engine memegang caption karaoke, label dari `labels.json`, timeline GSAP,
CSS dasar, topbar, dan perakitan dokumen. Kit ini hanya menambah primitif
konten yang sering disalin antar-film:

- `safe_area()` — batas area aman (10% atas, 20% bawah) sebagai angka;
- `text_card()` — kartu dengan kicker/title/body di atas `oe.card`;
- `chip_row()` — deretan chip (R/G/B, C/M/Y/K) di atas `oe.chip`;
- `stat_counter()` + `stat_counter_js()` + `format_angka()` — kartu
  hitungan besar dan animasinya;
- `progress_bar()` — progress bar + label kanal di atas `oe.topbar`;
- `label_tag()` — tag chapter di atas `oe.tag`.

Semua fungsi memakai `overlay_engine` yang sudah ada; tidak ada caption
karaoke, timeline, atau CSS dasar yang disalin ke sini. Build produksi tetap
memanggil engine untuk caption/label:

    import overlay_kit as ok

    dasar = ok.progress_bar(total, tl, "SAINS")
    kartu = ok.text_card("card-x", start, end, "dark", 320, 640,
                         kicker="JUDUL", title="Isi", body=isi)
    chips = ok.chip_row("hook-chips", start, durasi, [
        {"id": "hook-r", "letter": "R", "name": "MERAH",
         "color": oe.HOT, "besar": True},
    ])
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlay_engine as oe  # noqa: E402

WIDTH, HEIGHT = oe.WIDTH, oe.HEIGHT

# Area UI platform (TikTok/Reels): 10% atas, 20% bawah. Satu sumber dengan
# `overlay_engine` supaya laporan safe-area dan kit tidak bisa divergen.
SAFE_TOP_PCT = oe.SAFE_TOP_PCT
SAFE_BOTTOM_PCT = oe.SAFE_BOTTOM_PCT


# ------------------------------------------------------------
# Safe area
# ------------------------------------------------------------
@dataclass(frozen=True)
class SafeArea:
    """Batas area aman dalam piksel, dihitung dari tepi frame."""

    width: int
    height: int
    top: int
    bottom: int

    @property
    def batas_bawah(self) -> int:
        """Koordinat-y terakhir yang masih aman untuk teks kritis."""
        return self.height - self.bottom

    def dalam_aman(self, top: int, tinggi: int) -> bool:
        """True kalau kotak `top`..`top+tinggi` tidak masuk area UI."""
        return top >= self.top and (top + tinggi) <= self.batas_bawah

    def ringkas(self) -> str:
        return (f"{self.width}x{self.height}: aman y={self.top}.."
                f"{self.batas_bawah} (atas {self.top}px, bawah "
                f"{self.bottom}px)")


def safe_area(width: int = WIDTH, height: int = HEIGHT,
              top_pct: float = SAFE_TOP_PCT,
              bottom_pct: float = SAFE_BOTTOM_PCT) -> SafeArea:
    """Batas area aman untuk teks kritis (bukan gate, hanya angka)."""
    return SafeArea(
        width=int(width),
        height=int(height),
        top=round(int(height) * float(top_pct)),
        bottom=round(int(height) * float(bottom_pct)),
    )


# ------------------------------------------------------------
# Kartu + chip
# ------------------------------------------------------------
def text_card(id_, start, end, theme, top, height, *, kicker, title=None,
              body="", kicker_style=None, indent=8):
    """Kartu `oe.card` dengan struktur kicker/title/body.

    `body` adalah HTML sisa (grafik, persamaan, catatan) dan ditempel apa
    adanya, jadi konten tetap milik produksi.
    """
    pad = " " * indent
    isi = f'\n{pad}<div class="kicker"'
    if kicker_style:
        isi += f' style="{kicker_style}"'
    isi += f">{kicker}</div>"
    if title is not None:
        isi += f'\n{pad}<div class="title">{title}</div>'
    isi += body
    return oe.card(id_, start, end, theme, top, height, isi)


def chip_row(id_, start, duration, chips, *, track=4, indent=6):
    """Deretan chip dalam satu blok clip.

    `chips` adalah daftar dict: `id`, `letter`, `name`, `color`, opsional
    `ink` (default putih) dan `besar` (default False).
    """
    def _chip(c):
        return oe.chip(c["letter"], c["name"], c["color"],
                       c.get("ink", "#ffffff"),
                       besar=bool(c.get("besar", False)))

    isi = "".join(
        f'\n{" " * (indent + 2)}<div class="chip-wrap" id="{c["id"]}">'
        f'{_chip(c)}</div>'
        for c in chips
    )
    return (
        f'<div id="{id_}" class="clip chips-row" data-start="{start:.2f}"\n'
        f'{" " * (indent + 5)}data-duration="{max(0.2, duration):.2f}" '
        f'data-track-index="{track}">'
        f'{isi}\n{" " * indent}</div>'
    )


# ------------------------------------------------------------
# Hitungan
# ------------------------------------------------------------
def format_angka(nilai) -> str:
    """Format angka gaya Indonesia: 6220800 → `6.220.800`."""
    return f"{int(round(float(nilai))):,}".replace(",", ".")


def stat_counter(id_, start, duration, *, kicker, formula, note,
                 id_angka, nilai=0, cls="counter", track=4, indent=6):
    """Kartu hitungan: kicker, rumus, angka besar, catatan."""
    pad = " " * indent
    pad2 = " " * (indent + 2)
    return (
        f'<div id="{id_}" class="clip {cls}" data-start="{start:.2f}"\n'
        f'{" " * (indent + 5)}data-duration="{max(0.2, duration):.2f}" '
        f'data-track-index="{track}">\n'
        f'{pad2}<div class="kicker">{kicker}</div>\n'
        f'{pad2}<div class="formula">{formula}</div>\n'
        f'{pad2}<div class="number" id="{id_angka}">{nilai}</div>\n'
        f'{pad2}<div class="note">{note}</div>\n'
        f"{pad}</div>"
    )


def stat_counter_js(angka_id, nilai, mulai, durasi, *, variabel="hitung",
                    locale="id-ID"):
    """JS GSAP: angka naik 0 → `nilai` dengan pemisah ribuan `locale`."""
    return f'''
      const {variabel} = {{v: 0}};
      tl.to({variabel}, {{v: {int(nilai)}, duration: {durasi:.2f}, ease: "power2.out", onUpdate: () => {{
        document.getElementById("{angka_id}").textContent =
          Math.round({variabel}.v).toLocaleString("{locale}");
      }}}}, {mulai:.2f});
    '''


# ------------------------------------------------------------
# Topbar + tag
# ------------------------------------------------------------
def progress_bar(total, tl=None, label="SAINS", mulai=0):
    """Progress bar + label kanal; tween ditambahkan ke `tl` kalau ada.

    Label produksi baru tidak boleh memuat nama brand; `cek_brand.py` yang
    memeriksa, bukan fungsi ini.
    """
    if tl is not None:
        posisi = "0" if not mulai else f"{mulai:.2f}"
        tl.tambah(
            f'tl.fromTo("#progress-fill", {{scaleX:0}}, '
            f'{{scaleX:1, duration:{total:.2f}, ease:"none"}}, {posisi});'
        )
    return oe.topbar(total, label)


def label_tag(id_, start, end, isi, *, escape=True):
    """Tag chapter kanan atas (di atas `oe.tag`)."""
    return oe.tag(id_, start, end, oe.esc(isi) if escape else isi)
