#!/usr/bin/env python3
"""overlay_kit.py — primitif overlay yang belum ada di `overlay_engine.py`.

Engine memegang caption karaoke, label dari `labels.json`, timeline GSAP,
CSS dasar logam, progress bar, dan perakitan dokumen. Kit ini hanya menambah
primitif konten yang sering disalin antar-film:

- `safe_area()` — batas area aman (10% atas, 20% bawah) sebagai angka;
- `text_card()` — kartu metal dengan title + description (kicker/body opsional);
- `chip_row()` — deretan chip metal di atas `oe.chip`, opsional `top`;
- `stat_counter()` + `stat_counter_js()` + `format_angka()` — kartu
  hitungan besar dan animasinya;
- `progress_bar()` — progress bar logam saja.

Semua fungsi memakai `overlay_engine` yang sudah ada; tidak ada caption
karaoke, timeline, atau CSS dasar yang disalin ke sini. Build produksi tetap
memanggil engine untuk caption/label:

    import overlay_engine as oe
    import overlay_kit as ok

    dasar = ok.progress_bar(total, tl)
    kartu = ok.text_card("card-x", start, end, "paper", 320, 340,
                         title="Judul", description="Isi kartu.")
    chips = ok.chip_row("hook-chips", start, durasi, [
        {"id": "hook-au", "letter": "Au", "name": "GOLD",
         "color": oe.GOLD, "ink": oe.OBSIDIAN, "large": True},
    ], top=500)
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
    def limit_bottom(self) -> int:
        """Koordinat-y terakhir yang masih aman untuk teks kritis."""
        return self.height - self.bottom

    def within_safe(self, top: int, height_2: int) -> bool:
        """True kalau kotak `top`..`top+tinggi` tidak masuk area UI."""
        return top >= self.top and (top + height_2) <= self.limit_bottom

    def summary_line(self) -> str:
        return (f"{self.width}x{self.height}: aman y={self.top}.."
                f"{self.limit_bottom} (atas {self.top}px, bawah "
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
def text_card(id_, start, end, theme, top, height, *, title=None,
              description="", body="", kicker=None, kicker_style=None,
              indent=8):
    """Kartu `oe.card` dengan isi default title + description.

    `title` dan `description` adalah isi kartu default. `kicker` dan `body`
    opsional: kicker kecil di atas judul, body HTML bebas yang ditempel apa
    adanya. Keduanya hanya ditulis kalau diisi; tidak ada `.note` default.
    """
    pad = " " * indent
    content = ""
    if kicker is not None:
        content += f'\n{pad}<div class="kicker"'
        if kicker_style:
            content += f' style="{kicker_style}"'
        content += f">{kicker}</div>"
    if title:
        content += f'\n{pad}<div class="title">{title}</div>'
    if description:
        content += f'\n{pad}<div class="description">{description}</div>'
    content += body
    return oe.card(id_, start, end, theme, top, height, content)


def chip_row(id_, start, duration, chips, *, top=None, track=4, indent=6, large=False):
    """Deretan chip metal dalam satu blok clip.

    `chips` adalah daftar dict: `id`, `letter`, `name`, `color`, opsional
    `ink` (default putih) dan `besar` (default False). `top` opsional
    menggeser baris chip dari posisi CSS default (px), misalnya supaya
    tidak menabrak headline multi-baris; default tidak menulis inline top.
    """
    def _chip(c):
        return oe.chip(c["letter"], c["name"], c["color"],
                       c.get("ink", "#ffffff"),
                       large=bool(c.get("large", False)))

    content = "".join(
        f'\n{" " * (indent + 2)}<div class="chip-wrap" id="{c["id"]}">'
        f'{_chip(c)}</div>'
        for c in chips
    )
    gaya = "" if top is None else f' style="top:{int(top)}px"'
    return (
        f'<div id="{id_}" class="clip chips-row"{gaya} data-start="{start:.2f}"\n'
        f'{" " * (indent + 5)}data-duration="{max(0.2, duration):.2f}" '
        f'data-track-index="{track}">'
        f'{content}\n{" " * indent}</div>'
    )


# ------------------------------------------------------------
# Hitungan
# ------------------------------------------------------------
def format_number(value) -> str:
    """Format angka gaya Indonesia: 6220800 → `6.220.800`."""
    return f"{int(round(float(value))):,}".replace(",", ".")


def stat_counter(id_, start, duration, *, kicker, formula, note,
                 id_number, value=0, cls="counter", track=4, indent=6):
    """Kartu hitungan: kicker, rumus, angka besar, catatan."""
    pad = " " * indent
    pad2 = " " * (indent + 2)
    return (
        f'<div id="{id_}" class="clip {cls}" data-start="{start:.2f}"\n'
        f'{" " * (indent + 5)}data-duration="{max(0.2, duration):.2f}" '
        f'data-track-index="{track}">\n'
        f'{pad2}<div class="kicker">{kicker}</div>\n'
        f'{pad2}<div class="formula">{formula}</div>\n'
        f'{pad2}<div class="number" id="{id_number}">{value}</div>\n'
        f'{pad2}<div class="note">{note}</div>\n'
        f"{pad}</div>"
    )


def stat_counter_js(number_id, value, start_2, duration_2, *, variabel="hitung",
                    locale="id-ID"):
    """JS GSAP: angka naik 0 → `nilai` dengan pemisah ribuan `locale`."""
    return f'''
      const {variabel} = {{v: 0}};
      tl.to({variabel}, {{v: {int(value)}, duration: {duration_2:.2f}, ease: "power2.out", onUpdate: () => {{
        document.getElementById("{number_id}").textContent =
          Math.round({variabel}.v).toLocaleString("{locale}");
      }}}}, {start_2:.2f});
    '''


# ------------------------------------------------------------
# Progress bar
# ------------------------------------------------------------
def progress_bar(total, tl=None, start_2=0, *, loop=False):
    """Progress bar logam 6 px; tween ditambahkan ke `tl` kalau ada.

    `loop=True` memendekkan tween supaya selesai sebelum `oe.loop_out`
    mengosongkan bar di `total - oe.LOOP_EKOR`; tanpa ini HyperFrames
    melaporkan tween progress yang tumpang tindih dengan reset loop.
    """
    if tl is not None:
        position = "0" if not start_2 else f"{start_2:.2f}"
        duration_2 = (max(0.01, total - oe.LOOP_EKOR - 0.01) if loop
                  else total)
        tl.add(
            f'tl.fromTo("#progress-fill", {{scaleX:0}}, '
            f'{{scaleX:1, duration:{duration_2:.2f}, ease:"none"}}, {position});'
        )
    return oe.progress()
