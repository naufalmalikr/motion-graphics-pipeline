#!/usr/bin/env python3
"""overlay_engine.py — mesin overlay HyperFrames tanpa konten produksi.

Engine memegang hal yang sama untuk semua film:

- CSS dasar (variabel palet, tipografi, kartu, chip, stamp);
- caption karaoke: `buat_chunks` (maks kata/karakter), `caption_clips`,
  dan `caption_html` yang menulis fade + sorot per kata;
- timeline GSAP (`Timeline.masuk`, `.keluar`, `.tambah`) dan perakitan
  dokumen HTML (`dokumen_html`);
- pembacaan produksi: `muat_jobcfg`, `muat_konten`, `durasi_plate`,
  `jalankan` (parser CLI + tulis `05-overlay/index.html`).

Konten film tinggal di `production/<slug>/05-overlay/build.py`:

    import overlay_engine as oe

    def bangun(konteks):
        ...
        return oe.Hasil(html, cues, chunks, caps)

    if __name__ == "__main__":
        oe.jalankan(bangun, deskripsi=__doc__)

Modul ini **tidak boleh** memanggil `production_root()` saat diimpor: engine
harus bisa diimpor tanpa folder produksi (dipakai unit test dan `--help`).
Import `align_captions` juga ditunda karena modul itu membaca folder produksi
saat diimpor.
"""

import argparse
import contextlib
import html
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobcfg import muat as muat_jobcfg  # noqa: E402
from prodpaths import REPO_ROOT, production_root  # noqa: E402

WIDTH, HEIGHT = 1080, 1920

# Palet gaya rumah — dipakai CSS dasar dan boleh dipakai konten.
INK = "#1a1a1a"
GROUND = "#f3efe6"
PAPER = "#fbf8f0"
DARK = "#151517"
HOT = "#e03b2f"
HL = "#ffd84d"
GREEN = "#128a4e"
BLUE = "#1a4fd6"
MUTED = "#7d776d"

# Posisi overlay (px dari tepi frame). job.env bisa menimpanya lewat
# CAPTION_BOTTOM / TOPBAR_TOP.
CAPTION_BOTTOM = 220
TOPBAR_TOP = 54

# Pemisah blok HTML di dalam <div id="root">.
PEMISAH = "\n      "


# ------------------------------------------------------------
# Util
# ------------------------------------------------------------
def esc(teks: str) -> str:
    return html.escape(teks, quote=False)


def durasi_plate(path: Path) -> float | None:
    """Durasi file video lewat ffprobe; None kalau tidak ada/gagal."""
    path = Path(path)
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


@contextlib.contextmanager
def _produksi_aktif(produksi: Path):
    """Paksa production_root() sementara saat import align_captions.

    `align_captions` memanggil `production_root()` saat diimpor. Kalau engine
    dipakai dari luar folder produksi (run.py dari akar repo, unit test),
    import itu akan berhenti. Environment lama dipulihkan setelahnya.
    """
    import prodpaths

    lama_env = os.environ.get("MGP_PRODUCTION")
    lama_fn = prodpaths.production_root
    os.environ["MGP_PRODUCTION"] = str(produksi)
    prodpaths.production_root = lambda: Path(produksi)
    try:
        yield
    finally:
        prodpaths.production_root = lama_fn
        if lama_env is None:
            os.environ.pop("MGP_PRODUCTION", None)
        else:
            os.environ["MGP_PRODUCTION"] = lama_env


def waktu_frasa(kata: list[dict], frasa: str, produksi: Path | None = None):
    """Waktu mulai sebuah frasa di daftar kata (lihat align_captions)."""
    ctx = _produksi_aktif(Path(produksi)) if produksi else contextlib.nullcontext()
    with ctx:
        from align_captions import waktu_frasa as _cari
        return _cari(kata, frasa)


