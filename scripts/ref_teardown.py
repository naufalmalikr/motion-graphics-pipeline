#!/usr/bin/env python3
"""Reference video teardown: measure numbers, do not judge feel.

Written from scratch for this repo; does not use GPL code.

This tool only measures what a machine can measure (ffprobe, ffmpeg,
numpy, Pillow). It cannot hear the narration and cannot watch the
film; the judgement of pace, spelling, composition, and loop stays with
the human.

Subcommands:
    probe     ffprobe summary + rough frame duplication check
    sheets    time-labelled contact sheet (sheet-001.jpg, ...)
    captions  crop the caption band + optional OCR (ocr.json)
    pace      words/second, words per sentence, pauses
    motion    mean absolute diff of 60 evenly spaced frames + freeze detection
    audio     loudness, true peak, silence, RMS 0.5 s, energy segments
    all       probe + sheets + motion + audio (+ captions via flag)

Examples:
    .venv/bin/python scripts/ref_teardown.py probe refs/example.mp4
    .venv/bin/python scripts/ref_teardown.py sheets refs/example.mp4 out/
    .venv/bin/python scripts/ref_teardown.py captions refs/example.mp4 out/ \\
        --top 1300 --height 500
    .venv/bin/python scripts/ref_teardown.py pace out/ocr.json
    .venv/bin/python scripts/ref_teardown.py pace transcript.txt \\
        --video refs/example.mp4
    .venv/bin/python scripts/ref_teardown.py motion refs/example.mp4 --json
    .venv/bin/python scripts/ref_teardown.py all refs/example.mp4 out/ \\
        --captions --top 1300 --height 500

No new dependencies: numpy and Pillow are already used by the pipeline.
All output is written to the given folder; the source video is not modified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np

# Pillow is only imported when a sheet/label is actually built.
try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover - Pillow is present in the repo venv
    Image = None

MOTION_W, MOTION_H = 160, 284
DUP_W, DUP_H = 160, 284
FREEZE_THRESHOLD = 0.05  # mean abs diff (0-255 scale) for "identical"
DEFAULT_SHEET_THUMB_W = 240
DEFAULT_MAX_SHEET_FRAMES = 600


class ToolError(RuntimeError):
    """Error that must stop with a non-zero exit."""


# ---------------------------------------------------------------------------
# General utilities
# ---------------------------------------------------------------------------


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


def require_file(path: str, label: str = "file") -> Path:
    p = Path(path)
    if not p.exists():
        raise ToolError(f"{label} not found: {path}")
    if not p.is_file():
        raise ToolError(f"{label} is not a regular file: {path}")
    if p.stat().st_size == 0:
        raise ToolError(f"{label} is empty (0 bytes): {path}")
    return p


def run_ffmpeg(
    cmd: list[str], *, binary: bool = False, use_stderr: bool = False
) -> bytes | str:
    """Run ffmpeg/ffprobe; fail clearly if the exit code is not 0.

    use_stderr=True is used for filters that write their log to stderr
    (ebur128, silencedetect). Without it, the filter summary is unreadable.
    """
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except FileNotFoundError as exc:
        raise ToolError(f"binary not found: {cmd[0]}") from exc
    if proc.returncode != 0:
        tail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        detail = " | ".join(tail[-4:]) if tail else "(no stderr)"
        raise ToolError(f"{cmd[0]} failed (exit {proc.returncode}): {detail}")
    if binary:
        return proc.stdout
    if use_stderr:
        return proc.stderr.decode("utf-8", "replace")
    return proc.stdout.decode("utf-8", "replace")


def ffprobe_json(path: Path) -> dict:
    out = run_ffmpeg(
        [
            "ffprobe",
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
    )
    try:
        return json.loads(out)
    except json.JSONDecodeError as exc:
        raise ToolError(f"ffprobe returned broken JSON: {exc}") from exc


def parse_rate(value: str | None) -> float | None:
    if not value or value in {"0/0", "N/A"}:
        return None
    try:
        rate = float(Fraction(value))
    except (ValueError, ZeroDivisionError):
        return None
    return rate if rate > 0 else None


def ratio_label(width: int, height: int) -> str:
    try:
        f = Fraction(width, height).limit_denominator(50)
    except (ValueError, ZeroDivisionError):
        return "?"
    return f"{f.numerator}:{f.denominator}"


def r3(value: float | None) -> float | None:
    if value is None:
        return None
    return round(float(value), 3)


@dataclass
class Media:
    path: Path
    duration: float
    width: int
    height: int
    fps: float
    nb_frames: int | None
    nb_source: str
    video: dict
    audio: list[dict]
    fmt: dict


def media_info(path: str) -> Media:
    p = require_file(path, "video")
    data = ffprobe_json(p)
    streams = data.get("streams") or []
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise ToolError(f"no video stream in {path}")
    audio = [s for s in streams if s.get("codec_type") == "audio"]

    fmt = data.get("format") or {}
    duration = None
    for raw in (fmt.get("duration"), video.get("duration")):
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        if value > 0:
            duration = value
            break
    if duration is None:
        raise ToolError(f"duration unreadable from ffprobe: {path}")

    width = int(video.get("width") or 0)
    height = int(video.get("height") or 0)
    if width <= 0 or height <= 0:
        raise ToolError(f"resolution unreadable: {path}")

    fps = parse_rate(video.get("avg_frame_rate")) or parse_rate(
        video.get("r_frame_rate")
    )
    if not fps:
        raise ToolError(f"fps unreadable: {path}")

    nb = video.get("nb_frames")
    try:
        nb_frames = int(nb) if nb not in (None, "N/A") else None
    except (TypeError, ValueError):
        nb_frames = None
    nb_source = "container"
    if nb_frames is None:
        nb_frames = int(round(duration * fps))
        nb_source = "estimated duration x fps"

    return Media(
        path=p,
        duration=duration,
        width=width,
        height=height,
        fps=fps,
        nb_frames=nb_frames,
        nb_source=nb_source,
        video=video,
        audio=audio,
        fmt=fmt,
    )


def decode_gray(
    path: Path,
    fps: float,
    width: int,
    height: int,
    *,
    max_frames: int | None = None,
) -> np.ndarray:
    """Decode video frames into a (n, height, width) grayscale array."""
    vf = f"fps={fps:.9f},scale={width}:{height}:flags=area,format=gray"
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-vf", vf]
    if max_frames:
        cmd += ["-frames:v", str(max_frames)]
    cmd += ["-f", "rawvideo", "-pix_fmt", "gray", "-"]
    raw = run_ffmpeg(cmd, binary=True)
    frame_bytes = width * height
    if not raw:
        raise ToolError("ffmpeg produced no frames (decode failed)")
    usable = len(raw) - (len(raw) % frame_bytes)
    if usable == 0:
        raise ToolError(
            f"frame buffer is not a whole number of frames ({len(raw)} bytes for "
            f"{frame_bytes} bytes/frame)"
        )
    arr = np.frombuffer(raw[:usable], dtype=np.uint8)
    return arr.reshape(-1, height, width)


def decode_pcm(path: Path, sample_rate: int = 16000) -> np.ndarray:
    raw = run_ffmpeg(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(sample_rate),
            "-f",
            "s16le",
            "-",
        ],
        binary=True,
    )
    if not raw:
        raise ToolError("no audio samples were decoded")
    usable = len(raw) - (len(raw) % 2)
    return np.frombuffer(raw[:usable], dtype="<i2").astype(np.float32)


def silence_segments(
    path: Path,
    noise_db: int = 35,
    min_sec: float = 0.3,
    duration: float | None = None,
) -> list[dict]:
    """Detect audio pauses; used by audio and by pace (as a proxy)."""
    out = run_ffmpeg(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-af",
            f"silencedetect=noise=-{noise_db}dB:d={min_sec}",
            "-f",
            "null",
            "-",
        ],
        use_stderr=True,
    )
    segments: list[dict] = []
    start = None
    for line in out.splitlines():
        m = re.search(r"silence_start:\s*(-?[\d.]+)", line)
        if m:
            start = max(0.0, float(m.group(1)))
            continue
        m = re.search(r"silence_end:\s*([\d.]+)\s*\|\s*silence_duration:\s*([\d.]+)", line)
        if m and start is not None:
            segments.append(
                {
                    "start": r3(start),
                    "end": r3(float(m.group(1))),
                    "duration": r3(float(m.group(2))),
                }
            )
            start = None
    if start is not None and duration is not None and duration > start:
        segments.append(
            {
                "start": r3(start),
                "end": r3(duration),
                "duration": r3(duration - start),
            }
        )
    return segments


# ---------------------------------------------------------------------------
# probe
# ---------------------------------------------------------------------------


def duplicate_check(media: Media, window: float) -> dict:
    limit = max(1, int(round(min(window, media.duration) * media.fps)))
    frames = decode_gray(
        media.path, media.fps, DUP_W, DUP_H, max_frames=limit
    )
    hashes = [hashlib.blake2b(f.tobytes(), digest_size=8).digest() for f in frames]
    dup_flags = [hashes[i] == hashes[i - 1] for i in range(1, len(hashes))]
    dup_count = sum(dup_flags)

    runs = []
    start = None
    for i, is_dup in enumerate(dup_flags):
        if is_dup:
            if start is None:
                start = i
        else:
            if start is not None:
                runs.append((start, i))
                start = None
    if start is not None:
        runs.append((start, len(dup_flags)))

    covered = len(frames) / media.fps
    effective = (len(frames) - dup_count) / covered if covered > 0 else None

    return {
        "window_requested_sec": window,
        "frames_checked": len(frames),
        "seconds_checked": r3(covered),
        "sample_size": f"{DUP_W}x{DUP_H}",
        "native_fps": r3(media.fps),
        "duplicate_frames": dup_count,
        "duplicate_ratio": r3(dup_count / max(1, len(frames) - 1)),
        "duplicate_runs": len(runs),
        "longest_run_frames": max((b - a + 1 for a, b in runs), default=0),
        "runs_top": [
            {
                "start_sec": r3(a / media.fps),
                "end_sec": r3((b + 1) / media.fps),
                "frames": b - a + 1,
            }
            for a, b in runs[:5]
        ],
        "effective_fps_estimate": r3(effective),
        "method": (
            "decode at container fps, downscale to 160x284 gray, "
            "hash each frame; duplicate = exactly equal hash"
        ),
        "truncated": media.duration > covered + (1.0 / media.fps),
    }


def cmd_probe(args) -> tuple[dict, list[str]]:
    media = media_info(args.video)
    dup = duplicate_check(media, args.window)

    vbitrate = None
    if media.video.get("bit_rate"):
        try:
            vbitrate = int(media.video["bit_rate"])
        except (TypeError, ValueError):
            vbitrate = None
    total_bitrate = None
    try:
        total_bitrate = int(float(media.fmt.get("bit_rate")))
    except (TypeError, ValueError):
        total_bitrate = None

    audio_out = []
    for stream in media.audio:
        rate = channel = None
        try:
            rate = int(stream.get("sample_rate") or 0) or None
        except (TypeError, ValueError):
            pass
        channel = stream.get("channels")
        abr = None
        try:
            abr = int(stream["bit_rate"]) if stream.get("bit_rate") else None
        except (TypeError, ValueError):
            pass
        audio_out.append(
            {
                "index": stream.get("index"),
                "codec": stream.get("codec_name"),
                "sample_rate": rate,
                "channels": channel,
                "bitrate": abr,
            }
        )

    payload = {
        "command": "probe",
        "file": str(media.path),
        "duration_sec": r3(media.duration),
        "resolution": f"{media.width}x{media.height}",
        "aspect": ratio_label(media.width, media.height),
        "fps": r3(media.fps),
        "r_frame_rate": media.video.get("r_frame_rate"),
        "avg_frame_rate": media.video.get("avg_frame_rate"),
        "nb_frames": media.nb_frames,
        "nb_frames_source": media.nb_source,
        "video_codec": media.video.get("codec_name"),
        "pix_fmt": media.video.get("pix_fmt"),
        "profile": media.video.get("profile"),
        "video_bitrate": vbitrate,
        "format_bitrate": total_bitrate,
        "size_bytes": int(media.fmt.get("size") or media.path.stat().st_size),
        "audio_streams": audio_out,
        "duplicates": dup,
    }

    lines = [
        f"file        : {media.path}",
        f"duration    : {media.duration:.3f} s",
        f"resolution  : {media.width}x{media.height} ({payload['aspect']})",
        f"fps         : {media.fps:.3f} (r={media.video.get('r_frame_rate')}, "
        f"avg={media.video.get('avg_frame_rate')})",
    ]
    frame_line = f"frame       : {media.nb_frames}"
    if media.nb_source != "container":
        frame_line += f" ({media.nb_source})"
    lines.append(frame_line)
    lines += [
        f"codec       : {media.video.get('codec_name')} / {media.video.get('pix_fmt')}"
        f" / profile {media.video.get('profile')}",
    ]
    if total_bitrate:
        line = f"bitrate     : {total_bitrate / 1e6:.2f} Mbps (format)"
        if vbitrate:
            line += f", video {vbitrate / 1e6:.2f} Mbps"
        lines.append(line)
    if audio_out:
        for a in audio_out:
            br = f", {a['bitrate'] / 1000:.0f} kbps" if a["bitrate"] else ""
            lines.append(
                f"audio #{a['index']}    : {a['codec']}, {a['sample_rate']} Hz, "
                f"{a['channels']} ch{br}"
            )
    else:
        lines.append("audio       : no audio stream")
    lines.append(f"size        : {payload['size_bytes'] / (1024 * 1024):.2f} MiB")
    lines.append(
        f"duplicates  : {dup['frames_checked']} frames checked "
        f"({dup['seconds_checked']:.2f} s, {dup['sample_size']}), "
        f"{dup['duplicate_frames']} duplicates, {dup['duplicate_runs']} runs"
    )
    lines.append(
        f"eff. fps    : {dup['effective_fps_estimate']:.2f} "
        f"(estimated from the sample; container {media.fps:.2f})"
    )
    if dup["truncated"]:
        lines.append(
            f"note        : duplication was only checked for the first "
            f"{dup['seconds_checked']:.2f} s (--window {args.window})"
        )
    return payload, lines


# ---------------------------------------------------------------------------
# sheets
# ---------------------------------------------------------------------------


def load_font(size: int, bold: bool = False):
    if ImageFont is None:
        return None
    names = ["DejaVuSans-Bold.ttf", "DejaVuSans.ttf"] if bold else ["DejaVuSans.ttf"]
    for name in names:
        path = Path("/usr/share/fonts/truetype/dejavu") / name
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def cmd_sheets(args) -> tuple[dict, list[str]]:
    media = media_info(args.video)
    if Image is None:
        raise ToolError("Pillow is not installed; sheets need Pillow")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fps = float(args.fps)
    if fps <= 0:
        raise ToolError("--fps must be > 0")
    estimate = int(math.ceil(media.duration * fps))
    if estimate > args.max_frames:
        log(
            f"WARNING: {estimate} frames requested, capped at {args.max_frames}; "
            f"lower --fps if you need the whole duration."
        )
        frames_wanted = args.max_frames
    else:
        frames_wanted = estimate
    if frames_wanted < 1:
        raise ToolError("no frames to extract; check duration/fps")

    tmp = Path(tempfile.mkdtemp(prefix="refsheets-"))
    try:
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(media.path),
            "-vf",
            f"fps={fps:.9f},scale={args.thumb_width}:-2:flags=lanczos",
            "-frames:v",
            str(frames_wanted),
            "-start_number",
            "1",
            str(tmp / "t%05d.png"),
        ]
        run_ffmpeg(cmd)
        files = sorted(tmp.glob("t*.png"))
        if not files:
            raise ToolError("ffmpeg produced no frames for the sheet")

        cols, rows = max(1, args.cols), max(1, args.rows)
        per_sheet = cols * rows
        font = load_font(16)
        font_small = load_font(14)
        font_bold = load_font(18, bold=True)

        # Cell size follows the first frame (all frames are scaled to the same width).
        with Image.open(files[0]) as probe_img:
            cell_w, cell_h = probe_img.size
        pad, label_h, header_h = 8, 22, 36

        pages = math.ceil(len(files) / per_sheet)
        sheets = []
        for page in range(pages):
            chunk = files[page * per_sheet : (page + 1) * per_sheet]
            sheet_w = pad + cols * (cell_w + pad)
            used_rows = math.ceil(len(chunk) / cols)
            sheet_h = header_h + pad + used_rows * (cell_h + label_h + pad)
            canvas = Image.new("RGB", (sheet_w, sheet_h), (16, 16, 18))
            draw = ImageDraw.Draw(canvas)
            title = (
                f"{media.path.name}  ·  {media.duration:.2f}s  ·  "
                f"{cols}x{rows}  ·  sheet {page + 1}/{pages}"
            )
            draw.text((pad, 8), title, fill=(235, 235, 235), font=font_bold or font)

            for slot, path in enumerate(chunk):
                idx = page * per_sheet + slot
                t = idx / fps
                row, col = divmod(slot, cols)
                x = pad + col * (cell_w + pad)
                y = header_h + pad + row * (cell_h + label_h + pad)
                with Image.open(path) as img:
                    img = img.convert("RGB")
                    if img.size != (cell_w, cell_h):
                        img = img.resize((cell_w, cell_h))
                    canvas.paste(img, (x, y))
                draw.rectangle(
                    [x, y + cell_h, x + cell_w, y + cell_h + label_h],
                    fill=(28, 28, 32),
                )
                draw.text(
                    (x + 4, y + cell_h + 3),
                    f"{t:6.2f}s  #{idx + 1}",
                    fill=(210, 210, 210),
                    font=font_small or font,
                )

            target = out_dir / f"sheet-{page + 1:03d}.jpg"
            canvas.save(target, "JPEG", quality=88)
            sheets.append(
                {
                    "file": str(target),
                    "page": page + 1,
                    "frames": len(chunk),
                    "first_sec": r3((page * per_sheet) / fps),
                    "last_sec": r3((page * per_sheet + len(chunk) - 1) / fps),
                }
            )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    payload = {
        "command": "sheets",
        "video": str(media.path),
        "out_dir": str(out_dir),
        "fps": fps,
        "cols": args.cols,
        "rows": args.rows,
        "thumb_width": args.thumb_width,
        "frames_extracted": len(files),
        "frames_requested": frames_wanted,
        "filename_pattern": "sheet-NNN.jpg",
        "sheets": sheets,
    }
    lines = [
        f"video   : {media.path}",
        f"output  : {out_dir}",
        f"frames  : {len(files)} (target {frames_wanted}, fps {fps:g})",
        f"grid    : {args.cols}x{args.rows} per sheet, thumb {args.thumb_width}px",
        f"sheets  : {len(sheets)} file(s)",
    ]
    for s in sheets[:8]:
        lines.append(
            f"  - {s['file']}  ({s['frames']} frames, "
            f"{s['first_sec']:.2f}-{s['last_sec']:.2f} s)"
        )
    if len(sheets) > 8:
        lines.append(f"  ... {len(sheets) - 8} more sheet(s)")
    return payload, lines


# ---------------------------------------------------------------------------
# captions
# ---------------------------------------------------------------------------


OCR_INSTALL = [
    "pip install pytesseract",
    "sudo apt install tesseract-ocr tesseract-ocr-ind  # depends on the distro",
]


def ocr_engine():
    """Return (module, failure_reason). Never raises."""
    try:
        import pytesseract
    except ImportError:
        return None, "pytesseract is not installed"
    exe = shutil.which("tesseract")
    if not exe:
        return None, "tesseract binary not found on PATH"
    pytesseract.pytesseract.tesseract_cmd = exe
    return pytesseract, None


def clean_ocr(text: str) -> str:
    text = text.replace("\x0c", " ")
    text = re.sub(r"[ \t]+", " ", text)
    lines = [ln.strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln)


def dedupe_lines(lines: list[str]) -> list[str]:
    out: list[str] = []
    for line in lines:
        norm = re.sub(r"\s+", " ", line).strip()
        if not norm:
            continue
        if out and out[-1].lower() == norm.lower():
            continue
        out.append(norm)
    return out


def cmd_captions(args) -> tuple[dict, list[str]]:
    media = media_info(args.video)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    top, height = int(args.top), int(args.height)
    if top < 0 or height <= 0:
        raise ToolError("--top must be >= 0 and --height must be > 0")
    if top + height > media.height:
        raise ToolError(
            f"band {top}+{height} exceeds the video height {media.height}px"
        )
    even_height = height - (height % 2)
    if even_height != height:
        log(f"WARNING: --height {height} rounded to {even_height} (even)")
        height = even_height
    crop_width = media.width - (media.width % 2)
    if crop_width != media.width:
        log(
            f"WARNING: video width {media.width} is odd; crop trimmed to "
            f"{crop_width}px"
        )
    if height < 2:
        raise ToolError("--height is too small")
    fps = float(args.fps)
    if fps <= 0:
        raise ToolError("--fps must be > 0")

    tmp = Path(tempfile.mkdtemp(prefix="refcaps-"))
    try:
        run_ffmpeg(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(media.path),
                "-vf",
                f"fps={fps:.9f},crop={crop_width}:{height}:0:{top}",
                "-frames:v",
                str(args.max_frames),
                "-start_number",
                "1",
                str(tmp / "c%05d.png"),
            ]
        )
        extracted = sorted(tmp.glob("c*.png"))
        if not extracted:
            raise ToolError("ffmpeg produced no caption crops")
        strips = []
        for idx, src in enumerate(extracted):
            dest = out_dir / f"caption-{idx + 1:03d}.png"
            shutil.copyfile(src, dest)
            strips.append(
                {"index": idx + 1, "time_sec": r3(idx / fps), "file": str(dest)}
            )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    engine, reason = ocr_engine()
    ocr_info = {
        "available": engine is not None,
        "reason": reason,
        "install": OCR_INSTALL,
        "lang": args.ocr_lang,
    }
    ocr_lines: list[dict] = []
    text_raw = ""
    if engine is not None:
        used_lang = args.ocr_lang or "eng"
        ok = True
        try:
            texts = [
                clean_ocr(engine.image_to_string(Image.open(s["file"]), lang=used_lang))
                for s in strips
            ]
        except Exception as exc:  # missing language, broken binary, etc.
            try:
                texts = [
                    clean_ocr(engine.image_to_string(Image.open(s["file"])))
                    for s in strips
                ]
                used_lang = "default"
            except Exception as exc2:
                ok = False
                reason = f"OCR failed: {type(exc2).__name__}: {exc2}"
                ocr_info["available"] = False
                ocr_info["reason"] = reason
                texts = []
        if ok:
            for strip, text in zip(strips, texts):
                strip["text"] = text
                ocr_lines.append(
                    {"time_sec": strip["time_sec"], "text": text}
                )
            text_raw = "\n".join(t for t in texts if t.strip())
            ocr_info["lang_used"] = used_lang

    payload = {
        "command": "captions",
        "video": str(media.path),
        "video_duration_sec": r3(media.duration),
        "out_dir": str(out_dir),
        "band": {"top": top, "height": height, "width": crop_width, "fps": fps},
        "filename_pattern": "caption-NNN.png",
        "strips": strips,
        "ocr": ocr_info,
    }
    if engine is not None and ocr_info["available"]:
        lines_list = [ln for ln in text_raw.splitlines() if ln.strip()]
        deduped = dedupe_lines(lines_list)
        ocr_payload = {
            "video": str(media.path),
            "video_duration_sec": r3(media.duration),
            "band": payload["band"],
            "fps": fps,
            "engine": "tesseract via pytesseract",
            "lang": ocr_info.get("lang_used"),
            "strips": ocr_lines,
            "text_raw": text_raw,
            "text_dedup": "\n".join(deduped),
            "word_count_raw": len(re.findall(r"[\wÀ-ÿ'’-]+", text_raw)),
            "word_count_dedup": len(
                re.findall(r"[\wÀ-ÿ'’-]+", "\n".join(deduped))
            ),
            "notes": [
                "OCR can misread text; check it against a human ear.",
                "The dedup text only removes consecutive identical lines.",
            ],
        }
        ocr_path = out_dir / "ocr.json"
        ocr_path.write_text(
            json.dumps(ocr_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        payload["ocr_json"] = str(ocr_path)
        payload["ocr_text_dedup"] = ocr_payload["text_dedup"]

    lines = [
        f"video   : {media.path}",
        f"band    : top {top}px, height {height}px, width {crop_width}px",
        f"output  : {out_dir}",
        f"strips  : {len(strips)} file(s) (fps {fps:g})",
    ]
    if payload.get("ocr_json"):
        lines.append(f"ocr     : {payload['ocr_json']}")
        preview = payload.get("ocr_text_dedup", "").splitlines()[:5]
        for ln in preview:
            lines.append(f"  | {ln}")
        lines.append(
            "note    : OCR can be wrong; re-check with human ears/eyes."
        )
    else:
        lines.append(f"ocr     : not run ({ocr_info['reason']})")
        lines.append("how to install:")
        for step in OCR_INSTALL:
            lines.append(f"  {step}")
        lines.append("the crop is still saved; continue without OCR.")
    return payload, lines


# ---------------------------------------------------------------------------
# pace
# ---------------------------------------------------------------------------

WORD_RE = re.compile(r"[0-9A-Za-zÀ-ÿ'’-]+")


def count_words(text: str) -> int:
    return len(WORD_RE.findall(text))


def split_sentences(text: str) -> list[str]:
    chunks = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [c.strip() for c in chunks if c.strip()]


def load_pace_source(path: Path) -> tuple[str, str, dict | None]:
    """Return (mode, text, json_data)."""
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ToolError(f"broken JSON: {path}: {exc}") from exc
        if not isinstance(data, dict) or "strips" not in data:
            raise ToolError(
                f"{path} is not an ocr.json from the captions subcommand "
                "(no 'strips' field)"
            )
        text = data.get("text_dedup") or data.get("text_raw") or ""
        if not text.strip():
            raise ToolError(f"OCR in {path} has no text; cannot compute pace")
        return "ocr", text, data
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        raise ToolError(f"empty transcript: {path}")
    return "transcript", text, None


def cmd_pace(args) -> tuple[dict, list[str]]:
    src = require_file(args.source, "ocr.json/transcript")
    mode, text, data = load_pace_source(src)

    duration = None
    duration_source = None
    if args.video:
        media = media_info(args.video)
        duration = media.duration
        duration_source = f"ffprobe {args.video}"
        if args.duration:
            log("WARNING: --duration ignored because --video was given")
    elif args.duration:
        duration = float(args.duration)
        duration_source = "--duration"
    elif data is not None:
        raw = data.get("video_duration_sec")
        try:
            duration = float(raw)
            duration_source = "ocr.json (video_duration_sec)"
        except (TypeError, ValueError):
            duration = None
    if not duration or duration <= 0:
        raise ToolError(
            "duration unknown; pass --video <file> or --duration <seconds>"
        )
    if mode == "ocr" and data.get("video_duration_sec"):
        try:
            if abs(float(data["video_duration_sec"]) - duration) > 0.05:
                log(
                    "WARNING: --video duration differs from ocr.json; "
                    "the OCR may come from another video"
                )
        except (TypeError, ValueError):
            pass

    words = count_words(text)
    if words == 0:
        raise ToolError("no words to count")
    flow = re.sub(r"\s+", " ", text).strip()
    sentences = split_sentences(flow)
    sent_words = [count_words(s) for s in sentences]
    sent_report = [
        {"text": s, "words": n} for s, n in zip(sentences, sent_words)
    ]

    pauses = []
    pause_method = None
    pause_note = None
    if mode == "ocr":
        fps = float(data.get("fps") or 2.0)
        strips = data.get("strips") or []
        run_start = None
        for i, strip in enumerate(strips):
            empty = not (strip.get("text") or "").strip()
            if empty and run_start is None:
                run_start = i
            elif not empty and run_start is not None:
                pauses.append((run_start, i))
                run_start = None
        if run_start is not None:
            pauses.append((run_start, len(strips)))
        min_gap = max(2, int(round(1.0 * fps)))  # >= ~1 second
        items = [
            {
                "start_sec": r3(a / fps),
                "end_sec": r3(b / fps),
                "duration": r3((b - a) / fps),
            }
            for a, b in pauses
            if (b - a) >= min_gap
        ]
        pauses = items
        pause_method = "empty caption gap (>=1 s at the OCR fps)"
        pause_note = "a caption gap is not a speech pause; missing captions can fake one"
    else:
        pauses = []
        pause_method = "not available from a transcript"
        pause_note = "a transcript has no timestamps; use --video for audio pauses"

    if args.video:
        try:
            silence = silence_segments(Path(args.video), duration=duration)
            audio_pauses = {
                "method": "silencedetect -35dB d>=0.3s",
                "count": len(silence),
                "total_sec": r3(sum(s["duration"] for s in silence)),
                "items": silence,
                "note": "audio pause proxy; not a measurement of pauses between words",
            }
        except ToolError as exc:
            audio_pauses = {"available": False, "reason": str(exc)}
    else:
        audio_pauses = {"available": False, "reason": "needs --video"}

    payload = {
        "command": "pace",
        "source": str(src),
        "mode": mode,
        "video": args.video,
        "duration_sec": r3(duration),
        "duration_source": duration_source,
        "words": words,
        "words_per_sec": r3(words / duration),
        "words_per_min": r3(words / duration * 60),
        "syllables_per_sec": None,
        "sentence_count": len(sentences),
        "sentences": sent_report,
        "sentence_words": {
            "mean": r3(sum(sent_words) / len(sent_words)) if sent_words else None,
            "median": r3(float(np.median(sent_words))) if sent_words else None,
            "max": max(sent_words) if sent_words else None,
            "min": min(sent_words) if sent_words else None,
        },
        "pauses": {
            "method": pause_method,
            "count": len(pauses),
            "total_sec": r3(sum(p["duration"] for p in pauses)) if pauses else 0.0,
            "items": pauses,
            "note": pause_note,
        },
        "audio_pauses": audio_pauses,
        "syllables_note": "syllables are not counted; needs a dictionary/hypothesis, not a guess",
        "notes": [
            (
                "OCR text has had consecutive identical lines deduped."
                if mode == "ocr"
                else "Text from a transcript; not OCR."
            ),
            "This pace is a machine estimate; the felt pace is still judged by a human.",
        ],
    }

    lines = [
        f"source    : {src} (mode {mode})",
        f"duration  : {duration:.2f} s ({duration_source})",
        f"words     : {words}",
        f"rate      : {payload['words_per_sec']:.2f} words/second "
        f"({payload['words_per_min']:.0f} words/minute)",
        f"sentences : {len(sentences)} | mean "
        f"{payload['sentence_words']['mean'] or 0:.1f} words, "
        f"longest {payload['sentence_words']['max'] or 0} words",
    ]
    if mode == "ocr" and pauses:
        lines.append(
            f"gaps      : {len(pauses)} caption gaps >=1 s, total "
            f"{payload['pauses']['total_sec']:.2f} s"
        )
        for p in pauses[:5]:
            lines.append(
                f"  - {p['start_sec']:.1f}-{p['end_sec']:.1f} s "
                f"({p['duration']:.1f} s)"
            )
    if audio_pauses.get("count"):
        lines.append(
            f"audio     : {audio_pauses['count']} pause segments, total "
            f"{audio_pauses['total_sec']:.2f} s (silencedetect)"
        )
    for note in payload["notes"] + [pause_note]:
        if note:
            lines.append(f"note      : {note}")
    return payload, lines


# ---------------------------------------------------------------------------
# motion
# ---------------------------------------------------------------------------


def cmd_motion(args) -> tuple[dict, list[str]]:
    media = media_info(args.video)
    n = int(args.frames)
    if n < 2:
        raise ToolError("--frames must be at least 2")
    fps = n / media.duration
    frames = decode_gray(
        media.path, fps, MOTION_W, MOTION_H, max_frames=n
    )
    if len(frames) < 2:
        raise ToolError("fewer than 2 frames decoded; cannot compute diff")

    diffs = np.abs(
        frames[1:].astype(np.int16) - frames[:-1].astype(np.int16)
    ).mean(axis=(1, 2))
    step = 1.0 / fps
    times = [i * step for i in range(len(frames))]

    freeze_runs = []
    run_start = None
    for i, diff in enumerate(diffs):
        if diff <= FREEZE_THRESHOLD:
            if run_start is None:
                run_start = i
        else:
            if run_start is not None:
                freeze_runs.append((run_start, i + 1))
                run_start = None
    if run_start is not None:
        freeze_runs.append((run_start, len(diffs)))

    freezes = []
    for a, b in freeze_runs:
        count = b - a + 1
        if count > 3:
            freezes.append(
                {
                    "start_sec": r3(times[a]),
                    "end_sec": r3(times[b]),
                    "frames": count,
                    "duration_sec": r3(times[b] - times[a]),
                }
            )
    frozen_frames = sum(f["frames"] for f in freezes)

    order = np.argsort(diffs)[::-1][:5]
    top_motion = [
        {
            "from_sec": r3(times[int(i)]),
            "to_sec": r3(times[int(i) + 1]),
            "mean_abs_diff": r3(float(diffs[int(i)])),
        }
        for i in order
    ]

    payload = {
        "command": "motion",
        "video": str(media.path),
        "duration_sec": r3(media.duration),
        "sampled_frames": len(frames),
        "requested_frames": n,
        "sample_size": f"{MOTION_W}x{MOTION_H} grayscale",
        "sample_fps": r3(fps),
        "diff_metric": "mean absolute difference (0-255)",
        "median": r3(float(np.median(diffs))),
        "mean": r3(float(np.mean(diffs))),
        "p95": r3(float(np.percentile(diffs, 95))),
        "max": r3(float(np.max(diffs))),
        "pairs": len(diffs),
        "freeze_threshold": FREEZE_THRESHOLD,
        "freeze_min_frames": 4,
        "freeze_runs": freezes,
        "freeze_frames": frozen_frames,
        "freeze_ratio": r3(frozen_frames / len(frames)),
        "top_motion": top_motion,
        "series": [
            {
                "from_sec": r3(times[i]),
                "to_sec": r3(times[i + 1]),
                "diff": r3(float(diffs[i])),
            }
            for i in range(len(diffs))
        ],
        "notes": [
            "Motion numbers, not a composition judgement.",
            "Freeze = 4+ consecutive sample frames with diff <= "
            f"{FREEZE_THRESHOLD}; it can also be a deliberate still frame.",
        ],
    }

    lines = [
        f"video     : {media.path}",
        f"sample    : {len(frames)} evenly spaced frames @ {fps:.2f} fps, "
        f"{MOTION_W}x{MOTION_H} gray",
        f"diff      : median {payload['median']:.3f}, mean {payload['mean']:.3f}, "
        f"p95 {payload['p95']:.3f}, max {payload['max']:.3f} (0-255)",
        f"freeze    : {len(freezes)} runs >3 identical frames "
        f"({frozen_frames} frames, {payload['freeze_ratio'] * 100:.1f}%)",
    ]
    for f in freezes[:5]:
        lines.append(
            f"  - {f['start_sec']:.2f}-{f['end_sec']:.2f} s "
            f"({f['frames']} frames, {f['duration_sec']:.2f} s)"
        )
    lines.append("largest motion:")
    for m in top_motion[:3]:
        lines.append(
            f"  - {m['from_sec']:.2f}-{m['to_sec']:.2f} s: "
            f"{m['mean_abs_diff']:.2f}"
        )
    lines.append("note      : motion numbers, not a judgement of feel/composition.")
    return payload, lines


# ---------------------------------------------------------------------------
# audio
# ---------------------------------------------------------------------------


def parse_ebur128(stderr_text: str) -> dict:
    integrated = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s+LUFS", stderr_text)
    lra = re.findall(r"LRA:\s*(-?\d+(?:\.\d+)?)\s+LU", stderr_text)
    peaks = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s+dBFS", stderr_text)
    return {
        "integrated_lufs": r3(float(integrated[-1])) if integrated else None,
        "lra_lu": r3(float(lra[-1])) if lra else None,
        "true_peak_dbtp": r3(float(peaks[-1])) if peaks else None,
    }


def cmd_audio(args) -> tuple[dict, list[str]]:
    media = media_info(args.video)
    if not media.audio:
        raise ToolError(f"no audio stream in {args.video}")

    stderr = run_ffmpeg(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostats",
            "-i",
            str(media.path),
            "-map",
            "0:a:0",
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        use_stderr=True,
    )
    loud = parse_ebur128(stderr)
    if loud["integrated_lufs"] is None:
        raise ToolError("ebur128 produced no loudness summary")

    silence = silence_segments(media.path, duration=media.duration)

    sr = 16000
    samples = decode_pcm(media.path, sr)
    win = int(round(0.5 * sr))
    usable = (len(samples) // win) * win
    windows = samples[:usable].reshape(-1, win) if usable else np.empty((0, win))
    if len(windows) == 0:
        raise ToolError("audio too short for 0.5 s RMS")
    rms = np.sqrt(np.mean(windows.astype(np.float64) ** 2, axis=1))
    db = np.where(rms > 0, 20 * np.log10(np.maximum(rms, 1e-6) / 32768.0), -100.0)
    times = np.arange(len(windows)) * 0.5

    onsets = []
    for i in range(1, len(db)):
        delta = db[i] - db[i - 1]
        ratio = (rms[i] + 1e-9) / (rms[i - 1] + 1e-9)
        if delta >= 3.0 and ratio >= 1.4 and db[i] > -50:
            onsets.append(
                {
                    "time_sec": r3(float(times[i])),
                    "delta_db": r3(float(delta)),
                    "rms_dbfs": r3(float(db[i])),
                }
            )

    seg_count = int(round(media.duration / 6.0))
    seg_count = min(12, max(8, seg_count))
    seg_count = min(seg_count, len(windows))
    edges = np.linspace(0, len(windows), seg_count + 1).astype(int)
    segments = []
    for k in range(seg_count):
        a, b = int(edges[k]), int(edges[k + 1])
        if b <= a:
            continue
        seg_rms = float(np.sqrt(np.mean(windows[a:b].astype(np.float64) ** 2)))
        seg_db = 20 * math.log10(max(seg_rms, 1e-6) / 32768.0)
        segments.append(
            {
                "index": len(segments) + 1,
                "start_sec": r3(a * 0.5),
                "end_sec": r3(min(media.duration, b * 0.5)),
                "rms_dbfs": r3(seg_db),
            }
        )
    if segments:
        mean_db = float(np.mean([s["rms_dbfs"] for s in segments]))
        for seg in segments:
            if seg["rms_dbfs"] >= mean_db + 3:
                seg["label"] = "high"
            elif seg["rms_dbfs"] <= mean_db - 3:
                seg["label"] = "low"
            else:
                seg["label"] = "medium"

    clipping = int(np.count_nonzero(np.abs(samples) >= 32767))
    payload = {
        "command": "audio",
        "video": str(media.path),
        "duration_sec": r3(media.duration),
        "stream": {
            "codec": media.audio[0].get("codec_name"),
            "sample_rate": media.audio[0].get("sample_rate"),
            "channels": media.audio[0].get("channels"),
        },
        "loudness": loud,
        "true_peak_note": "ebur128 Peak = true peak (dBTP); repo limit <= -1.5",
        "silence": {
            "threshold_db": -35,
            "min_duration_sec": 0.3,
            "count": len(silence),
            "total_sec": r3(sum(s["duration"] for s in silence)),
            "segments": silence,
        },
        "rms_window_sec": 0.5,
        "rms_dbfs": {
            "median": r3(float(np.median(db))),
            "mean": r3(float(np.mean(db))),
            "min": r3(float(np.min(db))),
            "max": r3(float(np.max(db))),
        },
        "onsets": onsets,
        "onset_note": "rough onset: jump >=3 dB and RMS ratio >=1.4 per 0.5 s",
        "energy_segments": segments,
        "segment_count": len(segments),
        "clipping_samples": clipping,
        "notes": [
            "Loudness/peak from ffmpeg ebur128, not from listening.",
            "Energy segments are split evenly; not automatic chapter detection.",
            *(
                [
                    f"Short duration: only {len(segments)} segments "
                    "(target 8-12; capped by the number of 0.5 s windows)."
                ]
                if len(segments) < 8
                else []
            ),
        ],
    }

    lines = [
        f"video     : {media.path}",
        f"loudness  : {loud['integrated_lufs']:.2f} LUFS integrated"
        + (f", LRA {loud['lra_lu']:.1f} LU" if loud["lra_lu"] is not None else ""),
        f"true peak : {loud['true_peak_dbtp']:.2f} dBTP" if loud["true_peak_dbtp"] is not None else "true peak : ?",
        f"silence   : {len(silence)} segments, total "
        f"{payload['silence']['total_sec']:.2f} s (-35 dB, >=0.3 s)",
        f"rms 0.5s  : median {payload['rms_dbfs']['median']:.1f} dBFS, "
        f"min {payload['rms_dbfs']['min']:.1f}, max {payload['rms_dbfs']['max']:.1f}",
        f"onset     : {len(onsets)} rough jumps",
    ]
    for o in onsets[:6]:
        lines.append(f"  - {o['time_sec']:.1f} s (+{o['delta_db']:.1f} dB)")
    lines.append(f"segments  : {len(segments)} energy segments")
    for seg in segments:
        lines.append(
            f"  #{seg['index']:02d} {seg['start_sec']:5.1f}-{seg['end_sec']:5.1f} s  "
            f"{seg['rms_dbfs']:6.1f} dBFS  {seg['label']}"
        )
    if clipping:
        lines.append(f"clipping  : {clipping} samples hit full scale")
    lines.append("note      : audio numbers, not a judgement of feel; listening stays with a human.")
    return payload, lines


# ---------------------------------------------------------------------------
# all
# ---------------------------------------------------------------------------


def write_json(path: Path, payload: dict) -> None:
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def cmd_all(args) -> tuple[dict, list[str]]:
    media = media_info(args.video)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    probe_args = argparse.Namespace(video=str(media.path), window=args.window, json=False)
    probe, probe_lines = cmd_probe(probe_args)
    write_json(out_dir / "probe.json", probe)

    sheet_args = argparse.Namespace(
        video=str(media.path),
        out_dir=str(out_dir / "sheets"),
        fps=args.fps,
        cols=args.cols,
        rows=args.rows,
        thumb_width=args.thumb_width,
        max_frames=args.max_frames,
        json=False,
    )
    sheets, sheets_lines = cmd_sheets(sheet_args)
    write_json(out_dir / "sheets.json", sheets)

    motion_args = argparse.Namespace(video=str(media.path), frames=args.frames, json=False)
    motion, motion_lines = cmd_motion(motion_args)
    write_json(out_dir / "motion.json", motion)

    audio, audio_lines = cmd_audio(argparse.Namespace(video=str(media.path), json=False))
    write_json(out_dir / "audio.json", audio)

    captions = None
    captions_lines: list[str] = []
    if args.captions:
        if args.top is None or args.height is None:
            raise ToolError("--captions needs --top and --height")
        cap_args = argparse.Namespace(
            video=str(media.path),
            out_dir=str(out_dir / "captions"),
            top=args.top,
            height=args.height,
            fps=args.cap_fps,
            max_frames=args.cap_max_frames,
            ocr_lang=args.ocr_lang,
            json=False,
        )
        captions, captions_lines = cmd_captions(cap_args)
        write_json(out_dir / "captions.json", captions)

    payload = {
        "command": "all",
        "video": str(media.path),
        "out_dir": str(out_dir),
        "probe": probe,
        "sheets": sheets,
        "motion": motion,
        "audio": audio,
        "captions": captions,
        "limitations": [
            "This tool does not hear or watch.",
            "Caption OCR is optional and can misread.",
            "Pace/beat still has to be read by a human from the sheets and numbers.",
        ],
    }
    write_json(out_dir / "analysis.json", payload)

    lines = ["== PROBE ==", *probe_lines, "", "== SHEETS ==", *sheets_lines]
    lines += ["", "== MOTION ==", *motion_lines, "", "== AUDIO ==", *audio_lines]
    if captions:
        lines += ["", "== CAPTIONS ==", *captions_lines]
    lines += ["", f"JSON summary: {out_dir / 'analysis.json'}"]
    return payload, lines


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the result as JSON (JSON only on stdout)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ref_teardown.py",
        description=(
            "Measured teardown of a reference video: probe, contact sheet, "
            "caption, pace, motion, and audio. Does not judge feel."
        ),
    )
    sub = parser.add_subparsers(dest="command", metavar="<subcommand>")

    p = sub.add_parser("probe", help="compact ffprobe + frame duplication check")
    p.add_argument("video")
    p.add_argument(
        "--window",
        type=float,
        default=12.0,
        help="first seconds checked for duplication (default 12)",
    )
    add_json_flag(p)
    p.set_defaults(func=cmd_probe)

    p = sub.add_parser("sheets", help="time-labelled JPEG contact sheet")
    p.add_argument("video")
    p.add_argument("out_dir")
    p.add_argument("--fps", type=float, default=1.0, help="frames per second (default 1)")
    p.add_argument("--cols", type=int, default=5)
    p.add_argument("--rows", type=int, default=4)
    p.add_argument("--thumb-width", type=int, default=DEFAULT_SHEET_THUMB_W)
    p.add_argument(
        "--max-frames",
        type=int,
        default=DEFAULT_MAX_SHEET_FRAMES,
        help=f"cap on extracted frames (default {DEFAULT_MAX_SHEET_FRAMES})",
    )
    add_json_flag(p)
    p.set_defaults(func=cmd_sheets)

    p = sub.add_parser("captions", help="crop the caption band + optional OCR")
    p.add_argument("video")
    p.add_argument("out_dir")
    p.add_argument("--top", type=int, required=True, help="band top offset (px)")
    p.add_argument("--height", type=int, required=True, help="band height (px)")
    p.add_argument("--fps", type=float, default=2.0, help="crops per second (default 2)")
    p.add_argument("--max-frames", type=int, default=1200)
    p.add_argument(
        "--ocr-lang", default="eng", help="tesseract language (default eng; try ind)"
    )
    add_json_flag(p)
    p.set_defaults(func=cmd_captions)

    p = sub.add_parser("pace", help="words/second, words per sentence, pauses")
    p.add_argument("source", help="ocr.json from captions, or a .txt transcript")
    p.add_argument("--video", help="source video (for duration and audio pauses)")
    p.add_argument("--duration", type=float, help="duration in seconds when there is no video")
    add_json_flag(p)
    p.set_defaults(func=cmd_pace)

    p = sub.add_parser("motion", help="mean absolute diff + freeze detection")
    p.add_argument("video")
    p.add_argument("--frames", type=int, default=60)
    add_json_flag(p)
    p.set_defaults(func=cmd_motion)

    p = sub.add_parser("audio", help="loudness, silence, RMS, energy segments")
    p.add_argument("video")
    add_json_flag(p)
    p.set_defaults(func=cmd_audio)

    p = sub.add_parser("all", help="probe + sheets + motion + audio")
    p.add_argument("video")
    p.add_argument("out_dir")
    p.add_argument("--fps", type=float, default=1.0, help="sheet fps (default 1)")
    p.add_argument("--cols", type=int, default=5)
    p.add_argument("--rows", type=int, default=4)
    p.add_argument("--thumb-width", type=int, default=DEFAULT_SHEET_THUMB_W)
    p.add_argument("--max-frames", type=int, default=DEFAULT_MAX_SHEET_FRAMES)
    p.add_argument("--frames", type=int, default=60, help="motion sample frames")
    p.add_argument("--window", type=float, default=12.0)
    p.add_argument("--captions", action="store_true", help="also crop captions")
    p.add_argument("--top", type=int)
    p.add_argument("--height", type=int)
    p.add_argument("--cap-fps", type=float, default=2.0)
    p.add_argument("--cap-max-frames", type=int, default=1200)
    p.add_argument("--ocr-lang", default="eng")
    add_json_flag(p)
    p.set_defaults(func=cmd_all)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    try:
        payload, lines = args.func(args)
    except ToolError as exc:
        log(f"ERROR: {exc}")
        return 2
    except KeyboardInterrupt:
        log("CANCELLED")
        return 130

    if getattr(args, "json", False):
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
