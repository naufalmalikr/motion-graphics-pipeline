#!/usr/bin/env python3
"""preview_cues.py — preview ladder murah sebelum render film penuh (P1-6).

Yang dihasilkan (default ke `production/<slug>/06-output/qa/preview/`):

1. **Still cue** 270×480, 4 samples, di hook, tiap section (awal kalimat),
   finale, dan frame loop.
2. **Contact sheet** JPEG berlabel frame/detik/nama cue.
3. **Motion strip** 5–7 frame di sekitar event visibilitas (part swap /
   entry / exit) dari laporan `qa_scene.py`.
4. **Peak frame full-res** untuk setiap flash yang dilaporkan `qa_scene.py`.
5. **Colour check** ≥12 sample (grid 3×4 per still): mean RGB, saturation,
   luminance.

Script tidak pernah merender film penuh. Semua render memakai mode
`list`/`still` dari `02-blender/scene.py`. Default `--max-stills 0` dan
`--max-flash 0` berarti semua cue/flash dirender; nilai positif hanya
pagar opsional kalau preview terlalu mahal.

Contoh:

    python scripts/preview_cues.py --production production/<slug>
    python scripts/preview_cues.py --production production/<slug> --max-stills 8
    python scripts/preview_cues.py --production production/<slug> --json

Output JSON: `06-output/qa/preview/preview-cues.json`.
Exit: 0 sukses, 2 Blender/Pillow tidak tersedia atau render gagal.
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
from jobcfg import muat as muat_jobcfg  # noqa: E402

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover - pesan ramah saja
    Image = None


# ============================================================
# CUE
# ============================================================
def _waktu(frame: int, fps: int) -> float:
    return round((frame - 1) / float(fps or 1), 3)


def frame_dari_detik(detik: float, frame_end: int, fps: int) -> int:
    return max(1, min(frame_end, round(float(detik) * fps)))


def cue_penting(cues: Cues, frame_end: int, fps: int,
                max_stills: int) -> list[dict]:
    """Hook + tiap section + finale + loop.

    ``max_stills <= 0`` berarti semua cue (tanpa pemotongan); nilai positif
    membatasi jumlah still.
    """
    urut = sorted(cues.sentences.items(), key=lambda kv: kv[1]["start"])
    kandidat = []
    for i, (sid, info) in enumerate(urut):
        if i == 0:
            label = "hook"
        elif i == len(urut) - 1:
            label = "finale"
        else:
            label = f"section {sid}"
        frame = frame_dari_detik(info["start"], frame_end, fps)
        kandidat.append({"frame": frame, "sid": sid, "label": label})

    loop = {"frame": frame_end, "sid": "loop", "label": "loop"}
    if not kandidat or kandidat[-1]["frame"] != loop["frame"]:
        kandidat.append(loop)

    # Buang frame yang terlalu rapat (dalam 2 frame), utamakan yang awal.
    unik = []
    for item in kandidat:
        if any(abs(item["frame"] - u["frame"]) <= 1 for u in unik):
            continue
        unik.append(item)

    if max_stills > 0 and len(unik) > max_stills:
        if max_stills <= 2:
            pilih = [unik[0], unik[-1]][:max_stills]
        else:
            tengah = unik[1:-1]
            jumlah = max_stills - 2
            if len(tengah) > jumlah:
                indeks = [round(j * (len(tengah) - 1) / max(1, jumlah - 1))
                          for j in range(jumlah)]
                tengah = [tengah[i] for i in sorted(set(indeks))]
            pilih = [unik[0], *tengah, unik[-1]][:max_stills]
        unik = pilih

    for item in unik:
        item["time"] = _waktu(item["frame"], fps)
    return unik


def pilih_event(laporan: dict | None, frame_end: int, jumlah: int,
                menu: int = 6) -> list[dict]:
    """Pilih event entry/exit yang tersebar untuk motion strip."""
    if not laporan:
        return []
    event = []
    for ev in laporan.get("events") or []:
        frame = int(ev["frame"])
        if frame < menu // 2 + 1 or frame > frame_end - menu // 2:
            continue
        event.append(ev)

    dipilih = []
    for ev in sorted(event, key=lambda e: e["frame"]):
        if any(abs(ev["frame"] - d["frame"]) < 20 for d in dipilih):
            continue
        dipilih.append(ev)
        if len(dipilih) >= jumlah:
            break
    return dipilih


def frame_motion(pusat: int, jumlah: int, frame_end: int) -> list[int]:
    jumlah = max(5, min(7, jumlah))
    awal = max(1, pusat - jumlah // 2)
    akhir = min(frame_end, awal + jumlah - 1)
    awal = max(1, akhir - jumlah + 1)
    return list(range(awal, akhir + 1))


# ============================================================
# BLENDER
# ============================================================
def cari_blender(explicit: str | None) -> str | None:
    return qa_scene.cari_blender(explicit)


def _jalankan(cmd: list[str], timeout: int) -> None:
    try:
        hasil = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=timeout)
    except subprocess.TimeoutExpired as err:
        raise RuntimeError(
            f"Blender melewati batas waktu {timeout} dtk."
        ) from err
    if hasil.returncode != 0:
        ekor = (hasil.stderr or hasil.stdout or "").strip().splitlines()[-10:]
        raise RuntimeError(
            f"Blender gagal (exit {hasil.returncode}):\n" + "\n".join(ekor)
        )


def render_daftar(scene: Path, frames: list[int], out_dir: Path,
                  blender: str, timeout: int,
                  lebar: int | None = None, tinggi: int | None = None,
                  samples: int | None = None) -> None:
    if not frames:
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    args = [
        blender, "-b", "--python", str(scene), "--",
        "list", "--frames", ",".join(str(f) for f in sorted(set(frames))),
        "--out-dir", str(out_dir),
    ]
    if lebar:
        args += ["--width", str(lebar)]
    if tinggi:
        args += ["--height", str(tinggi)]
    if samples:
        args += ["--samples", str(samples)]
    _jalankan(args, timeout)


# ============================================================
# GAMBAR
# ============================================================
def _font(ukuran: int):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, ukuran)
            except OSError:
                break
    return ImageFont.load_default()


def buat_contact_sheet(stills: list[dict], out: Path) -> bool:
    if Image is None or not stills:
        return False
    ada = [s for s in stills if Path(s["path"]).exists()]
    if not ada:
        return False

    kolom = min(4, len(ada))
    baris = math.ceil(len(ada) / kolom)
    contoh = Image.open(ada[0]["path"])
    lebar, tinggi = contoh.size
    band = 46
    gap = 8
    header = 44
    sheet = Image.new(
        "RGB",
        (kolom * (lebar + gap) + gap,
         header + baris * (tinggi + band + gap) + gap),
        (24, 24, 28),
    )
    draw = ImageDraw.Draw(sheet)
    font = _font(18)
    kecil = _font(14)
    draw.text((gap, 12), "Preview cue — 270×480, 4 samples",
              fill=(235, 235, 230), font=font)

    for i, s in enumerate(ada):
        x = gap + (i % kolom) * (lebar + gap)
        y = header + (i // kolom) * (tinggi + band + gap)
        try:
            img = Image.open(s["path"]).convert("RGB").resize((lebar, tinggi))
        except OSError:
            continue
        sheet.paste(img, (x, y + band))
        draw.text((x + 4, y + 4), f"f{s['frame']:04d} · {s['time']:.2f}s",
                  fill=(250, 210, 130), font=kecil)
        draw.text((x + 4, y + 22), s["label"][:34],
                  fill=(220, 220, 220), font=kecil)

    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=88)
    return True


def buat_motion_strip(images: list[dict], out: Path, judul: str) -> bool:
    if Image is None or not images:
        return False
    ada = [s for s in images if Path(s["path"]).exists()]
    if not ada:
        return False

    contoh = Image.open(ada[0]["path"]).convert("RGB")
    tinggi = 300
    lebar = round(contoh.width * tinggi / contoh.height)
    band = 44
    gap = 6
    header = 40
    strip = Image.new(
        "RGB",
        (len(ada) * (lebar + gap) + gap, header + tinggi + band + gap),
        (24, 24, 28),
    )
    draw = ImageDraw.Draw(strip)
    draw.text((gap, 10), judul, fill=(235, 235, 230), font=_font(17))
    for i, s in enumerate(ada):
        x = gap + i * (lebar + gap)
        img = Image.open(s["path"]).convert("RGB").resize((lebar, tinggi))
        strip.paste(img, (x, header))
        draw.text((x + 3, header + tinggi + 6),
                  f"f{s['frame']:04d} {s['time']:.2f}s",
                  fill=(250, 210, 130), font=_font(13))
        if s.get("event"):
            draw.text((x + 3, header + tinggi + 22), s["event"][:20],
                      fill=(200, 200, 200), font=_font(11))

    out.parent.mkdir(parents=True, exist_ok=True)
    strip.save(out, quality=88)
    return True


def warna_sample(path: Path, kolom: int = 3, baris: int = 4) -> list[dict]:
    """Sample grid 3×4 per still: mean RGB, saturation, luminance."""
    if Image is None:
        return []
    try:
        img = Image.open(path).convert("RGB")
    except OSError:
        return []

    hasil = []
    w, h = img.size
    for by in range(baris):
        for bx in range(kolom):
            cx = min(w - 1, round((bx + 0.5) * w / kolom))
            cy = min(h - 1, round((by + 0.5) * h / baris))
            x0, x1 = max(0, cx - 2), min(w, cx + 3)
            y0, y1 = max(0, cy - 2), min(h, cy + 3)
            mentah = img.crop((x0, y0, x1, y1)).tobytes()
            piksel = [mentah[i:i + 3] for i in range(0, len(mentah), 3)]
            if not piksel:
                continue
            r = sum(p[0] for p in piksel) / len(piksel)
            g = sum(p[1] for p in piksel) / len(piksel)
            b = sum(p[2] for p in piksel) / len(piksel)
            maks, mini = max(r, g, b), min(r, g, b)
            sat = 0.0 if maks <= 0 else (maks - mini) / maks
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            hasil.append({
                "x": bx,
                "y": by,
                "rgb": [round(r, 1), round(g, 1), round(b, 1)],
                "hex": "#%02x%02x%02x" % (round(r), round(g), round(b)),
                "saturation": round(sat, 4),
                "luminance": round(lum, 1),
            })
    return hasil


def ringkas_warna(samples: list[dict]) -> dict:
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
def muat_qa(produksi: Path, blender: str | None, timeout: int) -> dict | None:
    """Baca qa-scene.json; kalau belum ada/basi, jalankan mode none."""
    qa_path = produksi / "06-output" / "qa" / "qa-scene.json"
    scene = produksi / "02-blender" / "scene.py"
    if qa_path.exists() and (not scene.exists()
                             or qa_path.stat().st_mtime >= scene.stat().st_mtime):
        try:
            return json.loads(qa_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    if not scene.exists() or not blender:
        return None
    try:
        dump, versi = qa_scene.ambil_dump(
            scene, qa_path.parent / "scene-dump.json", blender, timeout)
    except RuntimeError as err:
        print(f"⚠️  QA scene gagal: {err}", file=sys.stderr)
        return None
    laporan = qa_scene.bangun_laporan(
        dump, produksi.name, str(scene), blender=versi)
    qa_path.parent.mkdir(parents=True, exist_ok=True)
    qa_path.write_text(json.dumps(laporan, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8")
    return laporan


def _nama_aman(teks: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", teks).strip("-") or "objek"


# ============================================================
# MAIN
# ============================================================
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Preview ladder murah: cue still, contact sheet, motion.",
    )
    p.add_argument("--production", required=True, metavar="DIR")
    p.add_argument("--out", metavar="DIR",
                   help="folder output (default 06-output/qa/preview)")
    p.add_argument("--max-stills", type=int, default=0,
                   help="maksimum still cue; 0 = semua cue (default: 0)")
    p.add_argument("--motion-frames", type=int, default=6,
                   help="frame per motion strip, 5–7 (default 6)")
    p.add_argument("--max-motion-strips", type=int, default=3)
    p.add_argument("--max-flash", type=int, default=0,
                   help="maksimum peak flash full-res; 0 = semua peak "
                        "(default: 0)")
    p.add_argument("--width", type=int, default=270)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--samples", type=int, default=4)
    p.add_argument("--blender", metavar="PATH")
    p.add_argument("--timeout", type=int, default=1200,
                   help="batas waktu per panggilan Blender (detik)")
    p.add_argument("--json", action="store_true",
                   help="cetak ringkasan JSON ke stdout")
    args = p.parse_args(argv)

    if Image is None:
        print("ERROR: Pillow belum terpasang (pip install Pillow).",
              file=sys.stderr)
        return 2

    produksi = Path(args.production).resolve()
    scene = produksi / "02-blender" / "scene.py"
    if not scene.exists():
        print(f"ERROR: scene tidak ada: {scene}", file=sys.stderr)
        return 2
    blender = cari_blender(args.blender)
    if not blender:
        print("ERROR: Blender tidak ditemukan (set BLENDER atau PATH).",
              file=sys.stderr)
        return 2

    try:
        konfig = muat_jobcfg(produksi)
    except SystemExit as err:
        print(f"ERROR: jobcfg gagal: {err}", file=sys.stderr)
        return 2

    fps = int(konfig["FPS"])
    frame_end = int(konfig["FRAMES"])
    out = (Path(args.out) if args.out
           else produksi / "06-output" / "qa" / "preview").resolve()
    out.mkdir(parents=True, exist_ok=True)
    raw = out / "raw"
    mulai = time.time()

    words = produksi / "04-audio" / "words.json"
    script = produksi / "04-audio" / "script.json"
    try:
        cues = Cues(words_path=words,
                    script_path=script if script.exists() else None)
    except (OSError, ValueError, KeyError) as err:
        print(f"ERROR: cue tidak terbaca: {err}", file=sys.stderr)
        return 2

    stills = cue_penting(cues, frame_end, fps, args.max_stills)
    laporan_qa = muat_qa(produksi, blender, args.timeout)

    # Motion strip di sekitar event visibilitas.
    events = pilih_event(laporan_qa, frame_end, args.max_motion_strips,
                         args.motion_frames)
    motion = []
    for ev in events:
        frames = frame_motion(int(ev["frame"]), args.motion_frames, frame_end)
        motion.append({"event": ev, "frames": frames})

    semua_frame = [s["frame"] for s in stills]
    for m in motion:
        semua_frame.extend(m["frames"])
    semua_frame = sorted(set(semua_frame))

    try:
        render_daftar(scene, semua_frame, raw, blender, args.timeout,
                      lebar=args.width, tinggi=args.height,
                      samples=args.samples)
    except RuntimeError as err:
        print(f"ERROR: render preview gagal: {err}", file=sys.stderr)
        return 2

    # Contact sheet cue.
    daftar_still = []
    for s in stills:
        path = raw / f"f_{s['frame']:04d}.png"
        daftar_still.append({**s, "path": str(path)})
    contact = out / "contact-sheet.jpg"
    kontak_ok = buat_contact_sheet(daftar_still, contact)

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
            "time": _waktu(f, fps),
            "path": str(raw / f"f_{f:04d}.png"),
            "event": "; ".join(label_event.get(f, [])),
        } for f in m["frames"]]
        judul = (f"Motion strip {i}: {ev['action']} {ev['object']} "
                 f"@ f{ev['frame']} ({ev['time']:.2f}s)")
        path = out / f"motion-strip-{i:02d}.jpg"
        if buat_motion_strip(images, path, judul):
            strip_files.append(str(path))

    # Peak frame full-res untuk flash yang dilaporkan qa_scene.
    flash_files = []
    all_flash = []
    if laporan_qa:
        all_flash = (laporan_qa.get("flash") or {}).get("peaks") or []
    flash_peak = all_flash if args.max_flash <= 0 else all_flash[:args.max_flash]
    if flash_peak:
        flash_frames = sorted({int(p["frame"]) for p in flash_peak})
        flash_dir = out / "flash"
        try:
            render_daftar(scene, flash_frames, flash_dir, blender,
                          args.timeout)
        except RuntimeError as err:
            print(f"⚠️  render flash full-res gagal: {err}", file=sys.stderr)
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

    # Colour check: minimal 12 sample; grid 3x4 per still.
    samples = []
    for s in daftar_still:
        if Path(s["path"]).exists():
            for smp in warna_sample(Path(s["path"])):
                samples.append({**smp, "frame": s["frame"],
                                "label": s["label"]})
    if len(samples) < 12:
        # Tambahan dari frame motion supaya ambang 12 sample tetap terpenuhi.
        for m in motion:
            for f in m["frames"]:
                path = raw / f"f_{f:04d}.png"
                if path.exists():
                    for smp in warna_sample(path):
                        samples.append({**smp, "frame": f,
                                        "label": "motion"})
                if len(samples) >= 12:
                    break
            if len(samples) >= 12:
                break
    warna = ringkas_warna(samples)

    hasil = {
        "ok": True,
        "production": produksi.name,
        "fps": fps,
        "frame_end": frame_end,
        "max_stills": args.max_stills,
        "render": {
            "width": args.width,
            "height": args.height,
            "samples": args.samples,
            "cue_frames": len(stills),
            "extra_frames": len(semua_frame) - len(stills),
            "total_lowres": len(semua_frame),
        },
        "stills": daftar_still,
        "contact_sheet": str(contact) if kontak_ok else None,
        "motion_strips": strip_files,
        "flash_peaks": flash_files,
        "flash_total": len(all_flash),
        "colour": warna,
        "qa_scene": str(produksi / "06-output" / "qa" / "qa-scene.json")
                    if laporan_qa else None,
        "elapsed_s": round(time.time() - mulai, 1),
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    json_path = out / "preview-cues.json"
    json_path.write_text(json.dumps(hasil, ensure_ascii=False, indent=2) + "\n",
                         encoding="utf-8")

    if args.json:
        print(json.dumps(hasil, ensure_ascii=False, indent=2))
    else:
        print(f"=== Preview cue: {produksi.name} ===")
        print(f"still cue: {len(stills)} frame "
              f"({args.width}×{args.height}, {args.samples} samples)")
        for s in stills:
            print(f"  f{s['frame']:04d} {s['time']:6.2f}s  {s['label']}")
        print(f"motion strip: {len(strip_files)}")
        print(f"flash full-res: {len(flash_files)}/{len(all_flash)}")
        print(f"colour sample: {warna.get('count')} · "
              f"mean RGB {warna.get('mean_rgb')} · "
              f"saturation {warna.get('mean_saturation')} · "
              f"luminance {warna.get('min_luminance')}–"
              f"{warna.get('max_luminance')}")
        if kontak_ok:
            print(f"contact sheet: {contact}")
        for path in strip_files:
            print(f"motion:        {path}")
        print(f"laporan:       {json_path}")
        print(f"waktu:         {hasil['elapsed_s']} dtk")
    return 0


if __name__ == "__main__":
    sys.exit(main())