def muat_konten(produksi: Path) -> tuple[list[dict], str]:
    """Baca naskah + words.json produksi; keluar dengan pesan jelas kalau
    salah satunya belum ada."""
    produksi = Path(produksi)
    naskah_path = produksi / "01-riset" / "naskah.txt"
    words_path = produksi / "04-audio" / "words.json"

    if not words_path.exists():
        sys.exit(f"ERROR: {words_path} tidak ada. Jalankan tahap 2 dulu.")
    if not naskah_path.exists():
        sys.exit(f"ERROR: {naskah_path} tidak ada.")

    with _produksi_aktif(produksi):
        from align_captions import muat
        kata, naskah = muat(naskah_path, words_path)

    if not kata:
        sys.exit("ERROR: naskah kosong.")
    return kata, naskah


# ------------------------------------------------------------
# Caption karaoke
# ------------------------------------------------------------
def buat_chunks(kata, max_kata=6, max_char=34):
    """Pecah kata jadi blok caption: maks `max_kata` kata / `max_char`
    karakter, dan pecah di tanda baca kalau blok sudah cukup panjang."""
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
    """Ubah blok kata jadi (index, start, end, span html, kata)."""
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


def caption_html(caps, tl, warna=HL) -> str:
    """HTML blok caption + animasi fade dan sorot karaoke per kata."""
    bagian = []
    for i, start, end, spans, ch in caps:
        bagian.append(
            f'<div id="cap{i}" class="clip caption" data-start="{start:.2f}" '
            f'data-duration="{max(0.2, end - start):.2f}" data-track-index="8">{spans}</div>'
        )
        tl.tambah(
            f'tl.fromTo("#cap{i}", {{opacity:0, y:26}}, '
            f'{{opacity:1, y:0, duration:0.22, ease:"power2.out"}}, {start:.2f});'
        )
        tl.tambah(
            f'tl.to("#cap{i}", {{opacity:0, y:-14, duration:0.18}}, '
            f'{max(start + 0.25, end - 0.18):.2f});'
        )

    # karaoke per kata
    tl.tambah(f'''
      document.querySelectorAll(".caption span").forEach(el => {{
        const offset = parseFloat(el.dataset.t);
        const clip = el.closest(".clip");
        const mulai = parseFloat(clip.dataset.start);
        tl.to(el, {{color: "{warna}", duration: 0.01}}, mulai + offset);
      }});
    ''')
    return "".join(bagian)


# ------------------------------------------------------------
# Timeline GSAP
# ------------------------------------------------------------
class Timeline:
    """Kumpulan baris JS; digabung dengan spasi saat dokumen dirakit."""

    def __init__(self):
        self.baris: list[str] = []

    def tambah(self, js: str) -> "Timeline":
        self.baris.append(js)
        return self

    def masuk(self, sel, mulai, dur=0.45, y=26, scale=None,
              ease="power2.out") -> "Timeline":
        if scale is None:
            self.tambah(
                f'tl.fromTo("{sel}", {{opacity:0, y:{y}}}, '
                f'{{opacity:1, y:0, duration:{dur}, ease:"{ease}"}}, {mulai:.2f});'
            )
        else:
            self.tambah(
                f'tl.fromTo("{sel}", {{opacity:0, y:{y}, scale:{scale}}}, '
                f'{{opacity:1, y:0, scale:1, duration:{dur}, ease:"{ease}"}}, {mulai:.2f});'
            )
        return self

    def keluar(self, sel, selesai, dur=0.3, y=-16) -> "Timeline":
        self.tambah(
            f'tl.to("{sel}", {{opacity:0, y:{y}, duration:{dur}, '
            f'ease:"power2.in"}}, {max(0.0, selesai - dur):.2f});'
        )
        return self

    def __len__(self) -> int:
        return len(self.baris)

    def __iter__(self):
        return iter(self.baris)


# ------------------------------------------------------------
# HTML: potongan yang dipakai semua film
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


