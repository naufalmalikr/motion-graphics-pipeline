#!/usr/bin/env python3
"""qa_final.py — automated QA for the final film (06-output/film-final.mp4).

It checks numbers, not feel. This script cannot hear or watch the film; it
only measures the container, loudness, frames, and (optionally) word sync
from a fresh transcript. The human still decides whether to publish.

Usage (from the repo root):

    python scripts/qa_final.py --production production/<slug>
    python scripts/qa_final.py --production production/<slug> --colour
    python scripts/qa_final.py --production production/<slug> --sync
    python scripts/qa_final.py --production production/<slug> --json
    python scripts/qa_final.py --production production/<slug> --skip heavy

Output:
    06-output/qa/qa-final.json
    06-output/qa/contact-sheet.jpg
    06-output/qa/caption-crops.jpg   (+ caption-suspect-*.jpg when present)

Exit code 1 on any FAIL, 0 on PASS/PASS (partial)/WARN. The verdict
``PASS (partial)`` means there is no FAIL/WARN but some check was
``skipped`` (e.g. ``--colour``/``--sync`` not requested); the names of the
skipped checks are in the ``checks_skipped`` field.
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
import duration_contract  # noqa: E402
from prodpaths import REPO_ROOT, production_root  # noqa: E402

# ---------------------------------------------------------------
# Film contract
# ---------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
PIX_FMT = "yuv420p"
COLOUR_TAGS = ("bt709", "bt709", "bt709")  # space, transfer, primaries
AUDIO_CODEC, AUDIO_RATE, AUDIO_CHANNELS = "aac", 48000, 1

LOUDNESS_TARGET = -16.0
LOUDNESS_TOL = 1.0          # LU
TRUE_PEAK_MAX = -1.5        # dBTP
DUR_MIN = duration_contract.DUR_MIN
DUR_NORMAL_MAX = duration_contract.DUR_NORMAL_MAX
DUR_WARN_MAX = duration_contract.DUR_WARN_MAX
DUR_LONG_MAX = duration_contract.DUR_LONG_MAX
FRAME_TOL = 2

CAPTION_BAND = (60, 1440, 1020, 1760)   # x1, y1, x2, y2 (1080x1920)
CAPTION_FONT = 50                        # px, same as the overlay CSS
CONTACT_FRAMES = 16
COLOUR_SAMPLES = 12
COLOUR_BAND = (20, 175, 250, 250)        # x1, y1, x2, y2 in 270x480
COLOUR_WARN = 18.0
SYNC_P95_MAX = 0.15                      # seconds

FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
)


# ---------------------------------------------------------------
# Utils
# ---------------------------------------------------------------
def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def ffprobe_json(path: Path) -> dict:
    result = run([
        "ffprobe", "-v", "error", "-print_format", "json",
        "-show_streams", "-show_format", str(path),
    ])
    if result.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {result.stderr.strip()}")
    return json.loads(result.stdout)


def stream_of(probe: dict, kind: str) -> dict | None:
    for s in probe.get("streams", []):
        if s.get("codec_type") == kind:
            return s
    return None


def number(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def frame_number(seconds: float, fps: float = FPS) -> int:
    return max(0, int(round(seconds * fps)))


def extract_frames(video: Path, frame_nos: list[int], outdir: Path,
                   prefix: str, scale: str | None = None,
                   ext: str = "png", quality: int = 2) -> list[Path]:
    """Extract frames by frame number in a single ffmpeg call."""
    number_2 = sorted(set(frame_nos))
    if not number_2:
        return []
    outdir.mkdir(parents=True, exist_ok=True)
    ekspresi = "+".join(f"eq(n\\,{n})" for n in number_2)
    vf = f"select='{ekspresi}'"
    if scale:
        vf += f",scale={scale}"
    pattern = outdir / f"{prefix}_%03d.{ext}"
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(video),
        "-vf", vf, "-fps_mode", "passthrough",
    ]
    if ext == "jpg":
        cmd += ["-q:v", str(quality)]
    cmd.append(str(pattern))
    result = run(cmd)
    if result.returncode != 0:
        raise RuntimeError(
            f"ffmpeg failed to extract frames: {result.stderr.strip()[:400]}")

    file = sorted(outdir.glob(f"{prefix}_*.{ext}"))
    return file[:len(number_2)]


def font(size: int):
    from PIL import ImageFont
    for candidates in FONT_CANDIDATES:
        if Path(candidates).is_file():
            return ImageFont.truetype(candidates, size)
    return ImageFont.load_default()


def label_box(draw, xy, text: str, size_2: int = 22,
                fg=(255, 255, 255), bg=(0, 0, 0)):
    f = font(size_2)
    left, top, right, bottom = draw.textbbox((0, 0), text, font=f)
    w, h = right - left, bottom - top
    x, y = xy
    draw.rectangle([x, y, x + w + 10, y + h + 6], fill=bg)
    draw.text((x + 5, y + 3 - top), text, font=f, fill=fg)


# ---------------------------------------------------------------
# 1. Container format
# ---------------------------------------------------------------
def check_format(video: Path) -> dict:
    probe = ffprobe_json(video)
    v = stream_of(probe, "video")
    a = stream_of(probe, "audio")
    fmt = probe.get("format", {})

    if v is None:
        return {
            "status": "fail",
            "detail": {"error": "no video stream"},
            "_fail": ["format: file has no video stream"],
        }

    duration = number(fmt.get("duration")) or number(v.get("duration"))
    fps_pecahan = v.get("r_frame_rate", "0/0")
    try:
        fps = float(Fraction(fps_pecahan))
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    frame_aktual = int(number(v.get("nb_frames"), 0) or 0)
    frame_harap = round(duration * FPS) if duration else None

    detail = {
        "codec": v.get("codec_name"),
        "width": v.get("width"),
        "height": v.get("height"),
        "fps": fps_pecahan,
        "pix_fmt": v.get("pix_fmt"),
        "color_space": v.get("color_space"),
        "color_transfer": v.get("color_transfer"),
        "color_primaries": v.get("color_primaries"),
        "duration": round(duration, 3) if duration else None,
        "nb_frames": frame_aktual or None,
        "expected_frames": frame_harap,
        "size_bytes": number(fmt.get("size"), 0),
        "audio_codec": a.get("codec_name") if a else None,
        "audio_sample_rate": int(number(a.get("sample_rate"), 0)) if a else None,
        "audio_channels": a.get("channels") if a else None,
    }

    fail, warn = [], []
    if detail["codec"] != "h264":
        fail.append(f"format: codec {detail['codec']} is not h264")
    if (detail["width"], detail["height"]) != (WIDTH, HEIGHT):
        fail.append(
            f"format: size {detail['width']}x{detail['height']} "
            f"is not {WIDTH}x{HEIGHT}")
    if abs(fps - FPS) > 0.01:
        fail.append(f"format: fps {fps_pecahan} is not {FPS}/1")
    if detail["pix_fmt"] != PIX_FMT:
        fail.append(f"format: pix_fmt {detail['pix_fmt']} is not {PIX_FMT}")
    for name, value in zip(
            ("color_space", "color_transfer", "color_primaries"), COLOUR_TAGS):
        if detail[name] != value:
            fail.append(f"format: {name} {detail[name]} is not {value}")

    if duration is None:
        warn.append("format: duration unreadable")
    else:
        duration_band = duration_contract.band(duration)
        if duration_band == "fail":
            fail.append(
                f"format: duration {duration_contract.detail(duration)}")
        elif duration_band in ("warn", "long"):
            warn.append(
                f"format: duration {duration_contract.detail(duration)}")

    if frame_harap is not None:
        if not frame_aktual:
            warn.append("format: nb_frames not reported")
        elif abs(frame_aktual - frame_harap) > FRAME_TOL:
            warn.append(
                f"format: nb_frames {frame_aktual} differs "
                f"by {abs(frame_aktual - frame_harap)} from expected {frame_harap} "
                f"(tolerance ±{FRAME_TOL})")

    if a is None:
        fail.append("format: no audio stream")
    else:
        if detail["audio_codec"] != AUDIO_CODEC:
            fail.append(
                f"format: audio {detail['audio_codec']} is not {AUDIO_CODEC}")
        if detail["audio_sample_rate"] != AUDIO_RATE:
            fail.append(
                f"format: sample rate {detail['audio_sample_rate']} "
                f"is not {AUDIO_RATE}")
        if detail["audio_channels"] != AUDIO_CHANNELS:
            warn.append(
                f"format: audio {detail['audio_channels']} channels, "
                f"contract {AUDIO_CHANNELS} (mono)")

    status = "fail" if fail else ("warn" if warn else "ok")
    return {"status": status, "detail": detail,
            "_fail": fail, "_warn": warn}


# ---------------------------------------------------------------
# 2. Loudness (EBU R128)
# ---------------------------------------------------------------
def check_loudness(video: Path) -> dict:
    result = run([
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(video),
        "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-",
    ])
    if result.returncode != 0:
        return {
            "status": "warn",
            "detail": {"error": result.stderr.strip()[-400:]},
            "_warn": ["loudness: ebur128 measurement failed"],
        }

    text = result.stderr
    cocok_i = re.findall(r"I:\s+(-?\d+(?:\.\d+)?)\s+LUFS", text)
    cocok_tp = re.findall(r"Peak:\s+(-?\d+(?:\.\d+)?|-inf)\s+dBFS", text)

    if not cocok_i or not cocok_tp:
        return {
            "status": "warn",
            "detail": {"error": "I/Peak not found in ebur128 output"},
            "_warn": ["loudness: I/Peak values unreadable"],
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
            f"loudness: integrated {terpadu:.1f} LUFS outside "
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
def check_contact_sheet(video: Path, duration: float, qa_dir: Path,
                        count: int = CONTACT_FRAMES) -> dict:
    from PIL import Image, ImageDraw

    count = max(12, min(16, count))
    if duration <= 0:
        return {
            "status": "warn", "detail": {"error": "invalid duration"},
            "_warn": ["contact_sheet: invalid duration"],
        }

    time = [0.5 + i * (duration - 1.0) / (count - 1) for i in range(count)]
    number_2 = [frame_number(t) for t in time]

    with tempfile.TemporaryDirectory(prefix="qa-sheet-") as tmp:
        try:
            file = extract_frames(Path(video), number_2, Path(tmp), "sheet",
                                  scale="270:480", ext="jpg", quality=2)
        except RuntimeError as e:
            return {
                "status": "warn", "detail": {"error": str(e)},
                "_warn": ["contact_sheet: frames could not be extracted"],
            }

        if not file:
            return {
                "status": "warn", "detail": {"error": "0 frames"},
                "_warn": ["contact_sheet: 0 frames extracted"],
            }

        column = 4
        pad = 8
        line = math.ceil(len(file) / column)
        width = column * 270 + (column + 1) * pad
        height = line * 480 + (line + 1) * pad
        sheet = Image.new("RGB", (width, height), (18, 18, 20))
        image = ImageDraw.Draw(sheet)

        for i, path in enumerate(file):
            with Image.open(path) as im:
                thumb = im.convert("RGB")
                if thumb.size != (270, 480):
                    thumb = thumb.resize((270, 480))
            x = pad + (i % column) * (270 + pad)
            y = pad + (i // column) * (480 + pad)
            sheet.paste(thumb, (x, y))
            seconds = time[i] if i < len(time) else i
            label_box(image, (x + 6, y + 6), f"{seconds:.1f}s",
                        size_2=20)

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
            "timestamps": [round(t, 2) for t in time[:len(file)]],
        },
        "_fail": [], "_warn": [],
    }


# ---------------------------------------------------------------
# 4. Caption crops
# ---------------------------------------------------------------
def _box_caption(arr) -> list[int] | None:
    """Bounding box of the caption text relative to the band.

    Two approved styles must both register:

    - **boxed**: a nearly black neutral fill (rgba(18,18,20,.94)) — old films;
    - **outline** (current house style): bronze #a97142 glyphs for unspoken
      words and gold #e8b923 for spoken ones, with a 6 px obsidian stroke
      and no background box. Looking only for the dark box made every caption
      of an outline film read as "not detected", which is a false warning,
      not a missing caption.

    So: count a pixel when it is dark-neutral OR warm (gold/bronze). Both are
    distinctive against the bright-silver plate (#e9ebee).
    """
    import numpy as np
    if arr.ndim == 3:
        mx = arr.max(axis=2)
        mn = arr.min(axis=2)
        dark_neutral = (mx < 60) & ((mx - mn) < 14)
        # Warm ink: bronze (unspoken) and gold (spoken) are both much warmer
        # than the silver plate, so R-B separates them cleanly. Bronze #a97142
        # has R=169, which the old R>170 gold test wrongly rejected.
        warm = (
            (arr[:, :, 0] > 150)
            & ((arr[:, :, 0] - arr[:, :, 2]) > 70)
            & (arr[:, :, 1] > 90)
            & (arr[:, :, 2] < 160)
        )
        mask = dark_neutral | warm
        # The two styles need separate tests. Glyph-only captions are a small
        # warm minority. A dark caption is an *island* of dark neutral pixels:
        # if the whole band is dark, that is the film background, not a caption
        # box, and must not count (otherwise a dark film passes with no caption
        # at all).
        warm_enough = warm.mean() >= 0.01
        dark_enough = 0.05 <= dark_neutral.mean() <= 0.75
        if not (warm_enough or dark_enough):
            return None
    else:
        mask = arr < 60
        share = float(mask.mean())
        if not 0.05 <= share <= 0.75:
            return None
    # A boxed caption is a solid slab, so a 50-pixel run works. The outline
    # style is glyphs only: a column through a letter stroke holds far fewer
    # pixels, so the threshold has to follow the text height. Tying it to the
    # detected row count keeps the box tight for both styles.
    row_counts = mask.sum(axis=1)
    rows = np.where(row_counts > 50)[0]
    if not len(rows):
        return None
    min_col = max(4, min(12, int((rows[-1] - rows[0] + 1) * 0.08)))
    cols = np.where(mask.sum(axis=0) > min_col)[0]
    if not len(cols):
        return None
    return [int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1]


def _spoken_times(words_path: Path) -> list[float]:
    """Midpoint of every spoken word: probe points where a caption must exist.

    Fixed probes (duration/2, duration-5.2, ...) can land in a pause between
    two caption blocks — the narration has 0.3–0.4 s gaps between sentences —
    and that reads as "caption not detected" although the caption was simply
    not due yet.
    """
    import json
    try:
        data = json.loads(words_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    result = []
    for w in data.get("words") or []:
        try:
            result.append((float(w["start"]) + float(w["end"])) / 2.0)
        except (KeyError, TypeError, ValueError):
            continue
    return result


def _speech_bounds(words_path: Path) -> tuple[float | None, float | None]:
    """First start and last end of the narration, in seconds.

    `_spoken_times` gives midpoints, which are the right probe points for
    "a caption must be visible here" but the wrong numbers for "the narration
    has stopped": the last midpoint sits ~0.28 s before the last word ends, and
    the final caption keeps drawing through its fade after that. The negative
    control needs the real end of speech.
    """
    import json
    try:
        data = json.loads(words_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, None
    starts, ends = [], []
    for w in data.get("words") or []:
        try:
            starts.append(float(w["start"]))
            ends.append(float(w["end"]))
        except (KeyError, TypeError, ValueError):
            continue
    if not starts:
        return None, None
    return min(starts), max(ends)


def check_caption_crops(video: Path, duration: float, qa_dir: Path,
                        words_path: Path | None = None) -> dict:
    from PIL import Image, ImageDraw
    import numpy as np

    x1, y1, x2, y2 = CAPTION_BAND
    width, height = x2 - x1, y2 - y1

    if duration <= 0:
        return {
            "status": "warn", "detail": {"error": "invalid duration"},
            "_warn": ["caption_crops: invalid duration"],
        }

    random_2 = random.Random(20261126)
    limit = max(1.0, duration - 5.5)
    kandidat_random = [random_2.uniform(1.5, limit) for _ in range(2)]

    spoken = _spoken_times(words_path) if words_path else []

    def near_spoken(t: float) -> float:
        """Snap a probe to the nearest spoken word, so it is not in a pause."""
        if not spoken:
            return t
        return min(spoken, key=lambda x: abs(x - t))

    point = [
        ("hook", near_spoken(1.0), True),
        ("middle", near_spoken(duration / 2), True),
        ("end", near_spoken(max(1.0, duration - 5.2)), True),
        ("random-1", near_spoken(kandidat_random[0]), True),
        ("random-2", near_spoken(kandidat_random[1]), True),
    ]

    # Negative control: a probe where NO caption may appear. It is what keeps
    # the detector honest — one that always answers "caption present" would
    # pass every positive probe. It needs a window where the narration has
    # stopped *and* the last caption has finished fading.
    #
    # The probe is sampled at ±2 frames, so the window must hold 5 frames:
    #   probe - 2/fps >= speech_end + FADE   and   probe + 2/fps <= duration
    # `spoken` holds word MIDPOINTS, so `duration - tail` is not the silent
    # time; using it put the probe at 59.97 s in the proof film, inside the
    # final caption's fade (59.88–60.06), which read as a false positive.
    # When no such window exists the control is skipped with a note —
    # never turned into a fake failure.
    lead_end, tail_end = _speech_bounds(words_path)
    lead = spoken[0] if spoken else None
    # The last caption block fades out over ~0.18 s after the last word. 0.30 s
    # = that fade plus margin, measured from the built overlay of the proof
    # film (`tl.to("#capN", {opacity:0, duration:0.18}, 59.88)` with the last
    # word ending at 59.82). It is a lower bound, not a threshold for passing.
    CAPTION_FADE = 0.30
    HALF_SPAN = 2.0 / float(FPS) if FPS else 0.067
    blank_at = None
    if lead_end is not None and lead_end > 0.7:
        blank_at = lead_end / 2.0
    elif tail_end is not None:
        lo = tail_end + CAPTION_FADE + HALF_SPAN
        hi = duration - HALF_SPAN
        if hi - lo > 0.05:
            blank_at = (lo + hi) / 2.0
    elif not spoken:
        blank_at = max(0.5, duration - 2.8)
    if blank_at is not None:
        point.append(("silence", blank_at, False))

    number_2 = [frame_number(t) for _, t, _ in point]
    # Each probe also samples ±2 frames. A caption block is separated from the
    # next by a ~0.2 s fade, so a single frame can legitimately catch the
    # moment the previous block is gone and the next has not faded in yet.
    # "Caption present" means present at one of the three samples.
    number_2 = sorted({n + d for n in number_2 for d in (-2, 0, 2)})

    with tempfile.TemporaryDirectory(prefix="qa-caption-") as tmp:
        try:
            file = extract_frames(Path(video), number_2, Path(tmp), "cap",
                                  ext="png")
        except RuntimeError as e:
            return {
                "status": "warn", "detail": {"error": str(e)},
                "_warn": ["caption_crops: frames could not be extracted"],
            }

        if not file:
            return {
                "status": "warn", "detail": {"error": "0 frames"},
                "_warn": ["caption_crops: 0 frames extracted"],
            }

        # extract_frames returns files ordered by frame number; keep a lookup
        # from frame number to path so the ±2 samples of one probe can be
        # grouped back together.
        by_number = dict(zip(sorted(set(number_2)), file))

        info_frame, note, suspect = [], [], []
        gap = 8
        strip = Image.new(
            "RGB", (width, len(point) * (height + gap) + gap), (18, 18, 20))
        image = ImageDraw.Draw(strip)

        for index_2, (label, seconds, must_ada) in enumerate(point):
            base = frame_number(seconds)
            samples = [by_number[n] for n in
                       (base - 2, base, base + 2) if n in by_number]
            if not samples:
                continue
            crop_box = None
            bbox = None
            for path in samples:
                with Image.open(path) as im:
                    crop = im.convert("RGB").crop(CAPTION_BAND)
                found = _box_caption(np.asarray(crop))
                if crop_box is None:
                    crop_box = crop          # representative crop for the strip
                if found is not None:
                    bbox = found
                    break

            ada = bbox is not None
            reason = []
            if must_ada and not ada:
                reason.append("caption not detected")
            if bbox is not None:
                bx1, by1, bx2, by2 = bbox
                if by1 <= 1 or by2 >= height - 1:
                    reason.append("caption touches the band edge")
                if bx1 <= 1 or bx2 >= width - 1:
                    reason.append("caption touches the horizontal edge")
            if not must_ada and ada:
                reason.append("caption still visible after it should have disappeared")

            if reason:
                name = f"caption-suspect-{label}.jpg"
                if crop_box is None:
                    with Image.open(samples[0]) as im:
                        crop_box = im.convert("RGB").crop(CAPTION_BAND)
                crop_box.save(qa_dir / name, quality=90)
                suspect.append({"frame": label, "file": name,
                                "alasan": reason})
                note.append(f"caption_crops: {label} — {', '.join(reason)}")

            info_frame.append({
                "frame": label,
                "t": round(seconds, 2),
                "expect_caption": must_ada,
                "has_caption": ada,
                # bbox relative to the band, then absolute in the 1080x1920 frame
                "bbox_band": bbox,
                "bbox_frame": (
                    [x1 + bbox[0], y1 + bbox[1],
                     x1 + bbox[2], y1 + bbox[3]] if bbox else None),
                "suspect": bool(reason),
            })

            y = gap + index_2 * (height + gap)
            strip.paste(crop_box, (0, y))
            text = f"{label} {seconds:.1f}s"
            label_box(image, (6, y + 6), text, size_2=22,
                        fg=(255, 255, 255), bg=(0, 0, 0))
            if bbox:
                image.rectangle(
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

    warn = note
    status = "warn" if warn else "ok"
    return {"status": status, "detail": detail, "_fail": [], "_warn": warn}


# ---------------------------------------------------------------
# 5. Word sync (optional, --sync)
# ---------------------------------------------------------------
_WHISPER: dict = {}


def _load_whisper():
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
    model, device = _load_whisper()
    segments, info = model.transcribe(
        str(video), language="id", word_timestamps=True,
        beam_size=5, condition_on_previous_text=False,
    )
    word = []
    for seg in segments:
        for w in (seg.words or []):
            text = (w.word or "").strip()
            if not text:
                continue
            word.append({"word": text,
                         "start": float(w.start),
                         "end": float(w.end)})
    meta = {
        "device": device,
        "language": getattr(info, "language", None),
        "language_probability": round(
            float(getattr(info, "language_probability", 0.0)), 3),
        "duration": round(float(getattr(info, "duration", 0.0)), 2),
    }
    return word, meta


def check_sync(video: Path, root: Path) -> dict:
    words_path = root / "04-audio" / "words.json"
    narration_path = root / "01-research" / "narration.txt"

    if not words_path.is_file():
        return {
            "status": "skipped",
            "detail": {"reason": f"{rel(words_path)} does not exist"},
            "_warn": ["sync: words.json missing — skipped"],
        }

    try:
        from faster_whisper import WhisperModel  # noqa: F401
    except ImportError:
        return {
            "status": "skipped",
            "detail": {"reason": "faster-whisper not installed"},
            "_warn": ["sync: faster-whisper not installed — skipped"],
        }

    if not narration_path.is_file():
        return {
            "status": "skipped",
            "detail": {"reason": f"{rel(narration_path)} does not exist"},
            "_warn": ["sync: narration.txt missing — skipped"],
        }

    # align_captions computes production_root() at import time; point it first.
    os.environ.setdefault("MGP_PRODUCTION", str(root))
    from align_captions import (  # noqa: E402
        load_words, normalize, align_pairs, align, narration_tokens,
    )

    narration = narration_path.read_text(encoding="utf-8").strip()
    # The new schema (dict) must be normalized to a list first; align() and
    # narration_tokens() only accept a word list.
    words_json, _ = load_words(words_path)
    asr_words, meta = _transkrip(video)

    if not asr_words:
        return {
            "status": "warn",
            "detail": {"reason": "ASR produced no words", **meta},
            "_warn": ["sync: ASR produced no words"],
        }

    word_contract = align(narration, words_json)
    word_asr = align(narration, asr_words)
    original = narration_tokens(narration)

    # Only compare words that actually match on both sides, so interpolated
    # words do not add noise.
    def index_cocok(word: list[dict]) -> set[int]:
        a = [normalize(w) for w in original]
        b = [normalize(w.get("word", "")) for w in word]
        return {i for i, _ in align_pairs(a, b)}

    matches = index_cocok(words_json) & index_cocok(asr_words)
    if len(matches) < 20:
        matches = set(range(len(original)))

    diff = []
    for i in sorted(matches):
        if i >= len(word_contract) or i >= len(word_asr):
            continue
        asr = word_asr[i]["start"]
        contract = word_contract[i]["start"]
        diff.append({
            "word": original[i],
            "words_json_start": round(contract, 3),
            "asr_start": round(asr, 3),
            "diff": round(asr - contract, 3),
            "abs": round(abs(asr - contract), 4),
        })

    if not diff:
        return {
            "status": "warn",
            "detail": {"reason": "no words could be compared"},
            "_warn": ["sync: no words could be compared"],
        }

    value = sorted(d["abs"] for d in diff)
    median = value[len(value) // 2] if len(value) % 2 else (
        (value[len(value) // 2 - 1] + value[len(value) // 2]) / 2)
    p95 = value[max(0, math.ceil(0.95 * len(value)) - 1)]
    terburuk = sorted(diff, key=lambda d: d["abs"], reverse=True)[:10]

    fail = []
    if p95 > SYNC_P95_MAX:
        fail.append(
            f"sync: p95 difference {p95:.3f}s > {SYNC_P95_MAX:.2f}s")

    detail = {
        "words_compared": len(diff),
        "words_json": len(words_json),
        "asr_words": len(asr_words),
        "median_abs": round(median, 4),
        "p95_abs": round(p95, 4),
        "max_abs": round(value[-1], 4),
        "threshold_p95": SYNC_P95_MAX,
        "worst": terburuk,
        **meta,
    }
    return {
        "status": "fail" if fail else "ok",
        "detail": detail, "_fail": fail, "_warn": [],
    }


# ---------------------------------------------------------------
# 6. Final vs plate colour (optional, --colour)
# ---------------------------------------------------------------
def check_colour(video: Path, root: Path, duration: float) -> dict:
    import numpy as np
    from PIL import Image

    plate = root / "05-overlay" / "assets" / "plate.mp4"
    if not plate.is_file():
        return {
            "status": "skipped",
            "detail": {"reason": f"{rel(plate)} does not exist"},
            "_warn": ["colour: plate.mp4 missing — skipped"],
        }
    if duration <= 0:
        return {
            "status": "skipped", "detail": {"reason": "invalid duration"},
            "_warn": ["colour: invalid duration — skipped"],
        }

    time = [duration * (i + 0.5) / COLOUR_SAMPLES
             for i in range(COLOUR_SAMPLES)]
    number_2 = [frame_number(t) for t in time]
    x1, y1, x2, y2 = COLOUR_BAND

    with tempfile.TemporaryDirectory(prefix="qa-colour-") as tmp:
        tmp = Path(tmp)
        try:
            file_final = extract_frames(
                video, number_2, tmp / "final", "c", scale="270:480",
                ext="jpg", quality=2)
            file_plate = extract_frames(
                plate, number_2, tmp / "plat", "c", scale="270:480",
                ext="jpg", quality=2)
        except RuntimeError as e:
            return {
                "status": "warn", "detail": {"error": str(e)},
                "_warn": ["colour: frames could not be extracted"],
            }

        count = min(len(file_final), len(file_plate))
        if count == 0:
            return {
                "status": "warn", "detail": {"error": "0 frames"},
                "_warn": ["colour: 0 frames extracted"],
            }

        sample = []
        for i in range(count):
            with Image.open(file_final[i]) as a, Image.open(file_plate[i]) as b:
                fa = np.asarray(a.convert("RGB"), dtype=np.int16)
                fb = np.asarray(b.convert("RGB"), dtype=np.int16)
            diff = np.abs(fa[y1:y2, x1:x2] - fb[y1:y2, x1:x2]).mean()
            sample.append({
                "t": round(time[i], 2),
                "mean_abs_diff": round(float(diff), 2),
            })

    mean = sum(s["mean_abs_diff"] for s in sample) / len(sample)
    value = sorted(s["mean_abs_diff"] for s in sample)
    median = value[len(value) // 2] if len(value) % 2 else (
        (value[len(value) // 2 - 1] + value[len(value) // 2]) / 2)
    limit = value[-1]
    detail = {
        "plate": rel(plate),
        "samples": len(sample),
        "band": [x1, y1, x2, y2],
        "band_note": "coordinates in the 270x480 frame (downscaled)",
        "mean_abs_diff": round(mean, 2),
        "median_abs_diff": round(median, 2),
        "min_abs_diff": value[0],
        "max_abs_diff": limit,
        "threshold_warn": COLOUR_WARN,
        "per_sample": sample,
    }
    warn = []
    if mean > COLOUR_WARN:
        warn.append(
            f"colour: mean diff {mean:.1f} > {COLOUR_WARN:.0f} "
            f"(0-255) in the centre band; median {median:.1f}, "
            f"min {value[0]:.1f} (a high difference is usually the overlay)")
    return {
        "status": "warn" if warn else "ok",
        "detail": detail, "_fail": [], "_warn": warn,
    }


# ---------------------------------------------------------------
# Verdict
# ---------------------------------------------------------------
def skipped_checks(checks: dict) -> list[str]:
    """Names of checks whose status is ``skipped`` (e.g. colour/sync not requested)."""
    return [name for name, cek in checks.items()
            if cek.get("status") == "skipped"]


def compute_verdict(checks: dict) -> str:
    """Verdict purely from each check's status/_fail/_warn.

    - ``FAIL`` if any check failed or there is a ``_fail`` message.
    - ``WARN`` if any check warned or there is a ``_warn`` message.
    - ``PASS (partial)`` if a check is ``skipped`` but the rest are ok.
    - ``PASS`` if every check is ok.
    """
    fail = [message for cek in checks.values() for message in cek.get("_fail", [])]
    warn = [message for cek in checks.values() for message in cek.get("_warn", [])]
    if fail or any(cek.get("status") == "fail" for cek in checks.values()):
        return "FAIL"
    if warn or any(cek.get("status") == "warn" for cek in checks.values()):
        return "WARN"
    if skipped_checks(checks):
        return "PASS (partial)"
    return "PASS"


# ---------------------------------------------------------------
# CLI
# ---------------------------------------------------------------
def select_video(root: Path) -> Path:
    out = root / "06-output"
    final = out / "film-final.mp4"
    if final.is_file():
        return final
    raise SystemExit(
        "ERROR: final video not found.\n"
        f"  looked for: {rel(final)}\n"
        "Render & mux first: python run.py --only 7 && python run.py --only 8"
    )


def main() -> int:
    p = argparse.ArgumentParser(
        description="QA the final film: format, loudness, contact sheet, "
                    "caption, sync, colour.")
    p.add_argument("--production", help="production/<slug> folder")
    p.add_argument("--sync", action="store_true",
                   help="re-transcribe the final audio, compare words.json")
    p.add_argument("--colour", action="store_true",
                   help="compare final frames with plate frames")
    p.add_argument("--json", action="store_true",
                   help="print JSON to stdout (still writes the file)")
    p.add_argument("--skip", action="append", default=[],
                   help="skip checks: heavy, sync, colour "
                        "(repeatable / comma-separated)")
    p.add_argument("--frames", type=int, default=CONTACT_FRAMES,
                   help="number of contact sheet frames (12-16, default 16)")
    args = p.parse_args()

    # production_root() reads --production from sys.argv; safe here.
    root = production_root()
    skip = {s.strip().lower() for item in args.skip
              for s in item.split(",") if s.strip()}
    video = select_video(root)
    qa_dir = root / "06-output" / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)

    probe = ffprobe_json(video)
    duration = number(probe.get("format", {}).get("duration"), 0.0) or 0.0

    checks: dict[str, dict] = {}
    checks["format"] = check_format(video)
    checks["loudness"] = check_loudness(video)
    checks["contact_sheet"] = check_contact_sheet(
        video, duration, qa_dir, args.frames)
    checks["caption_crops"] = check_caption_crops(
        video, duration, qa_dir, root / "04-audio" / "words.json")

    if "sync" in skip or "heavy" in skip:
        checks["sync"] = {
            "status": "skipped",
            "detail": {"reason": "skipped (--skip)"},
            "_fail": [], "_warn": [],
        }
    elif args.sync:
        checks["sync"] = check_sync(video, root)
    else:
        checks["sync"] = {
            "status": "skipped",
            "detail": {"reason": "not requested (use --sync)"},
            "_fail": [], "_warn": [],
        }

    if "colour" in skip or "heavy" in skip:
        checks["colour"] = {
            "status": "skipped",
            "detail": {"reason": "skipped (--skip)"},
            "_fail": [], "_warn": [],
        }
    elif args.colour:
        checks["colour"] = check_colour(video, root, duration)
    else:
        checks["colour"] = {
            "status": "skipped",
            "detail": {"reason": "not requested (use --colour)"},
            "_fail": [], "_warn": [],
        }

    verdict = compute_verdict(checks)
    skipped = skipped_checks(checks)

    fail, warn = [], []
    for name, cek in checks.items():
        fail.extend(cek.pop("_fail", []))
        warn.extend(cek.pop("_warn", []))

    result = {
        "production": rel(root),
        "video": rel(video),
        "generated_at": datetime.now(timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
        "checks": checks,
        "skipped_checks": skipped,
        "verdict": verdict,
        "fail": fail,
        "warn": warn,
    }

    json_path = qa_dir / "qa-final.json"
    json_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1 if verdict == "FAIL" else 0

    # -----------------------------------------------------------
    # Summary table
    # -----------------------------------------------------------
    tanda = {"ok": "[ok]  ", "warn": "[warn]", "fail": "[fail]",
             "skipped": "[skip]"}
    summary_line = {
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
            f"(max {TRUE_PEAK_MAX:.1f})"),
        "contact_sheet": lambda d: (
            f"{d.get('frames', 0)} frames -> {d.get('file')}"),
        "caption_crops": lambda d: (
            f"band {d.get('band')} -> {d.get('file')}"
            + (f", {len(d.get('suspects', []))} suspect"
               if d.get("suspects") else ", no suspects")),
        "sync": lambda d: (
            f"{d.get('words_compared', 0)} words, "
            f"median {d.get('median_abs')}s, p95 {d.get('p95_abs')}s "
            f"(max {SYNC_P95_MAX:.2f})"
            if "p95_abs" in d else d.get("reason", "")),
        "colour": lambda d: (
            f"mean diff {d.get('mean_abs_diff')} / max "
            f"{d.get('max_abs_diff')} (0-255)"
            if "mean_abs_diff" in d else d.get("reason", "")),
    }

    print(f"QA final — {rel(root)}")
    print(f"video     {rel(video)}")
    for name, cek in checks.items():
        detail = cek.get("detail", {})
        text = summary_line.get(name, lambda d: "")(detail)
        print(f"  {tanda.get(cek['status'], '[?]   ')} {name:<14} {text}")

    for message in fail:
        print(f"  FAIL  {message}")
    for message in warn:
        print(f"  WARN  {message}")

    print(f"VERDICT   {verdict}")
    print(f"JSON      {rel(json_path)}")
    return 1 if verdict == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
