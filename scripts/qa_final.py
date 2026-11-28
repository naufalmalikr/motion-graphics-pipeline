#!/usr/bin/env python3
"""qa_final.py — QA otomatis film final (06-output/film-final.mp4).

Yang diperiksa angka, bukan rasa. Script ini tidak bisa mendengar atau
menonton film; ia hanya mengukur kontainer, loudness, frame, dan (opsional)
sinkron kata hasil transkripsi ulang. Manusia tetap yang memutuskan tayang.

Pakai (dari root repo):

    python scripts/qa_final.py --production production/<slug>
    python scripts/qa_final.py --production production/<slug> --colour
    python scripts/qa_final.py --production production/<slug> --sync
    python scripts/qa_final.py --production production/<slug> --json
    python scripts/qa_final.py --production production/<slug> --skip heavy

Output:
    06-output/qa/qa-final.json
    06-output/qa/contact-sheet.jpg
    06-output/qa/caption-crops.jpg   (+ caption-suspect-*.jpg bila ada)

Exit code 1 kalau ada FAIL, 0 kalau PASS/PASS (partial)/WARN. Verdict
``PASS (partial)`` berarti tidak ada FAIL/WARN tetapi ada check yang
``skipped`` (mis. ``--colour``/``--sync`` tidak diminta); nama check yang
dilewati ada di field ``checks_skipped``.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prodpaths import REPO_ROOT, production_root  # noqa: E402

# ---------------------------------------------------------------
# Kontrak film
# ---------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
PIX_FMT = "yuv420p"
COLOUR_TAGS = ("bt709", "bt709", "bt709")  # space, transfer, primaries
AUDIO_CODEC, AUDIO_RATE, AUDIO_CHANNELS = "aac", 48000, 1

LOUDNESS_TARGET = -16.0
LOUDNESS_TOL = 1.0          # LU
TRUE_PEAK_MAX = -1.5        # dBTP
DUR_MIN, DUR_MAX_OK = 58.0, 62.0
DUR_HARD_MAX = 65.0
FRAME_TOL = 2

CAPTION_BAND = (60, 1440, 1020, 1760)   # x1, y1, x2, y2 (1080x1920)
CAPTION_FONT = 50                        # px, sama dengan CSS overlay
CONTACT_FRAMES = 16
COLOUR_SAMPLES = 12
COLOUR_BAND = (20, 175, 250, 250)        # x1, y1, x2, y2 di 270x480
COLOUR_WARN = 18.0
SYNC_P95_MAX = 0.15                      # detik

FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


# ---------------------------------------------------------------
# Util
# ---------------------------------------------------------------
def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def ffprobe_json(path: Path) -> dict:
    hasil = run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_streams", "-show_format", str(path),
    ])
    if hasil.returncode != 0:
        raise RuntimeError(f"ffprobe gagal: {hasil.stderr.strip()}")
    return json.loads(hasil.stdout)


def stream_of(probe: dict, jenis: str) -> dict | None:
    for s in probe.get("streams", []):
        if s.get("codec_type") == jenis:
            return s
    return None


def angka(nilai, default=None):
    try:
        return float(nilai)
    except (TypeError, ValueError):
        return default


def frame_no(detik: float, fps: float = FPS) -> int:
    return max(0, int(round(detik * fps)))


def extract_frames(video: Path, frame_nos: list[int], outdir: Path,
                   prefix: str, scale: str | None = None,
                   ext: str = "png", quality: int = 2) -> list[Path]:
    """Ambil frame berdasarkan nomor frame, satu panggilan ffmpeg."""
    nomor = sorted(set(frame_nos))
    if not nomor:
        return []
    outdir.mkdir(parents=True, exist_ok=True)
    ekspresi = "+".join(f"eq(n\\,{n})" for n in nomor)
    vf = f"select='{ekspresi}'"
    if scale:
        vf += f",scale={scale}"
    pola = outdir / f"{prefix}_%03d.{ext}"
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(video),
        "-vf", vf, "-fps_mode", "passthrough",
    ]
    if ext == "jpg":
        cmd += ["-q:v", str(quality)]
    cmd.append(str(pola))
    hasil = run(cmd)
    if hasil.returncode != 0:
        raise RuntimeError(
            f"ffmpeg gagal mengambil frame: {hasil.stderr.strip()[:400]}")

    file = sorted(outdir.glob(f"{prefix}_*.{ext}"))
    return file[:len(nomor)]


def font(size: int):
    from PIL import ImageFont
    for kandidat in FONT_CANDIDATES:
        if Path(kandidat).is_file():
            return ImageFont.truetype(kandidat, size)
    return ImageFont.load_default()


def label_kotak(draw, xy, teks: str, ukuran: int = 22,
                fg=(255, 255, 255), bg=(0, 0, 0)):
    f = font(ukuran)
    kiri, atas, kanan, bawah = draw.textbbox((0, 0), teks, font=f)
    w, h = kanan - kiri, bawah - atas
    x, y = xy
    draw.rectangle([x, y, x + w + 10, y + h + 6], fill=bg)
    draw.text((x + 5, y + 3 - atas), teks, font=f, fill=fg)


# ---------------------------------------------------------------
# 1. Format kontainer
# ---------------------------------------------------------------
def check_format(video: Path) -> dict:
    probe = ffprobe_json(video)
    v = stream_of(probe, "video")
    a = stream_of(probe, "audio")
    fmt = probe.get("format", {})

    if v is None:
        return {
            "status": "fail",
            "detail": {"error": "tidak ada stream video"},
            "_fail": ["format: file tidak punya stream video"],
        }

    durasi = angka(fmt.get("duration")) or angka(v.get("duration"))
    fps_pecahan = v.get("r_frame_rate", "0/0")
    try:
        fps = float(Fraction(fps_pecahan))
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    frame_aktual = int(angka(v.get("nb_frames"), 0) or 0)
    frame_harap = round(durasi * FPS) if durasi else None

    detail = {
        "codec": v.get("codec_name"),
        "width": v.get("width"),
        "height": v.get("height"),
        "fps": fps_pecahan,
        "pix_fmt": v.get("pix_fmt"),
        "color_space": v.get("color_space"),
        "color_transfer": v.get("color_transfer"),
        "color_primaries": v.get("color_primaries"),
        "duration": round(durasi, 3) if durasi else None,
        "nb_frames": frame_aktual or None,
        "expected_frames": frame_harap,
        "size_bytes": angka(fmt.get("size"), 0),
        "audio_codec": a.get("codec_name") if a else None,
        "audio_sample_rate": int(angka(a.get("sample_rate"), 0)) if a else None,
        "audio_channels": a.get("channels") if a else None,
    }

    fail, warn = [], []
    if detail["codec"] != "h264":
        fail.append(f"format: codec {detail['codec']} bukan h264")
    if (detail["width"], detail["height"]) != (WIDTH, HEIGHT):
        fail.append(
            f"format: ukuran {detail['width']}x{detail['height']} "
            f"bukan {WIDTH}x{HEIGHT}")
    if abs(fps - FPS) > 0.01:
        fail.append(f"format: fps {fps_pecahan} bukan {FPS}/1")
    if detail["pix_fmt"] != PIX_FMT:
        fail.append(f"format: pix_fmt {detail['pix_fmt']} bukan {PIX_FMT}")
    for nama, nilai in zip(
            ("color_space", "color_transfer", "color_primaries"), COLOUR_TAGS):
        if detail[nama] != nilai:
            fail.append(f"format: {nama} {detail[nama]} bukan {nilai}")

    if durasi is None:
        warn.append("format: durasi tidak terbaca")
    elif durasi > DUR_HARD_MAX:
        fail.append(
            f"format: durasi {durasi:.2f}s > {DUR_HARD_MAX:.0f}s (hard fail)")
    elif not (DUR_MIN <= durasi <= DUR_MAX_OK):
        warn.append(
            f"format: durasi {durasi:.2f}s di luar {DUR_MIN:.0f}-"
            f"{DUR_MAX_OK:.0f}s (masih di bawah {DUR_HARD_MAX:.0f}s)")

    if frame_harap is not None:
        if not frame_aktual:
            warn.append("format: nb_frames tidak dilaporkan")
        elif abs(frame_aktual - frame_harap) > FRAME_TOL:
            warn.append(
                f"format: nb_frames {frame_aktual} beda "
                f"{abs(frame_aktual - frame_harap)} dari harapan {frame_harap} "
                f"(toleransi ±{FRAME_TOL})")

    if a is None:
        fail.append("format: tidak ada stream audio")
    else:
        if detail["audio_codec"] != AUDIO_CODEC:
            fail.append(
                f"format: audio {detail['audio_codec']} bukan {AUDIO_CODEC}")
        if detail["audio_sample_rate"] != AUDIO_RATE:
            fail.append(
                f"format: sample rate {detail['audio_sample_rate']} "
                f"bukan {AUDIO_RATE}")
        if detail["audio_channels"] != AUDIO_CHANNELS:
            warn.append(
                f"format: audio {detail['audio_channels']} channel, "
                f"kontrak {AUDIO_CHANNELS} (mono)")

    status = "fail" if fail else ("warn" if warn else "ok")
    return {"status": status, "detail": detail,
            "_fail": fail, "_warn": warn}


# ---------------------------------------------------------------
# 2. Loudness (EBU R128)
# ---------------------------------------------------------------
def check_loudness(video: Path) -> dict:
    hasil = run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(video),
        "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-",
    ])
    if hasil.returncode != 0:
        return {
            "status": "warn",
            "detail": {"error": hasil.stderr.strip()[-400:]},
            "_warn": ["loudness: pengukuran ebur128 gagal"],
        }

    teks = hasil.stderr
    cocok_i = re.findall(r"I:\s+(-?\d+(?:\.\d+)?)\s+LUFS", teks)
    cocok_tp = re.findall(r"Peak:\s+(-?\d+(?:\.\d+)?|-inf)\s+dBFS", teks)

    if not cocok_i or not cocok_tp:
        return {
            "status": "warn",
            "detail": {"error": "I/Peak tidak ditemukan di output ebur128"},
            "_warn": ["loudness: angka I/Peak tidak terbaca"],
        }

    terpadu = float(cocok_i[-1])
    true_peak = None if cocok_tp[-1] == "-inf" else float(cocok_tp[-1])

    detail = {
        "integrated_lufs": terpadu,
        "true_peak_dbtp": true_peak,
        "target_lufs": LOUDNESS_TARGET,
        "tolerance_lu": LOUDNESS_TOL,
        "true_peak_max_dbtp": TRUE_PEAK_MAX,
    }

    fail, warn = [], []
    if abs(terpadu - LOUDNESS_TARGET) > LOUDNESS_TOL:
        fail.append(
            f"loudness: integrated {terpadu:.1f} LUFS di luar "
            f"{LOUDNESS_TARGET:.0f}±{LOUDNESS_TOL:.0f} LU")
    if true_peak is not None and true_peak > TRUE_PEAK_MAX:
        fail.append(
            f"loudness: true peak {true_peak:.1f} dBTP > {TRUE_PEAK_MAX:.1f} dBTP")

    status = "fail" if fail else ("warn" if warn else "ok")
    return {"status": status, "detail": detail,
            "_fail": fail, "_warn": warn}


# ---------------------------------------------------------------
# 3. Contact sheet
# ---------------------------------------------------------------
def check_contact_sheet(video: Path, durasi: float, qa_dir: Path,
                        jumlah: int = CONTACT_FRAMES) -> dict:
    from PIL import Image, ImageDraw

    jumlah = max(12, min(16, jumlah))
    if durasi <= 0:
        return {
            "status": "warn", "detail": {"error": "durasi tidak valid"},
            "_warn": ["contact_sheet: durasi tidak valid"],
        }

    waktu = [0.5 + i * (durasi - 1.0) / (jumlah - 1) for i in range(jumlah)]
    nomor = [frame_no(t) for t in waktu]

    with tempfile.TemporaryDirectory(prefix="qa-sheet-") as tmp:
        try:
            file = extract_frames(Path(video), nomor, Path(tmp), "sheet",
                                  scale="270:480", ext="jpg", quality=2)
        except RuntimeError as e:
            return {
                "status": "warn", "detail": {"error": str(e)},
                "_warn": ["contact_sheet: frame tidak bisa diambil"],
            }

        if not file:
            return {
                "status": "warn", "detail": {"error": "0 frame"},
                "_warn": ["contact_sheet: 0 frame diambil"],
            }

        kolom = 4
        pad = 8
        baris = math.ceil(len(file) / kolom)
        lebar = kolom * 270 + (kolom + 1) * pad
        tinggi = baris * 480 + (baris + 1) * pad
        sheet = Image.new("RGB", (lebar, tinggi), (18, 18, 20))
        gambar = ImageDraw.Draw(sheet)

        for i, path in enumerate(file):
            with Image.open(path) as im:
                thumb = im.convert("RGB")
                if thumb.size != (270, 480):
                    thumb = thumb.resize((270, 480))
            x = pad + (i % kolom) * (270 + pad)
            y = pad + (i // kolom) * (480 + pad)
            sheet.paste(thumb, (x, y))
            detik = waktu[i] if i < len(waktu) else i
            label_kotak(gambar, (x + 6, y + 6), f"{detik:.1f}s",
                        ukuran=20)

        out = qa_dir / "contact-sheet.jpg"
        qa_dir.mkdir(parents=True, exist_ok=True)
        sheet.save(out, quality=88, optimize=True)

    return {
        "status": "ok",
        "detail": {
            "file": rel(out),
            "frames": len(file),
            "columns": 4,
            "thumb": "270x480",
            "quality": 88,
            "timestamps": [round(t, 2) for t in waktu[:len(file)]],
        },
        "_fail": [], "_warn": [],
    }


# ---------------------------------------------------------------
# 4. Caption crops
# ---------------------------------------------------------------
def _kotak_caption(arr) -> list[int] | None:
    """Bounding box kotak caption (gelap netral) relatif terhadap band.

    Latar film bisa gelap dan berwarna; kotak caption punya isi hampir
    hitam netral (rgba(18,18,20,.94)). Jadi yang dicari bukan "gelap"
    saja, tapi gelap DAN netral, dengan luas minimum.
    """
    import numpy as np
    if arr.ndim == 3:
        mx = arr.max(axis=2)
        mn = arr.min(axis=2)
        mask = (mx < 60) & ((mx - mn) < 14)
    else:
        mask = arr < 60
    if mask.mean() < 0.05:
        return None
    rows = np.where(mask.sum(axis=1) > 50)[0]
    cols = np.where(mask.sum(axis=0) > 50)[0]
    if not len(rows) or not len(cols):
        return None
    return [int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1]


def check_caption_crops(video: Path, durasi: float, qa_dir: Path) -> dict:
    from PIL import Image, ImageDraw
    import numpy as np

    x1, y1, x2, y2 = CAPTION_BAND
    lebar, tinggi = x2 - x1, y2 - y1

    if durasi <= 0:
        return {
            "status": "warn", "detail": {"error": "durasi tidak valid"},
            "_warn": ["caption_crops: durasi tidak valid"],
        }

    acak = random.Random(20261126)
    batas = max(1.0, durasi - 5.5)
    kandidat_acak = [acak.uniform(1.5, batas) for _ in range(2)]
    titik = [
        ("hook", 1.0, True),
        ("tengah", durasi / 2, True),
        ("akhir", max(1.0, durasi - 5.2), True),
        ("acak-1", kandidat_acak[0], True),
        ("acak-2", kandidat_acak[1], True),
        ("setelah-hilang", max(0.5, durasi - 2.8), False),
    ]

    nomor = [frame_no(t) for _, t, _ in titik]

    with tempfile.TemporaryDirectory(prefix="qa-caption-") as tmp:
        try:
            file = extract_frames(Path(video), nomor, Path(tmp), "cap",
                                  ext="png")
        except RuntimeError as e:
            return {
                "status": "warn", "detail": {"error": str(e)},
                "_warn": ["caption_crops: frame tidak bisa diambil"],
            }

        if not file:
            return {
                "status": "warn", "detail": {"error": "0 frame"},
                "_warn": ["caption_crops: 0 frame diambil"],
            }

        # extract_frames mengembalikan file terurut nomor frame, sedangkan
        # `titik` tidak selalu urut (ada titik acak). Petakan ulang supaya
        # label waktu tidak tertukar dengan frame.
        peta = dict(zip(sorted(set(nomor)), file))
        file = [peta[n] for n in nomor if n in peta]

        info_frame, catatan, suspect = [], [], []
        gap = 8
        strip = Image.new(
            "RGB", (lebar, len(file) * (tinggi + gap) + gap), (18, 18, 20))
        gambar = ImageDraw.Draw(strip)

        for i, path in enumerate(file):
            with Image.open(path) as im:
                crop = im.convert("RGB").crop(CAPTION_BAND)
            arr = np.asarray(crop)
            bbox = _kotak_caption(arr)
            label, detik, harus_ada = titik[i]

            ada = bbox is not None
            alasan = []
            if harus_ada and not ada:
                alasan.append("caption tidak terdeteksi")
            if bbox is not None:
                bx1, by1, bx2, by2 = bbox
                if by1 <= 1 or by2 >= tinggi - 1:
                    alasan.append("caption menyentuh tepi band")
                if bx1 <= 1 or bx2 >= lebar - 1:
                    alasan.append("caption menyentuh tepi horizontal")
            if not harus_ada and ada:
                alasan.append("caption masih terlihat setelah seharusnya hilang")

            if alasan:
                nama = f"caption-suspect-{label}.jpg"
                crop.save(qa_dir / nama, quality=90)
                suspect.append({"frame": label, "file": nama,
                                "alasan": alasan})
                catatan.append(f"caption_crops: {label} — {', '.join(alasan)}")

            info_frame.append({
                "frame": label,
                "t": round(detik, 2),
                "expect_caption": harus_ada,
                "has_caption": ada,
                # bbox relatif band, lalu absolut di frame 1080x1920
                "bbox_band": bbox,
                "bbox_frame": (
                    [x1 + bbox[0], y1 + bbox[1],
                     x1 + bbox[2], y1 + bbox[3]] if bbox else None),
                "suspect": bool(alasan),
            })

            y = gap + i * (tinggi + gap)
            strip.paste(crop, (0, y))
            teks = f"{label} {detik:.1f}s"
            label_kotak(gambar, (6, y + 6), teks, ukuran=22,
                        fg=(255, 255, 255), bg=(0, 0, 0))
            if bbox:
                gambar.rectangle(
                    [bbox[0], y + bbox[1], bbox[2], y + bbox[3]],
                    outline=(255, 60, 60), width=2)

        out = qa_dir / "caption-crops.jpg"
        qa_dir.mkdir(parents=True, exist_ok=True)
        strip.save(out, quality=88, optimize=True)

    detail = {
        "file": rel(out),
        "band": list(CAPTION_BAND),
        "caption_font_px": CAPTION_FONT,
        "frames": info_frame,
        "suspects": suspect,
    }

    warn = catatan
    status = "warn" if warn else "ok"
    return {"status": status, "detail": detail, "_fail": [], "_warn": warn}


# ---------------------------------------------------------------
# 5. Sinkron kata (opsional, --sync)
# ---------------------------------------------------------------
_WHISPER: dict = {}


def _muat_whisper():
    from faster_whisper import WhisperModel

    if _WHISPER.get("model") is not None:
        return _WHISPER["model"], _WHISPER["device"]

    model = None
    device = None
    try:
        model = WhisperModel("small", device="cuda", compute_type="float16")
        device = "cuda/float16"
    except Exception:
        model = WhisperModel("small", device="cpu", compute_type="int8")
        device = "cpu/int8"

    _WHISPER["model"] = model
    _WHISPER["device"] = device
    return model, device


def _transkrip(video: Path) -> tuple[list[dict], dict]:
    model, device = _muat_whisper()
    segments, info = model.transcribe(
        str(video), language="id", word_timestamps=True,
        beam_size=5, condition_on_previous_text=False,
    )
    kata = []
    for seg in segments:
        for w in (seg.words or []):
            teks = (w.word or "").strip()
            if not teks:
                continue
            kata.append({"word": teks,
                         "start": float(w.start),
                         "end": float(w.end)})
    meta = {
        "device": device,
        "language": getattr(info, "language", None),
        "language_probability": round(
            float(getattr(info, "language_probability", 0.0)), 3),
        "duration": round(float(getattr(info, "duration", 0.0)), 2),
    }
    return kata, meta


def check_sync(video: Path, root: Path) -> dict:
    words_path = root / "04-audio" / "words.json"
    naskah_path = root / "01-riset" / "naskah.txt"

    if not words_path.is_file():
        return {
            "status": "skipped",
            "detail": {"reason": f"{rel(words_path)} tidak ada"},
            "_warn": ["sync: words.json tidak ada — dilewati"],
        }

    try:
        from faster_whisper import WhisperModel  # noqa: F401
    except ImportError:
        return {
            "status": "skipped",
            "detail": {"reason": "faster-whisper tidak terpasang"},
            "_warn": ["sync: faster-whisper tidak terpasang — dilewati"],
        }

    if not naskah_path.is_file():
        return {
            "status": "skipped",
            "detail": {"reason": f"{rel(naskah_path)} tidak ada"},
            "_warn": ["sync: naskah.txt tidak ada — dilewati"],
        }

    # align_captions menghitung production_root() saat diimpor; arahkan dulu.
    os.environ.setdefault("MGP_PRODUCTION", str(root))
    from align_captions import (  # noqa: E402
        muat_words, normalisasi, sejajarkan, selaraskan, token_naskah,
    )

    naskah = naskah_path.read_text(encoding="utf-8").strip()
    # Schema baru (dict) harus dinormalkan ke list dulu; selaraskan() dan
    # token_transkrip() hanya menerima list kata.
    words_json, _ = muat_words(words_path)
    asr_words, meta = _transkrip(video)

    if not asr_words:
        return {
            "status": "warn",
            "detail": {"reason": "ASR tidak menghasilkan kata", **meta},
            "_warn": ["sync: ASR tidak menghasilkan kata"],
        }

    kata_kontrak = selaraskan(naskah, words_json)
    kata_asr = selaraskan(naskah, asr_words)
    asli = token_naskah(naskah)

    # Hanya bandingkan kata yang benar-benar cocok di kedua sisi, supaya
    # kata hasil interpolasi tidak menambah derau.
    def indeks_cocok(kata: list[dict]) -> set[int]:
        a = [normalisasi(w) for w in asli]
        b = [normalisasi(w.get("word", "")) for w in kata]
        return {i for i, _ in sejajarkan(a, b)}

    cocok = indeks_cocok(words_json) & indeks_cocok(asr_words)
    if len(cocok) < 20:
        cocok = set(range(len(asli)))

    selisih = []
    for i in sorted(cocok):
        if i >= len(kata_kontrak) or i >= len(kata_asr):
            continue
        asr = kata_asr[i]["start"]
        kontrak = kata_kontrak[i]["start"]
        selisih.append({
            "word": asli[i],
            "words_json_start": round(kontrak, 3),
            "asr_start": round(asr, 3),
            "diff": round(asr - kontrak, 3),
            "abs": round(abs(asr - kontrak), 4),
        })

    if not selisih:
        return {
            "status": "warn",
            "detail": {"reason": "tidak ada kata yang bisa dibandingkan"},
            "_warn": ["sync: tidak ada kata yang bisa dibandingkan"],
        }

    nilai = sorted(d["abs"] for d in selisih)
    median = nilai[len(nilai) // 2] if len(nilai) % 2 else (
        (nilai[len(nilai) // 2 - 1] + nilai[len(nilai) // 2]) / 2)
    p95 = nilai[max(0, math.ceil(0.95 * len(nilai)) - 1)]
    terburuk = sorted(selisih, key=lambda d: d["abs"], reverse=True)[:10]

    fail = []
    if p95 > SYNC_P95_MAX:
        fail.append(
            f"sync: p95 selisih {p95:.3f}s > {SYNC_P95_MAX:.2f}s")

    detail = {
        "words_compared": len(selisih),
        "words_json": len(words_json),
        "asr_words": len(asr_words),
        "median_abs": round(median, 4),
        "p95_abs": round(p95, 4),
        "max_abs": round(nilai[-1], 4),
        "threshold_p95": SYNC_P95_MAX,
        "worst": terburuk,
        **meta,
    }
    return {
        "status": "fail" if fail else "ok",
        "detail": detail, "_fail": fail, "_warn": [],
    }


# ---------------------------------------------------------------
# 6. Warna final vs plat (opsional, --colour)
# ---------------------------------------------------------------
def check_colour(video: Path, root: Path, durasi: float) -> dict:
    import numpy as np
    from PIL import Image

    plate = root / "05-overlay" / "assets" / "plate.mp4"
    if not plate.is_file():
        return {
            "status": "skipped",
            "detail": {"reason": f"{rel(plate)} tidak ada"},
            "_warn": ["colour: plate.mp4 tidak ada — dilewati"],
        }
    if durasi <= 0:
        return {
            "status": "skipped", "detail": {"reason": "durasi tidak valid"},
            "_warn": ["colour: durasi tidak valid — dilewati"],
        }

    waktu = [durasi * (i + 0.5) / COLOUR_SAMPLES
             for i in range(COLOUR_SAMPLES)]
    nomor = [frame_no(t) for t in waktu]
    x1, y1, x2, y2 = COLOUR_BAND

    with tempfile.TemporaryDirectory(prefix="qa-colour-") as tmp:
        tmp = Path(tmp)
        try:
            file_final = extract_frames(
                video, nomor, tmp / "final", "c", scale="270:480",
                ext="jpg", quality=2)
            file_plat = extract_frames(
                plate, nomor, tmp / "plat", "c", scale="270:480",
                ext="jpg", quality=2)
        except RuntimeError as e:
            return {
                "status": "warn", "detail": {"error": str(e)},
                "_warn": ["colour: frame tidak bisa diambil"],
            }

        jumlah = min(len(file_final), len(file_plat))
        if jumlah == 0:
            return {
                "status": "warn", "detail": {"error": "0 frame"},
                "_warn": ["colour: 0 frame diambil"],
            }

        sampel = []
        for i in range(jumlah):
            with Image.open(file_final[i]) as a, Image.open(file_plat[i]) as b:
                fa = np.asarray(a.convert("RGB"), dtype=np.int16)
                fb = np.asarray(b.convert("RGB"), dtype=np.int16)
            beda = np.abs(fa[y1:y2, x1:x2] - fb[y1:y2, x1:x2]).mean()
            sampel.append({
                "t": round(waktu[i], 2),
                "mean_abs_diff": round(float(beda), 2),
            })

    rata = sum(s["mean_abs_diff"] for s in sampel) / len(sampel)
    nilai = sorted(s["mean_abs_diff"] for s in sampel)
    median = nilai[len(nilai) // 2] if len(nilai) % 2 else (
        (nilai[len(nilai) // 2 - 1] + nilai[len(nilai) // 2]) / 2)
    maks = nilai[-1]
    detail = {
        "plate": rel(plate),
        "samples": len(sampel),
        "band": [x1, y1, x2, y2],
        "band_note": "koordinat di frame 270x480 (downscale)",
        "mean_abs_diff": round(rata, 2),
        "median_abs_diff": round(median, 2),
        "min_abs_diff": nilai[0],
        "max_abs_diff": maks,
        "threshold_warn": COLOUR_WARN,
        "per_sample": sampel,
    }
    warn = []
    if rata > COLOUR_WARN:
        warn.append(
            f"colour: mean diff {rata:.1f} > {COLOUR_WARN:.0f} "
            f"(0-255) di band tengah; median {median:.1f}, "
            f"min {nilai[0]:.1f} (selisih tinggi biasanya karena overlay)")
    return {
        "status": "warn" if warn else "ok",
        "detail": detail, "_fail": [], "_warn": warn,
    }


# ---------------------------------------------------------------
# Verdict
# ---------------------------------------------------------------
def checks_skipped(checks: dict) -> list[str]:
    """Nama check yang statusnya ``skipped`` (mis. colour/sync tidak diminta)."""
    return [nama for nama, cek in checks.items()
            if cek.get("status") == "skipped"]


def hitung_verdict(checks: dict) -> str:
    """Verdict murni dari status/_fail/_warn tiap check.

    - ``FAIL`` kalau ada check fail atau pesan ``_fail``.
    - ``WARN`` kalau ada check warn atau pesan ``_warn``.
    - ``PASS (partial)`` kalau ada check ``skipped`` tetapi sisanya ok.
    - ``PASS`` kalau semua check ok.
    """
    fail = [pesan for cek in checks.values() for pesan in cek.get("_fail", [])]
    warn = [pesan for cek in checks.values() for pesan in cek.get("_warn", [])]
    if fail or any(cek.get("status") == "fail" for cek in checks.values()):
        return "FAIL"
    if warn or any(cek.get("status") == "warn" for cek in checks.values()):
        return "WARN"
    if checks_skipped(checks):
        return "PASS (partial)"
    return "PASS"


# ---------------------------------------------------------------
# CLI
# ---------------------------------------------------------------
def pilih_video(root: Path) -> Path:
    out = root / "06-output"
    final = out / "film-final.mp4"
    lama = out / "film.mp4"
    if final.is_file():
        return final
    if lama.is_file():
        print("i  film-final.mp4 tidak ada — memakai 06-output/film.mp4",
              file=sys.stderr)
        return lama
    raise SystemExit(
        "ERROR: video final tidak ditemukan.\n"
        f"  dicari: {rel(final)}\n"
        f"          {rel(lama)}\n"
        "Render & mux dulu: python run.py --only 7 && python run.py --only 8"
    )


def main() -> int:
    p = argparse.ArgumentParser(
        description="QA film final: format, loudness, contact sheet, "
                    "caption, sinkron, warna.")
    p.add_argument("--production", help="folder production/<slug>")
    p.add_argument("--sync", action="store_true",
                   help="transkripsi ulang audio final, bandingkan words.json")
    p.add_argument("--colour", action="store_true",
                   help="bandingkan frame final dengan frame plat")
    p.add_argument("--json", action="store_true",
                   help="cetak JSON ke stdout (tetap menulis file)")
    p.add_argument("--skip", action="append", default=[],
                   help="lewati check: heavy, sync, colour "
                        "(boleh diulang / dipisah koma)")
    p.add_argument("--frames", type=int, default=CONTACT_FRAMES,
                   help="jumlah frame contact sheet (12-16, default 16)")
    args = p.parse_args()

    # production_root() membaca --production dari sys.argv; aman di sini.
    root = production_root()
    lewati = {s.strip().lower() for item in args.skip
              for s in item.split(",") if s.strip()}
    video = pilih_video(root)
    qa_dir = root / "06-output" / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)

    probe = ffprobe_json(video)
    durasi = angka(probe.get("format", {}).get("duration"), 0.0) or 0.0

    checks: dict[str, dict] = {}
    checks["format"] = check_format(video)
    checks["loudness"] = check_loudness(video)
    checks["contact_sheet"] = check_contact_sheet(
        video, durasi, qa_dir, args.frames)
    checks["caption_crops"] = check_caption_crops(video, durasi, qa_dir)

    if "sync" in lewati or "heavy" in lewati:
        checks["sync"] = {
            "status": "skipped",
            "detail": {"reason": "dilewati (--skip)"},
            "_fail": [], "_warn": [],
        }
    elif args.sync:
        checks["sync"] = check_sync(video, root)
    else:
        checks["sync"] = {
            "status": "skipped",
            "detail": {"reason": "tidak diminta (pakai --sync)"},
            "_fail": [], "_warn": [],
        }

    if "colour" in lewati or "heavy" in lewati:
        checks["colour"] = {
            "status": "skipped",
            "detail": {"reason": "dilewati (--skip)"},
            "_fail": [], "_warn": [],
        }
    elif args.colour:
        checks["colour"] = check_colour(video, root, durasi)
    else:
        checks["colour"] = {
            "status": "skipped",
            "detail": {"reason": "tidak diminta (pakai --colour)"},
            "_fail": [], "_warn": [],
        }

    verdict = hitung_verdict(checks)
    dilewati = checks_skipped(checks)

    fail, warn = [], []
    for nama, cek in checks.items():
        fail.extend(cek.pop("_fail", []))
        warn.extend(cek.pop("_warn", []))

    hasil = {
        "production": rel(root),
        "video": rel(video),
        "generated_at": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "checks": checks,
        "checks_skipped": dilewati,
        "verdict": verdict,
        "fail": fail,
        "warn": warn,
    }

    json_path = qa_dir / "qa-final.json"
    json_path.write_text(
        json.dumps(hasil, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")

    if args.json:
        print(json.dumps(hasil, indent=2, ensure_ascii=False))
        return 1 if verdict == "FAIL" else 0

    # -----------------------------------------------------------
    # Tabel ringkas
    # -----------------------------------------------------------
    tanda = {"ok": "[ok]  ", "warn": "[warn]", "fail": "[fail]",
             "skipped": "[skip]"}
    ringkas = {
        "format": lambda d: (
            f"{d.get('codec')} {d.get('width')}x{d.get('height')} "
            f"{d.get('fps')} {d.get('pix_fmt')} "
            f"{d.get('color_space')}/{d.get('color_transfer')}/"
            f"{d.get('color_primaries')} | "
            f"{d.get('duration')}s {d.get('nb_frames')}f | "
            f"{d.get('audio_codec')} {d.get('audio_sample_rate')}Hz "
            f"{d.get('audio_channels')}ch"),
        "loudness": lambda d: (
            f"I={d.get('integrated_lufs')} LUFS "
            f"(target {LOUDNESS_TARGET:.0f}±{LOUDNESS_TOL:.0f}), "
            f"TP={d.get('true_peak_dbtp')} dBTP "
            f"(maks {TRUE_PEAK_MAX:.1f})"),
        "contact_sheet": lambda d: (
            f"{d.get('frames', 0)} frame -> {d.get('file')}"),
        "caption_crops": lambda d: (
            f"band {d.get('band')} -> {d.get('file')}"
            + (f", {len(d.get('suspects', []))} suspect"
               if d.get("suspects") else ", tidak ada suspect")),
        "sync": lambda d: (
            f"{d.get('words_compared', 0)} kata, "
            f"median {d.get('median_abs')}s, p95 {d.get('p95_abs')}s "
            f"(maks {SYNC_P95_MAX:.2f})"
            if "p95_abs" in d else d.get("reason", "")),
        "colour": lambda d: (
            f"mean diff {d.get('mean_abs_diff')} / maks "
            f"{d.get('max_abs_diff')} (0-255)"
            if "mean_abs_diff" in d else d.get("reason", "")),
    }

    print(f"QA final — {rel(root)}")
    print(f"video     {rel(video)}")
    for nama, cek in checks.items():
        detail = cek.get("detail", {})
        teks = ringkas.get(nama, lambda d: "")(detail)
        print(f"  {tanda.get(cek['status'], '[?]   ')} {nama:<14} {teks}")

    for pesan in fail:
        print(f"  FAIL  {pesan}")
    for pesan in warn:
        print(f"  WARN  {pesan}")

    print(f"VERDICT   {verdict}")
    print(f"JSON      {rel(json_path)}")
    return 1 if verdict == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
