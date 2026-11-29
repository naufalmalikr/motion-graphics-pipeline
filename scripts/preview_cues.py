#!/usr/bin/env python3
"""preview_cues.py — cheap preview ladder before the full film render (P1-6).

What it produces (default to `production/<slug>/06-output/qa/preview/`):

1. **Cue stills** 270×480, 4 samples, at the hook, each section (sentence
   start), the finale, and the loop frame.
2. **Contact sheet** JPEG labelled with frame/second/cue name.
3. **Motion strip** 5–7 frames around visibility events (part swap /
   entry / exit) from the `qa_scene.py` report.
4. **Full-res peak frame** for every flash reported by `qa_scene.py`.
5. **Colour check** ≥12 samples (3×4 grid per still): mean RGB, saturation,
   luminance.

The script never renders the full film. Every render uses `list`/`still`
mode from `02-blender/scene.py`. Defaults `--max-stills 0` and
`--max-flash 0` mean every cue/flash is rendered; a positive value is only
an optional cap if the preview gets too expensive.

Examples:

    python scripts/preview_cues.py --production production/<slug>
    python scripts/preview_cues.py --production production/<slug> --max-stills 8
    python scripts/preview_cues.py --production production/<slug> --json

Output JSON: `06-output/qa/preview/preview-cues.json`.
Exit: 0 success, 2 Blender/Pillow unavailable or render failed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import qa_scene  # noqa: E402
from cues import Cues  # noqa: E402
from jobcfg import load as load_jobcfg  # noqa: E402

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover - friendly message only
    Image = None


# ============================================================
# CUE
# ============================================================
def _time(frame: int, fps: int) -> float:
    return round((frame - 1) / float(fps or 1), 3)


def frame_from_seconds(seconds: float, frame_end: int, fps: int) -> int:
    return max(1, min(frame_end, round(float(seconds) * fps)))


def cue_important(cues: Cues, frame_end: int, fps: int,
                max_stills: int) -> list[dict]:
    """Hook + each section + finale + loop.

    ``max_stills <= 0`` means every cue (no cut); a positive value limits
    the number of stills.
    """
    urut = sorted(cues.sentences.items(), key=lambda kv: kv[1]["start"])
    candidates = []
    for i, (sid, info) in enumerate(urut):
        if i == 0:
            label = "hook"
        elif i == len(urut) - 1:
            label = "finale"
        else:
            label = f"section {sid}"
        frame = frame_from_seconds(info["start"], frame_end, fps)
        candidates.append({"frame": frame, "sid": sid, "label": label})

    loop = {"frame": frame_end, "sid": "loop", "label": "loop"}
    if not candidates or candidates[-1]["frame"] != loop["frame"]:
        candidates.append(loop)

    # Drop frames that are too close (within 2 frames), prefer the earlier one.
    unique = []
    for item in candidates:
        if any(abs(item["frame"] - u["frame"]) <= 1 for u in unique):
            continue
        unique.append(item)

    if max_stills > 0 and len(unique) > max_stills:
        if max_stills <= 2:
            select = [unique[0], unique[-1]][:max_stills]
        else:
            center = unique[1:-1]
            count = max_stills - 2
            if len(center) > count:
                index = [round(j * (len(center) - 1) / max(1, count - 1))
                          for j in range(count)]
                center = [center[i] for i in sorted(set(index))]
            select = [unique[0], *center, unique[-1]][:max_stills]
        unique = select

    for item in unique:
        item["time"] = _time(item["frame"], fps)
    return unique


def select_event(report: dict | None, frame_end: int, count: int,
                menu: int = 6) -> list[dict]:
    """Pick spread-out entry/exit events for the motion strip."""
    if not report:
        return []
    event = []
    for ev in report.get("events") or []:
        frame = int(ev["frame"])
        if frame < menu // 2 + 1 or frame > frame_end - menu // 2:
            continue
        event.append(ev)

    dipilih = []
    for ev in sorted(event, key=lambda e: e["frame"]):
        if any(abs(ev["frame"] - d["frame"]) < 20 for d in dipilih):
            continue
        dipilih.append(ev)
        if len(dipilih) >= count:
            break
    return dipilih


def frame_motion(pusat: int, count: int, frame_end: int) -> list[int]:
    count = max(5, min(7, count))
    start = max(1, pusat - count // 2)
    end = min(frame_end, start + count - 1)
    start = max(1, end - count + 1)
    return list(range(start, end + 1))


# ============================================================
# BLENDER
# ============================================================
def find_blender(explicit: str | None) -> str | None:
    return qa_scene.find_blender(explicit)


def _run(cmd: list[str], timeout: int) -> None:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=timeout)
    except subprocess.TimeoutExpired as err:
        raise RuntimeError(
            f"Blender exceeded the {timeout} s timeout."
        ) from err
    if result.returncode != 0:
        ekor = (result.stderr or result.stdout or "").strip().splitlines()[-10:]
        raise RuntimeError(
            f"Blender failed (exit {result.returncode}):\n" + "\n".join(ekor)
        )


def render_list(scene: Path, frames: list[int], out_dir: Path,
                  blender: str, timeout: int,
                  width: int | None = None, height: int | None = None,
                  samples: int | None = None) -> None:
    if not frames:
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    args = [
        blender, "-b", "--python", str(scene), "--",
        "list", "--frames", ",".join(str(f) for f in sorted(set(frames))),
        "--out-dir", str(out_dir),
    ]
    if width:
        args += ["--width", str(width)]
    if height:
        args += ["--height", str(height)]
    if samples:
        args += ["--samples", str(samples)]
    _run(args, timeout)


# ============================================================
# IMAGES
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


def make_contact_sheet(stills: list[dict], out: Path) -> bool:
    if Image is None or not stills:
        return False
    ada = [s for s in stills if Path(s["path"]).exists()]
    if not ada:
        return False

    column = min(4, len(ada))
    line = math.ceil(len(ada) / column)
    example = Image.open(ada[0]["path"])
    width, height = example.size
    band = 46
    gap = 8
    header = 44
    sheet = Image.new(
        "RGB",
        (column * (width + gap) + gap,
         header + line * (height + band + gap) + gap),
        (24, 24, 28),
    )
    draw = ImageDraw.Draw(sheet)
    font = _font(18)
    small = _font(14)
    draw.text((gap, 12), "Cue preview — 270×480, 4 samples",
              fill=(235, 235, 230), font=font)

    for i, s in enumerate(ada):
        x = gap + (i % column) * (width + gap)
        y = header + (i // column) * (height + band + gap)
        try:
            img = Image.open(s["path"]).convert("RGB").resize((width, height))
        except OSError:
            continue
        sheet.paste(img, (x, y + band))
        draw.text((x + 4, y + 4), f"f{s['frame']:04d} · {s['time']:.2f}s",
                  fill=(250, 210, 130), font=small)
        draw.text((x + 4, y + 22), s["label"][:34],
                  fill=(220, 220, 220), font=small)

    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return True


def make_motion_strip(images: list[dict], out: Path, title: str) -> bool:
    if Image is None or not images:
        return False
    ada = [s for s in images if Path(s["path"]).exists()]
    if not ada:
        return False

    example = Image.open(ada[0]["path"]).convert("RGB")
    height = 300
    width = round(example.width * height / example.height)
    band = 44
    gap = 6
    header = 40
    strip = Image.new(
        "RGB",
        (len(ada) * (width + gap) + gap, header + height + band + gap),
        (24, 24, 28),
    )
    draw = ImageDraw.Draw(strip)
    draw.text((gap, 10), title, fill=(235, 235, 230), font=_font(17))
    for i, s in enumerate(ada):
        x = gap + i * (width + gap)
        img = Image.open(s["path"]).convert("RGB").resize((width, height))
        strip.paste(img, (x, header))
        draw.text((x + 3, header + height + 6),
                  f"f{s['frame']:04d} {s['time']:.2f}s",
                  fill=(250, 210, 130), font=_font(13))
        if s.get("event"):
            draw.text((x + 3, header + height + 22), s["event"][:20],
                      fill=(200, 200, 200), font=_font(11))

    out.parent.mkdir(parents=True, exist_ok=True)
    strip.save(out, quality=88)
    return True


def color_sample(path: Path, column: int = 3, line: int = 4) -> list[dict]:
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
            raw_2 = img.crop((x0, y0, x1, y1)).tobytes()
            piksel = [raw_2[i:i + 3] for i in range(0, len(raw_2), 3)]
            if not piksel:
                continue
            r = sum(p[0] for p in piksel) / len(piksel)
            g = sum(p[1] for p in piksel) / len(piksel)
            b = sum(p[2] for p in piksel) / len(piksel)
            limit, mini = max(r, g, b), min(r, g, b)
            sat = 0.0 if limit <= 0 else (limit - mini) / limit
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
        "samples": samples,
    }


# ============================================================
# QA
# ============================================================
def load_qa(production: Path, blender: str | None, timeout: int) -> dict | None:
    """Read qa-scene.json; if missing/stale, run none mode."""
    qa_path = production / "06-output" / "qa" / "qa-scene.json"
    scene = production / "02-blender" / "scene.py"
    if qa_path.exists() and (not scene.exists()
                             or qa_path.stat().st_mtime >= scene.stat().st_mtime):
        try:
            return json.loads(qa_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    if not scene.exists() or not blender:
        return None
    try:
        dump, version = qa_scene.fetch_dump(
            scene, qa_path.parent / "scene-dump.json", blender, timeout)
    except RuntimeError as err:
        print(f"⚠️  QA scene failed: {err}", file=sys.stderr)
        return None
    report = qa_scene.build_report(
        dump, production.name, str(scene), blender=version)
    qa_path.parent.mkdir(parents=True, exist_ok=True)
    qa_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    return report


def _name_safe(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", text).strip("-") or "object"


# ============================================================
# MAIN
# ============================================================
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Cheap preview ladder: cue stills, contact sheet, motion.",
    )
    p.add_argument("--production", required=True, metavar="DIR")
    p.add_argument("--out", metavar="DIR",
                   help="output folder (default 06-output/qa/preview)")
    p.add_argument("--max-stills", type=int, default=0,
                   help="maximum cue stills; 0 = all cues (default: 0)")
    p.add_argument("--motion-frames", type=int, default=6,
                   help="frames per motion strip, 5–7 (default 6)")
    p.add_argument("--max-motion-strips", type=int, default=3)
    p.add_argument("--max-flash", type=int, default=0,
                   help="maximum full-res flash peaks; 0 = all peaks "
                        "(default: 0)")
    p.add_argument("--width", type=int, default=270)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--samples", type=int, default=4)
    p.add_argument("--blender", metavar="PATH")
    p.add_argument("--timeout", type=int, default=1200,
                   help="timeout per Blender call (seconds)")
    p.add_argument("--json", action="store_true",
                   help="print a JSON summary to stdout")
    args = p.parse_args(argv)

    if Image is None:
        print("ERROR: Pillow is not installed (pip install Pillow).",
              file=sys.stderr)
        return 2

    production = Path(args.production).resolve()
    scene = production / "02-blender" / "scene.py"
    if not scene.exists():
        print(f"ERROR: scene missing: {scene}", file=sys.stderr)
        return 2
    blender = find_blender(args.blender)
    if not blender:
        print("ERROR: Blender not found (set BLENDER or PATH).",
              file=sys.stderr)
        return 2

    try:
        config = load_jobcfg(production)
    except SystemExit as err:
        print(f"ERROR: jobcfg failed: {err}", file=sys.stderr)
        return 2

    fps = int(config["FPS"])
    frame_end = int(config["FRAMES"])
    out = (Path(args.out) if args.out
           else production / "06-output" / "qa" / "preview").resolve()
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "raw"
    start = time.time()

    words = production / "04-audio" / "words.json"
    script = production / "04-audio" / "script.json"
    try:
        cues = Cues(words_path=words,
                    script_path=script if script.exists() else None)
    except (OSError, ValueError, KeyError) as err:
        print(f"ERROR: cues unreadable: {err}", file=sys.stderr)
        return 2

    stills = cue_important(cues, frame_end, fps, args.max_stills)
    report_qa = load_qa(production, blender, args.timeout)

    # Motion strips around visibility events.
    events = select_event(report_qa, frame_end, args.max_motion_strips,
                         args.motion_frames)
    motion = []
    for ev in events:
        frames = frame_motion(int(ev["frame"]), args.motion_frames, frame_end)
        motion.append({"event": ev, "frames": frames})

    all_frame = [s["frame"] for s in stills]
    for m in motion:
        all_frame.extend(m["frames"])
    all_frame = sorted(set(all_frame))

    try:
        render_list(scene, all_frame, raw, blender, args.timeout,
                      width=args.width, height=args.height,
                      samples=args.samples)
    except RuntimeError as err:
        print(f"ERROR: preview render failed: {err}", file=sys.stderr)
        return 2

    # Cue contact sheet.
    list_still = []
    for s in stills:
        path = raw / f"f_{s['frame']:04d}.png"
        list_still.append({**s, "path": str(path)})
    contact = out / "contact-sheet.jpg"
    contact_ok = make_contact_sheet(list_still, contact)

    # Motion strip.
    strip_files = []
    label_event = {}
    for m in motion:
        for f in m["frames"]:
            label_event.setdefault(f, []).append(
                f"{m['event']['action']} {m['event']['object']}")
    for i, m in enumerate(motion, 1):
        ev = m["event"]
        images = [{
            "frame": f,
            "time": _time(f, fps),
            "path": str(raw / f"f_{f:04d}.png"),
            "event": "; ".join(label_event.get(f, [])),
        } for f in m["frames"]]
        title = (f"Motion strip {i}: {ev['action']} {ev['object']} "
                 f"@ f{ev['frame']} ({ev['time']:.2f}s)")
        path = out / f"motion-strip-{i:02d}.jpg"
        if make_motion_strip(images, path, title):
            strip_files.append(str(path))

    # Full-res peak frame for each flash reported by qa_scene.
    flash_files = []
    all_flash = []
    if report_qa:
        all_flash = (report_qa.get("flash") or {}).get("peaks") or []
    flash_peak = all_flash if args.max_flash <= 0 else all_flash[:args.max_flash]
    if flash_peak:
        flash_frames = sorted({int(p["frame"]) for p in flash_peak})
        flash_dir = out / "flash"
        try:
            render_list(scene, flash_frames, flash_dir, blender,
                          args.timeout)
        except RuntimeError as err:
            print(f"⚠️  full-res flash render failed: {err}", file=sys.stderr)
        else:
            for p in flash_peak:
                path = flash_dir / f"f_{int(p['frame']):04d}.png"
                flash_files.append({
                    "object": p["object"],
                    "frame": p["frame"],
                    "time": p["time"],
                    "path": str(path),
                    "exists": path.exists(),
                })

    # Colour check: at least 12 samples; 3x4 grid per still.
    samples = []
    for s in list_still:
        if Path(s["path"]).exists():
            for smp in color_sample(Path(s["path"])):
                samples.append({**smp, "frame": s["frame"],
                                "label": s["label"]})
    if len(samples) < 12:
        # Extra samples from motion frames so the 12-sample threshold is still met.
        for m in motion:
            for f in m["frames"]:
                path = raw / f"f_{f:04d}.png"
                if path.exists():
                    for smp in color_sample(path):
                        samples.append({**smp, "frame": f,
                                        "label": "motion"})
                if len(samples) >= 12:
                    break
            if len(samples) >= 12:
                break
    color = summarize_color(samples)

    result = {
        "ok": True,
        "production": production.name,
        "fps": fps,
        "frame_end": frame_end,
        "max_stills": args.max_stills,
        "render": {
            "width": args.width,
            "height": args.height,
            "samples": args.samples,
            "cue_frames": len(stills),
            "extra_frames": len(all_frame) - len(stills),
            "total_lowres": len(all_frame),
        },
        "stills": list_still,
        "contact_sheet": str(contact) if contact_ok else None,
        "motion_strips": strip_files,
        "flash_peaks": flash_files,
        "flash_total": len(all_flash),
        "colour": color,
        "qa_scene": str(production / "06-output" / "qa" / "qa-scene.json")
                    if report_qa else None,
        "elapsed_s": round(time.time() - start, 1),
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    json_path = out / "preview-cues.json"
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"=== Cue preview: {production.name} ===")
        print(f"cue stills: {len(stills)} frames "
              f"({args.width}×{args.height}, {args.samples} samples)")
        for s in stills:
            print(f"  f{s['frame']:04d} {s['time']:6.2f}s  {s['label']}")
        print(f"motion strip: {len(strip_files)}")
        print(f"flash full-res: {len(flash_files)}/{len(all_flash)}")
        print(f"colour sample: {color.get('count')} · "
              f"mean RGB {color.get('mean_rgb')} · "
              f"saturation {color.get('mean_saturation')} · "
              f"luminance {color.get('min_luminance')}–"
              f"{color.get('max_luminance')}")
        if contact_ok:
            print(f"contact sheet: {contact}")
        for path in strip_files:
            print(f"motion:        {path}")
        print(f"report:        {json_path}")
        print(f"time:          {result['elapsed_s']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
