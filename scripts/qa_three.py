#!/usr/bin/env python3
"""qa_three.py — Gate 2 stills for the Three.js plate renderer.

The plate is rendered by Chrome headless + Three.js, so a "scene QA" that
inspects a Blender file proves nothing about what the camera will see. This
script renders real stills through the same runtime the plate uses
(`scripts/three/still.mjs`) and checks them, cheaply, before a 60–90 minute
render:

1. stills at frame 1, the last video frame, the guard frame `N+1`, the
   `PREVIEW_FRAME` (default 1), and the start of every SID in
   `02-three/timeline.json` (mapped to `t = (frame - 1) / fps`);
2. a labelled contact sheet `06-output/qa/preview/contact-sheet.jpg`
   (`f#### · t.tts · SID`);
3. a 3×4 colour grid per still → `06-output/qa/preview/preview.json`
   (mean RGB, saturation, luminance) and an overall `mean_rgb`;
4. a near-black check with the **same thresholds as `qa_frames.py`**
   (`NEAR_BLACK_MEAN = 16.0`, `NEAR_BLACK_DARK_RATIO = 0.98`) → critical;
5. still size must be exactly `STILL_W` × `STILL_H` (default 270×480, env
   `STILL_W`/`STILL_H`), and the contact sheet must hold every still.

Advisory (a warning, or a failure with `--strict`):

- a still whose mean greyscale is outside the loose 8–250 band
  (almost black or almost white — look at it);
- a still with mean saturation < 0.01 (perfectly flat, e.g. an empty plane);
- a still whose mean RGB deviates > 25 from the median across all stills
  (a shot that suddenly changes colour temperature).

What this script deliberately does **not** do (the plan removes it, because a
tool cannot judge it): camera travel per frame, camera jump detection,
unregistered flash peaks, and HUD/badge children. Those are **diperiksa
manusia** — a human opens the contact sheet and 3–5 stills. Gate 2 also stays
mandatory; a PASS here is not a Gate 2 approval.

Usage:

    python scripts/qa_three.py --production production/<slug>
    python scripts/qa_three.py --production production/<slug> --strict

Output:
    06-output/qa/preview/still-*.png
    06-output/qa/preview/contact-sheet.jpg
    06-output/qa/preview/preview.json
    06-output/qa/qa-three.json

Exit: 0 pass, 1 critical (or advisory with --strict), 2 cannot be evaluated
(still.mjs/Chrome failed, or a required input file is missing).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

try:  # imported as `scripts.qa_three` (unit tests)
    from scripts import jobcfg as jobcfg_module
except ImportError:  # run directly: python scripts/qa_three.py
    import jobcfg as jobcfg_module
    import prodpaths

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover - friendly message only
    Image = None

SCRIPTS = Path(__file__).resolve().parent
REPO = SCRIPTS.parent

# Same thresholds as qa_frames.py, imported rather than retyped so the two
# gates can never disagree. `qa_frames` imports PIL + jobcfg only (no Blender,
# no bpy), so importing it here is safe and cheap.
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
try:  # imported as `scripts.qa_three`
    from scripts import qa_frames
except ImportError:  # run directly / scripts on sys.path
    try:
        import qa_frames  # type: ignore
    except ImportError:  # pragma: no cover - only if Pillow is missing
        qa_frames = None

if qa_frames is not None:
    NEAR_BLACK_MEAN = qa_frames.NEAR_BLACK_MEAN
    NEAR_BLACK_DARK_RATIO = qa_frames.NEAR_BLACK_DARK_RATIO
    _frame_stats = qa_frames.compute_stats
    _is_near_black = qa_frames.is_near_black
else:  # pragma: no cover - fallback copy, values kept identical on purpose
    NEAR_BLACK_MEAN = 16.0
    NEAR_BLACK_DARK_RATIO = 0.98

    def _frame_stats(path, thumb=(135, 240)):
        with Image.open(path) as image:
            small = image.convert("L").resize(thumb, Image.Resampling.BOX)
        histogram = small.histogram()
        total = sum(histogram)
        if total == 0:
            return {"mean": 0.0, "dark_ratio": 1.0}
        mean = sum(v * c for v, c in enumerate(histogram)) / total
        return {"mean": round(mean, 3),
                "dark_ratio": round(sum(histogram[:16]) / total, 4)}

    def _is_near_black(row):
        return (row.get("dark_ratio", 0) >= NEAR_BLACK_DARK_RATIO
                and row.get("mean", 255) <= NEAR_BLACK_MEAN)

DEFAULT_STILL_W = 270
DEFAULT_STILL_H = 480
ADVISORY_MEAN_MIN = 8.0
ADVISORY_MEAN_MAX = 250.0
ADVISORY_SATURATION_MIN = 0.01
ADVISORY_RGB_DEVIATION = 25.0


# ============================================================
# Plan: frame list (pure, unit-tested)
# ============================================================
def frame_from_time(seconds: float, fps: int) -> int:
    """Absolute frame for an absolute time: render.mjs uses t = (f-1)/fps."""
    return int(round(float(seconds) * int(fps))) + 1


def sid_frame(shot: dict, sid: dict, fps: int) -> int:
    """First frame at or after one SID start inside a shot.

    `timeline.json` stores `sids[].start` as an absolute time and
    `sids[].offset` as the time since the shot started, so both
    `shot.start + offset` and `sid.start` name the same instant. Prefer the
    offset (it survives a future timeline change that stores local times) and
    fall back to the absolute start.

    The start often falls between frame times (e.g. 28.08 s at 30 fps, where
    frame 843 is 28.0667 s and frame 844 is 28.1 s). Rounding would pick 843,
    the last frame *before* the beat — and when a cut lands on the same instant
    that frame belongs to the previous shot. Use the first frame at or after
    the start so the still shows the beat the label has just entered.
    """
    start = float(shot.get("start", 0.0) or 0.0)
    if sid.get("offset") is not None:
        seconds = start + float(sid["offset"])
    else:
        seconds = float(sid.get("start", 0.0) or 0.0)
    steps = math.ceil(round(seconds * int(fps), 6))
    return int(steps) + 1


def build_still_plan(timeline: dict, frames: int, render_frames: int,
                     fps: int, preview_frame: int = 1) -> list[dict]:
    """Ordered, de-duplicated stills with their labels.

    Always: frame 1, the last video frame, the guard frame, and the preview
    frame. Plus the first frame of every SID, so every beat has a picture.

    Mandatory frames are only merged on the exact same frame number: the guard
    `N+1` is always exactly one frame after the last video frame `N`, and
    dropping it would silently remove the loop proof from Gate 2. SID starts
    are merged within 1 frame of an existing still (they usually land a frame
    or two from a rounded boundary).
    """
    request: list[dict] = []

    def add(frame: int, label: str, sid: str = "", shot: str = "",
            tolerance: int = 0) -> None:
        frame = max(1, min(int(render_frames), int(frame)))
        for old in request:
            if abs(old["frame"] - frame) <= tolerance:
                # Keep a SID label over a generic "frame 1" label, so the
                # contact sheet says which beat the hook frame belongs to.
                if not old["sid"] and sid:
                    old.update(label=label, sid=sid, shot=shot)
                return
        request.append({"frame": frame, "label": label, "sid": sid,
                        "shot": shot})

    add(1, "hook", shot=(timeline.get("shots") or [{}])[0].get("shot", ""))
    add(frames, "last video", shot=_shot_at(timeline, frames, fps))
    add(render_frames, "guard N+1", shot=_shot_at(timeline, render_frames, fps))
    add(int(preview_frame), f"preview f{int(preview_frame)}",
        shot=_shot_at(timeline, int(preview_frame), fps))
    for shot in timeline.get("shots") or []:
        for sid in shot.get("sids") or []:
            sid_name = str(sid.get("sid", "")).strip().upper()
            add(sid_frame(shot, sid, fps), sid_name or "SID",
                sid=sid_name, shot=str(shot.get("shot", "")), tolerance=1)

    request.sort(key=lambda item: item["frame"])
    for item in request:
        item["time"] = round((item["frame"] - 1) / float(fps or 1), 3)
    return request


def _shot_at(timeline: dict, frame: int, fps: int) -> str:
    t = (frame - 1) / float(fps or 1)
    for shot in timeline.get("shots") or []:
        start = float(shot.get("start", 0.0) or 0.0)
        dur = float(shot.get("dur", 0.0) or 0.0)
        if start <= t < start + dur:
            return str(shot.get("shot", ""))
    return ""


# ============================================================
# Colour: 3x4 grid per still (mean RGB / saturation / luminance)
# ============================================================
# These two functions are plain PIL maths. They are kept local (not imported
# from a shared module) so Gate 2 has no dependency beyond Pillow.
def color_sample(path, column: int = 3, line: int = 4) -> list[dict]:
    """3×4 grid samples per still: mean RGB, saturation, luminance."""
    if Image is None:
        return []
    try:
        img = Image.open(path).convert("RGB")
    except OSError:
        return []

    result = []
    w, h = img.size
    for by in range(line):
        for bx in range(column):
            cx = min(w - 1, round((bx + 0.5) * w / column))
            cy = min(h - 1, round((by + 0.5) * h / line))
            x0, x1 = max(0, cx - 2), min(w, cx + 3)
            y0, y1 = max(0, cy - 2), min(h, cy + 3)
            raw = img.crop((x0, y0, x1, y1)).tobytes()
            pixels = [raw[i:i + 3] for i in range(0, len(raw), 3)]
            if not pixels:
                continue
            r = sum(p[0] for p in pixels) / len(pixels)
            g = sum(p[1] for p in pixels) / len(pixels)
            b = sum(p[2] for p in pixels) / len(pixels)
            peak, low = max(r, g, b), min(r, g, b)
            sat = 0.0 if peak <= 0 else (peak - low) / peak
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            result.append({
                "x": bx,
                "y": by,
                "rgb": [round(r, 1), round(g, 1), round(b, 1)],
                "hex": "#%02x%02x%02x" % (round(r), round(g), round(b)),
                "saturation": round(sat, 4),
                "luminance": round(lum, 1),
            })
    return result


def summarize_color(samples: list[dict]) -> dict:
    if not samples:
        return {"count": 0}
    n = len(samples)
    return {
        "count": n,
        "mean_rgb": [
            round(sum(s["rgb"][i] for s in samples) / n, 1) for i in range(3)
        ],
        "mean_saturation": round(
            sum(s["saturation"] for s in samples) / n, 4),
        "min_luminance": min(s["luminance"] for s in samples),
        "max_luminance": max(s["luminance"] for s in samples),
    }


def _median(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


# ============================================================
# Images
# ============================================================
def _font(size: int):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                break
    return ImageFont.load_default()


def make_contact_sheet(stills: list[dict], out: Path) -> int:
    """Labelled JPEG grid; returns the number of images placed (0 on failure).

    Layout: 4 columns, a caption band under each still (frame / second / SID).
    """
    if Image is None or not stills:
        return 0
    present = [s for s in stills if Path(s["path"]).exists()]
    if not present:
        return 0

    column = min(4, len(present))
    rows = math.ceil(len(present) / column)
    with Image.open(present[0]["path"]) as first:
        width, height = first.size
    band = 46
    gap = 8
    header = 44
    sheet = Image.new(
        "RGB",
        (column * (width + gap) + gap,
         header + rows * (height + band + gap) + gap),
        (24, 24, 28),
    )
    draw = ImageDraw.Draw(sheet)
    font = _font(18)
    small = _font(14)
    draw.text((gap, 12), "Gate 2 stills — Three.js plate", fill=(235, 235, 230),
              font=font)

    placed = 0
    for i, still in enumerate(present):
        x = gap + (i % column) * (width + gap)
        y = header + (i // column) * (height + band + gap)
        try:
            with Image.open(still["path"]) as image:
                tile = image.convert("RGB").resize((width, height))
        except OSError:
            continue
        sheet.paste(tile, (x, y + band))
        draw.text((x + 4, y + 4), f"f{still['frame']:04d} · "
                  f"{still['time']:.2f}s · {still['label']}",
                  fill=(250, 210, 130), font=small)
        draw.text((x + 4, y + 22), f"SID {still.get('sid') or '-'} · "
                  f"{still.get('shot') or '-'}",
                  fill=(220, 220, 220), font=small)
        placed += 1

    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return placed


# ============================================================
# Server + stills
# ============================================================
def _loader_ok(port: int) -> bool:
    """True when `port` serves THIS repo's shared loader (not a stale POC)."""
    try:
        import urllib.request

        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/scripts/three/index.html", timeout=1.5
        ) as response:
            body = response.read().decode("utf-8", "replace")
        return "thin plate loader" in body.lower()
    except Exception:
        return False


