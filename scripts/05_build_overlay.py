#!/usr/bin/env python3
"""
05_build_overlay.py — komposisi HyperFrames untuk film 60 detik
"Kenapa layar monitor pakai RGB sedangkan printer pakai CMY?"

Input (relatif ke folder produksi):
    01-riset/naskah.txt
    04-audio/words.json
    05-overlay/assets/plate.mp4 (opsional, untuk durasi)

Output:
    05-overlay/index.html

Cara pakai:
    cd production/<judul>
    ../../.venv/bin/python ../../scripts/05_build_overlay.py
    ../../.venv/bin/python ../../scripts/05_build_overlay.py --chunk 6

Posisi caption dan topbar bisa dikonfigurasi tanpa mengubah gaya (font, warna,
karaoke per kata tetap). Nilai default sekarang dari `job.env` lewat
`scripts/jobcfg.py` (environment menang atas file):

    CAPTION_BOTTOM=300 TOPBAR_TOP=54 \
        ../../.venv/bin/python ../../scripts/05_build_overlay.py
    ../../.venv/bin/python ../../scripts/05_build_overlay.py \
        --caption-bottom 300 --topbar-top 54

Catatan: menaikkan `TOPBAR_TOP` melewati ~110 px bisa menabrak headline yang
mulai di `top: 135–150 px`; uji still dulu sebelum memakainya.

- `CAPTION_BOTTOM` / `--caption-bottom`: jarak tepi bawah caption ke tepi bawah
  frame, dalam px. Default job.env 220.
- `TOPBAR_TOP` / `--topbar-top`: jarak tepi atas topbar dan tag chapter ke tepi
  atas frame, dalam px. Default job.env 54.
- `CAPTION_MAX_WORDS` / `--chunk`: kata maksimum per blok caption (default 6).
- `CAPTION_MAX_CHARS`: karakter maksimum per blok caption (default 34).
- Argumen CLI menang atas environment dan job.env.

Script mencetak nilai yang dipakai dan verdict safe-zone sederhana. Peringatan
(bukan kegagalan) muncul kalau caption < 180 px dari bawah atau topbar < 100 px
dari atas. Untuk video vertikal, area UI TikTok/Reels kira-kira 10% atas + 20%
bawah; nilai default 220 px berarti tepi bawah caption masih di area UI.
"""

import argparse
import html
import json
import math
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from align_captions import muat, waktu_frasa  # noqa: E402
from jobcfg import muat as muat_jobcfg  # noqa: E402
from prodpaths import production_root  # noqa: E402

ROOT = production_root()
KONFIG = muat_jobcfg(ROOT)
OVERLAY_DIR = ROOT / "05-overlay"
WORDS_JSON = ROOT / "04-audio" / "words.json"
NASKAH = ROOT / "01-riset" / "naskah.txt"

WIDTH, HEIGHT = 1080, 1920

# Palet — samakan dengan Blender
INK = "#1a1a1a"
GROUND = "#f3efe6"
PAPER = "#fbf8f0"
DARK = "#151517"
HOT = "#e03b2f"
HL = "#ffd84d"
GREEN = "#128a4e"
BLUE = "#1a4fd6"
CYAN = "#00b8d4"
MAGENTA = "#e6007e"
YELLOW = "#ffd400"
BLACK = "#1b1b1b"
MUTED = "#7d776d"


# ------------------------------------------------------------
# Util
# ------------------------------------------------------------
def esc(teks: str) -> str:
    return html.escape(teks, quote=False)


def rupiah(angka: int) -> str:
    return f"{angka:,}".replace(",", ".")


def durasi_plate(path: Path) -> float | None:
    if not path.exists():
        return None
    try:
        hasil = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True,
        )
    except OSError:
        return None
    if hasil.returncode != 0:
        return None
    try:
        return float(hasil.stdout.strip())
    except ValueError:
        return None


# ------------------------------------------------------------
# Caption
# ------------------------------------------------------------
def buat_chunks(kata, max_kata=6, max_char=34):
    chunks, cur = [], []
    for w in kata:
        calon = cur + [w]
        teks = " ".join(x["word"] for x in calon)
        if cur and (len(calon) > max_kata or len(teks) > max_char):
            chunks.append(cur)
            cur = [w]
        else:
            cur = calon

        if w["word"].endswith((".", "!", "?")) and len(cur) >= 3:
            chunks.append(cur)
            cur = []
        elif w["word"].endswith(",") and len(cur) >= 5:
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def caption_clips(chunks, total_duration):
    blocks = []
    for i, ch in enumerate(chunks):
        start = max(0.0, ch[0]["start"] - 0.05)
        next_start = (chunks[i + 1][0]["start"] - 0.02
                      if i + 1 < len(chunks) else total_duration)
        end = min(next_start, ch[-1]["end"] + 0.24)
        end = max(end, start + 0.7)
        spans = []
        for w in ch:
            offset = max(0.0, w["start"] - start)
            spans.append(
                f'<span data-t="{offset:.2f}">{esc(w["word"])}</span>'
            )
        blocks.append((i, start, end, " ".join(spans), ch))
    return blocks


# ------------------------------------------------------------
# SVG kurva kerucut
# ------------------------------------------------------------
def bell_path(peak_nm, sigma, amp, x0=80, x1=720, y_base=330, n=90):
    titik = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        nm = 380 + (x - x0) / (x1 - x0) * 320
        y = y_base - amp * math.exp(-((nm - peak_nm) ** 2) / (2 * sigma ** 2))
        titik.append((x, y))
    return "M " + " L ".join(f"{x:.1f},{y:.1f}" for x, y in titik)


# ------------------------------------------------------------
# HTML
# ------------------------------------------------------------
def chip(letter, name, color, ink="#ffffff", besar=False):
    cls = "chip chip-lg" if besar else "chip"
    return (
        f'<div class="{cls}" style="background:{color};color:{ink}">'
        f'<div class="big">{letter}</div>'
        f'<div class="sub">{name}</div>'
        f"</div>"
    )


def headline(id_, start, end, isi, top=150, size=76, color=INK):
    return (
        f'<div id="{id_}" class="clip headline" data-start="{start:.2f}" '
        f'data-duration="{max(0.2, end - start):.2f}" data-track-index="3" '
        f'style="top:{top}px;font-size:{size}px;color:{color};">{isi}</div>'
    )


def tag(id_, start, end, isi):
    return (
        f'<div id="{id_}" class="clip tag" data-start="{start:.2f}" '
        f'data-duration="{max(0.2, end - start):.2f}" data-track-index="6">'
        f"{isi}</div>"
    )


def card(id_, start, end, theme, top, height, inner):
    return (
        f'<div id="{id_}" class="clip card {theme}" data-start="{start:.2f}" '
        f'data-duration="{max(0.2, end - start):.2f}" data-track-index="2" '
        f'style="top:{top}px;height:{height}px;">{inner}</div>'
    )


def final_card(id_, start, end, theme, left, inner):
    return (
        f'<div id="{id_}" class="clip card final-card {theme}" '
        f'data-start="{start:.2f}" data-duration="{max(0.2, end - start):.2f}" '
        f'data-track-index="2" style="left:{left}px;top:1120px;'
        f'width:450px;height:275px;">{inner}</div>'
    )


