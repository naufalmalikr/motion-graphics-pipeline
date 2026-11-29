#!/usr/bin/env python3
"""qa_frames.py — cari frame plat near-black dan yang menyimpang dari tetangganya.

Alat ukur, bukan gate otomatis: script ini tidak pernah memutuskan film layak.
Ia hanya menandai frame yang perlu dilihat manusia sebelum encode. Exit code
tetap 0 walau ada suspect; `run.py` yang memutuskan gate-nya.

Cara kerja:
1. Scan ``03-plate/f_*.png``.
2. Untuk setiap frame, hitung rata-rata kecerahan (grayscale, downscale
   135×240) dan rasio piksel gelap.
3. Tandai suspect dengan dua tingkat severity:

   - **critical / near_black**: frame hampir hitam total (``dark_ratio >=
     0.98`` dan ``mean <= 16``). Diperiksa untuk SETIAP frame, termasuk frame
     pertama dan terakhir, jadi rangkaian frame hitam yang seragam dengan
     tetangganya tetap tertangkap. Ini yang memblokir gate di `run.py`.
   - **advisory / delta**: frame yang menonjol dari KEDUA tetangganya
     (selisih rata-rata > ``--threshold``). Bisa animasi/flash yang sah, jadi
     hanya peringatan; frame tepi tidak dinilai dengan cara ini karena hanya
     punya satu tetangga.

   Satu frame hanya muncul sekali di daftar; near_black (critical) menang.
   Daftar diurutkan critical dulu, lalu skor menurun.
4. Simpan hasil per frame di ``03-plate/.qa-cache.json`` dengan kunci
   ``mtime`` + ``size``, jadi frame yang tidak berubah tidak dihitung ulang.

Output:
   06-output/qa/scan.json              ringkasan + daftar suspect
   06-output/qa/frame-suspect-*.jpg    crop 3 suspect terkuat (kalau ada)

``scan.json`` memuat ``suspect_count``, ``critical_count``, dan
``advisory_count``. Tiap suspect punya ``kind`` (``near_black``/``delta``) dan
``severity`` (``critical``/``advisory``). Skor near_black = ``255 - mean``
(makin gelap makin tinggi); skor delta = selisih minimum dari kedua tetangga.

Pakai dari folder produksi:
    ../../.venv/bin/python ../../scripts/qa_frames.py
    ../../.venv/bin/python ../../scripts/qa_frames.py --threshold 8 --json
    ../../.venv/bin/python ../../scripts/qa_frames.py --production production/<slug>

Exit code: 0 selalu (walau ada suspect), kecuali input tidak ada (1).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageChops

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobcfg import load as load_jobcfg  # noqa: E402

THUMB = (135, 240)
CACHE_VERSION = 1
FRAME_RE = re.compile(r"^f_(\d+)\.png$", re.IGNORECASE)
CROP_PREFIX = "frame-suspect-"
NEAR_BLACK_DARK_RATIO = 0.98
NEAR_BLACK_MEAN = 16.0


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def frame_number(path: Path) -> int | None:
    match = FRAME_RE.match(path.name)
    return int(match.group(1)) if match else None


def list_frames(plate_dir: Path) -> list[tuple[int, Path]]:
    frames: list[tuple[int, Path]] = []
    for path in plate_dir.iterdir():
        if not path.is_file():
            continue
        number_data = frame_number(path)
        if number_data is not None:
            frames.append((number_data, path))
    frames.sort(key=lambda item: item[0])
    return frames


def cache_key(path: Path) -> str:
    stat = path.stat()
    return f"{stat.st_mtime_ns}:{stat.st_size}"


def compute_stats(path: Path) -> dict:
    """Rata-rata grayscale 0–255 dan rasio piksel < 16 pada thumbnail."""
    with Image.open(path) as image:
        thumb = image.convert("L").resize(THUMB, Image.Resampling.BOX)
    histogram = thumb.histogram()
    total = sum(histogram)
    if total == 0:
        return {"mean": 0.0, "dark_ratio": 1.0}
    mean = sum(value * count for value, count in enumerate(histogram)) / total
    dark = sum(histogram[:16]) / total
    return {"mean": round(mean, 3), "dark_ratio": round(dark, 4)}


def load_cache(path: Path) -> dict:
    try:
        with path.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    if data.get("version") != CACHE_VERSION or not isinstance(data.get("frames"), dict):
        return {}
    return data["frames"]


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    tmp.replace(path)


def is_near_black(row: dict) -> bool:
    """True kalau thumbnail frame hampir hitam total."""
    dark = row.get("dark_ratio")
    mean = row.get("mean")
    return (
        dark is not None
        and mean is not None
        and dark >= NEAR_BLACK_DARK_RATIO
        and mean <= NEAR_BLACK_MEAN
    )


def _neighbours(rows: list[dict],
                index: int) -> tuple[dict | None, dict | None]:
    left = rows[index - 1] if index > 0 else None
    right = rows[index + 1] if index + 1 < len(rows) else None
    return left, right


def build_suspects(rows: list[dict], threshold: float) -> list[dict]:
    """Suspect critical (near-black) + advisory (delta tetangga).

    Near-black diperiksa untuk setiap frame, termasuk frame tepi, supaya
    rangkaian frame hitam yang seragam tetap tertangkap. Delta tetangga hanya
    untuk frame yang punya dua tetangga. Satu frame hanya muncul sekali;
    near-black menang atas delta.
    """
    suspects: list[dict] = []
    already: set[str] = set()

    def add(item: dict) -> None:
        if item["frame"] in already:
            return
        already.add(item["frame"])
        suspects.append(item)

    for index, current in enumerate(rows):
        if not is_near_black(current):
            continue
        left, right = _neighbours(rows, index)
        diff_left = abs(current["mean"] - left["mean"]) if left else None
        diff_right = abs(current["mean"] - right["mean"]) if right else None
        add({
            "frame": current["frame"],
            "number": current["number"],
            "index": index,
            "mean": current["mean"],
            "dark_ratio": current["dark_ratio"],
            "left": left["frame"] if left else None,
            "right": right["frame"] if right else None,
            "diff_left": round(diff_left, 3) if diff_left is not None else None,
            "diff_right": round(diff_right, 3) if diff_right is not None else None,
            "score": round(255.0 - current["mean"], 3),
            "kind": "near_black",
            "severity": "critical",
        })

    for index in range(1, len(rows) - 1):
        left = rows[index - 1]
        current = rows[index]
        right = rows[index + 1]
        diff_left = abs(current["mean"] - left["mean"])
        diff_right = abs(current["mean"] - right["mean"])
        score = min(diff_left, diff_right)
        if score <= threshold:
            continue
        add({
            "frame": current["frame"],
            "number": current["number"],
            "index": index,
            "mean": current["mean"],
            "dark_ratio": current["dark_ratio"],
            "left": left["frame"],
            "right": right["frame"],
            "diff_left": round(diff_left, 3),
            "diff_right": round(diff_right, 3),
            "score": round(score, 3),
            "kind": "delta",
            "severity": "advisory",
        })

    suspects.sort(key=lambda item: (
        0 if item["severity"] == "critical" else 1,
        -item["score"],
    ))
    return suspects


def _reference_image(paths: list[Path], size: tuple[int, int]) -> Image.Image:
    refs = []
    for path in paths:
        with Image.open(path) as image:
            refs.append(image.convert("L").resize(size, Image.Resampling.BOX))
    if not refs:
        raise ValueError("tidak ada frame referensi")
    if len(refs) == 1:
        return refs[0]
    return ImageChops.blend(refs[0], refs[1], 0.5)


def make_crop(frame: Path, neighbours: list[Path], dest: Path) -> dict | None:
    """Crop area yang paling berbeda dari rata-rata tetangga."""
    try:
        with Image.open(frame) as image:
            image = image.convert("RGB")
    except OSError:
        return None

    size = image.size
    reference = _reference_image(neighbours, size)
    diff = ImageChops.difference(image.convert("L"), reference)
    mask = diff.point(lambda value: 255 if value > 24 else 0)
    box = mask.getbbox()
    if box is None:
        width, height = size
        side = min(width, height) // 2
        box = (
            (width - side) // 2,
            (height - side) // 2,
            (width + side) // 2,
            (height + side) // 2,
        )

    pad_x = max(8, int((box[2] - box[0]) * 0.08))
    pad_y = max(8, int((box[3] - box[1]) * 0.08))
    box = (
        max(0, box[0] - pad_x),
        max(0, box[1] - pad_y),
        min(size[0], box[2] + pad_x),
        min(size[1], box[3] + pad_y),
    )
    if box[2] - box[0] < 16 or box[3] - box[1] < 16:
        box = (0, 0, size[0], size[1])

    crop = image.crop(box)
    if crop.width > 540:
        ratio = 540 / crop.width
        crop = crop.resize((540, max(1, round(crop.height * ratio))), Image.Resampling.LANCZOS)
    dest.parent.mkdir(parents=True, exist_ok=True)
    crop.save(dest, "JPEG", quality=85)
    return {"path": str(dest), "box": list(box)}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cari frame near-black dan frame yang menyimpang dari "
                    "kedua tetangganya.",
        epilog="near-black (critical) diperiksa untuk semua frame, termasuk "
               "frame tepi; delta tetangga hanya advisory.",
    )
    parser.add_argument(
        "--production", default=".",
        help="folder produksi (default: folder kerja sekarang)",
    )
    parser.add_argument(
        "--threshold", type=float, default=12.0,
        help="selisih rata-rata grayscale minimum dari kedua tetangga (default: 12)",
    )
    parser.add_argument(
        "--limit", type=int, default=20,
        help="jumlah suspect maksimum yang dicetak/disimpan di scan.json (default: 20)",
    )
    parser.add_argument("--json", action="store_true", help="cetak scan.json ke stdout")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    production = Path(args.production).expanduser().resolve()
    plate_dir = production / "03-plate"
    qa_dir = production / "06-output" / "qa"

    if not plate_dir.is_dir():
        print(f"ERROR: folder {plate_dir} tidak ada.", file=sys.stderr)
        return 1

    frames = list_frames(plate_dir)
    if not frames:
        print(f"ERROR: tidak ada frame f_*.png di {plate_dir}", file=sys.stderr)
        return 1

    cache_path = plate_dir / ".qa-cache.json"
    cache = load_cache(cache_path)
    reused = 0
    computed = 0
    rows: list[dict] = []
    errors: list[dict] = []

    for number_data, path in frames:
        key = cache_key(path)
        entry = cache.get(path.name)
        if entry and entry.get("key") == key:
            stats = {"mean": entry["mean"], "dark_ratio": entry["dark_ratio"]}
            reused += 1
        else:
            try:
                stats = compute_stats(path)
            except OSError as exc:
                errors.append({"frame": path.name, "error": str(exc)})
                cache.pop(path.name, None)
                stats = {"mean": None, "dark_ratio": None}
            computed += 1
        if stats["mean"] is not None:
            cache[path.name] = {"key": key, **stats}
        rows.append({"number": number_data, "frame": path.name, **stats, "path": path})

    # Buang entri cache untuk frame yang sudah tidak ada.
    names = {path.name for _, path in frames}
    pruned = [name for name in cache if name not in names]
    for name in pruned:
        cache.pop(name, None)
    save_json(cache_path, {"version": CACHE_VERSION, "frames": cache})

    readable = [row for row in rows if row["mean"] is not None]
    suspects = build_suspects(readable, args.threshold)
    critical = [item for item in suspects if item["severity"] == "critical"]
    advisory = [item for item in suspects if item["severity"] == "advisory"]
    strongest = suspects[:3]

    if qa_dir.is_dir():
        for old in qa_dir.glob(f"{CROP_PREFIX}*.jpg"):
            old.unlink(missing_ok=True)

    crops = []
    for suspect in strongest:
        index = suspect["index"]
        neighbours = [readable[i]["path"] for i in (index - 1, index + 1)
                      if 0 <= i < len(readable)]
        dest = qa_dir / f"{CROP_PREFIX}{Path(suspect['frame']).stem}.jpg"
        try:
            info = make_crop(readable[index]["path"], neighbours, dest)
        except ValueError:
            # Plate satu frame: tidak ada pembanding untuk crop.
            info = None
        if info:
            crops.append({
                "frame": suspect["frame"],
                "score": suspect["score"],
                "kind": suspect["kind"],
                "severity": suspect["severity"],
                **info,
            })

    try:
        config = load_jobcfg(production)
        video_frames = int(config["FRAMES"])
        render_frames = int(config["RENDER_FRAMES"])
    except Exception:
        video_frames = max(1, len(rows) - 1)
        render_frames = len(rows)

    guard_frame = f"f_{render_frames:04d}.png"
    guard_present = any(row["frame"].casefold() == guard_frame
                        for row in rows)
    limited = suspects[: max(0, args.limit)]
    result = {
        "generated_at": now_iso(),
        "production": str(production),
        "plate_dir": str(plate_dir),
        "threshold": args.threshold,
        "frame_count": len(rows),
        "video_frames": video_frames,
        "render_frames": render_frames,
        "guard_frame": guard_frame,
        "guard_present": guard_present,
        "first_frame": rows[0]["frame"],
        "last_frame": rows[-1]["frame"],
        "suspect_count": len(suspects),
        "critical_count": len(critical),
        "advisory_count": len(advisory),
        "suspects": limited,
        "crops": crops,
        "errors": errors,
        "cache": {
            "path": str(cache_path),
            "reused": reused,
            "computed": computed,
            "pruned": len(pruned),
        },
    }
    save_json(qa_dir / "scan.json", result)

    if args.json:
        json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")
        return 0

    print(f"→ {len(rows)} frame di {plate_dir} "
          f"({video_frames} video + guard {guard_frame})")
    if not guard_present:
        print(f"⚠️  Guard {guard_frame} tidak ada; encode akan menolak.")
    print(f"→ cache: {reused} dipakai ulang, {computed} dihitung, {len(pruned)} dibuang")
    if errors:
        print(f"⚠️  {len(errors)} frame tidak bisa dibaca (lihat \"errors\" di scan.json).")
    if not suspects:
        print(f"✅ Tidak ada frame near-black atau yang menonjol dari kedua "
              f"tetangga (ambang {args.threshold:g}).")
    else:
        print(f"⚠️  {len(suspects)} suspect: {len(critical)} critical "
              f"(near-black), {len(advisory)} advisory (delta); "
              f"ambang {args.threshold:g}, menampilkan {len(limited)}:")
        print(f"   {'frame':<12} {'jenis':<11} {'mean':>8} {'gelap':>7} "
              f"{'Δkiri':>8} {'Δkanan':>8} {'skor':>8}")
        for item in limited:
            diff_left = item.get("diff_left")
            diff_right = item.get("diff_right")
            left_2 = f"{diff_left:>8.1f}" if diff_left is not None else f"{'-':>8}"
            right_2 = f"{diff_right:>8.1f}" if diff_right is not None else f"{'-':>8}"
            print(f"   {item['frame']:<12} {item['kind']:<11} "
                  f"{item['mean']:>8.1f} {item['dark_ratio']:>7.2f} "
                  f"{left_2} {right_2} {item['score']:>8.1f}")
        if len(suspects) > len(limited):
            print(f"   … {len(suspects) - len(limited)} lagi tidak ditampilkan (--limit)")
        for crop in crops:
            print(f"   crop: {crop['path']}")
    print(f"→ scan: {qa_dir / 'scan.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