def _port_answers(port: int) -> bool:
    """True when anything at all is listening and answering on `port`."""
    import socket

    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return True
    except OSError:
        return False


def ensure_server(production: Path) -> tuple[int, subprocess.Popen | None]:
    """Return (port, process-or-None). Starts a server only when needed.

    A port can be answered by a different project (a stale POC, or any other
    service). Reusing it would serve the wrong files, so a server is accepted
    only when it serves THIS repo's loader; otherwise the next port is tried
    and the chosen one printed.
    """
    base = int(os.environ.get("PORT", "8787") or 8787)
    # The log belongs to this production, not to the current directory: run.py
    # sets MGP_PRODUCTION, but a direct `--production DIR` call does not.
    log_dir = Path(production) / "06-output" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)

    for port in range(base, base + 11):
        if _loader_ok(port):
            print(f"→ Reusing the plate server on port {port}")
            return port, None
        check = subprocess.run(
            ["node", str(SCRIPTS / "three" / "server.mjs"),
             "--check", "--port", str(port)],
            capture_output=True,
        )
        if check.returncode == 0 or _port_answers(port):
            print(f"⚠️  Port {port} is answered by a server that is not this "
                  f"repo's plate loader; trying {port + 1}", file=sys.stderr)
            continue

        handle = open(log_dir / "server.log", "ab")
        process = subprocess.Popen(
            ["node", str(SCRIPTS / "three" / "server.mjs"),
             "--port", str(port)],
            stdout=handle, stderr=subprocess.STDOUT,
        )
        for _ in range(50):
            time.sleep(0.1)
            if _loader_ok(port):
                print(f"→ Plate server on port {port}")
                return port, process
            if process.poll() is not None:
                break
        else:
            process.terminate()
            raise RuntimeError(
                f"server.mjs did not answer on port {port}; see "
                f"{log_dir / 'server.log'}"
            )
        # The process exited (e.g. EADDRINUSE from a race): try the next port.
        print(f"⚠️  server.mjs could not bind port {port}; trying {port + 1}",
              file=sys.stderr)

    raise RuntimeError(f"no free port in {base}–{base + 10}")


