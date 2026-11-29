#!/usr/bin/env python3
"""overlay_engine.py — mesin overlay HyperFrames tanpa konten produksi.

Engine memegang hal yang sama untuk semua film:

- CSS dasar gaya logam: palet perak/bronze/emas, kartu metal, chip metal,
  caption karaoke, dan progress bar;
- caption karaoke: `buat_chunks` (maks kata/karakter), `caption_clips`,
  dan `caption_html` yang menulis fade + sorot per kata;
- label dari data: `muat_labels`, `waktu_anchor`, dan `label_clips` membaca
  `01-riset/labels.json` (teks, anchor, offset, duration, style). Tidak ada
  mapping label hardcoded di `build.py`; `labels.json` yang hilang gagal keras;
- timeline GSAP (`Timeline.masuk`, `.keluar`, `.tambah`), loop penutup
  (`loop_frame`, `loop_out`), dan perakitan dokumen HTML (`dokumen_html`);
- pembacaan produksi: `muat_jobcfg`, `muat_konten`, `durasi_plate`,
  `jalankan` (parser CLI + tulis `05-overlay/index.html`).

Default produksi hanya menampilkan progress bar di atas frame.

Konten film tinggal di `production/<slug>/05-overlay/build.py`:

    import overlay_engine as oe

    def bangun(konteks):
        tl = oe.Timeline()
        chunks = oe.buat_chunks(konteks.kata)
        caps = oe.caption_clips(chunks, konteks.total)
        isi = [oe.progress(), oe.caption_html(caps, tl)]
        css = oe.css_dasar(konteks.caption_bottom)
        return oe.Hasil(
            oe.dokumen_html(konteks.total, css, isi, tl.baris),
            {}, chunks, caps,
        )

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
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobcfg import muat as muat_jobcfg  # noqa: E402
from prodpaths import REPO_ROOT, production_root  # noqa: E402

WIDTH, HEIGHT = 1080, 1920

# Palet logam (sRGB) — satu sumber untuk CSS dasar dan konten.
SILVER = "#e9ebee"        # ground / halaman, perak terang
SILVER_2 = "#f4f5f7"      # atas kartu perak / logam terang
SILVER_3 = "#c9cdd4"      # bawah kartu perak / garis
OBSIDIAN = "#17181c"      # teks utama, outline caption
OBSIDIAN_2 = "#24262c"    # dasar kartu gelap
OBSIDIAN_3 = "#0d0e11"    # ujung gelap kartu
STEEL = "#8a9099"         # abu logam tengah
BRONZE = "#a97142"        # dasar progress bar
BRONZE_DEEP = "#7a4e2b"   # ujung gelap progress / chip bronze
BRONZE_LIGHT = "#d0a06a"  # kilau progress bar
GOLD = "#e8b923"          # dasar kilau emas
GOLD_BRIGHT = "#ffd75e"   # kata karaoke aktif / emas terang
GOLD_DEEP = "#b8860b"     # ujung gelap gradien emas
MUTED = "#5b5f67"         # teks sekunder bila diizinkan

# Alias pendek untuk token yang dipakai CSS dan helper tema.
# GREEN/BLUE tidak punya padanan logam; jangan dipakai di konten baru.
INK = OBSIDIAN
GROUND = SILVER
PAPER = SILVER_2
DARK = OBSIDIAN_2
HOT = BRONZE
HL = GOLD_BRIGHT
GREEN = "#128a4e"
BLUE = "#1a4fd6"

# Posisi overlay (px dari tepi frame). job.env bisa menimpanya lewat
# CAPTION_BOTTOM.
CAPTION_BOTTOM = 300

# Event loop 50 ms sebelum akhir: frame terakhir 30 fps (2,9667 dtk untuk
# film 3 dtk) sudah melihat loop-frame dan progress kosong.
LOOP_EKOR = 0.05

# Batas area aman teks kritis (persen tinggi frame). Dipakai bersama oleh
# laporan safe-area di sini dan `overlay_kit.safe_area()`.
SAFE_TOP_PCT = 0.10
SAFE_BOTTOM_PCT = 0.20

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


def caption_html(caps, tl, warna=GOLD_BRIGHT) -> str:
    """HTML blok caption + animasi fade dan sorot karaoke per kata.

    Teks dasar caption berwarna `GOLD` (lihat `css_dasar`); kata yang sudah
    diucapkan berubah ke `warna` (default `GOLD_BRIGHT`) lewat GSAP.
    """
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
    """Satu chip metal: warna dasar `color` + kilau gradient dari CSS.

    Warna dan tinta masuk sebagai custom property supaya `.chip` di CSS
    dasar yang memegang gradient, tepi terang, dan tepi gelap.
    """
    cls = "chip chip-lg" if besar else "chip"
    return (
        f'<div class="{cls}" style="--chip:{color};--chip-ink:{ink}">'
        f'<div class="big">{letter}</div>'
        f'<div class="sub">{name}</div>'
        f"</div>"
    )


def headline(id_, start, end, isi, top=220, size=76, color=INK):
    return (
        f'<div id="{id_}" class="clip headline" data-start="{start:.2f}" '
        f'data-duration="{max(0.2, end - start):.2f}" data-track-index="3" '
        f'style="top:{top}px;font-size:{size}px;color:{color};">{isi}</div>'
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


# ------------------------------------------------------------
# Label dari data (01-riset/labels.json)
# ------------------------------------------------------------
LABEL_STYLES = ("chip", "headline")
LABEL_END = "END"  # anchor_end khusus: akhir film (total)

_SID_RE = re.compile(r"^(S\d{1,3})(?:\s+(.*))?$", re.IGNORECASE)


@dataclass(frozen=True)
class LabelClip:
    """Satu label yang sudah punya waktu absolut."""

    id: str
    text: str
    style: str
    anchor: str
    anchor_end: str | None
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class LabelSet:
    """Hasil `label_clips`: HTML siap tempel + waktu tiap label."""

    clips: tuple[LabelClip, ...]
    html: str
    path: Path | None

    def __len__(self) -> int:
        return len(self.clips)

    def __iter__(self):
        return iter(self.clips)


def waktu_anchor(cues, anchor: str, total: float):
    """Waktu absolut untuk anchor label.

    Bentuk yang diterima:

    - ``"S12"`` → mulai kalimat S12 (`cues.sentence`);
    - ``"S12 tiga subpiksel"`` → kata/frasa di dalam S12 (`cues.T`);
    - ``"END"``/``"TOTAL"`` → akhir film (`total`);
    - teks lain → frasa lintas SID (`cues.phrase`).

    Anchor yang tidak ditemukan tetap gagal keras lewat `Cues` (CueError).
    """
    if anchor is None:
        raise ValueError("anchor label tidak boleh kosong")
    teks = str(anchor).strip()
    if not teks:
        raise ValueError("anchor label tidak boleh kosong")
    if teks.upper() in (LABEL_END, "TOTAL", "$END"):
        return float(total)

    m = _SID_RE.match(teks)
    if m:
        sid = m.group(1).upper()
        kata = (m.group(2) or "").strip()
        if not kata:
            return float(cues.sentence(sid))
        return float(cues.T(sid, kata))
    return float(cues.phrase(teks))


def muat_labels(judul_labels=None, produksi=None):
    """Baca label dari path/dict/list; kembalikan dict berisi ``labels``.

    ``None`` berarti cari ``<produksi>/01-riset/labels.json``. Kalau file itu
    tidak ada, fungsi ini **gagal keras** (``FileNotFoundError``): setiap
    produksi wajib punya ``labels.json``.
    """
    path = None
    if isinstance(judul_labels, (str, os.PathLike)):
        path = Path(judul_labels)
    elif judul_labels is None and produksi is not None:
        path = Path(produksi) / "01-riset" / "labels.json"

    if path is not None and path.is_file():
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        labels = data.get("labels") if isinstance(data, dict) else data
        if not isinstance(labels, list):
            raise ValueError(f"{path}: kunci 'labels' harus berupa list")
        return {"labels": labels, "path": path}

    if isinstance(judul_labels, dict):
        labels = judul_labels.get("labels")
        if not isinstance(labels, list):
            raise ValueError("objek labels harus punya kunci 'labels' (list)")
        return {"labels": labels, "path": None}
    if isinstance(judul_labels, list):
        return {"labels": judul_labels, "path": None}

    raise FileNotFoundError(path or "labels.json")


def _label_html(clip: LabelClip, data: dict) -> str:
    """HTML satu label sesuai ``style``-nya (tanpa animasi)."""
    if clip.style == "headline":
        return headline(
            clip.id, clip.start, clip.end, esc(clip.text),
            top=int(data.get("top", 220)),
            size=int(data.get("size", 76)),
            color=data.get("color", INK),
        )
    if clip.style == "chip":
        warna = data.get("color", HOT)
        ink = data.get("ink", "#ffffff")
        kiri = int(data.get("left", 70))
        atas = int(data.get("top", 318))
        huruf = str(data.get("letter") or (clip.text[:1].upper() or "?"))
        nama = str(data.get("name") or clip.text)
        return (
            f'<div id="{clip.id}" class="clip label-chip" '
            f'data-start="{clip.start:.2f}" '
            f'data-duration="{max(0.2, clip.end - clip.start):.2f}" '
            f'data-track-index="6" style="position:absolute;left:{kiri}px;'
            f'top:{atas}px;z-index:36;">'
            f"{chip(huruf, esc(nama), warna, ink)}</div>"
        )
    raise ValueError(
        f"style label tidak didukung: {clip.style!r} "
        f"(pilih {', '.join(LABEL_STYLES)})"
    )


def label_clips(judul_labels, cues, total, *, produksi=None,
                id_prefix="lbl") -> LabelSet:
    """Bangun label overlay dari ``labels.json``.

    ``judul_labels`` boleh path, dict ``{"labels": [...]}``, list, atau
    ``None`` (cari ``01-riset/labels.json`` di folder produksi). ``cues``
    adalah objek `cues.Cues` (atau adaptor konten) untuk menyelesaikan
    ``anchor``/``anchor_end``; anchor yang hilang gagal keras. ``total``
    dipakai untuk anchor khusus ``END`` dan batas akhir film.

    Skema satu label::

        {"text": "SUBPIKSEL", "anchor": "S12 tiga subpiksel",
         "offset": 0.0, "duration": 1.5, "style": "headline"}

    - ``anchor`` wajib: SID kalimat, ``SID kata``, frasa, atau ``END``.
    - ``anchor_end`` opsional: penanda cue berikutnya; kalau ada, label
      berakhir di situ (kecuali ``duration`` juga diisi).
    - ``duration`` opsional: panjang label dalam detik.
    - ``offset`` opsional: geser mulai/akhir dari anchor (detik).
    - ``style``: ``chip`` atau ``headline``.

    Tidak ada mapping label di build.py: teks, urutan, waktu, dan gaya semua
    berasal dari data. Animasi masuk/keluar tetap tugas konten (loop atas
    ``clips``), supaya timing GSAP tidak disembunyikan di engine.
    """
    if cues is None:
        raise ValueError("label_clips butuh cues untuk menyelesaikan anchor")
    if total is None:
        total = getattr(cues, "dur", 0.0)
    produksi = produksi or getattr(cues, "produksi", None)

    data = muat_labels(judul_labels, produksi)
    clips: list[LabelClip] = []
    bagian: list[str] = []

    for i, lab in enumerate(data["labels"]):
        if not isinstance(lab, dict):
            raise ValueError(f"label #{i} harus objek JSON, bukan {type(lab).__name__}")
        teks = str(lab.get("text", "")).strip()
        if not teks:
            raise ValueError(f"label #{i} tidak punya 'text'")
        anchor = str(lab.get("anchor", "")).strip()
        if not anchor:
            raise ValueError(f"label #{i} ({teks!r}) tidak punya 'anchor'")
        anchor_end = lab.get("anchor_end")
        if anchor_end is not None:
            anchor_end = str(anchor_end).strip() or None

        style = str(lab.get("style", "headline")).strip().lower()
        if style not in LABEL_STYLES:
            raise ValueError(
                f"label {teks!r}: style {style!r} tidak didukung "
                f"(pilih {', '.join(LABEL_STYLES)})"
            )

        offset = float(lab.get("offset", 0.0) or 0.0)
        duration = lab.get("duration")
        duration = None if duration in (None, "") else float(duration)

        mulai = waktu_anchor(cues, anchor, total) + offset
        if anchor_end:
            akhir_cue = waktu_anchor(cues, anchor_end, total) + offset
            akhir = mulai + duration if duration is not None else akhir_cue
        elif duration is not None:
            akhir = mulai + duration
        else:
            raise ValueError(
                f"label {teks!r}: isi 'anchor_end' atau 'duration'"
            )
        if akhir <= mulai:
            raise ValueError(
                f"label {teks!r}: akhir {akhir:.2f}s <= mulai {mulai:.2f}s"
            )

        clip = LabelClip(
            id=f"{id_prefix}{i}",
            text=teks,
            style=style,
            anchor=anchor,
            anchor_end=anchor_end,
            start=mulai,
            end=akhir,
        )
        clips.append(clip)
        bagian.append(_label_html(clip, lab))

    return LabelSet(
        clips=tuple(clips),
        html="".join(bagian),
        path=data.get("path"),
    )


def progress():
    """Markup progress bar: track + fill, tanpa label kanal."""
    return '<div id="progress" class="progress"><div id="progress-fill"></div></div>'


def lapisan_gelap(total):
    """Lapisan gelap penuh frame; opasitasnya diatur timeline konten."""
    return (
        f'<div id="dim-dark" class="clip dim-dark" data-start="0" '
        f'data-duration="{total:.2f}" data-track-index="1"></div>'
    )


def loop_frame(overlay_dir: Path, total, tl, mulai=None):
    """Tandai <img> frame loop + fade-in; string kosong kalau asetnya tidak ada.

    ``mulai`` default ``max(0, total - 0.05)`` supaya frame terakhir (30 fps)
    sudah memakai frame pertama plat. Jangan memakai asumsi 60 dtk: film
    pendek dan panjang punya ``total`` berbeda.
    """
    path = Path(overlay_dir) / "assets" / "loop-frame.png"
    if not path.exists():
        return ""
    if mulai is None:
        mulai = max(0.0, float(total) - 0.05)
    tl.tambah(f'tl.to("#loop-frame", {{opacity:1, duration:0.01}}, {mulai:.2f});')
    return (
        f'<img id="loop-frame" class="clip loop-frame" src="assets/loop-frame.png" '
        f'data-start="{mulai:.2f}" data-duration="{max(0.01, total - mulai):.2f}" '
        f'data-track-index="1" alt="">'
    )


def loop_start(overlay_dir: Path, total, tl, dur=0.05):
    """Tutup frame 0 dengan gambar loop yang sama seperti frame terakhir.

    Tanpa ini, frame 0 berasal dari decode video sedangkan frame terakhir
    dari PNG; beda ±1 LSB kompresi membuat loop tidak bit-identik. Gambar
    pembuka hanya tampil ``dur`` detik pertama, lalu GSAP menyembunyikannya.
    """
    path = Path(overlay_dir) / "assets" / "loop-frame.png"
    if not path.exists():
        return ""
    dur = max(0.01, min(float(dur), float(total)))
    tl.tambah(f'tl.set("#loop-frame-start", {{opacity:0}}, {dur:.2f});')
    return (
        f'<img id="loop-frame-start" class="clip loop-frame loop-frame-start" '
        f'src="assets/loop-frame.png" data-start="0" data-duration="{dur:.2f}" '
        f'data-track-index="1" alt="">'
    )


def loop_out(tl, total, *, fade=0.22):
    """Fade semua konten dan kosongkan progress sebelum frame terakhir.

    Event loop sengaja di ``total - 0.05``, bukan ``total - 1/fps``: frame
    terakhir 30 fps (2,9667 dtk untuk film 3 dtk) harus sudah melihat frame
    loop dan progress kosong. Fade mulai ``max(0, loop_at - fade)`` dan
    berakhir di ``loop_at``, jadi kata caption terakhir tidak terpotong.

    Tween progress dari ``progress_bar(..., loop=True)`` sudah selesai
    sebelum ``loop_at``, jadi satu ``tl.set`` cukup untuk mengosongkan bar
    di frame terakhir.
    """
    total = float(total)
    loop_at = max(0.0, total - LOOP_EKOR)
    mulai = max(0.0, loop_at - max(0.0, float(fade)))
    durasi = max(0.0, loop_at - mulai)

    tl.tambah(
        f'tl.to(".caption, .card, .headline, .chips-row, .stamp", '
        f'{{opacity:0, duration:{durasi:.2f}, ease:"power2.in"}}, {mulai:.2f});'
    )
    tl.tambah(f'tl.set("#progress-fill", {{scaleX:0}}, {loop_at:.2f});')


# ------------------------------------------------------------
# Audio musik/SFX untuk preview (P2-3)
# ------------------------------------------------------------
def _cues_preview(produksi: Path):
    """Cues produksi untuk anchor SFX/ducking; None kalau words.json belum ada."""
    import cues as cue_mod

    words = Path(produksi) / "04-audio" / "words.json"
    if not words.is_file():
        return None
    script = Path(produksi) / "04-audio" / "script.json"
    return cue_mod.Cues(
        words_path=words,
        script_path=script if script.is_file() else None,
    )


def audio_overlay(overlay_dir: Path, total: float, *,
                  allow_missing: bool = False):
    """`(html, js)` untuk musik/SFX, atau None kalau musik.json tidak ada.

    Tanpa `05-overlay/musik.json`, fungsi ini tidak mengubah apa pun: HTML
    yang ditulis tetap byte-identik dengan versi sebelum P2-3. `js` memakai
    GSAP `volume` supaya preview (`npx hyperframes preview`) mendengar musik
    turun saat narasi bicara — ducking yang sama dengan `scripts/musik.py`
    di finalisasi, hanya perkiraan audionya (bukan hasil mix final).
    """
    overlay_dir = Path(overlay_dir)
    path = overlay_dir / "musik.json"
    if not path.is_file():
        return None

    import musik

    data = musik.validasi(musik.muat(path), overlay_dir.parent,
                          allow_missing=allow_missing)

    cues = None
    if data["music"] or any(e.get("anchor") for e in data["sfx"]):
        try:
            cues = _cues_preview(overlay_dir.parent)
        except (musik.MusikError, ValueError):
            if any(e.get("anchor") for e in data["sfx"]):
                raise
            print("⚠️  words.json belum ada: ducking preview statis.",
                  file=sys.stderr)

    sfx = musik.resolusi_sfx(data, cues, durasi=total)

    potongan_html: list[str] = []
    potongan_js: list[str] = []

    music = data["music"]
    if music:
        volume = 10 ** (float(music["gain_db"]) / 20)
        ducked = 10 ** ((float(music["gain_db"])
                         + float(music["ducking_db"])) / 20)
        durasi_out = max(0.0, total - float(music["fade_out"]))
        potongan_html.append(
            f'<audio id="musik-bed" class="clip" '
            f'src="{html.escape(music["file"], quote=True)}" '
            f'data-start="0" data-duration="{total:.2f}" '
            f'data-track-index="2" preload="auto"></audio>'
        )
        langkah = [
            f'bed.volume = {volume:.4f};',
            f'tl.fromTo(bed, {{volume:0}}, {{volume:{volume:.4f}, '
            f'duration:{float(music["fade_in"]):.3f}, ease:"none"}}, 0);',
        ]
        if float(music["fade_out"]) > 0:
            langkah.append(
                f'tl.to(bed, {{volume:0, duration:{float(music["fade_out"]):.3f}, '
                f'ease:"none"}}, {durasi_out:.2f});'
            )
        intervals = musik.interval_bicara(cues, total)
        for a, b in intervals:
            langkah.append(
                f'tl.to(bed, {{volume:{ducked:.4f}, duration:0.15}}, {a:.2f});'
            )
            langkah.append(
                f'tl.to(bed, {{volume:{volume:.4f}, duration:0.25}}, {b:.2f});'
            )
        potongan_js.append(
            '(() => { const bed = document.getElementById("musik-bed");'
            ' if (!bed) return; ' + " ".join(langkah) + ' })();'
        )

    for i, entri in enumerate(sfx, start=1):
        lama = durasi_plate(Path(entri["path"])) or 1.0
        potongan_html.append(
            f'<audio id="sfx-{i}" class="clip" '
            f'src="{html.escape(entri["file"], quote=True)}" '
            f'data-start="{float(entri["start"]):.2f}" data-duration="{lama:.2f}" '
            f'data-track-index="2" preload="auto"></audio>'
        )

    if not potongan_html:
        return None
    return "\n      ".join(potongan_html), " ".join(potongan_js)


def sisipkan_audio(dokumen: str, audio_html: str, audio_js: str = "") -> str:
    """Sisipkan `<audio>` setelah plat dan JS ducking sebelum timeline disimpan.

    Jangkar sengaja literal dari `dokumen_html`; kalau tidak ketemu, dokumen
    dikembalikan apa adanya dengan peringatan (jangan merusak HTML yang sah).
    """
    if not audio_html:
        return dokumen

    jangkar = "muted playsinline></video>"
    pos = dokumen.find(jangkar)
    if pos < 0:
        print("⚠️  audio overlay: jangkar </video> tidak ditemukan; dilewati.",
              file=sys.stderr)
        return dokumen
    pos += len(jangkar)
    dokumen = dokumen[:pos] + "\n      " + audio_html + dokumen[pos:]

    if audio_js:
        jangkar_js = 'window.__timelines["main"] = tl;'
        pos = dokumen.find(jangkar_js)
        if pos < 0:
            print("⚠️  audio overlay: jangkar timeline tidak ditemukan; "
                  "JS ducking dilewati.", file=sys.stderr)
        else:
            dokumen = (dokumen[:pos] + audio_js + "\n      "
                       + dokumen[pos:])
    return dokumen


# ------------------------------------------------------------
# CSS dasar
# ------------------------------------------------------------
def css_dasar(caption_bottom=CAPTION_BOTTOM, tambahan=""):
    """CSS gaya rumah logam + `tambahan` (CSS konten) sebelum caption.

    `tambahan` sengaja ditulis sebelum aturan `.caption` supaya gaya caption
    karaoke (emas + outline obsidian, tanpa kartu) tidak bisa ditimpa CSS
    konten biasa.
    """
    return f'''
      :root {{
        --ground: {GROUND};
        --silver: {SILVER};
        --silver-2: {SILVER_2};
        --silver-3: {SILVER_3};
        --ink: {INK};
        --obsidian: {OBSIDIAN};
        --obsidian-2: {OBSIDIAN_2};
        --obsidian-3: {OBSIDIAN_3};
        --paper: {PAPER};
        --dark: {DARK};
        --steel: {STEEL};
        --bronze: {BRONZE};
        --bronze-deep: {BRONZE_DEEP};
        --bronze-light: {BRONZE_LIGHT};
        --gold: {GOLD};
        --gold-bright: {GOLD_BRIGHT};
        --gold-deep: {GOLD_DEEP};
        --hl: {HL};
        --hot: {HOT};
        --hot-ink: {BRONZE_DEEP};
        --muted: {MUTED};
        --font: Lato, "Liberation Sans", Arial, sans-serif;
        --mono: "DejaVu Sans Mono", "Liberation Mono", monospace;
      }}
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:{WIDTH}px; height:{HEIGHT}px; overflow:hidden; background:var(--ground); font-family:var(--font); }}
      #root {{ width:100%; height:100%; position:relative; overflow:hidden; background:var(--ground); }}
      .plate {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
      .dim-dark {{ position:absolute; inset:0; background:#08080a; opacity:0; pointer-events:none; }}
      .loop-frame {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; z-index:13; opacity:0; pointer-events:none; }}
      .loop-frame.loop-frame-start {{ opacity:1; }}
      .progress {{ position:absolute; left:0; top:0; width:100%; height:6px; background:rgba(13,14,17,.18); z-index:40; }}
      #progress-fill {{ width:100%; height:100%; background:linear-gradient(90deg, var(--bronze-deep) 0%, var(--bronze) 42%, var(--bronze-light) 76%, var(--bronze) 100%); box-shadow:inset 0 1px 0 rgba(255,255,255,.45), 0 0 12px rgba(169,113,66,.35); transform-origin:left center; }}
      .headline {{ position:absolute; left:70px; width:940px; font-weight:900; line-height:.98; letter-spacing:-2px; color:var(--obsidian); z-index:12; }}
      .headline .hl {{ color:var(--obsidian); background:linear-gradient(180deg, var(--gold-bright) 0%, var(--gold) 58%, var(--gold-deep) 100%); padding:0 14px 4px; border-radius:12px; -webkit-box-decoration-break:clone; box-decoration-break:clone; box-shadow:inset 0 2px 0 rgba(255,255,255,.55), inset 0 -3px 0 rgba(0,0,0,.18); }}
      .headline .box, .final-line .box {{ background:var(--gold-bright); color:var(--obsidian); padding:0 12px; border-radius:12px; }}
      .card {{ position:absolute; left:60px; width:960px; border-radius:36px; padding:38px 46px; z-index:10; isolation:isolate; overflow:hidden; }}
      .card.paper {{ background:linear-gradient(180deg, rgba(255,255,255,.92) 0%, rgba(255,255,255,0) 24%), linear-gradient(160deg, var(--silver-2) 0%, var(--silver) 56%, var(--silver-3) 100%); color:var(--obsidian); border:1px solid rgba(23,24,28,.18); box-shadow:inset 0 3px 0 rgba(255,255,255,.92), inset 0 -4px 0 rgba(23,24,28,.10), 0 34px 80px rgba(23,24,28,.18); }}
      .card.steel {{ background:linear-gradient(180deg, rgba(255,255,255,.45) 0%, rgba(255,255,255,0) 24%), linear-gradient(160deg, #aab0b8 0%, var(--steel) 52%, #626973 100%); color:var(--silver-2); border:1px solid rgba(255,255,255,.32); box-shadow:inset 0 3px 0 rgba(255,255,255,.55), inset 0 -4px 0 rgba(0,0,0,.30), 0 34px 80px rgba(23,24,28,.24); }}
      .card.dark {{ background:linear-gradient(180deg, rgba(255,255,255,.14) 0%, rgba(255,255,255,0) 18%), linear-gradient(160deg, var(--obsidian-2) 0%, var(--obsidian) 56%, var(--obsidian-3) 100%); color:var(--silver); border:1px solid rgba(255,255,255,.14); box-shadow:inset 0 2px 0 rgba(255,255,255,.20), inset 0 -4px 0 rgba(0,0,0,.50), 0 34px 90px rgba(0,0,0,.36); }}
      .kicker {{ font-family:var(--mono); font-size:20px; letter-spacing:3px; opacity:.62; margin-bottom:8px; }}
      .title {{ font-size:42px; font-weight:900; letter-spacing:-1px; line-height:1.02; }}
      .description {{ margin-top:12px; font-size:26px; font-weight:500; line-height:1.35; opacity:.82; max-width:820px; }}
      .note {{ font-family:var(--mono); font-size:20px; letter-spacing:.5px; opacity:.68; line-height:1.4; }}
      .chips-row {{ position:absolute; left:70px; top:340px; width:940px; display:flex; justify-content:center; gap:18px; padding:14px 16px; border-radius:34px; background:linear-gradient(180deg, var(--silver-2) 0%, var(--silver) 55%, var(--silver-3) 100%); border:1px solid rgba(23,24,28,.16); box-shadow:inset 0 3px 0 rgba(255,255,255,.9), inset 0 -4px 0 rgba(23,24,28,.12), 0 24px 50px rgba(23,24,28,.14); z-index:14; }}
      .chip-wrap {{ display:flex; border-radius:24px; background:transparent; }}
      .chip {{ --chip:{STEEL}; --chip-ink:#ffffff; min-width:150px; height:165px; border-radius:24px; display:flex; flex-direction:column; align-items:center; justify-content:center; color:var(--chip-ink); background:linear-gradient(180deg, rgba(255,255,255,.62) 0%, rgba(255,255,255,.14) 20%, rgba(0,0,0,.08) 56%, rgba(0,0,0,.34) 100%), var(--chip); border:1px solid rgba(255,255,255,.24); box-shadow:inset 0 3px 0 rgba(255,255,255,.65), inset 0 -5px 0 rgba(0,0,0,.35), 0 18px 36px rgba(23,24,28,.18); text-shadow:0 1px 2px rgba(0,0,0,.22); }}
      .chip .big {{ font-size:54px; font-weight:900; line-height:1; }}
      .chip .sub {{ font-family:var(--mono); font-size:15px; letter-spacing:2px; margin-top:8px; opacity:.85; }}
      .chip.chip-lg {{ min-width:150px; height:165px; }}
      .stamp {{ position:absolute; left:50%; top:760px; transform:translateX(-50%) rotate(-7deg); background:linear-gradient(180deg, var(--gold-bright) 0%, var(--gold) 58%, var(--gold-deep) 100%); color:var(--obsidian); font-size:56px; font-weight:900; letter-spacing:-1px; padding:16px 30px; border-radius:18px; z-index:16; box-shadow:inset 0 2px 0 rgba(255,255,255,.55), inset 0 -3px 0 rgba(0,0,0,.18), 0 14px 34px rgba(0,0,0,.2); }}
''' + tambahan + f'''      .caption {{ position:absolute; left:80px; right:80px; bottom:{caption_bottom}px; background:none; border:0; padding:0; color:var(--gold); font-size:50px; font-weight:700; line-height:1.26; text-align:center; z-index:30; -webkit-text-stroke: 3px var(--obsidian); paint-order: stroke fill; text-shadow:0 4px 16px rgba(23,24,28,.45); }}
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
    max_kata: int
    max_char: int
    argumen: argparse.Namespace | None = None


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
    parser.add_argument("--caption-bottom", type=int, default=None, metavar="PX",
                        help="jarak tepi bawah caption dari bawah frame "
                             "(default: job.env CAPTION_BOTTOM)")
    return parser


def laporkan_safe_area(caption_bottom: int) -> None:
    """Cetak posisi caption dan verdict safe-zone sederhana (bukan gate)."""
    bawah_pct = caption_bottom / HEIGHT * 100
    batas_bawah = HEIGHT * SAFE_BOTTOM_PCT

    print(f"→ Caption bottom: {caption_bottom}px ({bawah_pct:.1f}% dari tinggi frame)")
    print("   Perkiraan safe zone TikTok/Reels: 10% atas "
          f"({HEIGHT * SAFE_TOP_PCT:.0f}px) + 20% bawah ({batas_bawah:.0f}px).")

    if caption_bottom < 180:
        print(f"   PERINGATAN: caption {caption_bottom}px < 180px — tepi bawah "
              f"caption sangat dekat tepi frame ({bawah_pct:.1f}% dari bawah).")

    if caption_bottom >= batas_bawah:
        print("   Verdict caption: di luar area UI bawah 20%.")
    else:
        print("   Verdict caption: tepi bawah masih di area UI bawah; "
              f"butuh ≥{batas_bawah:.0f}px untuk keluar dari 20%.")


def jalankan(bangun, produksi=None, argv=None, deskripsi=None) -> Hasil:
    """Entry point bersama: baca produksi, panggil `bangun(konteks)`, tulis."""
    args = parser_cli(deskripsi).parse_args(argv)
    root = _root_produksi(produksi, args.production)
    konfigurasi = muat_jobcfg(root)

    caption_bottom = (args.caption_bottom if args.caption_bottom is not None
                      else konfigurasi["CAPTION_BOTTOM"])
    max_kata = (args.chunk if args.chunk is not None
                else konfigurasi["CAPTION_MAX_WORDS"])
    max_char = konfigurasi["CAPTION_MAX_CHARS"]
    if caption_bottom < 0:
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
        max_kata=max_kata,
        max_char=max_char,
        argumen=args,
    )
    hasil = bangun(konteks)

    # Musik/SFX hanya untuk preview (P2-3). Tanpa musik.json, HTML tidak
    # disentuh sama sekali (byte-identik dengan sebelum P2-3).
    audio = audio_overlay(overlay_dir, total)
    if audio is not None:
        audio_html, audio_js = audio
        hasil.html = sisipkan_audio(hasil.html, audio_html, audio_js)
        print(f"→ Audio overlay: {audio_html.count('<audio')} clip "
              "(musik/SFX) untuk preview")

    overlay_dir.mkdir(parents=True, exist_ok=True)
    (overlay_dir / "index.html").write_text(hasil.html, encoding="utf-8")

    print(f"→ job.env: FPS {konfigurasi['FPS']}, DUR {konfigurasi['DUR']:.2f}s "
          f"({konfigurasi['FRAMES']} frame)")
    print(f"→ Caption: maks {max_kata} kata / {max_char} karakter")
    print(f"→ {len(kata)} kata → {len(hasil.caps)} blok caption")
    print(f"→ Durasi: {total:.2f} detik")
    laporkan_safe_area(caption_bottom)
    for nama, waktu in hasil.cues.items():
        print(f"   {nama:14s} {waktu:6.2f}s")
    print(f"→ Output: {overlay_dir / 'index.html'}")
    print("")
    print("Langkah berikutnya:")
    print("  cd 05-overlay && npx hyperframes lint .")
    print("  cd 05-overlay && npx hyperframes render -o ../06-output/film-silent.mp4")
    return hasil