def topbar(total, teks="BEDAH WARNA"):
    """Progress bar + label kanal di atas frame."""
    return (
        f'<div id="progress" class="progress"><div id="progress-fill"></div></div>'
        f'<div class="clip topbar" data-start="0" data-duration="{total:.2f}" data-track-index="20">'
        f'<div class="eyebrow"><span class="dot"></span> {teks}</div>'
        f"</div>"
    )


def lapisan_gelap(total):
    """Lapisan gelap penuh frame; opasitasnya diatur timeline konten."""
    return (
        f'<div id="dim-dark" class="clip dim-dark" data-start="0" '
        f'data-duration="{total:.2f}" data-track-index="1"></div>'
    )


def loop_frame(overlay_dir: Path, total, tl, mulai=59.75):
    """Tag <img> frame loop + fade-in; string kosong kalau asetnya tidak ada."""
    path = Path(overlay_dir) / "assets" / "loop-frame.png"
    if not path.exists():
        return ""
    tl.tambah(f'tl.to("#loop-frame", {{opacity:1, duration:0.01}}, {mulai:.2f});')
    return (
        f'<img id="loop-frame" class="clip loop-frame" src="assets/loop-frame.png" '
        f'data-start="{mulai:.2f}" data-duration="{max(0.2, total - mulai):.2f}" '
        f'data-track-index="1" alt="">'
    )


# ------------------------------------------------------------
# CSS dasar
# ------------------------------------------------------------
def css_dasar(caption_bottom=CAPTION_BOTTOM, topbar_top=TOPBAR_TOP,
              tambahan=""):
    """CSS gaya rumah + `tambahan` (CSS konten) sebelum aturan caption.

    Urutan ini sengaja: aturan `.caption` tetap paling akhir seperti versi
    lama, supaya `index.html` produksi RGB byte-identik.
    """
    return f'''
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
''' + tambahan + f'''      .caption {{ position:absolute; left:80px; right:80px; bottom:{caption_bottom}px; background:rgba(18,18,20,.94); color:#fff; border-radius:30px; padding:26px 36px; font-size:50px; font-weight:700; line-height:1.26; text-align:center; z-index:30; box-shadow:0 20px 50px rgba(0,0,0,.22); }}
      .caption span {{ display:inline-block; margin:0 5px; }}
    '''