def build_html(kata, naskah, total,
               caption_bottom=KONFIG["CAPTION_BOTTOM"],
               topbar_top=KONFIG["TOPBAR_TOP"],
               max_kata=KONFIG["CAPTION_MAX_WORDS"],
               max_char=KONFIG["CAPTION_MAX_CHARS"]):
    cues = {
        "hook": 0.0,
        "printer": waktu_frasa(kata, "Buka printer") or 5.06,
        "eye": waktu_frasa(kata, "Layar memancarkan") or 11.54,
        "additive": waktu_frasa(kata, "Merah hijau biru dicampur") or 17.10,
        "subtractive": waktu_frasa(kata, "Tinta menyerap cahaya") or 23.78,
        "sub_card": waktu_frasa(kata, "Cyan menyerap merah") or 25.54,
        "why_rgb": waktu_frasa(kata, "Kenapa bukan tinta") or 34.60,
        "k": waktu_frasa(kata, "Tiga tinta itu") or 40.76,
        "subpixel": waktu_frasa(kata, "Satu piksel berisi") or 46.42,
        "finale": waktu_frasa(kata, "Jadi layar menambah") or 52.42,
        "loop": waktu_frasa(kata, "Dua cara satu trik") or 55.64,
        "end": total,
    }

    chunks = buat_chunks(kata, max_kata=max_kata, max_char=max_char)
    caps = caption_clips(chunks, total)
    # Empat detik terakhir sudah punya hero line besar; caption karaoke
    # yang mengulang kalimat yang sama justru bersaing dengan punchline.
    caps = [c for c in caps if c[1] < cues["loop"] - 0.05]

    js: list[str] = []

    def masuk(sel, mulai, dur=0.45, y=26, scale=None, ease="power2.out"):
        if scale is None:
            js.append(
                f'tl.fromTo("{sel}", {{opacity:0, y:{y}}}, '
                f'{{opacity:1, y:0, duration:{dur}, ease:"{ease}"}}, {mulai:.2f});'
            )
        else:
            js.append(
                f'tl.fromTo("{sel}", {{opacity:0, y:{y}, scale:{scale}}}, '
                f'{{opacity:1, y:0, scale:1, duration:{dur}, ease:"{ease}"}}, {mulai:.2f});'
            )

    def keluar(sel, selesai, dur=0.3, y=-16):
        js.append(
            f'tl.to("{sel}", {{opacity:0, y:{y}, duration:{dur}, '
            f'ease:"power2.in"}}, {max(0.0, selesai - dur):.2f});'
        )

    # ---------------- top bar & progress ----------------
    dasar = (
        f'<div id="progress" class="progress"><div id="progress-fill"></div></div>'
        f'<div class="clip topbar" data-start="0" data-duration="{total:.2f}" data-track-index="20">'
        f'<div class="eyebrow"><span class="dot"></span> BEDAH WARNA</div>'
        f"</div>"
    )
    js.append(f'tl.fromTo("#progress-fill", {{scaleX:0}}, {{scaleX:1, duration:{total:.2f}, ease:"none"}}, 0);')

    # ---------------- tag chapter ----------------
    tag_defs = [
        ("tag0", cues["hook"], cues["printer"], "01 / LAYAR"),
        ("tag1", cues["printer"], cues["eye"], "02 / PRINTER"),
        ("tag2", cues["eye"], cues["additive"], "03 / MATA"),
        ("tag3", cues["additive"], cues["subtractive"], "04 / CAHAYA"),
        ("tag4", cues["subtractive"], cues["why_rgb"], "05 / TINTA"),
        ("tag5", cues["why_rgb"], cues["subpixel"], "06 / KENAPA"),
        ("tag6", cues["subpixel"], cues["finale"], "07 / PIKSEL"),
        ("tag7", cues["finale"], cues["end"], "08 / JAWABAN"),
    ]
    tag_html = "".join(tag(i, a, b, t) for i, a, b, t in tag_defs)
    for i, a, b, _ in tag_defs:
        js.append(f'tl.fromTo("#{i}", {{opacity:0}}, {{opacity:1, duration:0.25}}, {a:.2f});')
        js.append(f'tl.to("#{i}", {{opacity:0, duration:0.2}}, {max(0.0, b - 0.22):.2f});')

    # ---------------- dim overlay ----------------
    dim_html = (
        f'<div id="dim-dark" class="clip dim-dark" data-start="0" '
        f'data-duration="{total:.2f}" data-track-index="1"></div>'
    )
    for waktu, opasitas in [
        (0.0, 0.0), (cues["eye"], 0.52), (cues["subtractive"], 0.0),
        (cues["sub_card"], 0.10), (cues["why_rgb"], 0.08),
        (cues["subpixel"], 0.45), (cues["finale"], 0.0),
    ]:
        js.append(
            f'tl.to("#dim-dark", {{opacity:{opasitas}, duration:0.45}}, {waktu:.2f});'
        )

    # ---------------- HOOK: monitor + RGB chips ----------------
    hook_html = f'''
      {headline("head-hook", 1.6, cues["printer"] - 0.15,
                'TITIKNYA<br><span class="hl">CUMA TIGA.</span>', top=135, size=78)}
      <div id="hook-chips" class="clip chips-row" data-start="1.9"
           data-duration="{max(0.2, cues["printer"] - 2.0):.2f}" data-track-index="4">
        <div class="chip-wrap" id="hook-r">{chip("R", "MERAH", HOT, besar=True)}</div>
        <div class="chip-wrap" id="hook-g">{chip("G", "HIJAU", GREEN, besar=True)}</div>
        <div class="chip-wrap" id="hook-b">{chip("B", "BIRU", BLUE, besar=True)}</div>
      </div>
    '''
    js.append(f'tl.fromTo("#head-hook", {{opacity:0, y:26}}, {{opacity:1, y:0, duration:0.5, ease:"power2.out"}}, 1.6);')
    keluar("#head-hook", cues["printer"] - 0.05)
    for sel, waktu in [("#hook-r", 2.62), ("#hook-g", 3.54), ("#hook-b", 4.34)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, y:26, scale:0.88}}, '
            f'{{opacity:1, y:0, scale:1, duration:0.38, ease:"back.out(1.7)"}}, {waktu:.2f});'
        )
    keluar("#hook-chips", cues["printer"] - 0.05, dur=0.25)

    # ---------------- PRINTER: CMYK chips ----------------
    printer_html = f'''
      {headline("head-printer", cues["printer"] + 0.05, cues["eye"] - 0.12,
                'SEKARANG,<br><span class="hl">BUKA PRINTER.</span>', top=135, size=76)}
      <div id="prn-chips" class="clip chips-row" data-start="{cues["printer"] + 0.1:.2f}"
           data-duration="{max(0.2, cues["eye"] - cues["printer"] - 0.2):.2f}" data-track-index="4">
        <div class="chip-wrap" id="prn-c">{chip("C", "CYAN", CYAN, besar=True)}</div>
        <div class="chip-wrap" id="prn-m">{chip("M", "MAGENTA", MAGENTA, besar=True)}</div>
        <div class="chip-wrap" id="prn-y">{chip("Y", "YELLOW", YELLOW, INK, besar=True)}</div>
        <div class="chip-wrap" id="prn-k">{chip("K", "HITAM", BLACK, besar=True)}</div>
      </div>
      <div id="stamp" class="clip stamp" data-start="10.15" data-duration="1.25" data-track-index="5">KOK BEDA?</div>
    '''
    js.append(f'tl.fromTo("#head-printer", {{opacity:0, y:26}}, {{opacity:1, y:0, duration:0.5}}, {cues["printer"] + 0.05:.2f});')
    keluar("#head-printer", cues["eye"] - 0.02)
    for sel, waktu in [("#prn-c", 6.56), ("#prn-m", 7.46), ("#prn-y", 8.52), ("#prn-k", 9.42)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, y:26, scale:0.88}}, '
            f'{{opacity:1, y:0, scale:1, duration:0.38, ease:"back.out(1.7)"}}, {waktu:.2f});'
        )
    js.append('tl.fromTo("#stamp", {opacity:0, scale:1.35, rotation:-7}, {opacity:1, scale:1, rotation:-7, duration:0.35, ease:"back.out(2)"}, 10.18);')
    keluar("#prn-chips", cues["eye"] - 0.02, dur=0.25)
    keluar("#stamp", cues["eye"] - 0.02, dur=0.2)

    # ---------------- EYE / CONES ----------------
    eye_paths = [
        ("cone-s", bell_path(420, 18, 220), CYAN),
        ("cone-m", bell_path(534, 32, 250), GREEN),
        ("cone-l", bell_path(564, 40, 260), HOT),
    ]
    eye_svg = "".join(
        f'<path id="{pid}" class="cone-path" d="{d}" stroke="{c}" />'
        for pid, d, c in eye_paths
    )
    eye_card = headline(
        "head-eye", 12.95, cues["additive"] - 0.12,
        'TIGA <span class="hl">RESEPTOR.</span>', top=145, size=72,
        color="#f6f1e7",
    ) + card(
        "card-eye", 12.95, cues["additive"] - 0.05, "dark", 320, 640,
        f'''
        <div class="kicker">RETINA · TIGA JENIS SEL</div>
        <div class="title">Mata cuma butuh<br>tiga sinyal.</div>
        <div class="cone-stage">
          <svg viewBox="0 0 800 410" width="100%" height="100%">
            <defs>
              <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
                <feGaussianBlur stdDeviation="5" result="b"/>
                <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
              </filter>
              <pattern id="grid" width="80" height="64" patternUnits="userSpaceOnUse">
                <path d="M 80 0 L 0 0 0 64" fill="none" stroke="rgba(255,255,255,0.07)" stroke-width="1"/>
              </pattern>
            </defs>
            <rect x="80" y="56" width="640" height="274" fill="url(#grid)"/>
            <line x1="80" y1="330" x2="720" y2="330" stroke="rgba(255,255,255,0.25)" stroke-width="2"/>
            <g filter="url(#glow)">{eye_svg}</g>
            <g class="cone-label" id="lab-s">
              <circle cx="160" cy="112" r="6" fill="{CYAN}"/>
              <text x="160" y="88" fill="{CYAN}" text-anchor="middle">S · ≈420 nm</text>
            </g>
            <g class="cone-label" id="lab-m">
              <circle cx="388" cy="84" r="6" fill="{GREEN}"/>
              <text x="388" y="60" fill="{GREEN}" text-anchor="middle">M · ≈534 nm</text>
            </g>
            <g class="cone-label" id="lab-l">
              <circle cx="448" cy="330" r="5" fill="{HOT}"/>
              <text x="448" y="368" fill="{HOT}" text-anchor="middle">L · ≈564 nm</text>
            </g>
            <text x="400" y="402" fill="rgba(255,255,255,.42)" font-family="DejaVu Sans Mono" font-size="22" text-anchor="middle">PANJANG GELOMBANG (nm)</text>
            <text x="80" y="368" fill="rgba(255,255,255,.45)" font-family="DejaVu Sans Mono" font-size="22">380</text>
            <text x="700" y="368" fill="rgba(255,255,255,.45)" font-family="DejaVu Sans Mono" font-size="22" text-anchor="end">700 nm</text>
          </svg>
        </div>
        <div class="note">Puncak sensitivitas tiap jenis sel kerucut. Sumber: Roorda &amp; Williams (1999).</div>
        '''
    )
    js.append(f'tl.fromTo("#card-eye", {{opacity:0, y:36, scale:0.97}}, {{opacity:1, y:0, scale:1, duration:0.5}}, 12.95);')
    js.append(f'tl.fromTo("#head-eye", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, 12.95);')
    keluar("#card-eye", cues["additive"] - 0.02)
    keluar("#head-eye", cues["additive"] - 0.02)
    for pid, waktu in [("cone-s", 13.55), ("cone-m", 14.15), ("cone-l", 14.75)]:
        js.append(f'''
        (() => {{
          const p = document.getElementById("{pid}");
          const len = p.getTotalLength();
          p.style.strokeDasharray = len;
          p.style.strokeDashoffset = len;
          tl.to(p, {{strokeDashoffset:0, duration:0.9, ease:"power2.inOut"}}, {waktu:.2f});
        }})();''')
    for lid, waktu in [("lab-s", 13.90), ("lab-m", 14.50), ("lab-l", 15.10)]:
        js.append(f'tl.fromTo("#{lid}", {{opacity:0}}, {{opacity:1, duration:0.35}}, {waktu:.2f});')

    # ---------------- ADDITIVE ----------------
    add_card = headline(
        "head-add", cues["additive"] + 0.05, cues["subtractive"] - 0.12,
        'CAHAYA <span class="hl">DITAMBAH.</span>', top=145, size=72,
        color="#f6f1e7",
    ) + card(
        "card-add", cues["additive"] + 0.05, cues["subtractive"] - 0.05, "dark", 320, 680,
        f'''
        <div class="kicker">LAYAR · CAHAYA DITAMBAH</div>
        <div class="title">Aditif: makin banyak<br>cahaya, makin terang.</div>
        <div class="mix-stage add-stage">
          <div class="mix-circle add-circle add-red" id="add-r"></div>
          <div class="mix-circle add-circle add-green" id="add-g"></div>
          <div class="mix-circle add-circle add-blue" id="add-b"></div>
          <div class="boost add-boost" id="add-boost"></div>
          <div class="mix-label" id="lab-r" style="left:105px;top:96px;color:{HOT}">R</div>
          <div class="mix-label" id="lab-g" style="right:105px;top:96px;color:{GREEN}">G</div>
          <div class="mix-label" id="lab-b" style="left:50%;bottom:0;transform:translateX(-50%);color:{BLUE}">B</div>
        </div>
        <div class="eq" id="add-eq">
          <span style="color:{HOT}">R</span> <span class="plus">+</span>
          <span style="color:{GREEN}">G</span> <span class="plus">+</span>
          <span style="color:{BLUE}">B</span> <span class="plus">=</span>
          <span class="eq-white">PUTIH</span>
        </div>
        <div class="note" id="add-note">Semua cahaya menyala → mata melihat putih.</div>
        '''
    )
    js.append(f'tl.fromTo("#card-add", {{opacity:0, y:36, scale:0.97}}, {{opacity:1, y:0, scale:1, duration:0.5}}, {cues["additive"] + 0.05:.2f});')
    js.append(f'tl.fromTo("#head-add", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {cues["additive"] + 0.05:.2f});')
    keluar("#card-add", cues["subtractive"] - 0.02)
    keluar("#head-add", cues["subtractive"] - 0.02)
    for sel, waktu in [("#add-r", 17.35), ("#add-g", 18.10), ("#add-b", 18.85)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, scale:0.55}}, '
            f'{{opacity:0.96, scale:1, duration:0.55, ease:"power2.out"}}, {waktu:.2f});'
        )
    js.append('tl.fromTo("#add-eq", {opacity:0, y:18}, {opacity:1, y:0, duration:0.45}, 19.5);')
    js.append('tl.fromTo("#add-note", {opacity:0}, {opacity:0.6, duration:0.4}, 20.6);')
    js.append('tl.to("#add-boost", {opacity:0.55, duration:0.8}, 21.3);')
    js.append('tl.to("#add-boost", {opacity:0.75, duration:1.0}, 22.3);')
    for sel, waktu in [("#lab-r", 17.40), ("#lab-g", 18.15), ("#lab-b", 18.90)]:
        js.append(f'tl.fromTo("{sel}", {{opacity:0}}, {{opacity:1, duration:0.3}}, {waktu:.2f});')

    # ---------------- SUBTRACTIVE ----------------
    sub_card = headline(
        "head-sub", cues["subtractive"] + 0.05, cues["why_rgb"] - 0.12,
        'TINTA <span class="hl">MENGURANGI.</span>', top=145, size=72,
    ) + card(
        "card-sub", cues["sub_card"] - 0.05, cues["why_rgb"] - 0.05, "paper", 320, 680,
        f'''
        <div class="kicker" style="opacity:.5">KERTAS · TINTA MENYERAP</div>
        <div class="title">Subtraktif: makin banyak<br>tinta, makin gelap.</div>
        <div class="mix-stage paper-stage">
          <div class="mix-circle sub-circle sub-cyan" id="sub-c"></div>
          <div class="mix-circle sub-circle sub-magenta" id="sub-m"></div>
          <div class="mix-circle sub-circle sub-yellow" id="sub-y"></div>
          <div class="boost sub-boost" id="sub-boost"></div>
          <div class="mix-label" id="lab-c" style="left:105px;top:96px;color:{CYAN}">C</div>
          <div class="mix-label" id="lab-m" style="right:105px;top:96px;color:{MAGENTA}">M</div>
          <div class="mix-label" id="lab-y" style="left:50%;bottom:0;transform:translateX(-50%);color:#b38f00">Y</div>
        </div>
        <div class="eq" id="sub-eq">
          <span style="color:{CYAN}">C</span> <span class="plus">+</span>
          <span style="color:{MAGENTA}">M</span> <span class="plus">+</span>
          <span style="color:#c9a400">Y</span> <span class="plus">≈</span>
          <span class="eq-black">HITAM KERUH</span>
        </div>
        <div class="note" id="sub-note">Putih = kertas kosong. Tinta mengurangi cahaya yang pantul.</div>
        '''
    )
    js.append(f'tl.fromTo("#card-sub", {{opacity:0, y:36, scale:0.97}}, {{opacity:1, y:0, scale:1, duration:0.5}}, {cues["sub_card"] - 0.05:.2f});')
    js.append(f'tl.fromTo("#head-sub", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {cues["subtractive"] + 0.05:.2f});')
    keluar("#card-sub", cues["why_rgb"] - 0.02)
    keluar("#head-sub", cues["why_rgb"] - 0.02)
    for sel, waktu in [("#sub-c", 25.70), ("#sub-m", 27.00), ("#sub-y", 28.30)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, scale:0.55}}, '
            f'{{opacity:0.94, scale:1, duration:0.55, ease:"power2.out"}}, {waktu:.2f});'
        )
    js.append('tl.fromTo("#sub-eq", {opacity:0, y:18}, {opacity:1, y:0, duration:0.45}, 29.5);')
    js.append('tl.fromTo("#sub-note", {opacity:0}, {opacity:0.6, duration:0.4}, 30.3);')
    js.append('tl.to("#sub-boost", {opacity:0.50, duration:0.9}, 31.2);')
    js.append('tl.to("#sub-boost", {opacity:0.70, duration:1.0}, 33.2);')
    for sel, waktu in [("#lab-c", 25.75), ("#lab-m", 27.05), ("#lab-y", 28.35)]:
        js.append(f'tl.fromTo("{sel}", {{opacity:0}}, {{opacity:1, duration:0.3}}, {waktu:.2f});')

    # ---------------- WHY NOT RGB / K ----------------
    why_card = headline(
        "head-why", cues["why_rgb"] + 0.05, cues["k"] - 0.10,
        'KENAPA BUKAN <span class="hl">RGB?</span>', top=145, size=68,
    ) + headline(
        "head-k", cues["k"] - 0.05, cues["subpixel"] - 0.12,
        'MAKANYA ADA <span class="hl">SI K.</span>', top=145, size=68,
    ) + card(
        "card-why", cues["why_rgb"] + 0.05, cues["subpixel"] - 0.05, "paper", 320, 600,
        f'''
        <div class="kicker" style="opacity:.5">DUA JENIS TINTA · DUA HASIL</div>
        <div class="why-grid">
          <div class="why-half" id="why-left">
            <div class="why-title" style="color:{HOT}">TINTA RGB</div>
            <div class="why-stage" id="why-left-stage">
              <div class="mix-circle rgb-r" id="rgb-r"></div>
              <div class="mix-circle rgb-g" id="rgb-g"></div>
              <div class="mix-circle rgb-b" id="rgb-b"></div>
            </div>
            <div class="why-result" style="color:{HOT}">LUMPUR GELAP</div>
            <div class="mud-swatch" id="mud-swatch"><span></span> HASIL CAMPURAN</div>
          </div>
          <div class="why-divider"></div>
          <div class="why-half" id="why-right">
            <div class="why-title">TINTA CMYK</div>
            <div class="why-stage" id="why-right-stage">
              <div class="mix-circle cmy-c" id="cmy-c"></div>
              <div class="mix-circle cmy-m" id="cmy-m"></div>
              <div class="mix-circle cmy-y" id="cmy-y"></div>
              <div class="k-badge" id="cmy-k">K</div>
            </div>
            <div class="why-result-wrap">
              <div class="why-result" id="why-result-cmy" style="color:#7a5a2e">HITAM KERUH</div>
              <div class="why-result" id="why-result-k" style="color:{GREEN}">HITAM PEKAT</div>
            </div>
          </div>
        </div>
        <div class="note" id="why-note">Tiga tinta gelap jadi lumpur.</div>
        <div class="why-legend" id="why-legend"><span class="k-dot">K</span> KEY PLATE · HITAM PEKAT + TEKS TAJAM</div>
        '''
    )
    js.append(f'tl.fromTo("#card-why", {{opacity:0, y:36, scale:0.97}}, {{opacity:1, y:0, scale:1, duration:0.5}}, {cues["why_rgb"] + 0.05:.2f});')
    js.append(f'tl.fromTo("#head-why", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {cues["why_rgb"] + 0.05:.2f});')
    keluar("#card-why", cues["subpixel"] - 0.02)
    keluar("#head-why", cues["k"] - 0.02)
    js.append(f'tl.fromTo("#head-k", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {cues["k"] - 0.02:.2f});')
    keluar("#head-k", cues["subpixel"] - 0.02)
    for sel, waktu in [("#rgb-r", 34.85), ("#rgb-g", 35.55), ("#rgb-b", 36.25)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, scale:0.55}}, '
            f'{{opacity:0.94, scale:1, duration:0.5, ease:"power2.out"}}, {waktu:.2f});'
        )
    js.append('tl.to("#why-left", {opacity:1, duration:0.3}, 34.7);')
    js.append('tl.to("#why-right", {opacity:0.38, duration:0.3}, 34.7);')
    js.append('tl.fromTo("#mud-swatch", {opacity:0, x:-10}, {opacity:1, x:0, duration:0.4}, 38.6);')
    js.append('tl.fromTo("#why-note", {opacity:0}, {opacity:0.6, duration:0.4}, 40.9);')
    for sel, waktu in [("#cmy-c", 34.95), ("#cmy-m", 35.65), ("#cmy-y", 36.35)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, scale:0.55}}, '
            f'{{opacity:0.94, scale:1, duration:0.5, ease:"power2.out"}}, {waktu:.2f});'
        )
    js.append(f'tl.to("#why-left", {{opacity:0.38, duration:0.35}}, {cues["k"]:.2f});')
    js.append(f'tl.to("#why-right", {{opacity:1, duration:0.35}}, {cues["k"]:.2f});')
    js.append(f'tl.fromTo("#why-legend", {{opacity:0, y:10}}, {{opacity:1, y:0, duration:0.4}}, 44.9);')
    js.append('tl.to("#why-result-cmy", {opacity:0, duration:0.25}, 44.55);')
    js.append('tl.fromTo("#why-result-k", {opacity:0}, {opacity:1, duration:0.3}, 44.70);')
    js.append('tl.to("#why-note", {opacity:0, duration:0.25}, 44.55);')
    js.append('tl.fromTo("#cmy-k", {opacity:0, scale:0.2, rotation:-18}, {opacity:1, scale:1, rotation:0, duration:0.45, ease:"back.out(2.2)"}, 44.65);')
    js.append('tl.to("#cmy-k", {scale:1.08, duration:0.18, yoyo:true, repeat:1}, 45.4);')

    # ---------------- SUBPIKSEL ----------------
    pixel_box = headline(
        "head-px", cues["subpixel"] + 0.05, cues["finale"] - 0.12,
        '1 PIKSEL = <span class="hl">3 SUBPIKSEL.</span>', top=145, size=64,
        color="#f6f1e7",
    ) + f'''
      <div id="pixel-box" class="clip pixel-box" data-start="{cues["subpixel"] - 0.05:.2f}"
           data-duration="{max(0.2, cues["finale"] - cues["subpixel"] + 0.02):.2f}" data-track-index="4">
        <div class="pixel-label">1 PIKSEL</div>
        <div class="pixel-x3">× 3 SUBPIKSEL</div>
        <div class="pixel-bars">
          <div id="px-r" style="background:{HOT}"></div>
          <div id="px-g" style="background:{GREEN}"></div>
          <div id="px-b" style="background:{BLUE}"></div>
        </div>
        <div class="pixel-bar-labels"><span style="color:#ff7a68">R</span><span style="color:#5fe69a">G</span><span style="color:#6f90ff">B</span></div>
      </div>
    '''
    counter_card = f'''
      <div id="counter" class="clip counter" data-start="48.85"
           data-duration="{max(0.2, cues["finale"] - 48.9):.2f}" data-track-index="4">
        <div class="kicker">HITUNGAN · BUKAN SPESIFIKASI PABRIK</div>
        <div class="formula">1920 × 1080 × 3</div>
        <div class="number" id="counter-number">0</div>
        <div class="note">SUBPIKSEL PADA LAYAR FULL HD</div>
      </div>
    '''
    js.append(f'tl.fromTo("#pixel-box", {{opacity:0, scale:0.92}}, {{opacity:1, scale:1, duration:0.45}}, {cues["subpixel"] - 0.02:.2f});')
    js.append(f'tl.fromTo("#head-px", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {cues["subpixel"] + 0.05:.2f});')
    keluar("#pixel-box", cues["finale"] - 0.02)
    keluar("#head-px", cues["finale"] - 0.02)
    for sel, waktu in [("#px-r", 46.55), ("#px-g", 47.05), ("#px-b", 47.55)]:
        js.append(
            f'tl.fromTo("{sel}", {{scaleY:0.1, opacity:0.3}}, '
            f'{{scaleY:1, opacity:1, duration:0.45, ease:"power2.out", transformOrigin:"bottom"}}, {waktu:.2f});'
        )
    js.append('tl.fromTo("#counter", {opacity:0, y:28}, {opacity:1, y:0, duration:0.45}, 48.9);')
    js.append('''
      const hitung = {v: 0};
      tl.to(hitung, {v: 6220800, duration: 1.9, ease: "power2.out", onUpdate: () => {
        document.getElementById("counter-number").textContent =
          Math.round(hitung.v).toLocaleString("id-ID");
      }}, 49.05);
    ''')
    keluar("#counter", cues["finale"] - 0.02)

    # ---------------- FINALE ----------------
    final_left_inner = f'''
      <div class="kicker">LAYAR</div>
      <div class="final-eq"><span style="color:{GREEN}">＋</span> CAHAYA</div>
      <div class="mini-chips">
        <span style="background:{HOT}">R</span>
        <span style="background:{GREEN}">G</span>
        <span style="background:{BLUE}">B</span>
      </div>
    '''
    final_right_inner = f'''
      <div class="kicker" style="opacity:.5">PRINTER</div>
      <div class="final-eq"><span style="color:{HOT}">−</span> CAHAYA</div>
      <div class="mini-chips">
        <span style="background:{CYAN}">C</span>
        <span style="background:{MAGENTA}">M</span>
        <span style="background:{YELLOW};color:{INK}">Y</span>
        <span style="background:{BLACK}">K</span>
      </div>
    '''
    final_html = (
        headline("head-final", cues["finale"] + 0.05, 57.9,
                 'DUA CARA,<br><span class="hl">SATU TUJUAN.</span>', top=142, size=76)
        + final_card("final-left", cues["finale"] + 0.15, cues["end"],
                     "dark", 60, final_left_inner)
        + final_card("final-right", cues["finale"] + 0.85, cues["end"],
                     "paper", 570, final_right_inner)
        + f'''
      <div id="final-line" class="clip final-line" data-start="{cues["loop"] + 0.05:.2f}"
           data-duration="{max(0.2, cues["end"] - cues["loop"] - 0.05):.2f}" data-track-index="5">
        SATU TRIK: MENIPU <span class="box">3 SEL</span> DI MATAMU.
      </div>
      <div id="source" class="clip source" data-start="57.5"
           data-duration="{max(0.2, cues["end"] - 57.5):.2f}" data-track-index="5">
        SUMBER: ROORDA &amp; WILLIAMS (1999) · KIPPHAN (2001)<br>
        6.220.800 = HITUNGAN 1920×1080×3
      </div>
    '''
    )
    js.append(f'tl.fromTo("#head-final", {{opacity:0, y:26}}, {{opacity:1, y:0, duration:0.5}}, {cues["finale"] + 0.05:.2f});')
    keluar("#head-final", 57.9)
    js.append(f'tl.fromTo("#final-left", {{opacity:0, y:34, scale:0.96}}, {{opacity:1, y:0, scale:1, duration:0.5}}, {cues["finale"] + 0.15:.2f});')
    js.append(f'tl.fromTo("#final-right", {{opacity:0, y:34, scale:0.96}}, {{opacity:1, y:0, scale:1, duration:0.5}}, {cues["finale"] + 0.85:.2f});')
    js.append(f'tl.fromTo("#final-line", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {cues["loop"] + 0.05:.2f});')
    js.append('tl.fromTo("#source", {opacity:0}, {opacity:0.65, duration:0.4}, 57.5);')

    # ---------------- LOOP FRAME ----------------
    loop_path = OVERLAY_DIR / "assets" / "loop-frame.png"
    loop_tag = ""
    if loop_path.exists():
        loop_tag = (
            f'<img id="loop-frame" class="clip loop-frame" src="assets/loop-frame.png" '
            f'data-start="59.75" data-duration="{max(0.2, total - 59.75):.2f}" '
            f'data-track-index="1" alt="">'
        )
        js.append(
            'tl.to("#loop-frame", {opacity:1, duration:0.01}, 59.75);'
        )
        js.append('tl.to("#tag7", {opacity:0, duration:0.15}, 59.6);')
        keluar("#final-line", 59.73, dur=0.25)
        keluar("#source", 59.73, dur=0.25)

    # ---------------- CAPTIONS ----------------
    caption_html = []
    for i, start, end, spans, ch in caps:
        caption_html.append(
            f'<div id="cap{i}" class="clip caption" data-start="{start:.2f}" '
            f'data-duration="{max(0.2, end - start):.2f}" data-track-index="8">{spans}</div>'
        )
        js.append(
            f'tl.fromTo("#cap{i}", {{opacity:0, y:26}}, '
            f'{{opacity:1, y:0, duration:0.22, ease:"power2.out"}}, {start:.2f});'
        )
        js.append(
            f'tl.to("#cap{i}", {{opacity:0, y:-14, duration:0.18}}, '
            f'{max(start + 0.25, end - 0.18):.2f});'
        )

    # karaoke per kata
    js.append('''
      document.querySelectorAll(".caption span").forEach(el => {
        const offset = parseFloat(el.dataset.t);
        const clip = el.closest(".clip");
        const mulai = parseFloat(clip.dataset.start);
        tl.to(el, {color: "''' + HL + '''", duration: 0.01}, mulai + offset);
      });
    ''')

    # ---------------- CSS ----------------
    css = f'''
      :root {{
        --ground: {GROUND};
        --ink: {INK};
        --hot: {HOT};
        --hot-ink: #a82018;
        --hl: {HL};
        --paper: {PAPER};
        --dark: {DARK};
        --muted: {MUTED};
        --font: Lato, "Liberation Sans", Arial, sans-serif;
        --mono: "DejaVu Sans Mono", "Liberation Mono", monospace;
      }}
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:{WIDTH}px; height:{HEIGHT}px; overflow:hidden; background:var(--ground); font-family:var(--font); }}
      #root {{ width:100%; height:100%; position:relative; overflow:hidden; }}
      .plate {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
      .dim-dark {{ position:absolute; inset:0; background:#08080a; opacity:0; pointer-events:none; }}
      .loop-frame {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; z-index:13; opacity:0; pointer-events:none; }}
      .progress {{ position:absolute; left:0; top:0; width:100%; height:5px; background:rgba(26,26,26,.10); z-index:40; }}
      #progress-fill {{ width:100%; height:100%; background:var(--hot); transform-origin:left center; transform:scaleX(0); }}
      .topbar {{ position:absolute; left:70px; right:70px; top:{topbar_top}px; display:flex; justify-content:space-between; z-index:35; }}
      .eyebrow {{ font-family:var(--mono); font-size:20px; letter-spacing:4px; color:var(--ink); opacity:.55; text-shadow:0 2px 12px rgba(243,239,230,.9); }}
      .eyebrow .dot {{ display:inline-block; width:10px; height:10px; border-radius:50%; background:var(--hot); margin-right:10px; vertical-align:1px; }}
      .tag {{ position:absolute; right:70px; top:{topbar_top}px; font-family:var(--mono); font-size:20px; letter-spacing:3px; color:var(--hot-ink); background:rgba(243,239,230,.85); padding:6px 12px; border-radius:8px; z-index:36; }}
      .headline {{ position:absolute; left:70px; width:940px; font-weight:900; line-height:.98; letter-spacing:-2px; color:var(--ink); z-index:12; }}
      .headline .hl {{ color:var(--hot-ink); }}
      .headline .box, .final-line .box {{ background:var(--hl); color:var(--ink); padding:0 12px; border-radius:12px; }}
      .card {{ position:absolute; left:60px; width:960px; border-radius:36px; padding:38px 46px; z-index:10; isolation:isolate; }}
      .card.dark {{ background:var(--dark); color:#f6f1e7; box-shadow:0 34px 90px rgba(0,0,0,.30); border:1px solid rgba(255,255,255,.14); }}
      .card.paper {{ background:var(--paper); color:var(--ink); box-shadow:0 34px 90px rgba(0,0,0,.16); border:1px solid rgba(26,26,26,.08); }}
      .kicker {{ font-family:var(--mono); font-size:20px; letter-spacing:3px; opacity:.62; margin-bottom:8px; }}
      .title {{ font-size:42px; font-weight:900; letter-spacing:-1px; line-height:1.02; }}
      .note {{ font-family:var(--mono); font-size:20px; letter-spacing:.5px; opacity:.68; line-height:1.4; }}
      .chips-row {{ position:absolute; left:70px; top:318px; width:940px; display:flex; justify-content:center; gap:18px; z-index:14; }}
      .chip-wrap {{ display:flex; border-radius:24px; background:rgba(26,26,26,.035); outline:2px dashed rgba(26,26,26,.12); outline-offset:-2px; }}
      .chip {{ min-width:150px; height:165px; border-radius:24px; display:flex; flex-direction:column; align-items:center; justify-content:center; box-shadow:0 16px 34px rgba(0,0,0,.16); }}
      .chip .big {{ font-size:54px; font-weight:900; line-height:1; }}
      .chip .sub {{ font-family:var(--mono); font-size:15px; letter-spacing:2px; margin-top:8px; opacity:.85; }}
      .chip.chip-lg {{ min-width:150px; height:165px; }}
      .stamp {{ position:absolute; left:50%; top:760px; transform:translateX(-50%) rotate(-7deg); background:var(--hl); color:var(--ink); font-size:56px; font-weight:900; letter-spacing:-1px; padding:16px 30px; border-radius:18px; z-index:16; box-shadow:0 14px 34px rgba(0,0,0,.2); }}
      .cone-stage {{ height:350px; margin-top:12px; }}
      .cone-path {{ fill:none; stroke-width:6; stroke-linecap:round; }}
      .cone-label text {{ font-family:var(--mono); font-size:30px; letter-spacing:.5px; }}
      .mix-stage {{ position:relative; width:760px; height:380px; margin:6px auto 0; isolation:isolate; }}
      .mix-circle {{ position:absolute; width:235px; height:235px; border-radius:50%; }}
      .add-circle {{ mix-blend-mode:screen; }}
      .add-red {{ left:165px; top:10px; background:radial-gradient(circle at 38% 34%, #ff7a68, {HOT} 70%); }}
      .add-green {{ left:360px; top:10px; background:radial-gradient(circle at 38% 34%, #5fe69a, {GREEN} 70%); }}
      .add-blue {{ left:263px; top:140px; background:radial-gradient(circle at 38% 34%, #6f90ff, {BLUE} 70%); }}
      .mix-label {{ position:absolute; font-family:var(--mono); font-size:30px; font-weight:700; z-index:3; background:rgba(243,239,230,.86); padding:2px 8px; border-radius:6px; }}
      .boost {{ position:absolute; width:180px; height:180px; border-radius:50%; pointer-events:none; }}
      .add-boost {{ left:290px; top:80px; background:radial-gradient(circle, rgba(255,255,255,.95), rgba(255,255,255,0) 70%); mix-blend-mode:screen; opacity:0; }}
      .sub-boost {{ left:290px; top:80px; background:radial-gradient(circle, rgba(0,0,0,.70), rgba(0,0,0,0) 70%); mix-blend-mode:multiply; opacity:0; }}
      .paper-stage .sub-circle {{ mix-blend-mode:multiply; opacity:0; }}
      .sub-cyan {{ left:165px; top:10px; background:{CYAN}; }}
      .sub-magenta {{ left:360px; top:10px; background:{MAGENTA}; }}
      .sub-yellow {{ left:263px; top:140px; background:{YELLOW}; }}
      .eq {{ text-align:center; font-size:40px; font-weight:900; letter-spacing:-.5px; margin-top:8px; }}
      .eq .plus {{ color:var(--muted); font-weight:400; }}
      .eq-white {{ background:#fff; color:var(--ink); padding:4px 14px; border-radius:10px; }}
      .eq-black {{ background:#241f1a; color:#f6f1e7; padding:4px 14px; border-radius:10px; }}
      .why-grid {{ display:flex; gap:20px; margin-top:8px; }}
      .why-half {{ width:420px; opacity:1; }}
      .why-divider {{ width:1px; background:rgba(26,26,26,.12); }}
      .why-title {{ font-family:var(--mono); font-size:24px; letter-spacing:3px; margin-bottom:6px; }}
      .why-stage {{ position:relative; height:270px; isolation:isolate; }}
      .why-stage .mix-circle {{ width:178px; height:178px; mix-blend-mode:multiply; }}
      .rgb-r {{ left:50px; top:16px; background:#f06a5e; }}
      .rgb-g {{ left:156px; top:16px; background:#4fae7f; }}
      .rgb-b {{ left:103px; top:92px; background:#5f7bd6; }}
      .cmy-c {{ left:50px; top:16px; background:#7fd8e6; }}
      .cmy-m {{ left:156px; top:16px; background:#f27ab5; }}
      .cmy-y {{ left:103px; top:92px; background:#ffe680; }}
      .k-badge {{ position:absolute; left:146px; top:84px; width:92px; height:92px; border-radius:50%; background:#050505; color:#fff; display:flex; align-items:center; justify-content:center; font-size:46px; font-weight:900; z-index:4; box-shadow:0 0 0 5px var(--paper); }}
      .why-result {{ font-size:24px; font-weight:900; letter-spacing:1px; }}
      .why-result-wrap {{ position:relative; height:30px; }}
      .why-result-wrap .why-result {{ position:absolute; left:0; top:0; }}
      #why-result-k {{ opacity:0; }}
      .mud-swatch {{ display:flex; align-items:center; gap:8px; margin-top:12px; font-family:var(--mono); font-size:16px; letter-spacing:1px; color:var(--muted); opacity:0; }}
      .mud-swatch span {{ width:32px; height:32px; border-radius:8px; background:#1c2327; }}
      .why-legend {{ position:absolute; left:46px; right:46px; bottom:28px; padding-top:14px; border-top:1px solid rgba(26,26,26,.12); font-family:var(--mono); font-size:18px; letter-spacing:1px; color:#5a554c; display:flex; align-items:center; gap:10px; }}
      .why-legend .k-dot {{ width:30px; height:30px; border-radius:8px; background:#050505; color:#fff; display:flex; align-items:center; justify-content:center; font-size:16px; font-weight:700; }}
      .pixel-box {{ position:absolute; left:280px; top:350px; width:520px; height:520px; border:4px dashed rgba(255,255,255,.85); border-radius:12px; background:rgba(8,8,10,.55); z-index:14; }}
      .pixel-label {{ position:absolute; left:0; top:-64px; font-family:var(--mono); font-size:24px; letter-spacing:2px; color:#fff; background:rgba(20,20,22,.82); padding:6px 14px; border-radius:8px; }}
      .pixel-x3 {{ position:absolute; right:0; top:-64px; font-family:var(--mono); font-size:20px; letter-spacing:1px; color:var(--ink); background:var(--hl); padding:6px 12px; border-radius:8px; }}
      .pixel-bars {{ position:absolute; left:50%; top:50%; transform:translate(-50%,-50%); display:flex; gap:5px; }}
      .pixel-bars div {{ width:112px; height:330px; border-radius:4px; transform-origin:bottom center; box-shadow:0 0 34px rgba(255,255,255,.12); }}
      .pixel-bar-labels {{ position:absolute; left:50%; bottom:44px; transform:translateX(-50%); width:346px; display:flex; justify-content:space-around; font-family:var(--mono); font-size:28px; font-weight:700; }}
      .pixel-bar-labels span {{ background:rgba(10,10,12,.72); padding:4px 10px; border-radius:6px; }}
      .counter {{ position:absolute; left:90px; top:965px; width:900px; height:300px; border-radius:32px; background:rgba(18,18,20,.94); color:#f6f1e7; padding:26px 38px; z-index:14; border:1px solid rgba(255,255,255,.08); box-shadow:0 30px 80px rgba(0,0,0,.3); }}
      .counter .formula {{ font-family:var(--mono); font-size:38px; color:var(--hl); letter-spacing:1px; margin-top:4px; }}
      .counter .number {{ font-family:var(--mono); font-size:82px; font-weight:700; letter-spacing:-2px; line-height:1.05; font-variant-numeric:tabular-nums; }}
      .counter .note {{ font-size:20px; opacity:.65; }}
      .final-eq {{ font-size:46px; font-weight:900; letter-spacing:-1px; margin:6px 0 14px; }}
      .final-card {{ padding:24px 28px; border-radius:28px; }}
      .final-card .kicker {{ font-size:17px; letter-spacing:2px; margin-bottom:4px; }}
      .final-card .final-eq {{ font-size:40px; margin:4px 0 12px; }}
      .mini-chips {{ display:flex; gap:10px; }}
      .mini-chips span {{ width:58px; height:58px; border-radius:12px; color:#fff; display:flex; align-items:center; justify-content:center; font-size:26px; font-weight:900; }}
      .final-line {{ position:absolute; left:60px; width:960px; top:1425px; text-align:center; font-size:42px; font-weight:900; letter-spacing:-1px; line-height:1.1; color:var(--ink); z-index:14; }}
      .source {{ position:absolute; left:60px; width:960px; top:1495px; text-align:center; font-family:var(--mono); font-size:20px; line-height:1.4; letter-spacing:.3px; color:var(--ink); z-index:14; }}
      .caption {{ position:absolute; left:80px; right:80px; bottom:{caption_bottom}px; background:rgba(18,18,20,.94); color:#fff; border-radius:30px; padding:26px 36px; font-size:50px; font-weight:700; line-height:1.26; text-align:center; z-index:30; box-shadow:0 20px 50px rgba(0,0,0,.22); }}
      .caption span {{ display:inline-block; margin:0 5px; }}
    '''

    html_out = f'''<!doctype html>
<html lang="id">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={WIDTH}, height={HEIGHT}" />
    <script src="assets/vendor/gsap.min.js"
            onerror="this.onerror=null;this.src='https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js'"></script>
    <style>{css}</style>
  </head>
  <body>
    <div id="root"
         data-composition-id="main"
         data-start="0"
         data-duration="{total:.2f}"
         data-width="{WIDTH}"
         data-height="{HEIGHT}">
      <video class="plate clip" id="plate" src="assets/plate.mp4"
             data-start="0" data-duration="{total:.2f}"
             data-track-index="0" muted playsinline></video>
      {loop_tag}
      {dim_html}
      {dasar}
      {tag_html}
      {hook_html}
      {printer_html}
      {eye_card}
      {add_card}
      {sub_card}
      {why_card}
      {pixel_box}
      {counter_card}
      {final_html}
      {"".join(caption_html)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {" ".join(js)}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
'''
    return html_out, cues, chunks, caps


