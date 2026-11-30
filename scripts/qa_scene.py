#!/usr/bin/env python3
"""qa_scene.py — QA the Blender scene before an expensive render (P1-6).

This script runs the production scene in `none` mode through Blender,
captures introspection (`--dump`), then analyses:

1. **Camera** — travel distance per frame, the largest step, and single-
   frame jumps (step > 4× the neighbour's step, or a one-frame position
   that deviates > 4× its neighbour distance).
2. **HUD / camera children** — visibility ranges per frame; flags
   `COMES BACK` (reappears after disappearing) and `STAYS TO END` (still
   visible in the last frame).
3. **Flash** — objects whose scale peaks for 1–2 frames; the peak second is
   printed. A flash not registered in `scene["flash_peaks_json"]` counts as
   a critical defect.

Main output: `production/<slug>/06-output/qa/qa-scene.json`.
Exit code: 0 pass, 1 critical defect (or warning with `--strict`),
2 Blender failed to run / dump could not be read.

Examples:

    python scripts/qa_scene.py --production production/<slug>
    python scripts/qa_scene.py --production production/<slug> --json
    python scripts/qa_scene.py --production production/<slug> --strict

The pure analysis (no Blender) lives in `analyze_camera`, `analyze_hud`,
`analyze_flash`, and `build_report`; unit tests use synthetic dumps.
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
THRESHOLD_FLASH = 0.10   # minimum relative prominence


# ============================================================
# PURE ANALYSIS (no bpy needed)
# ============================================================
def _distance(a, b) -> float:
    return sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)) ** 0.5


def _time(frame: int, fps: int) -> float:
    """Frame 1 = second 0 (the scene cue pattern)."""
    return round((int(frame) - 1) / float(fps or 1), 3)


def _range_visibilitas(vis: list[bool], frames: list[int] | None = None) -> list[dict]:
    """Turn a boolean series into visible frame ranges."""
    if not vis:
        return []
    if frames is None:
        frames = list(range(1, len(vis) + 1))
    result = []
    start = None
    for f, value in zip(frames, vis):
        if value and start is None:
            start = f
        elif not value and start is not None:
            result.append({"start": start, "end": f - 1})
            start = None
    if start is not None:
        result.append({"start": start, "end": frames[-1]})
    return result


def _step_camera(locs: list[list[float]]) -> list[float]:
    return [_distance(locs[i], locs[i - 1]) for i in range(1, len(locs))]


def _quat_angle(a, b) -> float:
    """Angle between two quaternions (radians), tolerant of the q/-q sign.

    The quaternions are normalised first. `dump()` writes float32 values, so a
    raw dot product of two identical rotations can be 1 - 1e-7; `acos` turns
    that rounding into ~4e-4 rad, which used to read as a loop defect even
    though the rendered frames are pixel-identical.
    """
    if len(a) != 4 or len(b) != 4:
        return 0.0
    na = math.sqrt(sum(float(x) * float(x) for x in a))
    nb = math.sqrt(sum(float(y) * float(y) for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    dot = abs(sum(float(x) * float(y) for x, y in zip(a, b)) / (na * nb))
    dot = min(1.0, max(-1.0, dot))
    return 2.0 * math.acos(dot)


def analyze_seam(dump: dict, fps: int = 30) -> dict:
    """Check the N -> 1 seam: endpoint and velocity.

    The guard frame N+1 must equal frame 1. A different endpoint = critical
    defect (Gate 2 fails). A velocity that reverses/stops is only a warning:
    the value needs human judgement, not an automatic threshold.
    """
    frame_end = int(dump.get("frame_end") or 1)
    # New dumps have an explicit `video_frames` (= N, guard = N+1). Old dumps
    # do not: every frame in the dump is a video frame.
    if "video_frames" in dump or dump.get("loop"):
        video_frames = int(dump.get("video_frames")
                           or max(1, frame_end - 1))
    else:
        video_frames = frame_end

    # Old dumps (before the guard contract) were not meant to be judged on
    # their seam. A full re-render produces a new dump.
    if not dump.get("loop"):
        return {
            "video_frames": video_frames,
            "guard_frame": frame_end,
            "skipped": "dump without a loop block (old scene); full re-render",
            "cameras": [],
            "objects": [],
            "defects": [],
            "warnings": [],
        }

    guard = video_frames  # 0-based index of frame N+1 in the sample array
    tol = 1e-5
    defects: list[dict] = []
    warnings: list[dict] = []
    cameras_out: list[dict] = []
    objects_out: list[dict] = []

    for cam in dump.get("cameras") or []:
        name = cam.get("name", "?")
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
        ortho_back = (abs(d_ortho_start) > 1e-5
                       and abs(d_ortho_end) > 1e-5
                       and d_ortho_start * d_ortho_end < 0)
        ortho_ok = (not ortho_back
                    and abs(abs(d_ortho_start) - abs(d_ortho_end))
                    <= max(0.25 * max(abs(d_ortho_start),
                                      abs(d_ortho_end)), 1e-5))

        if not endpoint_ok:
            defects.append({
                "code": "loop_kamera",
                "level": "critical",
                "message": (
                    f"camera {name}: frame 1 vs {frame_end} differ "
                    f"(position {end_loc:.6f}, ortho {end_ortho:.6f}, "
                    f"rotation {end_rot:.6f})"
                ),
            })
        if speed > 1e-5 and not velocity_ok:
            warnings.append({
                "code": "loop_kecepatan_kamera",
                "level": "warning",
                "message": (
                    f"camera {name}: seam velocity does not connect "
                    f"(Δ{v_start} -> Δ{v_end}); check the cyclic curve"
                ),
            })
        if speed > 1e-5 and not ortho_ok:
            warnings.append({
                "code": "loop_zoom_kamera",
                "level": "warning",
                "message": (
                    f"camera {name}: zoom direction/size changes at the seam "
                    f"({d_ortho_start:+.6f} -> {d_ortho_end:+.6f})"
                ),
            })

        cameras_out.append({
            "name": name,
            "endpoint_ok": endpoint_ok,
            "endpoint_error": {
                "location": round(end_loc, 6),
                "ortho": round(end_ortho, 6),
                "rotation": round(end_rot, 6),
            },
            "velocity_ok": velocity_ok,
            "ortho_ok": ortho_ok,
        })

    # Object/light samples from the scene_kit dump. Every object is sampled at
    # frames 1, 2, N, N+1; a static object passes automatically (zero delta).
    samples = (dump.get("loop") or {}).get("samples") or []
    per_object: dict[str, dict[int, dict]] = {}
    for item in samples:
        per_object.setdefault(item.get("name", "?"), {})[
            int(item.get("frame", 0))] = item

    for name, frames in per_object.items():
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
        for key in ("energy",):
            if key in s1 or key in sg:
                if abs(float(s1.get(key, 0.0))
                       - float(sg.get(key, 0.0))) > tol:
                    endpoint_ok = False
        for a, b in zip(s1.get("color") or [], sg.get("color") or []):
            if abs(float(a) - float(b)) > tol:
                endpoint_ok = False

        v_start = [float(b) - float(a) for a, b in zip(m1, m2)]
        v_end = [float(b) - float(a) for a, b in zip(mn, mg)]
        scale = max(max(abs(x) for x in v_start),
                    max(abs(x) for x in v_end), 1e-6)
        dv = max(abs(a - b) for a, b in zip(v_start, v_end))
        velocity_ok = dv <= max(0.25 * scale, 1e-6)

        if not endpoint_ok:
            defects.append({
                "code": "loop_objek",
                "level": "critical",
                "message": (
                    f"object {name}: frame 1 vs {frame_end} differ "
                    f"(matrix {end_matrix:.6f})"
                ),
            })
        if scale > 1e-5 and not velocity_ok:
            warnings.append({
                "code": "loop_kecepatan_objek",
                "level": "warning",
                "message": (
                    f"object {name}: seam transform delta changes; "
                    "check the cyclic curve"
                ),
            })

        objects_out.append({
            "name": name,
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
    """Analyse each camera's path.

    `cameras` follows the scene dump: `[{name, location: [[x,y,z],...],
    ortho: [...]}, ...]`. The per-frame step is computed from the camera
    world location. Cuts between cameras are not counted because each
    camera object is analysed on its own (a `scene.camera` change is not
    camera motion).
    """
    per_camera = []
    all_lompat = []
    step_largest = {"camera": None, "step": 0.0, "frame": None}

    for cam in cameras:
        name = cam.get("name", "?")
        locs = cam.get("location") or []
        ortho = cam.get("ortho") or []
        steps = _step_camera(locs)
        jumps = []

        if steps:
            idx = max(range(len(steps)), key=lambda i: steps[i])
            if (step_largest["camera"] is None
                    or steps[idx] > step_largest["step"]):
                step_largest = {
                    "camera": name,
                    "step": round(steps[idx], 6),
                    "frame": idx + 2,
                }

            # (a) a single step far larger than its neighbours.
            for i in range(1, len(steps) - 1):
                s = steps[i]
                tetangga = max(steps[i - 1], steps[i + 1])
                if s > min_step and s > faktor * max(tetangga, 1e-9):
                    jumps.append({
                        "camera": name,
                        "frame": i + 2,
                        "time": _time(i + 2, fps),
                        "type": "step",
                        "step": round(s, 6),
                        "neighbor_step": round(tetangga, 6),
                    })

            # (b) a one-frame position that deviates in both directions.
            for i in range(1, len(locs) - 1):
                to_left = _distance(locs[i], locs[i - 1])
                to_right = _distance(locs[i], locs[i + 1])
                lurus = _distance(locs[i - 1], locs[i + 1])
                if (min(to_left, to_right) > min_step
                        and min(to_left, to_right)
                        > faktor * max(lurus, 1e-9)):
                    frame = i + 1
                    if not any(j["frame"] == frame for j in jumps):
                        jumps.append({
                            "camera": name,
                            "frame": frame,
                            "time": _time(frame, fps),
                            "type": "excursion",
                            "step": round(min(to_left, to_right), 6),
                            "neighbor_step": round(lurus, 6),
                        })

        ortho_steps = [abs(float(ortho[i]) - float(ortho[i - 1]))
                       for i in range(1, len(ortho))]
        max_ortho = round(max(ortho_steps), 6) if ortho_steps else 0.0

        per_camera.append({
            "name": name,
            "frames": len(locs),
            "max_step": round(max(steps), 6) if steps else 0.0,
            "max_step_frame": (max(range(len(steps)),
                                   key=lambda i: steps[i]) + 2) if steps else None,
            "max_ortho_step": max_ortho,
            "jumps": jumps,
        })
        all_lompat.extend(jumps)

    return {
        "count": len(cameras),
        "max_step": step_largest,
        "jumps": all_lompat,
        "per_camera": per_camera,
    }


def analyze_hud(objects: list[dict], frame_end: int,
                 fps: int) -> dict:
    """Visibility ranges for HUD/camera children + COMES BACK/STAYS TO END flags."""
    result = []
    for obj in objects:
        if not obj.get("hud"):
            continue
        vis = obj.get("visibility")
        if vis is None:
            vis = [True] * max(1, frame_end)
        span = _range_visibilitas(vis)
        comes_back = len(span) > 1
        stays = bool(vis) and bool(vis[-1])
        never = not any(vis)
        result.append({
            "name": obj.get("name", "?"),
            "ranges": [
                {
                    "start": r["start"],
                    "end": r["end"],
                    "start_time": _time(r["start"], fps),
                    "end_time": _time(r["end"], fps),
                }
                for r in span
            ],
            "COMES_BACK": comes_back,
            "STAYS_TO_END": stays,
            "never_visible": never,
        })

    return {
        "count": len(result),
        "objects": result,
        "comes_back": [o["name"] for o in result if o["COMES_BACK"]],
        "stays_to_end": [o["name"] for o in result if o["STAYS_TO_END"]],
        "never_visible": [o["name"] for o in result if o["never_visible"]],
    }


def _magnitudo_scale(s) -> float:
    if isinstance(s, (int, float)):
        return abs(float(s))
    return max((abs(float(x)) for x in s), default=0.0)


def _cocok_registri(obj_name: str, frame: int, registri: list[dict],
                    fps: int = 30) -> bool:
    for entry in registri or []:
        name = entry.get("object") or entry.get("name") or entry.get("obj")
        if name != obj_name:
            continue
        if entry.get("frame") is not None:
            if abs(int(entry["frame"]) - frame) <= 1:
                return True
        elif entry.get("time") is not None:
            # tolerance of ±1 frame expressed in seconds
            if abs(float(entry["time"]) - (frame - 1) / float(fps)) <= 0.05:
                return True
    return False


def analyze_flash(objects: list[dict], fps: int,
                   registri: list[dict] | None = None,
                   threshold: float = THRESHOLD_FLASH) -> dict:
    """Detect a scale that peaks for 1–2 frames (flash).

    Peak = a scale value higher than both neighbours with a relative
    prominence >= `threshold`. Peak width is measured at half prominence;
    only peaks 1–2 frames wide count as a flash. A flash not recorded in the
    scene registry lands in `unregistered` (critical defect).
    """
    registri = registri or []
    peaks = []
    for obj in objects:
        scale = obj.get("scale")
        if not scale:
            continue
        name = obj.get("name", "?")
        mag = [_magnitudo_scale(s) for s in scale]
        if len(mag) < 3:
            continue
        urut = sorted(mag)
        baseline = urut[len(urut) // 2]

        for i in range(1, len(mag) - 1):
            left, center, right = mag[i - 1], mag[i], mag[i + 1]
            if not (center > left and center >= right):
                continue
            puncak = center - max(left, right)
            rel = puncak / max(abs(center), 1e-9)
            if rel < threshold:
                continue

            level = baseline + puncak * 0.5
            left_i = i
            while left_i > 0 and mag[left_i - 1] > level:
                left_i -= 1
            right_i = i
            while right_i < len(mag) - 1 and mag[right_i + 1] > level:
                right_i += 1
            width = right_i - left_i + 1
            if width > 2:
                continue

            frame = i + 1
            peaks.append({
                "object": name,
                "frame": frame,
                "time": _time(frame, fps),
                "scale": round(center, 6),
                "baseline": round(baseline, 6),
                "prominence": round(rel, 4),
                "width": width,
                "registered": _cocok_registri(name, frame, registri, fps),
            })

    unregistered = [p for p in peaks if not p["registered"]]
    detected = {(p["object"], p["frame"]) for p in peaks}
    missing = []
    for entry in registri:
        name = entry.get("object") or entry.get("name") or entry.get("obj")
        frame = entry.get("frame")
        if frame is None and entry.get("time") is not None:
            frame = round(float(entry["time"]) * fps) + 1
        if frame is None:
            continue
        if not any(name == n and abs(int(frame) - f) <= 1
                   for n, f in detected):
            missing.append({"object": name, "frame": int(frame)})

    return {
        "peaks": peaks,
        "unregistered": unregistered,
        "registered_missing": missing,
    }


def collect_events(objects: list[dict]) -> list[dict]:
    """Unique visibility events (entry/exit) for the preview motion strip."""
    event = []
    dilihat = set()
    for obj in objects:
        for ev in obj.get("visibility_events") or []:
            key = (int(ev["frame"]), bool(ev["visible"]))
            if key in dilihat:
                continue
            dilihat.add(key)
            event.append({
                "frame": int(ev["frame"]),
                "time": None,
                "action": "entry" if ev["visible"] else "exit",
                "object": obj.get("name"),
            })
    event.sort(key=lambda e: (e["frame"], e["action"], e["object"] or ""))
    return event


def build_report(dump: dict, production: str, scene_path: str,
                   blender: str | None = None,
                   faktor: float = FAKTOR_LOMPAT,
                   min_step: float = MIN_STEP) -> dict:
    """Combine the analyses into a report ready to write."""
    fps = int(dump.get("fps") or 30)
    frame_end = int(dump.get("frame_end") or 1)
    # New dumps have an explicit `video_frames` (= N, guard = N+1). Old dumps
    # do not: every frame in the dump is a video frame.
    if "video_frames" in dump or dump.get("loop"):
        video_frames = int(dump.get("video_frames")
                           or max(1, frame_end - 1))
    else:
        video_frames = frame_end

    # The guard N+1 is not part of the video. HUD/flash/event analysis uses N
    # frames; the seam uses N+1 to compare endpoints.
    objects = []
    for obj in dump.get("objects") or []:
        item = dict(obj)
        for key in ("visibility", "scale"):
            if isinstance(item.get(key), list):
                item[key] = item[key][:video_frames]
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
                    key: cam[key][:video_frames]
                    for key in ("location", "ortho", "rotation")
                    if isinstance(cam.get(key), list)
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
                f"camera {jump['camera']} jumps at frame {jump['frame']} "
                f"({jump['time']}s), step {jump['step']} vs neighbour "
                f"{jump['neighbor_step']} ({jump['type']})"
            ),
        })

    for name in hud["comes_back"]:
        defects.append({
            "code": "hud_kembali",
            "level": "critical",
            "message": f"HUD {name} reappears after disappearing (COMES BACK)",
        })
    for name in hud["stays_to_end"]:
        warnings.append({
            "code": "hud_sampai_akhir",
            "level": "warning",
            "message": f"HUD {name} is still visible until the last frame "
                       "(STAYS TO END)",
        })
    for name in hud["never_visible"]:
        warnings.append({
            "code": "hud_tak_terlihat",
            "level": "warning",
            "message": f"HUD {name} is never visible",
        })

    for p in flash["unregistered"]:
        defects.append({
            "code": "flash_tanpa_peak",
            "level": "critical",
            "message": (
                f"flash {p['object']} at frame {p['frame']} "
                f"({p['time']}s, scale {p['scale']}) is not registered in "
                "scene['flash_peaks_json']"
            ),
        })
    for p in flash["registered_missing"]:
        warnings.append({
            "code": "flash_peak_hilang",
            "level": "warning",
            "message": f"flash registry {p['object']} frame {p['frame']} "
                       "found no peak in the scene",
        })

    if camera["count"] == 0:
        defects.append({
            "code": "tanpa_kamera",
            "level": "critical",
            "message": "scene has no camera",
        })

    defects.extend(seam["defects"])
    warnings.extend(seam["warnings"])

    return {
        "ok": not defects,
        "production": production,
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
# RUNNING BLENDER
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
    """Run `scene.py -- none --dump`; return (dump, blender version)."""
    binari = find_blender(blender)
    if not binari:
        raise RuntimeError(
            "Blender not found (set BLENDER=/path/blender or make "
            "sure `blender` is on PATH)."
        )

    dump_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        binari, "-b", "--python", str(scene), "--",
        "none", "--dump", str(dump_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=timeout)
    except subprocess.TimeoutExpired as err:
        raise RuntimeError(
            f"Blender exceeded the {timeout} s timeout in none mode."
        ) from err

    if result.returncode != 0:
        ekor = (result.stderr or result.stdout or "").strip().splitlines()[-8:]
        raise RuntimeError(
            f"Blender failed (exit {result.returncode}):\n" + "\n".join(ekor)
        )
    if not dump_path.exists():
        raise RuntimeError(
            "Blender finished but no dump was written. "
            "Make sure scene.py supports none --dump mode."
        )
    try:
        dump = json.loads(dump_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise RuntimeError(f"Scene dump is not valid JSON: {err}") from err
    if not dump.get("ok"):
        raise RuntimeError("Scene dump is not marked ok=true.")

    version = "?"
    try:
        v = subprocess.run([binari, "--version"], capture_output=True,
                           text=True, timeout=30)
        version = (v.stdout or "").splitlines()[0].strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return dump, version or binari


# ============================================================
# CLI
# ============================================================
def print_human_report(report: dict) -> None:
    c = report.get("counts") or {}
    print(f"=== QA scene: {report['production']} ===")
    print(f"objects {c.get('objects')} (meshes {c.get('meshes')}), "
          f"materials {c.get('materials')}, "
          f"cameras {c.get('cameras')}, "
          f"keyframes {c.get('keyframes')} "
          f"across {c.get('animated_objects')} animated objects")
    print(f"duration {report.get('dur')}s · "
          f"video frames {report.get('frame_start')}–"
          f"{report.get('video_frames')} (+ guard "
          f"{report.get('frame_end')}) @ {report.get('fps')}fps")
    seam = report.get("seam") or {}
    if seam.get("skipped"):
        print(f"seam: skipped ({seam['skipped']})")
    else:
        kam_seam = seam.get("cameras") or []
        obj_seam = seam.get("objects") or []
        endpoint_ok = sum(1 for x in kam_seam + obj_seam
                          if x.get("endpoint_ok"))
        velocity_ok = sum(1 for x in kam_seam
                          if x.get("velocity_ok") and x.get("ortho_ok"))
        print(f"seam: video {seam.get('video_frames')} + guard "
              f"{seam.get('guard_frame')}; endpoints OK "
              f"{endpoint_ok}/{len(kam_seam) + len(obj_seam)}; "
              f"camera velocity OK {velocity_ok}/{len(kam_seam)}")

    kam = report["camera"]
    limit = kam["max_step"]
    if limit.get("camera"):
        print(f"camera: largest step {limit['step']} by {limit['camera']} "
              f"at frame {limit['frame']}")
    else:
        print("camera: no motion data")
    if kam["jumps"]:
        for j in kam["jumps"]:
            print(f"  ⚠️  JUMP {j['camera']} frame {j['frame']} "
                  f"({j['time']}s) step {j['step']} "
                  f"vs neighbour {j['neighbor_step']}")
    else:
        print("  single-frame jumps: 0")

    hud = report["hud"]
    print(f"HUD/camera children: {hud['count']} objects; "
          f"COMES BACK {len(hud['comes_back'])}; "
          f"STAYS TO END {len(hud['stays_to_end'])}")
    for o in hud["objects"]:
        span = ", ".join(
            f"{r['start']}–{r['end']}" for r in o["ranges"]) or "not visible"
        flag = []
        if o["COMES_BACK"]:
            flag.append("COMES BACK")
        if o["STAYS_TO_END"]:
            flag.append("STAYS TO END")
        print(f"  {o['name']}: {span}"
              + (f" [{', '.join(flag)}]" if flag else ""))

    flash = report["flash"]
    print(f"flash: {len(flash['peaks'])} peaks detected; "
          f"{len(flash['unregistered'])} unregistered")
    for p in flash["peaks"]:
        tanda = "OK" if p["registered"] else "NOT REGISTERED"
        print(f"  {p['object']} frame {p['frame']} ({p['time']}s) "
              f"scale {p['scale']} width {p['width']}f · {tanda}")

    print(f"visibility events: {len(report['events'])}")
    for d in report["defects"]:
        print(f"  ❌ {d['code']}: {d['message']}")
    for w in report["warnings"]:
        print(f"  ⚠️  {w['code']}: {w['message']}")
    print(f"verdict: {'PASS' if report['ok'] else 'FAIL'}"
          + (f" ({len(report['warnings'])} warning)"
             if report["warnings"] else ""))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="QA the Blender scene (camera, HUD, flash) before rendering.",
    )
    p.add_argument("--production", required=True, metavar="DIR",
                   help="production folder, e.g. production/<slug>")
    p.add_argument("--json", action="store_true",
                   help="print the JSON report to stdout")
    p.add_argument("--out", metavar="PATH",
                   help="report path (default 06-output/qa/qa-scene.json)")
    p.add_argument("--strict", action="store_true",
                   help="warnings also make exit 1")
    p.add_argument("--blender", metavar="PATH",
                   help="Blender binary (default BLENDER or PATH)")
    p.add_argument("--timeout", type=int, default=300,
                   help="none mode timeout (seconds, default 300)")
    p.add_argument("--factor", type=float, default=FAKTOR_LOMPAT,
                   help="camera jump factor (default 4.0)")
    p.add_argument("--min-step", type=float, default=MIN_STEP,
                   help="minimum step considered motion (default 0.0005)")
    p.add_argument("--from-dump", metavar="PATH",
                   help="analyse an existing dump (no Blender)")
    args = p.parse_args(argv)

    production = Path(args.production).resolve()
    scene = production / "02-blender" / "scene.py"
    out = (Path(args.out) if args.out
           else production / "06-output" / "qa" / "qa-scene.json")
    dump_path = out.parent / "scene-dump.json"

    if args.from_dump:
        dump_file = Path(args.from_dump)
        if not dump_file.exists():
            print(f"ERROR: dump missing: {dump_file}", file=sys.stderr)
            return 2
        dump = json.loads(dump_file.read_text(encoding="utf-8"))
        version = None
    else:
        if not scene.exists():
            print(f"ERROR: scene missing: {scene}", file=sys.stderr)
            return 2
        try:
            dump, version = fetch_dump(scene, dump_path, args.blender,
                                     args.timeout)
        except RuntimeError as err:
            print(f"ERROR: {err}", file=sys.stderr)
            return 2

    report = build_report(
        dump, production.name, str(scene), blender=version,
        faktor=args.factor, min_step=args.min_step,
    )

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human_report(report)
        print(f"report: {out}")

    failed = bool(report["defects"]) or (args.strict and report["warnings"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
