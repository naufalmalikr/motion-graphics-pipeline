#!/usr/bin/env python3
"""build.py — konten overlay film RGB (produksi kenapa-layar-rgb-printer-cmy).

Film: "Kenapa layar monitor pakai RGB sedangkan printer pakai CMY?"

File ini hanya berisi konten: cue narasi, label/topbar, teks, kartu, dan
animasi. Mesin caption/timeline/CSS dasar ada di `scripts/overlay_engine.py`
dan primitif kartu/chip/hitungan ada di `scripts/overlay_kit.py`, jadi
produksi lain tidak perlu menyalin kode itu.

Cara pakai (dari akar repo atau folder produksi):

    python production/kenapa-layar-rgb-printer-cmy/05-overlay/build.py \
        --production production/kenapa-layar-rgb-printer-cmy
"""

import math
import sys
from pathlib import Path


def _cari_repo(mulai: Path) -> Path:
    """Naik sampai menemukan scripts/overlay_engine.py (root repo)."""
    for p in [mulai, *mulai.parents]:
        if (p / "scripts" / "overlay_engine.py").is_file():
            return p
    raise SystemExit(
        "ERROR: scripts/overlay_engine.py tidak ditemukan. "
        "Jalankan file ini dari dalam repo motion-graphics-pipeline."
    )


REPO_ROOT = _cari_repo(Path(__file__).resolve().parent)
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import cues as cue_mod  # noqa: E402
import overlay_engine as oe  # noqa: E402
import overlay_kit as ok  # noqa: E402

# Palet konten — samakan dengan material Blender.
INK = oe.INK
HOT = oe.HOT
GREEN = oe.GREEN
BLUE = oe.BLUE
CYAN = "#00b8d4"
MAGENTA = "#e6007e"
YELLOW = "#ffd400"
BLACK = "#1b1b1b"


# ------------------------------------------------------------
# SVG kurva kerucut (khusus kartu retina)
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
# CSS tambahan khusus film ini (dasar ada di overlay_engine.css_dasar)
# ------------------------------------------------------------
CSS_KONTEN = f'''      .cone-stage {{ height:350px; margin-top:12px; }}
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
'''


# ------------------------------------------------------------
# Cue narasi
# ------------------------------------------------------------
class _CueKonten:
    """Adaptor tipis untuk mode legacy.

    Produksi normal memakai ``Cues`` dengan ``allow_fallback=False``: anchor
    yang hilang langsung gagal. Produksi lama tanpa ``script.json`` boleh
    memakai fallback; nilainya ``None`` dan adaptor ini memetakannya ke 0.0
    supaya overlay lama tetap bisa dibangun.
    """

    def __init__(self, cues, legacy=False):
        self._cues = cues
        self.legacy = bool(legacy)

    @staticmethod
    def _n(nilai):
        return 0.0 if nilai is None else nilai

    def T(self, *args, **kwargs):
        return self._n(self._cues.T(*args, **kwargs))

    def sentence(self, *args, **kwargs):
        return self._n(self._cues.sentence(*args, **kwargs))

    def phrase(self, *args, **kwargs):
        return self._n(self._cues.phrase(*args, **kwargs))

    @property
    def dur(self):
        return self._cues.dur

    @property
    def produksi(self):
        return self._cues.produksi


