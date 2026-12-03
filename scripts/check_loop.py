#!/usr/bin/env python3
"""check_loop.py — check the seam of the N-frame video against the N+1 guard.

The scene renders N+1 frames. Frames 1..N go into the video; frame N+1 is the
guard: it must equal frame 1, but it is not encoded. When the guard matches,
the N -> 1 step is a normal motion step, not a jump.

What is measured:
1. Pixel identity of frame 1 vs frame N+1 (max, mean, p99.9). A small
   tolerance is used because GPU output is not byte-identical (see
   docs/benchmark-render-gpu.md).
2. The size of steps 1->2, N->1, and N-1->N. A seam step far larger or far
   smaller than its neighbours is a warning; motion direction is still
   checked by a human on the contact sheet, not from pixel averages.

Exit 1 when guard identity fails. Warnings do not fail unless `--strict`.
This is a measuring tool; the publish decision stays with the human at Gate 4.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobcfg import load as load_jobcfg  # noqa: E402
from prodpaths import production_root  # noqa: E402


def _load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"), dtype=np.int16)


def _diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if a.shape != b.shape:
        raise ValueError(f"frame sizes differ: {a.shape} vs {b.shape}")
    return np.abs(a - b)


def _mean_diff(path_a: Path, path_b: Path) -> float | None:
    if not (path_a.is_file() and path_b.is_file()):
        return None
    return round(float(_diff(_load_rgb(path_a), _load_rgb(path_b)).mean()), 4)


def _frame_path(plate: Path, number_data: int) -> Path:
    return plate / f"f_{number_data:04d}.png"


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Check frame 1 vs guard N+1 identity and the seam step.",
    )
    p.add_argument("--production", metavar="DIR",
                   help="production folder (default MGP_PRODUCTION / cwd)")
    p.add_argument("--out", metavar="PATH",
                   help="JSON report (default 06-output/qa/seam.json)")
    p.add_argument("--json", action="store_true", help="print JSON to stdout")
    p.add_argument("--max-diff", type=int, default=4,
                   help="maximum channel difference frame 1 vs N+1 (default 4)")
    p.add_argument("--max-mean", type=float, default=0.10,
                   help="maximum mean channel difference (default 0.10)")
    p.add_argument("--max-p999", type=float, default=2.0,
                   help="maximum 99.9th percentile channel difference (default 2.0)")
    p.add_argument("--range", metavar="A-B", dest="frame_range",
                   help=("check a sample instead of the whole plate. The guard "
                         "is always compared with frame 1 (it is rendered at "
                         "t=0 by contract), so the sample must include frame 1; "
                         "the seam step is reported only when B is the last "
                         "video frame. Useful before the full render."))
    p.add_argument("--strict", action="store_true",
                   help="warnings also make exit 1")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    root = (Path(args.production).resolve() if args.production
            else production_root())
    try:
        cfg = load_jobcfg(root)
    except Exception as err:
        print(f"ERROR: jobcfg failed: {err}", file=sys.stderr)
        return 2

    video_frames = int(cfg["FRAMES"])
    render_frames = int(cfg["RENDER_FRAMES"])
    plate = root / "03-plate"
    guard_path = _frame_path(plate, render_frames)

    # `--range A-B` checks a sample that was rendered on its own (Gate 2), so
    # the plate may contain only A..B plus the guard. The guard is ALWAYS
    # rendered from t=0 (plan §3.1), so its reference is frame 1 — never frame A.
    # A sample that does not include frame 1 cannot check guard identity, and
    # saying so is better than comparing two unrelated frames.
    range_a = range_b = None
    if args.frame_range:
        try:
            left, right = args.frame_range.split("-", 1)
            range_a, range_b = int(left), int(right)
        except ValueError:
            print(f"ERROR: --range wants A-B (got {args.frame_range!r})",
                  file=sys.stderr)
            return 2
        if range_a < 1 or range_b < range_a:
            print(f"ERROR: invalid --range {args.frame_range}",
                  file=sys.stderr)
            return 2
        range_b = min(range_b, video_frames)

    first_path = _frame_path(plate, 1)
    start_frame = 1  # the guard's source by contract
    end_frame = range_b if range_b else video_frames
    end_path = _frame_path(plate, end_frame)

    defects: list[dict] = []
    warnings: list[dict] = []
    identity = None

    if not first_path.is_file() or not guard_path.is_file():
        defects.append({
            "code": "guard_hilang",
            "message": (
                f"{first_path.name} or {guard_path.name} is missing"
                + (" (a --range sample that excludes frame 1 cannot prove "
                   "guard identity; render frame 1 too)"
                   if range_a and range_a > 1 else "")
            ),
        })
    else:
        try:
            a, b = _load_rgb(first_path), _load_rgb(guard_path)
            diff = _diff(a, b)
        except (OSError, ValueError) as err:
            defects.append({"code": "guard_baca", "message": str(err)})
        else:
            identity = {
                "max": int(diff.max()),
                "mean": round(float(diff.mean()), 4),
                "p999": round(float(np.percentile(diff, 99.9)), 4),
                "pixels_gt_2": round(float((diff > 2).mean()), 6),
            }
            if (identity["max"] > args.max_diff
                    or identity["mean"] > args.max_mean
                    or identity["p999"] > args.max_p999):
                defects.append({
                    "code": "guard_beda",
                    "message": (
                        f"frame {start_frame} vs {render_frames} differ: "
                        f"max {identity['max']} (>{args.max_diff}), "
                        f"mean {identity['mean']} (>{args.max_mean}), "
                        f"p99.9 {identity['p999']} (>{args.max_p999})"
                    ),
                })

    # Step sizes: the seam step is only meaningful when the sample ends at the
    # last video frame. A partial range still reports the guard identity.
    last_video = _frame_path(plate, video_frames)
    sample_complete = end_frame == video_frames
    steps = {
        "start_1_2": _mean_diff(_frame_path(plate, 1), _frame_path(plate, 2)),
        "seam_N_1": _mean_diff(end_path, first_path) if sample_complete else None,
        "prev_Nm1_N": _mean_diff(_frame_path(plate, max(1, video_frames - 1)),
                                  last_video) if sample_complete else None,
    }
    if (steps["seam_N_1"] is not None
            and steps["start_1_2"] is not None
            and steps["prev_Nm1_N"] is not None):
        ref = max(steps["start_1_2"], steps["prev_Nm1_N"])
        if ref > 0.05 and steps["seam_N_1"] > 2.5 * ref:
            warnings.append({
                "code": "langkah_seam_besar",
                "message": (
                    f"N->1 step {steps['seam_N_1']} is far larger "
                    f"than its neighbours {ref}; check motion/velocity on the contact sheet"
                ),
            })
        elif ref > 0.05 and steps["seam_N_1"] < 0.2 * ref:
            warnings.append({
                "code": "langkah_seam_kecil",
                "message": (
                    f"N->1 step {steps['seam_N_1']} is far smaller "
                    f"than its neighbours {ref}; check for a pause at the seam"
                ),
            })

    result = {
        "ok": not defects,
        "production": str(root),
        "video_frames": video_frames,
        "render_frames": render_frames,
        "guard_frame": str(guard_path),
        "guard_source_frame": start_frame,
        "sample_range": [range_a, range_b] if range_a else None,
        "tolerance": {
            "max_diff": args.max_diff,
            "max_mean": args.max_mean,
            "max_p999": args.max_p999,
        },
        "identity": identity,
        "steps": steps,
        "defects": defects,
        "warnings": warnings,
    }

    out = (Path(args.out) if args.out
           else root / "06-output" / "qa" / "seam.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"=== Seam check: {root.name} ===")
        print(f"video {video_frames} frames; render {render_frames} "
              f"(guard {render_frames} not encoded)")
        if range_a:
            print(f"sample range: {range_a}-{end_frame}"
                  + ("" if sample_complete else " (guard identity only: the "
                     "range does not end at the last video frame)"))
        if identity:
            print(f"frame {start_frame} vs {render_frames}: max {identity['max']}, "
                  f"mean {identity['mean']}, p99.9 {identity['p999']}")
        if all(v is not None for v in steps.values()):
            print(f"steps: 1->2 {steps['start_1_2']}, "
                  f"N->1 {steps['seam_N_1']}, "
                  f"N-1->N {steps['prev_Nm1_N']}")
        for d in defects:
            print(f"❌ {d['code']}: {d['message']}")
        for w in warnings:
            print(f"⚠️  {w['code']}: {w['message']}")
        print(f"verdict: {'PASS' if not defects else 'FAIL'} "
              f"({len(warnings)} warning)")
        print(f"report: {out}")

    failed = bool(defects) or (args.strict and bool(warnings))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
