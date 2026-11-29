#!/usr/bin/env python3
"""qa_scene.py — QA scene Blender sebelum render mahal (P1-6).

Script ini menjalankan scene produksi dalam mode `none` lewat Blender,
mengambil introspeksi (`--dump`), lalu menganalisis:

1. **Kamera** — jarak perpindahan per frame, step terbesar, dan lompatan
   single-frame (step > 4× step tetangga, atau posisi satu frame yang
   menyimpang > 4× jarak tetangganya).
2. **HUD / anak kamera** — rentang visibilitas per frame; flag `COMES BACK`
   (muncul lagi setelah hilang) dan `STAYS TO END` (masih terlihat di frame
   terakhir).
3. **Flash** — objek dengan scale yang memuncak 1–2 frame; detik peak
   dicetak. Flash yang tidak terdaftar di `scene["flash_peaks_json"]`
   dihitung defect kritis.

Output utama: `production/<slug>/06-output/qa/qa-scene.json`.
Exit code: 0 lulus, 1 defect kritis (atau warning bila `--strict`),
2 gagal menjalankan Blender/membaca dump.

Contoh:

    python scripts/qa_scene.py --production production/<slug>
    python scripts/qa_scene.py --production production/<slug> --json
    python scripts/qa_scene.py --production production/<slug> --strict

Analisis murni (tanpa Blender) ada di `analisis_kamera`, `analisis_hud`,
`analisis_flash`, dan `bangun_laporan`; unit test memakai dump sintetis.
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

FAKTOR_LOMPAT = 4.0
MIN_STEP = 0.0005
THRESHOLD_FLASH = 0.10   # prominence relatif minimum


# ============================================================
# ANALISIS MURNI (tidak butuh bpy)
# ============================================================
def _distance(a, b) -> float:
    return sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)) ** 0.5


def _time(frame: int, fps: int) -> float:
    """Frame 1 = detik 0 (pola cue scene)."""
    return round((int(frame) - 1) / float(fps or 1), 3)


def _range_visibilitas(vis: list[bool], frames: list[int] | None = None) -> list[dict]:
    """Ubah deret boolean menjadi rentang frame yang terlihat."""
    if not vis:
        return []
    if frames is None:
        frames = list(range(1, len(vis) + 1))
    hasil = []
    mulai = None
    for f, nilai in zip(frames, vis):
        if nilai and mulai is None:
            mulai = f
        elif not nilai and mulai is not None:
            hasil.append({"start": mulai, "end": f - 1})
            mulai = None
    if mulai is not None:
        hasil.append({"start": mulai, "end": frames[-1]})
    return hasil


def _step_camera(locs: list[list[float]]) -> list[float]:
    return [_distance(locs[i], locs[i - 1]) for i in range(1, len(locs))]


def _quat_angle(a, b) -> float:
    """Sudut antara dua quaternion (radian), tahan tanda q/-q."""
    if len(a) != 4 or len(b) != 4:
        return 0.0
    dot = abs(sum(float(x) * float(y) for x, y in zip(a, b)))
    dot = min(1.0, max(-1.0, dot))
    return 2.0 * math.acos(dot)


def analyze_seam(dump: dict, fps: int = 30) -> dict:
    """Cek sambungan N -> 1: endpoint dan kecepatan.

    Frame guard N+1 harus sama dengan frame 1. Endpoint yang beda = defect
    kritis (Gate 2 gagal). Kecepatan yang berbalik/berhenti hanya warning:
    nilainya perlu dinilai manusia, bukan ambang otomatis.
    """
    frame_end = int(dump.get("frame_end") or 1)
    # Dump baru punya `video_frames` eksplisit (= N, guard = N+1). Dump lama
    # tidak punya: semua frame di dump memang frame video.
    if "video_frames" in dump or dump.get("loop"):
        video_frames = int(dump.get("video_frames")
                           or max(1, frame_end - 1))
    else:
        video_frames = frame_end

    # Dump lama (sebelum kontrak guard) tidak dimaksudkan untuk dinilai
    # seam-nya. Render ulang penuh menghasilkan dump baru.
    if not dump.get("loop"):
        return {
            "video_frames": video_frames,
            "guard_frame": frame_end,
            "skipped": "dump tanpa blok loop (scene lama); render ulang penuh",
            "cameras": [],
            "objects": [],
            "defects": [],
            "warnings": [],
        }

    guard = video_frames  # index 0-based frame N+1 di array sample
    tol = 1e-5
    defects: list[dict] = []
    warnings: list[dict] = []
    cameras_out: list[dict] = []
    objects_out: list[dict] = []

    for cam in dump.get("cameras") or []:
        nama = cam.get("name", "?")
        loc = cam.get("location") or []
        ortho = [float(x) for x in (cam.get("ortho") or [])]
        rot = cam.get("rotation") or []
        if (len(loc) <= guard or len(ortho) <= guard
                or len(rot) <= guard):
            continue

        end_loc = _distance(loc[0], loc[guard])
        end_ortho = abs(ortho[0] - ortho[guard])
        end_rot = _quat_angle(rot[0], rot[guard])
        endpoint_ok = (end_loc <= tol and end_ortho <= tol
                       and end_rot <= 1e-4)

        v_start = [float(loc[1][i]) - float(loc[0][i])
                   for i in range(3)]
        v_end = [float(loc[guard][i]) - float(loc[guard - 1][i])
                 for i in range(3)]
        speed = max(_distance(v_start, [0, 0, 0]),
                    _distance(v_end, [0, 0, 0]))
        dv = _distance(v_start, v_end)
        velocity_ok = dv <= max(0.25 * speed, 1e-5)

        d_ortho_start = ortho[1] - ortho[0]
        d_ortho_end = ortho[guard] - ortho[guard - 1]
        ortho_balik = (abs(d_ortho_start) > 1e-5
                       and abs(d_ortho_end) > 1e-5
                       and d_ortho_start * d_ortho_end < 0)
        ortho_ok = (not ortho_balik
                    and abs(abs(d_ortho_start) - abs(d_ortho_end))
                    <= max(0.25 * max(abs(d_ortho_start),
                                      abs(d_ortho_end)), 1e-5))

        if not endpoint_ok:
            defects.append({
                "code": "loop_kamera",
                "level": "critical",
                "message": (
                    f"kamera {nama}: frame 1 vs {frame_end} beda "
                    f"(posisi {end_loc:.6f}, ortho {end_ortho:.6f}, "
                    f"rotasi {end_rot:.6f})"
                ),
            })
        if speed > 1e-5 and not velocity_ok:
            warnings.append({
                "code": "loop_kecepatan_kamera",
                "level": "warning",
                "message": (
                    f"kamera {nama}: kecepatan seam tidak nyambung "
                    f"(Δ{v_start} -> Δ{v_end}); cek kurva siklik"
                ),
            })
        if speed > 1e-5 and not ortho_ok:
            warnings.append({
                "code": "loop_zoom_kamera",
                "level": "warning",
                "message": (
                    f"kamera {nama}: arah/besar zoom berubah di seam "
                    f"({d_ortho_start:+.6f} -> {d_ortho_end:+.6f})"
                ),
            })

        cameras_out.append({
            "name": nama,
            "endpoint_ok": endpoint_ok,
            "endpoint_error": {
                "location": round(end_loc, 6),
                "ortho": round(end_ortho, 6),
                "rotation": round(end_rot, 6),
            },
            "velocity_ok": velocity_ok,
            "ortho_ok": ortho_ok,
        })

    # Sampel objek/light dari dump scene_kit. Semua objek disampel di frame
    # 1, 2, N, N+1; static object otomatis lolos (delta nol).
    samples = (dump.get("loop") or {}).get("samples") or []
    per_objek: dict[str, dict[int, dict]] = {}
    for item in samples:
        per_objek.setdefault(item.get("name", "?"), {})[
            int(item.get("frame", 0))] = item

    for nama, frames in per_objek.items():
        s1, s2 = frames.get(1), frames.get(2)
        sn, sg = frames.get(video_frames), frames.get(frame_end)
        if not (s1 and s2 and sn and sg):
            continue

        m1, m2 = s1.get("matrix") or [], s2.get("matrix") or []
        mn, mg = sn.get("matrix") or [], sg.get("matrix") or []
        if not (len(m1) == len(m2) == len(mn) == len(mg) == 16):
            continue

        end_matrix = max(abs(float(a) - float(b))
                         for a, b in zip(m1, mg))
        endpoint_ok = end_matrix <= tol
        if bool(s1.get("hide_render")) != bool(sg.get("hide_render")):
            endpoint_ok = False
        for kunci in ("energy",):
            if kunci in s1 or kunci in sg:
                if abs(float(s1.get(kunci, 0.0))
                       - float(sg.get(kunci, 0.0))) > tol:
                    endpoint_ok = False
        for a, b in zip(s1.get("color") or [], sg.get("color") or []):
            if abs(float(a) - float(b)) > tol:
                endpoint_ok = False

        v_start = [float(b) - float(a) for a, b in zip(m1, m2)]
        v_end = [float(b) - float(a) for a, b in zip(mn, mg)]
        skala = max(max(abs(x) for x in v_start),
                    max(abs(x) for x in v_end), 1e-6)
        dv = max(abs(a - b) for a, b in zip(v_start, v_end))
        velocity_ok = dv <= max(0.25 * skala, 1e-6)

        if not endpoint_ok:
            defects.append({
                "code": "loop_objek",
                "level": "critical",
                "message": (
                    f"objek {nama}: frame 1 vs {frame_end} beda "
                    f"(matrix {end_matrix:.6f})"
                ),
            })
        if skala > 1e-5 and not velocity_ok:
            warnings.append({
                "code": "loop_kecepatan_objek",
                "level": "warning",
                "message": (
                    f"objek {nama}: delta transformasi seam berubah; "
                    "cek kurva siklik"
                ),
            })

        objects_out.append({
            "name": nama,
            "endpoint_ok": endpoint_ok,
            "endpoint_matrix": round(end_matrix, 6),
            "velocity_ok": velocity_ok,
        })

    return {
        "video_frames": video_frames,
        "guard_frame": frame_end,
        "tolerance": tol,
        "cameras": cameras_out,
        "objects": objects_out,
        "defects": defects,
        "warnings": warnings,
    }


def analyze_camera(cameras: list[dict], fps: int,
                    faktor: float = FAKTOR_LOMPAT,
                    min_step: float = MIN_STEP) -> dict:
    """Analisis jalur tiap kamera.

    `cameras` mengikuti dump scene: `[{name, location: [[x,y,z],...],
    ortho: [...]}, ...]`. Step per frame dihitung dari lokasi world kamera.
    Cut antar kamera tidak dihitung karena tiap objek kamera dianalisis
    sendiri (perubahan `scene.camera` bukan gerak kamera).
    """
    per_kamera = []
    semua_lompat = []
    step_terbesar = {"camera": None, "step": 0.0, "frame": None}

    for cam in cameras:
        nama = cam.get("name", "?")
        locs = cam.get("location") or []
        ortho = cam.get("ortho") or []
        steps = _step_camera(locs)
        jumps = []

        if steps:
            idx = max(range(len(steps)), key=lambda i: steps[i])
            if (step_terbesar["camera"] is None
                    or steps[idx] > step_terbesar["step"]):
                step_terbesar = {
                    "camera": nama,
                    "step": round(steps[idx], 6),
                    "frame": idx + 2,
                }

            # (a) step tunggal yang jauh lebih besar dari tetangganya.
            for i in range(1, len(steps) - 1):
                s = steps[i]
                tetangga = max(steps[i - 1], steps[i + 1])
                if s > min_step and s > faktor * max(tetangga, 1e-9):
                    jumps.append({
                        "camera": nama,
                        "frame": i + 2,
                        "time": _time(i + 2, fps),
                        "type": "step",
                        "step": round(s, 6),
                        "neighbor_step": round(tetangga, 6),
                    })

            # (b) posisi satu frame yang menyimpang ke dua arah.
            for i in range(1, len(locs) - 1):
                ke_kiri = _distance(locs[i], locs[i - 1])
                ke_kanan = _distance(locs[i], locs[i + 1])
                lurus = _distance(locs[i - 1], locs[i + 1])
                if (min(ke_kiri, ke_kanan) > min_step
                        and min(ke_kiri, ke_kanan)
                        > faktor * max(lurus, 1e-9)):
                    frame = i + 1
                    if not any(j["frame"] == frame for j in jumps):
                        jumps.append({
                            "camera": nama,
                            "frame": frame,
                            "time": _time(frame, fps),
                            "type": "excursion",
                            "step": round(min(ke_kiri, ke_kanan), 6),
                            "neighbor_step": round(lurus, 6),
                        })

        ortho_steps = [abs(float(ortho[i]) - float(ortho[i - 1]))
                       for i in range(1, len(ortho))]
        maks_ortho = round(max(ortho_steps), 6) if ortho_steps else 0.0

        per_kamera.append({
            "name": nama,
            "frames": len(locs),
            "max_step": round(max(steps), 6) if steps else 0.0,
            "max_step_frame": (max(range(len(steps)),
                                   key=lambda i: steps[i]) + 2) if steps else None,
            "max_ortho_step": maks_ortho,
            "jumps": jumps,
        })
        semua_lompat.extend(jumps)

    return {
        "count": len(cameras),
        "max_step": step_terbesar,
        "jumps": semua_lompat,
        "per_camera": per_kamera,
    }


def analyze_hud(objects: list[dict], frame_end: int,
                 fps: int) -> dict:
    """Rentang visibilitas HUD/anak kamera + flag COMES BACK/STAYS TO END."""
    hasil = []
    for obj in objects:
        if not obj.get("hud"):
            continue
        vis = obj.get("visibility")
        if vis is None:
            vis = [True] * max(1, frame_end)
        rentang = _range_visibilitas(vis)
        comes_back = len(rentang) > 1
        stays = bool(vis) and bool(vis[-1])
        never = not any(vis)
        hasil.append({
            "name": obj.get("name", "?"),
            "ranges": [
                {
                    "start": r["start"],
                    "end": r["end"],
                    "start_time": _time(r["start"], fps),
                    "end_time": _time(r["end"], fps),
                }
                for r in rentang
            ],
            "COMES_BACK": comes_back,
            "STAYS_TO_END": stays,
            "never_visible": never,
        })

    return {
        "count": len(hasil),
        "objects": hasil,
        "comes_back": [o["name"] for o in hasil if o["COMES_BACK"]],
        "stays_to_end": [o["name"] for o in hasil if o["STAYS_TO_END"]],
        "never_visible": [o["name"] for o in hasil if o["never_visible"]],
    }


def _magnitudo_scale(s) -> float:
    if isinstance(s, (int, float)):
        return abs(float(s))
    return max((abs(float(x)) for x in s), default=0.0)


def _cocok_registri(obj_name: str, frame: int, registri: list[dict],
                    fps: int = 30) -> bool:
    for entri in registri or []:
        nama = entri.get("object") or entri.get("name") or entri.get("obj")
        if nama != obj_name:
            continue
        if entri.get("frame") is not None:
            if abs(int(entri["frame"]) - frame) <= 1:
                return True
        elif entri.get("time") is not None:
            # toleransi ±1 frame dalam detik
            if abs(float(entri["time"]) - (frame - 1) / float(fps)) <= 0.05:
                return True
    return False


def analyze_flash(objects: list[dict], fps: int,
                   registri: list[dict] | None = None,
                   ambang: float = THRESHOLD_FLASH) -> dict:
    """Deteksi scale yang memuncak 1–2 frame (flash).

    Peak = nilai scale lebih tinggi dari kedua tetangganya dengan prominence
    relatif >= `ambang`. Lebar peak diukur pada setengah prominence; hanya
    peak selebar 1–2 frame yang dianggap flash. Flash yang tidak tercatat
    di registri scene masuk `unregistered` (defect kritis).
    """
    registri = registri or []
    peaks = []
    for obj in objects:
        skala = obj.get("scale")
        if not skala:
            continue
        nama = obj.get("name", "?")
        mag = [_magnitudo_scale(s) for s in skala]
        if len(mag) < 3:
            continue
        urut = sorted(mag)
        baseline = urut[len(urut) // 2]

        for i in range(1, len(mag) - 1):
            kiri, tengah, kanan = mag[i - 1], mag[i], mag[i + 1]
            if not (tengah > kiri and tengah >= kanan):
                continue
            puncak = tengah - max(kiri, kanan)
            rel = puncak / max(abs(tengah), 1e-9)
            if rel < ambang:
                continue

            level = baseline + puncak * 0.5
            kiri_i = i
            while kiri_i > 0 and mag[kiri_i - 1] > level:
                kiri_i -= 1
            kanan_i = i
            while kanan_i < len(mag) - 1 and mag[kanan_i + 1] > level:
                kanan_i += 1
            lebar = kanan_i - kiri_i + 1
            if lebar > 2:
                continue

            frame = i + 1
            peaks.append({
                "object": nama,
                "frame": frame,
                "time": _time(frame, fps),
                "scale": round(tengah, 6),
                "baseline": round(baseline, 6),
                "prominence": round(rel, 4),
                "width": lebar,
                "registered": _cocok_registri(nama, frame, registri, fps),
            })

    unregistered = [p for p in peaks if not p["registered"]]
    terdeteksi = {(p["object"], p["frame"]) for p in peaks}
    missing = []
    for entri in registri:
        nama = entri.get("object") or entri.get("name") or entri.get("obj")
        frame = entri.get("frame")
        if frame is None and entri.get("time") is not None:
            frame = round(float(entri["time"]) * fps) + 1
        if frame is None:
            continue
        if not any(nama == n and abs(int(frame) - f) <= 1
                   for n, f in terdeteksi):
            missing.append({"object": nama, "frame": int(frame)})

    return {
        "peaks": peaks,
        "unregistered": unregistered,
        "registered_missing": missing,
    }


def collect_events(objects: list[dict]) -> list[dict]:
    """Event visibilitas unik (entry/exit) untuk preview motion strip."""
    event = []
    dilihat = set()
    for obj in objects:
        for ev in obj.get("visibility_events") or []:
            kunci = (int(ev["frame"]), bool(ev["visible"]))
            if kunci in dilihat:
                continue
            dilihat.add(kunci)
            event.append({
                "frame": int(ev["frame"]),
                "time": None,
                "action": "entry" if ev["visible"] else "exit",
                "object": obj.get("name"),
            })
    event.sort(key=lambda e: (e["frame"], e["action"], e["object"] or ""))
    return event


def build_report(dump: dict, produksi: str, scene_path: str,
                   blender: str | None = None,
                   faktor: float = FAKTOR_LOMPAT,
                   min_step: float = MIN_STEP) -> dict:
    """Gabungkan analisis menjadi laporan siap tulis."""
    fps = int(dump.get("fps") or 30)
    frame_end = int(dump.get("frame_end") or 1)
    # Dump baru punya `video_frames` eksplisit (= N, guard = N+1). Dump lama
    # tidak punya: semua frame di dump memang frame video.
    if "video_frames" in dump or dump.get("loop"):
        video_frames = int(dump.get("video_frames")
                           or max(1, frame_end - 1))
    else:
        video_frames = frame_end

    # Guard N+1 bukan bagian video. Analisis HUD/flash/event memakai N frame;
    # seam memakai N+1 untuk membandingkan endpoint.
    objects = []
    for obj in dump.get("objects") or []:
        item = dict(obj)
        for kunci in ("visibility", "scale"):
            if isinstance(item.get(kunci), list):
                item[kunci] = item[kunci][:video_frames]
        if isinstance(item.get("visibility_events"), list):
            item["visibility_events"] = [
                ev for ev in item["visibility_events"]
                if int(ev.get("frame", 0)) <= video_frames
            ]
        objects.append(item)

    camera = analyze_camera(
        [
            {
                **cam,
                **{
                    kunci: cam[kunci][:video_frames]
                    for kunci in ("location", "ortho", "rotation")
                    if isinstance(cam.get(kunci), list)
                },
            }
            for cam in dump.get("cameras") or []
        ],
        fps, faktor=faktor, min_step=min_step,
    )
    hud = analyze_hud(objects, video_frames, fps)
    flash = analyze_flash(objects, fps,
                           dump.get("flash_peaks_registered") or [])
    event = collect_events(objects)
    seam = analyze_seam(dump, fps)
    for ev in event:
        ev["time"] = _time(ev["frame"], fps)

    defects = []
    warnings = []

    for jump in camera["jumps"]:
        defects.append({
            "code": "kamera_lompat",
            "level": "critical",
            "message": (
                f"kamera {jump['camera']} melompat di frame {jump['frame']} "
                f"({jump['time']}s), step {jump['step']} vs tetangga "
                f"{jump['neighbor_step']} ({jump['type']})"
            ),
        })

    for nama in hud["comes_back"]:
        defects.append({
            "code": "hud_kembali",
            "level": "critical",
            "message": f"HUD {nama} muncul lagi setelah hilang (COMES BACK)",
        })
    for nama in hud["stays_to_end"]:
        warnings.append({
            "code": "hud_sampai_akhir",
            "level": "warning",
            "message": f"HUD {nama} masih terlihat sampai frame terakhir "
                       "(STAYS TO END)",
        })
    for nama in hud["never_visible"]:
        warnings.append({
            "code": "hud_tak_terlihat",
            "level": "warning",
            "message": f"HUD {nama} tidak pernah terlihat",
        })

    for p in flash["unregistered"]:
        defects.append({
            "code": "flash_tanpa_peak",
            "level": "critical",
            "message": (
                f"flash {p['object']} di frame {p['frame']} "
                f"({p['time']}s, scale {p['scale']}) tidak terdaftar di "
                "scene['flash_peaks_json']"
            ),
        })
    for p in flash["registered_missing"]:
        warnings.append({
            "code": "flash_peak_hilang",
            "level": "warning",
            "message": f"registri flash {p['object']} frame {p['frame']} "
                       "tidak menemukan peak di scene",
        })

    if camera["count"] == 0:
        defects.append({
            "code": "tanpa_kamera",
            "level": "critical",
            "message": "scene tidak punya kamera",
        })

    defects.extend(seam["defects"])
    warnings.extend(seam["warnings"])

    return {
        "ok": not defects,
        "production": produksi,
        "scene": scene_path,
        "blender": blender,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "fps": fps,
        "dur": dump.get("dur"),
        "frame_start": dump.get("frame_start", 1),
        "frame_end": frame_end,
        "video_frames": video_frames,
        "counts": dump.get("counts") or {},
        "camera": camera,
        "hud": hud,
        "flash": flash,
        "events": event,
        "seam": seam,
        "defects": defects,
        "warnings": warnings,
    }


# ============================================================
# MENJALANKAN BLENDER
# ============================================================
def find_blender(explicit: str | None = None) -> str | None:
    if explicit:
        return explicit if Path(explicit).is_file() else None
    env = os.environ.get("BLENDER")
    if env and Path(env).is_file():
        return env
    return shutil.which("blender")


def fetch_dump(scene: Path, dump_path: Path, blender: str | None,
               timeout: int) -> tuple[dict, str]:
    """Jalankan `scene.py -- none --dump`, kembalikan (dump, versi blender)."""
    binari = find_blender(blender)
    if not binari:
        raise RuntimeError(
            "Blender tidak ditemukan (set BLENDER=/path/blender atau "
            "pastikan `blender` ada di PATH)."
        )

    dump_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        binari, "-b", "--python", str(scene), "--",
        "none", "--dump", str(dump_path),
    ]
    try:
        hasil = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=timeout)
    except subprocess.TimeoutExpired as err:
        raise RuntimeError(
            f"Blender melewati batas waktu {timeout} dtk saat mode none."
        ) from err

    if hasil.returncode != 0:
        ekor = (hasil.stderr or hasil.stdout or "").strip().splitlines()[-8:]
        raise RuntimeError(
            f"Blender gagal (exit {hasil.returncode}):\n" + "\n".join(ekor)
        )
    if not dump_path.exists():
        raise RuntimeError(
            "Blender selesai tetapi dump tidak dibuat. "
            "Pastikan scene.py mendukung mode none --dump."
        )
    try:
        dump = json.loads(dump_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise RuntimeError(f"Dump scene bukan JSON valid: {err}") from err
    if not dump.get("ok"):
        raise RuntimeError("Dump scene tidak bertanda ok=true.")

    versi = "?"
    try:
        v = subprocess.run([binari, "--version"], capture_output=True,
                           text=True, timeout=30)
        versi = (v.stdout or "").splitlines()[0].strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return dump, versi or binari


# ============================================================
# CLI
# ============================================================
def print_human_report(laporan: dict) -> None:
    c = laporan.get("counts") or {}
    print(f"=== QA scene: {laporan['production']} ===")
    print(f"objek {c.get('objects')} (mesh {c.get('meshes')}), "
          f"material {c.get('materials')}, "
          f"kamera {c.get('cameras')}, "
          f"keyframe {c.get('keyframes')} "
          f"di {c.get('animated_objects')} objek beranimasi")
    print(f"durasi {laporan.get('dur')}s · "
          f"video frame {laporan.get('frame_start')}–"
          f"{laporan.get('video_frames')} (+ guard "
          f"{laporan.get('frame_end')}) @ {laporan.get('fps')}fps")
    seam = laporan.get("seam") or {}
    if seam.get("skipped"):
        print(f"seam: dilewati ({seam['skipped']})")
    else:
        kam_seam = seam.get("cameras") or []
        obj_seam = seam.get("objects") or []
        endpoint_ok = sum(1 for x in kam_seam + obj_seam
                          if x.get("endpoint_ok"))
        velocity_ok = sum(1 for x in kam_seam
                          if x.get("velocity_ok") and x.get("ortho_ok"))
        print(f"seam: video {seam.get('video_frames')} + guard "
              f"{seam.get('guard_frame')}; endpoint OK "
              f"{endpoint_ok}/{len(kam_seam) + len(obj_seam)}; "
              f"velocity kamera OK {velocity_ok}/{len(kam_seam)}")

    kam = laporan["camera"]
    maks = kam["max_step"]
    if maks.get("camera"):
        print(f"kamera: step terbesar {maks['step']} oleh {maks['camera']} "
              f"di frame {maks['frame']}")
    else:
        print("kamera: tidak ada data gerak")
    if kam["jumps"]:
        for j in kam["jumps"]:
            print(f"  ⚠️  LOMPAT {j['camera']} frame {j['frame']} "
                  f"({j['time']}s) step {j['step']} "
                  f"vs tetangga {j['neighbor_step']}")
    else:
        print("  lompatan single-frame: 0")

    hud = laporan["hud"]
    print(f"HUD/anak kamera: {hud['count']} objek; "
          f"COMES BACK {len(hud['comes_back'])}; "
          f"STAYS TO END {len(hud['stays_to_end'])}")
    for o in hud["objects"]:
        rentang = ", ".join(
            f"{r['start']}–{r['end']}" for r in o["ranges"]) or "tidak terlihat"
        flag = []
        if o["COMES_BACK"]:
            flag.append("COMES BACK")
        if o["STAYS_TO_END"]:
            flag.append("STAYS TO END")
        print(f"  {o['name']}: {rentang}"
              + (f" [{', '.join(flag)}]" if flag else ""))

    flash = laporan["flash"]
    print(f"flash: {len(flash['peaks'])} peak terdeteksi; "
          f"{len(flash['unregistered'])} tanpa registri")
    for p in flash["peaks"]:
        tanda = "OK" if p["registered"] else "TIDAK TERDAFTAR"
        print(f"  {p['object']} frame {p['frame']} ({p['time']}s) "
              f"scale {p['scale']} lebar {p['width']}f · {tanda}")

    print(f"event visibilitas: {len(laporan['events'])}")
    for d in laporan["defects"]:
        print(f"  ❌ {d['code']}: {d['message']}")
    for w in laporan["warnings"]:
        print(f"  ⚠️  {w['code']}: {w['message']}")
    print(f"verdict: {'PASS' if laporan['ok'] else 'FAIL'}"
          + (f" ({len(laporan['warnings'])} warning)"
             if laporan["warnings"] else ""))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="QA scene Blender (kamera, HUD, flash) sebelum render.",
    )
    p.add_argument("--production", required=True, metavar="DIR",
                   help="folder produksi, contoh production/<slug>")
    p.add_argument("--json", action="store_true",
                   help="cetak laporan JSON ke stdout")
    p.add_argument("--out", metavar="PATH",
                   help="path laporan (default 06-output/qa/qa-scene.json)")
    p.add_argument("--strict", action="store_true",
                   help="warning juga membuat exit 1")
    p.add_argument("--blender", metavar="PATH",
                   help="binary Blender (default BLENDER atau PATH)")
    p.add_argument("--timeout", type=int, default=300,
                   help="batas waktu mode none (detik, default 300)")
    p.add_argument("--factor", type=float, default=FAKTOR_LOMPAT,
                   help="faktor lompatan kamera (default 4.0)")
    p.add_argument("--min-step", type=float, default=MIN_STEP,
                   help="step minimum yang dianggap gerak (default 0.0005)")
    p.add_argument("--from-dump", metavar="PATH",
                   help="analisis dump yang sudah ada (tanpa Blender)")
    args = p.parse_args(argv)

    produksi = Path(args.production).resolve()
    scene = produksi / "02-blender" / "scene.py"
    out = (Path(args.out) if args.out
           else produksi / "06-output" / "qa" / "qa-scene.json")
    dump_path = out.parent / "scene-dump.json"

    if args.from_dump:
        dump_file = Path(args.from_dump)
        if not dump_file.exists():
            print(f"ERROR: dump tidak ada: {dump_file}", file=sys.stderr)
            return 2
        dump = json.loads(dump_file.read_text(encoding="utf-8"))
        versi = None
    else:
        if not scene.exists():
            print(f"ERROR: scene tidak ada: {scene}", file=sys.stderr)
            return 2
        try:
            dump, versi = fetch_dump(scene, dump_path, args.blender,
                                     args.timeout)
        except RuntimeError as err:
            print(f"ERROR: {err}", file=sys.stderr)
            return 2

    laporan = build_report(
        dump, produksi.name, str(scene), blender=versi,
        faktor=args.factor, min_step=args.min_step,
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(laporan, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    if args.json:
        print(json.dumps(laporan, ensure_ascii=False, indent=2))
    else:
        print_human_report(laporan)
        print(f"laporan: {out}")

    gagal = bool(laporan["defects"]) or (args.strict and laporan["warnings"])
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