def _buat_cues(konteks):
    """Muat cue dari words.json, plus script.json kalau ada.

    ``words.json`` schema baru sudah membawa metadata ``sentences``; kalau
    ``script.json`` ada, isinya yang dipakai. Jalur normal selalu
    ``allow_fallback=False``: ``words.json`` rusak atau anchor hilang harus
    terlihat sebagai kegagalan, bukan mode legacy diam-diam.
    ``--allow-fallback`` eksplisit adalah satu-satunya jalur legacy: anchor
    yang hilang menjadi 0.0 dengan peringatan.
    """
    words_path = konteks.produksi / "04-audio" / "words.json"
    script_path = konteks.produksi / "04-audio" / "script.json"
    paksa_fallback = bool(getattr(konteks, "allow_fallback", False))

    try:
        return _CueKonten(cue_mod.Cues(
            words_path=words_path,
            script_path=script_path if script_path.exists() else None,
            # Normal (tanpa --allow-fallback): gagal keras. Flag eksplisit
            # tetap mengaktifkan fallback anchor legacy.
            allow_fallback=paksa_fallback,
        ))
    except ValueError:
        if not paksa_fallback:
            # Jangan menutupi words.json rusak/schema tak dikenal dengan
            # adaptor legacy. Gagal keras supaya pemanggil memperbaiki data.
            raise
        print("⚠️  Cue: --allow-fallback eksplisit; pakai adaptor legacy "
              "(anchor hilang → 0.0, dengan peringatan).", file=sys.stderr)
        return _CueKonten(cue_mod.Cues(
            words_path=words_path,
            script={"sentences": [{"sid": "S01", "text": konteks.naskah}]},
            allow_fallback=True,
        ), legacy=True)