def laporkan_safe_area(caption_bottom: int, topbar_top: int) -> None:
    """Cetak posisi terpakai dan verdict safe-zone sederhana (bukan gate)."""
    bawah_pct = caption_bottom / HEIGHT * 100
    atas_pct = topbar_top / HEIGHT * 100
    batas_atas = HEIGHT * 0.10
    batas_bawah = HEIGHT * 0.20

    print(f"→ Caption bottom: {caption_bottom}px ({bawah_pct:.1f}% dari tinggi frame)")
    print(f"→ Topbar/tag top: {topbar_top}px ({atas_pct:.1f}% dari atas frame)")
    print("   Perkiraan safe zone TikTok/Reels: 10% atas "
          f"({batas_atas:.0f}px) + 20% bawah ({batas_bawah:.0f}px).")

    if caption_bottom < 180:
        print(f"   PERINGATAN: caption {caption_bottom}px < 180px — tepi bawah "
              f"caption sangat dekat tepi frame ({bawah_pct:.1f}% dari bawah).")
    if topbar_top < 100:
        print(f"   PERINGATAN: topbar {topbar_top}px < 100px — label masuk "
              f"area UI atas ({atas_pct:.1f}% dari atas).")

    if caption_bottom >= batas_bawah:
        print("   Verdict caption: di luar area UI bawah 20%.")
    else:
        print("   Verdict caption: tepi bawah masih di area UI bawah; "
              f"butuh ≥{batas_bawah:.0f}px untuk keluar dari 20%.")
    if topbar_top >= batas_atas:
        print("   Verdict topbar: di luar area UI atas 10%.")
    else:
        print("   Verdict topbar: masih di area UI atas 10%; "
              f"butuh ≥{batas_atas:.0f}px untuk keluar.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--production", metavar="DIR",
        help="Folder produksi (default: MGP_PRODUCTION atau folder aktif)",
    )
    parser.add_argument("--chunk", type=int, default=None,
                        help="kata maksimum per blok caption "
                             f"(default: job.env CAPTION_MAX_WORDS = "
                             f"{KONFIG['CAPTION_MAX_WORDS']})")
    parser.add_argument("--karaoke", action="store_true", default=True,
                        help="mode kata-per-kata (default aktif)")
    parser.add_argument("--per-kalimat", action="store_true",
                        help="dipertahankan untuk kompatibilitas")
    parser.add_argument("--caption-bottom", type=int, default=None, metavar="PX",
                        help="jarak tepi bawah caption dari bawah frame "
                             "(default: job.env CAPTION_BOTTOM = "
                             f"{KONFIG['CAPTION_BOTTOM']})")
    parser.add_argument("--topbar-top", type=int, default=None, metavar="PX",
                        help="jarak tepi atas topbar/tag dari atas frame "
                             "(default: job.env TOPBAR_TOP = "
                             f"{KONFIG['TOPBAR_TOP']})")
    args = parser.parse_args()

    caption_bottom = (args.caption_bottom if args.caption_bottom is not None
                      else KONFIG["CAPTION_BOTTOM"])
    topbar_top = (args.topbar_top if args.topbar_top is not None
                  else KONFIG["TOPBAR_TOP"])
    max_kata = (args.chunk if args.chunk is not None
                else KONFIG["CAPTION_MAX_WORDS"])
    max_char = KONFIG["CAPTION_MAX_CHARS"]
    if caption_bottom < 0 or topbar_top < 0:
        sys.exit("ERROR: posisi overlay tidak boleh negatif.")
    if max_kata < 1 or max_char < 1:
        sys.exit("ERROR: batas caption harus lebih dari 0.")

    if not WORDS_JSON.exists():
        sys.exit(f"ERROR: {WORDS_JSON} tidak ada. Jalankan tahap 2 dulu.")
    if not NASKAH.exists():
        sys.exit(f"ERROR: {NASKAH} tidak ada.")

    kata, naskah = muat(NASKAH, WORDS_JSON)
    if not kata:
        sys.exit("ERROR: naskah kosong.")

    plate = OVERLAY_DIR / "assets" / "plate.mp4"
    # Jangan percaya plate lama yang lebih pendek dari narasi: bisa jadi
    # sisa render film sebelumnya. Pakai yang paling panjang dengan DUR
    # dari jobcfg (OFFSET + words.dur + TAIL).
    total = max(durasi_plate(plate) or 0.0, KONFIG["DUR"])

    html_out, cues, chunks, caps = build_html(
        kata, naskah, total,
        caption_bottom=caption_bottom, topbar_top=topbar_top,
        max_kata=max_kata, max_char=max_char,
    )

    OVERLAY_DIR.mkdir(parents=True, exist_ok=True)
    (OVERLAY_DIR / "index.html").write_text(html_out, encoding="utf-8")

    print(f"→ job.env: FPS {KONFIG['FPS']}, DUR {KONFIG['DUR']:.2f}s "
          f"({KONFIG['FRAMES']} frame)")
    print(f"→ Caption: maks {max_kata} kata / {max_char} karakter")
    print(f"→ {len(kata)} kata → {len(caps)} blok caption")
    print(f"→ Durasi: {total:.2f} detik")
    laporkan_safe_area(caption_bottom, topbar_top)
    for nama, waktu in cues.items():
        print(f"   {nama:14s} {waktu:6.2f}s")
    print(f"→ Output: {OVERLAY_DIR / 'index.html'}")
    print("")
    print("Langkah berikutnya:")
    print("  cd 05-overlay && npx hyperframes lint .")
    print("  cd 05-overlay && npx hyperframes render -o ../06-output/film-silent.mp4")


if __name__ == "__main__":
    main()