# ------------------------------------------------------------
# Dokumen
# ------------------------------------------------------------
def dokumen_html(total, css, isi: list[str], js: list[str]) -> str:
    """Rakit `index.html` HyperFrames dari CSS, blok isi, dan baris JS."""
    return f'''<!doctype html>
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
      {PEMISAH.join(isi)}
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


# ------------------------------------------------------------
# CLI + pemuatan produksi
# ------------------------------------------------------------
@dataclass(frozen=True)
class Konteks:
    """Semua yang dibutuhkan konten untuk membangun satu overlay."""

    produksi: Path
    overlay_dir: Path
    konfigurasi: dict
    kata: list[dict]
    naskah: str
    total: float
    caption_bottom: int
    topbar_top: int
    max_kata: int
    max_char: int
    argumen: argparse.Namespace | None = None
    allow_fallback: bool = False


@dataclass
class Hasil:
    """Hasil `bangun(konteks)`; engine yang menulis file dan mencetak laporan."""

    html: str
    cues: dict
    chunks: list = field(default_factory=list)
    caps: list = field(default_factory=list)


def _root_produksi(produksi=None, arg_produksi=None) -> Path:
    if produksi is not None:
        return Path(produksi).resolve()
    if arg_produksi:
        p = Path(arg_produksi)
        return p.resolve() if p.is_absolute() else (REPO_ROOT / p).resolve()
    return production_root()


def parser_cli(deskripsi: str | None = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=deskripsi or "Build overlay HyperFrames untuk satu produksi.",
    )
    parser.add_argument(
        "--production", metavar="DIR",
        help="Folder produksi (default: MGP_PRODUCTION atau folder aktif)",
    )
    parser.add_argument("--chunk", type=int, default=None,
                        help="kata maksimum per blok caption "
                             "(default: job.env CAPTION_MAX_WORDS)")
    parser.add_argument("--karaoke", action="store_true", default=True,
                        help="mode kata-per-kata (default aktif)")
    parser.add_argument("--per-kalimat", action="store_true",
                        help="dipertahankan untuk kompatibilitas")
    parser.add_argument("--caption-bottom", type=int, default=None, metavar="PX",
                        help="jarak tepi bawah caption dari bawah frame "
                             "(default: job.env CAPTION_BOTTOM)")
    parser.add_argument("--topbar-top", type=int, default=None, metavar="PX",
                        help="jarak tepi atas topbar/tag dari atas frame "
                             "(default: job.env TOPBAR_TOP)")
    parser.add_argument(
        "--allow-fallback", action="store_true",
        help="legacy saja: anchor cue yang hilang menghasilkan None + "
             "peringatan, bukan gagal keras",
    )
    return parser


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


def jalankan(bangun, produksi=None, argv=None, deskripsi=None) -> Hasil:
    """Entry point bersama: baca produksi, panggil `bangun(konteks)`, tulis."""
    args = parser_cli(deskripsi).parse_args(argv)
    root = _root_produksi(produksi, args.production)
    konfigurasi = muat_jobcfg(root)

    caption_bottom = (args.caption_bottom if args.caption_bottom is not None
                      else konfigurasi["CAPTION_BOTTOM"])
    topbar_top = (args.topbar_top if args.topbar_top is not None
                  else konfigurasi["TOPBAR_TOP"])
    max_kata = (args.chunk if args.chunk is not None
                else konfigurasi["CAPTION_MAX_WORDS"])
    max_char = konfigurasi["CAPTION_MAX_CHARS"]
    if caption_bottom < 0 or topbar_top < 0:
        sys.exit("ERROR: posisi overlay tidak boleh negatif.")
    if max_kata < 1 or max_char < 1:
        sys.exit("ERROR: batas caption harus lebih dari 0.")

    overlay_dir = root / "05-overlay"
    kata, naskah = muat_konten(root)

    plate = overlay_dir / "assets" / "plate.mp4"
    # Jangan percaya plate lama yang lebih pendek dari narasi: bisa jadi
    # sisa render film sebelumnya. Pakai yang paling panjang dengan DUR
    # dari jobcfg (OFFSET + words.dur + TAIL).
    total = max(durasi_plate(plate) or 0.0, konfigurasi["DUR"])

    konteks = Konteks(
        produksi=root,
        overlay_dir=overlay_dir,
        konfigurasi=konfigurasi,
        kata=kata,
        naskah=naskah,
        total=total,
        caption_bottom=caption_bottom,
        topbar_top=topbar_top,
        max_kata=max_kata,
        max_char=max_char,
        argumen=args,
        allow_fallback=bool(getattr(args, "allow_fallback", False)),
    )
    hasil = bangun(konteks)

    overlay_dir.mkdir(parents=True, exist_ok=True)
    (overlay_dir / "index.html").write_text(hasil.html, encoding="utf-8")

    print(f"→ job.env: FPS {konfigurasi['FPS']}, DUR {konfigurasi['DUR']:.2f}s "
          f"({konfigurasi['FRAMES']} frame)")
    print(f"→ Caption: maks {max_kata} kata / {max_char} karakter")
    print(f"→ {len(kata)} kata → {len(hasil.caps)} blok caption")
    print(f"→ Durasi: {total:.2f} detik")
    laporkan_safe_area(caption_bottom, topbar_top)
    for nama, waktu in hasil.cues.items():
        print(f"   {nama:14s} {waktu:6.2f}s")
    print(f"→ Output: {overlay_dir / 'index.html'}")
    print("")
    print("Langkah berikutnya:")
    print("  cd 05-overlay && npx hyperframes lint .")
    print("  cd 05-overlay && npx hyperframes render -o ../06-output/film-silent.mp4")
    return hasil