# ------------------------------------------------------------
# Konten film
# ------------------------------------------------------------
def bangun(konteks: "oe.Konteks") -> "oe.Hasil":
    kata = konteks.kata
    total = konteks.total
    C = _buat_cues(konteks)

    cues = {
        "hook": C.sentence("S01"),
        "printer": C.sentence("S03"),
        "eye": C.sentence("S05"),
        "additive": C.sentence("S07"),
        "subtractive": C.sentence("S09"),
        "sub_card": C.sentence("S10"),
        "why_rgb": C.sentence("S13"),
        "k": C.sentence("S15"),
        "subpixel": C.sentence("S17"),
        "finale": C.sentence("S19"),
        "loop": C.sentence("S20"),
        "end": total,
    }

    chunks = oe.buat_chunks(kata, max_kata=konteks.max_kata,
                            max_char=konteks.max_char)
    caps = oe.caption_clips(chunks, total)
    # Empat detik terakhir sudah punya hero line besar; caption karaoke
    # yang mengulang kalimat yang sama justru bersaing dengan punchline.
    # Di mode legacy cue "loop" tidak diketahui (None → 0.0), jadi jangan
    # membuang caption berdasarkan anchor yang tidak ada.
    if not C.legacy:
        caps = [c for c in caps if c[1] < cues["loop"] - 0.05]

    tl = oe.Timeline()
    keluar = tl.keluar
    js = tl.baris

    # ---------------- top bar & progress ----------------
    dasar = ok.progress_bar(total, tl, "BEDAH WARNA")

    # ---------------- tag chapter ----------------
    # Daftar tag tidak lagi hardcoded di sini: teks, urutan, dan waktunya
    # dibaca dari 01-riset/labels.json lewat engine. Anchor tetap cue kata/
    # kalimat, jadi label ikut bergeser kalau naskah di-align ulang.
    labels = oe.label_clips(None, C, total, id_prefix="tag",
                            fallback=C.legacy)
    tag_html = labels.html
    for klip in labels.clips:
        js.append(f'tl.fromTo("#{klip.id}", {{opacity:0}}, {{opacity:1, duration:0.25}}, {klip.start:.2f});')
        js.append(f'tl.to("#{klip.id}", {{opacity:0, duration:0.2}}, {max(0.0, klip.end - 0.22):.2f});')

    # ---------------- dim overlay ----------------
    dim_html = oe.lapisan_gelap(total)
    for waktu, opasitas in [
        (0.0, 0.0), (cues["eye"], 0.52), (cues["subtractive"], 0.0),
        (cues["sub_card"], 0.10), (cues["why_rgb"], 0.08),
        (cues["subpixel"], 0.45), (cues["finale"], 0.0),
    ]:
        js.append(
            f'tl.to("#dim-dark", {{opacity:{opasitas}, duration:0.45}}, {waktu:.2f});'
        )

    # ---------------- HOOK: monitor + RGB chips ----------------
    hook_in = C.T("S01", "layar", end=True)
    hook_chips = hook_in + 0.22
    hook_chip_row = ok.chip_row(
        "hook-chips", hook_chips,
        max(0.2, cues["printer"] - 0.1 - hook_chips),
        [
            {"id": "hook-r", "letter": "R", "name": "MERAH",
             "color": HOT, "besar": True},
            {"id": "hook-g", "letter": "G", "name": "HIJAU",
             "color": GREEN, "besar": True},
            {"id": "hook-b", "letter": "B", "name": "BIRU",
             "color": BLUE, "besar": True},
        ],
    )
    hook_html = f'''
      {oe.headline("head-hook", hook_in, cues["printer"] - 0.15,
                   'TITIKNYA<br><span class="hl">CUMA TIGA.</span>', top=135, size=78)}
      {hook_chip_row}
    '''
    js.append(f'tl.fromTo("#head-hook", {{opacity:0, y:26}}, {{opacity:1, y:0, duration:0.5, ease:"power2.out"}}, {hook_in:.2f});')
    keluar("#head-hook", cues["printer"] - 0.05)
    for sel, waktu in [
        ("#hook-r", C.T("S02", "merah")),
        ("#hook-g", C.T("S02", "hijau")),
        ("#hook-b", C.T("S02", "biru")),
    ]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, y:26, scale:0.88}}, '
            f'{{opacity:1, y:0, scale:1, duration:0.38, ease:"back.out(1.7)"}}, {waktu:.2f});'
        )
    keluar("#hook-chips", cues["printer"] - 0.05, dur=0.25)

    # ---------------- PRINTER: CMYK chips ----------------
    prn_chip_row = ok.chip_row(
        "prn-chips", cues["printer"] + 0.1,
        max(0.2, cues["eye"] - cues["printer"] - 0.2),
        [
            {"id": "prn-c", "letter": "C", "name": "CYAN",
             "color": CYAN, "besar": True},
            {"id": "prn-m", "letter": "M", "name": "MAGENTA",
             "color": MAGENTA, "besar": True},
            {"id": "prn-y", "letter": "Y", "name": "YELLOW",
             "color": YELLOW, "ink": INK, "besar": True},
            {"id": "prn-k", "letter": "K", "name": "HITAM",
             "color": BLACK, "besar": True},
        ],
    )
    printer_html = f'''
      {oe.headline("head-printer", cues["printer"] + 0.05, cues["eye"] - 0.12,
                   'SEKARANG,<br><span class="hl">BUKA PRINTER.</span>', top=135, size=76)}
      {prn_chip_row}
      <div id="stamp" class="clip stamp" data-start="{C.sentence("S04") - 0.05:.2f}" data-duration="1.25" data-track-index="5">KOK BEDA?</div>
    '''
    js.append(f'tl.fromTo("#head-printer", {{opacity:0, y:26}}, {{opacity:1, y:0, duration:0.5}}, {cues["printer"] + 0.05:.2f});')
    keluar("#head-printer", cues["eye"] - 0.02)
    for sel, waktu in [
        ("#prn-c", C.T("S03", "cyan")),
        ("#prn-m", C.T("S03", "magenta")),
        ("#prn-y", C.T("S03", "kuning")),
        ("#prn-k", C.T("S03", "hitam")),
    ]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, y:26, scale:0.88}}, '
            f'{{opacity:1, y:0, scale:1, duration:0.38, ease:"back.out(1.7)"}}, {waktu:.2f});'
        )
    js.append(f'tl.fromTo("#stamp", {{opacity:0, scale:1.35, rotation:-7}}, {{opacity:1, scale:1, rotation:-7, duration:0.35, ease:"back.out(2)"}}, {C.sentence("S04") - 0.02:.2f});')
    keluar("#prn-chips", cues["eye"] - 0.02, dur=0.25)
    keluar("#stamp", cues["eye"] - 0.02, dur=0.2)

    # ---------------- EYE / CONES ----------------
    eye_in = C.T("S05", "cahaya", end=True)
    cone_s = C.T("S06", "Mata")
    cone_m = C.T("S06", "tiga")
    cone_l = C.T("S06", "sel")
    eye_paths = [
        ("cone-s", bell_path(420, 18, 220), CYAN),
        ("cone-m", bell_path(534, 32, 250), GREEN),
        ("cone-l", bell_path(564, 40, 260), HOT),
    ]
    eye_svg = "".join(
        f'<path id="{pid}" class="cone-path" d="{d}" stroke="{c}" />'
        for pid, d, c in eye_paths
    )
    eye_card = oe.headline(
        "head-eye", eye_in, cues["additive"] - 0.12,
        'TIGA <span class="hl">RESEPTOR.</span>', top=145, size=72,
        color="#f6f1e7",
    ) + ok.text_card(
        "card-eye", eye_in, cues["additive"] - 0.05, "dark", 320, 640,
        kicker="RETINA · TIGA JENIS SEL",
        title="Mata cuma butuh<br>tiga sinyal.",
        body=f'''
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
    js.append(f'tl.fromTo("#card-eye", {{opacity:0, y:36, scale:0.97}}, {{opacity:1, y:0, scale:1, duration:0.5}}, {eye_in:.2f});')
    js.append(f'tl.fromTo("#head-eye", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {eye_in:.2f});')
    keluar("#card-eye", cues["additive"] - 0.02)
    keluar("#head-eye", cues["additive"] - 0.02)
    for pid, waktu in [
        ("cone-s", cone_s),
        ("cone-m", cone_m),
        ("cone-l", cone_l),
    ]:
        js.append(f'''
        (() => {{
          const p = document.getElementById("{pid}");
          const len = p.getTotalLength();
          p.style.strokeDasharray = len;
          p.style.strokeDashoffset = len;
          tl.to(p, {{strokeDashoffset:0, duration:0.9, ease:"power2.inOut"}}, {waktu:.2f});
        }})();''')
    for lid, waktu in [
        ("lab-s", cone_s + 0.35),
        ("lab-m", cone_m + 0.35),
        ("lab-l", cone_l + 0.35),
    ]:
        js.append(f'tl.fromTo("#{lid}", {{opacity:0}}, {{opacity:1, duration:0.35}}, {waktu:.2f});')

    # ---------------- ADDITIVE ----------------
    add_card = oe.headline(
        "head-add", cues["additive"] + 0.05, cues["subtractive"] - 0.12,
        'CAHAYA <span class="hl">DITAMBAH.</span>', top=145, size=72,
        color="#f6f1e7",
    ) + ok.text_card(
        "card-add", cues["additive"] + 0.05, cues["subtractive"] - 0.05, "dark", 320, 680,
        kicker="LAYAR · CAHAYA DITAMBAH",
        title="Aditif: makin banyak<br>cahaya, makin terang.",
        body=f'''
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
    add_r = C.T("S07", "merah")
    add_g = C.T("S07", "hijau")
    add_b = C.T("S07", "biru")
    for sel, waktu in [("#add-r", add_r), ("#add-g", add_g), ("#add-b", add_b)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, scale:0.55}}, '
            f'{{opacity:0.96, scale:1, duration:0.55, ease:"power2.out"}}, {waktu:.2f});'
        )
    js.append(f'tl.fromTo("#add-eq", {{opacity:0, y:18}}, {{opacity:1, y:0, duration:0.45}}, {C.T("S07", "putih"):.2f});')
    js.append(f'tl.fromTo("#add-note", {{opacity:0}}, {{opacity:0.6, duration:0.4}}, {C.T("S08", "aditif"):.2f});')
    js.append(f'tl.to("#add-boost", {{opacity:0.55, duration:0.8}}, {C.T("S08", "makin"):.2f});')
    js.append(f'tl.to("#add-boost", {{opacity:0.75, duration:1.0}}, {C.T("S08", "cahaya"):.2f});')
    for sel, waktu in [
        ("#lab-r", add_r + 0.05),
        ("#lab-g", add_g + 0.05),
        ("#lab-b", add_b + 0.05),
    ]:
        js.append(f'tl.fromTo("{sel}", {{opacity:0}}, {{opacity:1, duration:0.3}}, {waktu:.2f});')

    # ---------------- SUBTRACTIVE ----------------
    sub_card = oe.headline(
        "head-sub", cues["subtractive"] + 0.05, cues["why_rgb"] - 0.12,
        'TINTA <span class="hl">MENGURANGI.</span>', top=145, size=72,
    ) + ok.text_card(
        "card-sub", cues["sub_card"] - 0.05, cues["why_rgb"] - 0.05, "paper", 320, 680,
        kicker="KERTAS · TINTA MENYERAP",
        kicker_style="opacity:.5",
        title="Subtraktif: makin banyak<br>tinta, makin gelap.",
        body=f'''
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
    sub_c = C.T("S10", "cyan")
    sub_m = C.T("S10", "magenta")
    sub_y = C.T("S10", "kuning")
    for sel, waktu in [("#sub-c", sub_c), ("#sub-m", sub_m), ("#sub-y", sub_y)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, scale:0.55}}, '
            f'{{opacity:0.94, scale:1, duration:0.55, ease:"power2.out"}}, {waktu:.2f});'
        )
    js.append(f'tl.fromTo("#sub-eq", {{opacity:0, y:18}}, {{opacity:1, y:0, duration:0.45}}, {C.T("S10", "biru"):.2f});')
    js.append(f'tl.fromTo("#sub-note", {{opacity:0}}, {{opacity:0.6, duration:0.4}}, {C.T("S11", "kertas"):.2f});')
    js.append(f'tl.to("#sub-boost", {{opacity:0.50, duration:0.9}}, {C.T("S11", "kosong"):.2f});')
    js.append(f'tl.to("#sub-boost", {{opacity:0.70, duration:1.0}}, {C.T("S12", "gelap"):.2f});')
    for sel, waktu in [
        ("#lab-c", sub_c + 0.05),
        ("#lab-m", sub_m + 0.05),
        ("#lab-y", sub_y + 0.05),
    ]:
        js.append(f'tl.fromTo("{sel}", {{opacity:0}}, {{opacity:1, duration:0.3}}, {waktu:.2f});')

    # ---------------- WHY NOT RGB / K ----------------
    why_card = oe.headline(
        "head-why", cues["why_rgb"] + 0.05, cues["k"] - 0.10,
        'KENAPA BUKAN <span class="hl">RGB?</span>', top=145, size=68,
    ) + oe.headline(
        "head-k", cues["k"] - 0.05, cues["subpixel"] - 0.12,
        'MAKANYA ADA <span class="hl">SI K.</span>', top=145, size=68,
    ) + ok.text_card(
        "card-why", cues["why_rgb"] + 0.05, cues["subpixel"] - 0.05, "paper", 320, 600,
        kicker="DUA JENIS TINTA · DUA HASIL",
        kicker_style="opacity:.5",
        body=f'''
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
    rgb_r = C.T("S13", "merah")
    rgb_g = C.T("S13", "hijau")
    rgb_b = C.T("S13", "biru")
    for sel, waktu in [("#rgb-r", rgb_r), ("#rgb-g", rgb_g), ("#rgb-b", rgb_b)]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, scale:0.55}}, '
            f'{{opacity:0.94, scale:1, duration:0.5, ease:"power2.out"}}, {waktu:.2f});'
        )
    why_switch = cues["why_rgb"] + 0.1
    js.append(f'tl.to("#why-left", {{opacity:1, duration:0.3}}, {why_switch:.2f});')
    js.append(f'tl.to("#why-right", {{opacity:0.38, duration:0.3}}, {why_switch:.2f});')
    js.append(f'tl.fromTo("#mud-swatch", {{opacity:0, x:-10}}, {{opacity:1, x:0, duration:0.4}}, {C.T("S14", "lumpur"):.2f});')
    js.append(f'tl.fromTo("#why-note", {{opacity:0}}, {{opacity:0.6, duration:0.4}}, {C.T("S15", "Tiga") + 0.1:.2f});')
    for sel, waktu in [
        ("#cmy-c", rgb_r + 0.1),
        ("#cmy-m", rgb_g + 0.1),
        ("#cmy-y", rgb_b + 0.1),
    ]:
        js.append(
            f'tl.fromTo("{sel}", {{opacity:0, scale:0.55}}, '
            f'{{opacity:0.94, scale:1, duration:0.5, ease:"power2.out"}}, {waktu:.2f});'
        )
    js.append(f'tl.to("#why-left", {{opacity:0.38, duration:0.35}}, {cues["k"]:.2f});')
    js.append(f'tl.to("#why-right", {{opacity:1, duration:0.35}}, {cues["k"]:.2f});')
    s16_hitam = C.T("S16", "hitam")
    js.append(f'tl.fromTo("#why-legend", {{opacity:0, y:10}}, {{opacity:1, y:0, duration:0.4}}, {s16_hitam + 0.3:.2f});')
    js.append(f'tl.to("#why-result-cmy", {{opacity:0, duration:0.25}}, {s16_hitam - 0.05:.2f});')
    js.append(f'tl.fromTo("#why-result-k", {{opacity:0}}, {{opacity:1, duration:0.3}}, {s16_hitam + 0.1:.2f});')
    js.append(f'tl.to("#why-note", {{opacity:0, duration:0.25}}, {s16_hitam - 0.05:.2f});')
    js.append(f'tl.fromTo("#cmy-k", {{opacity:0, scale:0.2, rotation:-18}}, {{opacity:1, scale:1, rotation:0, duration:0.45, ease:"back.out(2.2)"}}, {s16_hitam + 0.05:.2f});')
    js.append(f'tl.to("#cmy-k", {{scale:1.08, duration:0.18, yoyo:true, repeat:1}}, {C.T("S16", "si"):.2f});')

    # ---------------- SUBPIKSEL ----------------
    pixel_box = oe.headline(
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
    counter_in = C.T("S18", "Full") - 0.17
    counter_card = f'''
      {ok.stat_counter(
          "counter", counter_in, max(0.2, cues["finale"] - counter_in),
          kicker="HITUNGAN · BUKAN SPESIFIKASI PABRIK",
          formula="1920 × 1080 × 3",
          note="SUBPIKSEL PADA LAYAR FULL HD",
          id_angka="counter-number",
      )}
    '''
    js.append(f'tl.fromTo("#pixel-box", {{opacity:0, scale:0.92}}, {{opacity:1, scale:1, duration:0.45}}, {cues["subpixel"] - 0.02:.2f});')
    js.append(f'tl.fromTo("#head-px", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {cues["subpixel"] + 0.05:.2f});')
    keluar("#pixel-box", cues["finale"] - 0.02)
    keluar("#head-px", cues["finale"] - 0.02)
    for sel, waktu in [
        ("#px-r", C.T("S17", "Satu")),
        ("#px-g", C.T("S17", "berisi")),
        ("#px-b", C.T("S17", "tiga")),
    ]:
        js.append(
            f'tl.fromTo("{sel}", {{scaleY:0.1, opacity:0.3}}, '
            f'{{scaleY:1, opacity:1, duration:0.45, ease:"power2.out", transformOrigin:"bottom"}}, {waktu:.2f});'
        )
    js.append(f'tl.fromTo("#counter", {{opacity:0, y:28}}, {{opacity:1, y:0, duration:0.45}}, {counter_in:.2f});')
    hitung_mulai = C.T("S18", "enam")
    hitung_dur = max(0.6, C.T("S18", "cahaya") - hitung_mulai + 0.3)
    js.append(ok.stat_counter_js(
        "counter-number", 6220800, hitung_mulai, hitung_dur))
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
    head_final_end = C.T("S20", "menipu")
    source_in = C.T("S20", "trik") + 0.2
    final_html = (
        oe.headline("head-final", cues["finale"] + 0.05, head_final_end,
                    'DUA CARA,<br><span class="hl">SATU TUJUAN.</span>', top=142, size=76)
        + oe.final_card("final-left", cues["finale"] + 0.15, cues["end"],
                        "dark", 60, final_left_inner)
        + oe.final_card("final-right", cues["finale"] + 0.85, cues["end"],
                        "paper", 570, final_right_inner)
        + f'''
      <div id="final-line" class="clip final-line" data-start="{cues["loop"] + 0.05:.2f}"
           data-duration="{max(0.2, cues["end"] - cues["loop"] - 0.05):.2f}" data-track-index="5">
        SATU TRIK: MENIPU <span class="box">3 SEL</span> DI MATAMU.
      </div>
      <div id="source" class="clip source" data-start="{source_in:.2f}"
           data-duration="{max(0.2, cues["end"] - source_in):.2f}" data-track-index="5">
        SUMBER: ROORDA &amp; WILLIAMS (1999) · KIPPHAN (2001)<br>
        6.220.800 = HITUNGAN 1920×1080×3
      </div>
    '''
    )
    js.append(f'tl.fromTo("#head-final", {{opacity:0, y:26}}, {{opacity:1, y:0, duration:0.5}}, {cues["finale"] + 0.05:.2f});')
    keluar("#head-final", head_final_end)
    js.append(f'tl.fromTo("#final-left", {{opacity:0, y:34, scale:0.96}}, {{opacity:1, y:0, scale:1, duration:0.5}}, {cues["finale"] + 0.15:.2f});')
    js.append(f'tl.fromTo("#final-right", {{opacity:0, y:34, scale:0.96}}, {{opacity:1, y:0, scale:1, duration:0.5}}, {cues["finale"] + 0.85:.2f});')
    js.append(f'tl.fromTo("#final-line", {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.45}}, {cues["loop"] + 0.05:.2f});')
    js.append(f'tl.fromTo("#source", {{opacity:0}}, {{opacity:0.65, duration:0.4}}, {source_in:.2f});')

    # ---------------- LOOP FRAME ----------------
    loop_tag = oe.loop_frame(konteks.overlay_dir, total, tl,
                             mulai=total - 0.65)
    if loop_tag:
        js.append(f'tl.to("#{labels.clips[-1].id}", {{opacity:0, duration:0.15}}, {total - 0.80:.2f});')
        keluar("#final-line", total - 0.67, dur=0.25)
        keluar("#source", total - 0.67, dur=0.25)

    # ---------------- CAPTIONS ----------------
    caption_html = oe.caption_html(caps, tl)

    isi = [
        loop_tag,
        dim_html,
        dasar,
        tag_html,
        hook_html,
        printer_html,
        eye_card,
        add_card,
        sub_card,
        why_card,
        pixel_box,
        counter_card,
        final_html,
        caption_html,
    ]
    css = oe.css_dasar(konteks.caption_bottom, konteks.topbar_top, CSS_KONTEN)
    html_out = oe.dokumen_html(total, css, isi, js)
    return oe.Hasil(html_out, cues, chunks, caps)


def main(argv=None):
    return oe.jalankan(bangun, argv=argv, deskripsi=__doc__)


if __name__ == "__main__":
    main()
