#!/usr/bin/env python3
"""check_loop.py — cek seam video N frame terhadap guard N+1.

Scene merender N+1 frame. Frame 1..N masuk video; frame N+1 adalah guard:
harus sama dengan frame 1, tetapi tidak diencode. Kalau guard sama, langkah
N -> 1 adalah langkah gerak normal, bukan lompatan.

Yang diukur:
1. Identitas piksel frame 1 vs frame N+1 (max, mean, p99.9). Toleransi kecil
   dipakai karena EEVEE/GPU tidak byte-identik (lihat
   docs/benchmark-render-gpu.md).
2. Besar langkah 1->2, N->1, dan N-1->N. Langkah seam yang jauh lebih besar
   atau jauh lebih kecil dari tetangganya adalah warning; arah gerak tetap
   diperiksa di qa_scene (kamera/objek), bukan dari rata-rata piksel.

Exit 1 kalau identitas guard gagal. Warning tidak menggagalkan kecuali
`--strict`. Ini alat ukur; keputusan tayang tetap manusia di Gate 4.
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
        raise ValueError(f"ukuran frame beda: {a.shape} vs {b.shape}")
    return np.abs(a - b)


def _mean_diff(path_a: Path, path_b: Path) -> float | None:
    if not (path_a.is_file() and path_b.is_file()):
        return None
    return round(float(_diff(_load_rgb(path_a), _load_rgb(path_b)).mean()), 4)


def _frame_path(plate: Path, number_data: int) -> Path:
    return plate / f"f_{number_data:04d}.png"


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Cek identitas frame 1 vs guard N+1 dan langkah seam.",
    )
    p.add_argument("--production", metavar="DIR",
                   help="folder produksi (default MGP_PRODUCTION / cwd)")
    p.add_argument("--out", metavar="PATH",
                   help="laporan JSON (default 06-output/qa/seam.json)")
    p.add_argument("--json", action="store_true", help="cetak JSON ke stdout")
    p.add_argument("--max-diff", type=int, default=4,
                   help="selisih kanal maksimum frame 1 vs N+1 (default 4)")
    p.add_argument("--max-mean", type=float, default=0.10,
                   help="rata-rata selisih kanal maksimum (default 0.10)")
    p.add_argument("--max-p999", type=float, default=2.0,
                   help="persentil 99,9 selisih kanal maksimum (default 2.0)")
    p.add_argument("--strict", action="store_true",
                   help="warning juga membuat exit 1")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    root = (Path(args.production).resolve() if args.production
            else production_root())
    try:
        cfg = load_jobcfg(root)
    except Exception as err:
        print(f"ERROR: jobcfg gagal: {err}", file=sys.stderr)
        return 2

    video_frames = int(cfg["FRAMES"])
    render_frames = int(cfg["RENDER_FRAMES"])
    plate = root / "03-plate"
    guard_path = _frame_path(plate, render_frames)
    first_path = _frame_path(plate, 1)

    defects: list[dict] = []
    warnings: list[dict] = []
    identity = None

    if not first_path.is_file() or not guard_path.is_file():
        defects.append({
            "code": "guard_hilang",
            "message": f"{first_path.name} atau {guard_path.name} tidak ada",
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
                        f"frame 1 vs {render_frames} beda: "
                        f"max {identity['max']} (>{args.max_diff}), "
                        f"mean {identity['mean']} (>{args.max_mean}), "
                        f"p99.9 {identity['p999']} (>{args.max_p999})"
                    ),
                })

    steps = {
        "start_1_2": _mean_diff(_frame_path(plate, 1), _frame_path(plate, 2)),
        "seam_N_1": _mean_diff(_frame_path(plate, video_frames), first_path),
        "prev_Nm1_N": _mean_diff(_frame_path(plate, max(1, video_frames - 1)),
                                  _frame_path(plate, video_frames)),
    }
    if (steps["seam_N_1"] is not None
            and steps["start_1_2"] is not None
            and steps["prev_Nm1_N"] is not None):
        ref = max(steps["start_1_2"], steps["prev_Nm1_N"])
        if ref > 0.05 and steps["seam_N_1"] > 2.5 * ref:
            warnings.append({
                "code": "langkah_seam_besar",
                "message": (
                    f"langkah N->1 {steps['seam_N_1']} jauh lebih besar "
                    f"dari tetangga {ref}; cek gerak/kecepatan di qa_scene"
                ),
            })
        elif ref > 0.05 and steps["seam_N_1"] < 0.2 * ref:
            warnings.append({
                "code": "langkah_seam_kecil",
                "message": (
                    f"langkah N->1 {steps['seam_N_1']} jauh lebih kecil "
                    f"dari tetangga {ref}; cek apakah ada pause di seam"
                ),
            })

    result = {
        "ok": not defects,
        "production": str(root),
        "video_frames": video_frames,
        "render_frames": render_frames,
        "guard_frame": str(guard_path),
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
        print(f"=== Cek seam: {root.name} ===")
        print(f"video {video_frames} frame; render {render_frames} "
              f"(guard {render_frames} tidak diencode)")
        if identity:
            print(f"frame 1 vs {render_frames}: max {identity['max']}, "
                  f"mean {identity['mean']}, p99.9 {identity['p999']}")
        if all(v is not None for v in steps.values()):
            print(f"langkah: 1->2 {steps['start_1_2']}, "
                  f"N->1 {steps['seam_N_1']}, "
                  f"N-1->N {steps['prev_Nm1_N']}")
        for d in defects:
            print(f"❌ {d['code']}: {d['message']}")
        for w in warnings:
            print(f"⚠️  {w['code']}: {w['message']}")
        print(f"verdict: {'PASS' if not defects else 'FAIL'} "
              f"({len(warnings)} warning)")
        print(f"laporan: {out}")

    gagal = bool(defects) or (args.strict and bool(warnings))
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