def js_number(value: float) -> str:
    """Format a number like JS `String(n)` (still.mjs names its files that way)."""
    number = float(value)
    if number.is_integer():
        return str(int(number))
    return repr(number)


def still_path(out: Path, prefix: str, seconds: float) -> Path:
    name = f"{prefix}-{js_number(seconds).replace('.', '_')}.png"
    return out / name


def render_stills(scene: Path, out: Path, plan: list[dict], width: int,
                  height: int, port: int) -> None:
    cmd = [
        "node", str(SCRIPTS / "three" / "still.mjs"),
        "--scene", str(scene),
        "--at", ",".join(js_number(item["time"]) for item in plan),
        "--out", str(out),
        "--prefix", "still",
        "--width", str(width),
        "--height", str(height),
        "--port", str(port),
    ]
    result = subprocess.run(cmd, cwd=REPO)
    if result.returncode != 0:
        raise RuntimeError(
            f"still.mjs failed (exit {result.returncode}); Gate 2 cannot be "
            "evaluated"
        )


# ============================================================
# Main
# ============================================================
def analyse(stills: list[dict], width: int, height: int) -> tuple[list, list]:
    """Return (critical, advisory) from still files already rendered."""
    critical: list[dict] = []
    advisory: list[dict] = []
    means: list[float] = []
    for still in stills:
        path = Path(still["path"])
        frame = still["frame"]
        if not path.exists():
            critical.append({"frame": frame, "kind": "missing_still",
                             "detail": f"{path} was not written"})
            continue
        try:
            with Image.open(path) as image:
                size = image.size
        except OSError as err:
            critical.append({"frame": frame, "kind": "unreadable",
                             "detail": f"{err}"})
            continue
        if size != (width, height):
            critical.append({
                "frame": frame, "kind": "bad_size",
                "detail": f"{size[0]}×{size[1]} ≠ {width}×{height}",
            })
        stats = _frame_stats(path)
        still["mean"] = stats["mean"]
        still["dark_ratio"] = stats["dark_ratio"]
        means.append(float(stats["mean"]))
        if _is_near_black(stats):
            critical.append({
                "frame": frame, "kind": "near_black",
                "detail": f"mean {stats['mean']} with dark_ratio "
                          f"{stats['dark_ratio']} (≥{NEAR_BLACK_DARK_RATIO})",
            })
        elif stats["mean"] < ADVISORY_MEAN_MIN:
            advisory.append({
                "frame": frame, "kind": "very_dark",
                "detail": f"mean {stats['mean']} < {ADVISORY_MEAN_MIN}",
            })
        elif stats["mean"] > ADVISORY_MEAN_MAX:
            advisory.append({
                "frame": frame, "kind": "very_bright",
                "detail": f"mean {stats['mean']} > {ADVISORY_MEAN_MAX}",
            })

    median_rgb = [
        _median([float(s["mean_rgb"][i]) for s in stills if s.get("mean_rgb")])
        for i in range(3)
    ]
    for still in stills:
        rgb = still.get("mean_rgb")
        if not rgb:
            continue
        if float(still.get("mean_saturation", 1.0)) < ADVISORY_SATURATION_MIN:
            advisory.append({
                "frame": still["frame"], "kind": "flat_colour",
                "detail": f"mean saturation {still['mean_saturation']} "
                          f"< {ADVISORY_SATURATION_MIN}",
            })
        deviation = max(abs(float(rgb[i]) - median_rgb[i]) for i in range(3))
        if deviation > ADVISORY_RGB_DEVIATION:
            advisory.append({
                "frame": still["frame"], "kind": "colour_outlier",
                "detail": f"mean RGB {rgb} deviates {deviation:.1f} from "
                          f"median {[round(v, 1) for v in median_rgb]} "
                          f"(> {ADVISORY_RGB_DEVIATION})",
            })

    return critical, advisory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Gate 2: Three.js stills + PNG checks before the render.",
    )
    parser.add_argument("--production", required=True, metavar="DIR")
    parser.add_argument("--strict", action="store_true",
                        help="treat advisory warnings as a failure (exit 1)")
    parser.add_argument("--json", action="store_true",
                        help="print the report as JSON")
    args = parser.parse_args(argv)

    if Image is None:
        print("ERROR: Pillow is not installed (pip install Pillow).",
              file=sys.stderr)
        return 2

    root = Path(args.production).resolve()
    scene = root / "02-three"
    required = (scene / "timeline.json", scene / "parts.json",
                scene / "scene.js")
    for path in required:
        if not path.is_file():
            print(f"ERROR: {path} is missing; Gate 2 cannot be evaluated.",
                  file=sys.stderr)
            print("       Run stage 3 (author.py + three_timeline.py) first.",
                  file=sys.stderr)
            return 2

    try:
        cfg = jobcfg_module.load(root)
    except SystemExit as err:  # jobcfg prints on bad numbers
        print(f"ERROR: jobcfg failed: {err}", file=sys.stderr)
        return 2
    except ValueError as err:
        print(f"ERROR: jobcfg failed: {err}", file=sys.stderr)
        return 2

    fps = int(cfg["FPS"])
    frames = int(cfg["FRAMES"])
    render_frames = int(cfg["RENDER_FRAMES"])
    preview_frame = int(os.environ.get("PREVIEW_FRAME", "1") or 1)
    width = int(os.environ.get("STILL_W", DEFAULT_STILL_W) or DEFAULT_STILL_W)
    height = int(os.environ.get("STILL_H", DEFAULT_STILL_H) or DEFAULT_STILL_H)

    try:
        timeline = json.loads((scene / "timeline.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError) as err:
        print(f"ERROR: timeline.json is unreadable: {err}", file=sys.stderr)
        return 2

    out_dir = root / "06-output" / "qa" / "preview"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Preflight before deleting anything: the old stills are the human's last
    # Gate 2 evidence. Wiping them and then failing on a missing tool leaves the
    # gate with nothing to look at, which is worse than not running at all.
    missing = [name for name in ("node", "google-chrome")
               if shutil.which(name) is None]
    if missing and not (missing == ["google-chrome"]
                        and shutil.which("chromium")):
        print("ERROR: Gate 2 cannot run: "
              + ", ".join(missing) + " not on PATH.", file=sys.stderr)
        print("       Existing stills were left untouched.", file=sys.stderr)
        return 2

    # Old stills would otherwise be counted as "requested" by the sheet check.
    for old in out_dir.glob("still-*.png"):
        old.unlink()

    plan = build_still_plan(timeline, frames, render_frames, fps,
                            preview_frame)
    for item in plan:
        item["path"] = str(still_path(out_dir, "still", item["time"]))

    started = time.time()
    server = None
    try:
        port, server = ensure_server(root)
        render_stills(scene, out_dir, plan, width, height, port)
    except (RuntimeError, OSError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        print("       Gate 2 cannot be evaluated: a human must look at the "
              "stills and no render should start.", file=sys.stderr)
        return 2
    finally:
        if server is not None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()

    samples = []
    for item in plan:
        path = Path(item["path"])
        grid = color_sample(path) if path.exists() else []
        colour = summarize_color(grid)
        item["color"] = colour
        item["mean_rgb"] = colour.get("mean_rgb")
        item["mean_saturation"] = colour.get("mean_saturation")
        samples.extend(grid)

    critical, advisory = analyse(plan, width, height)
    overall = summarize_color(samples)

    contact = out_dir / "contact-sheet.jpg"
    placed = make_contact_sheet(plan, contact)
    if placed < len(plan):
        critical.append({
            "frame": 0, "kind": "contact_sheet",
            "detail": f"{placed}/{len(plan)} stills in {contact.name}",
        })

    report = {
        "checked": "qa_three",
        "production": root.name,
        "fps": fps,
        "frames": {
            "video": frames,
            "render": render_frames,
            "stills": [s["frame"] for s in plan],
        },
        "still_size": [width, height],
        "critical": critical,
        "advisory": advisory,
        "color": overall,
        "stills": [
            {
                "frame": s["frame"],
                "time": s["time"],
                "label": s["label"],
                "sid": s.get("sid", ""),
                "shot": s.get("shot", ""),
                "path": s["path"],
                "mean": s.get("mean"),
                "dark_ratio": s.get("dark_ratio"),
                "mean_rgb": s.get("mean_rgb"),
                "mean_saturation": s.get("mean_saturation"),
                "color": s.get("color", {}),
            }
            for s in plan
        ],
        "contact_sheet": str(contact) if contact.exists() else None,
        "elapsed_s": round(time.time() - started, 1),
        "watched_by_human": [
            "camera travel per frame",
            "camera jump / flash peaks",
            "HUD / badge children",
        ],
        "note": "PASS here is not a Gate 2 approval; a human opens the "
                "contact sheet and 3–5 stills.",
    }

    qa_dir = root / "06-output" / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    (qa_dir / "qa-three.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (out_dir / "preview.json").write_text(
        json.dumps({
            "production": root.name,
            "still_size": [width, height],
            "color": overall,
            "stills": [
                {"frame": s["frame"], "time": s["time"],
                 "sid": s.get("sid", ""), "color": s.get("color", {})}
                for s in plan
            ],
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"=== Gate 2 stills: {root.name} ===")
        print(f"{'frame':>6}  {'time':>7}  {'mean':>7}  {'dark':>6}  "
              f"{'sat':>6}  label")
        for still in plan:
            print(f"{still['frame']:>6}  {still['time']:>7.2f}  "
                  f"{still.get('mean', 0):>7.1f}  "
                  f"{still.get('dark_ratio', 0):>6.3f}  "
                  f"{still.get('mean_saturation', 0):>6.3f}  "
                  f"{still['label']}")
        print(f"contact sheet: {contact} ({placed}/{len(plan)} stills)")
        print(f"colour: mean RGB {overall.get('mean_rgb')} · "
              f"saturation {overall.get('mean_saturation')} · "
              f"luminance {overall.get('min_luminance')}–"
              f"{overall.get('max_luminance')}")
        for item in critical:
            print(f"CRITICAL f{item['frame']:04d} {item['kind']}: "
                  f"{item['detail']}")
        for item in advisory:
            print(f"advisory f{item['frame']:04d} {item['kind']}: "
                  f"{item['detail']}")
        print(f"report: {qa_dir / 'qa-three.json'}  "
              f"({report['elapsed_s']} s)")

    if critical:
        print(f"FAIL: {len(critical)} critical still defect(s).", file=sys.stderr)
        return 1
    if advisory and args.strict:
        print(f"FAIL (--strict): {len(advisory)} advisory warning(s).",
              file=sys.stderr)
        return 1
    if advisory:
        print(f"⚠️  {len(advisory)} advisory warning(s); Gate 2 still needs a "
              "human.", file=sys.stderr)
    print("PASS (tool checks only; composition/camera are human-checked).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
