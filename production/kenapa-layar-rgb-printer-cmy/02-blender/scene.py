"""
Scene Blender produksi RGB:
"Kenapa layar monitor pakai RGB sedangkan printer pakai CMY?"

Gaya: isometrik, orthographic, latar krem, cutaway printer.
Bahasa visual: objek 3D solid + overlay tipografi di HyperFrames.

File ini milik produksi (P1-2). Mesin/pipeline tetap di `scripts/`; untuk
produksi baru salin `template/02-blender/scene.py.example`, jangan mengedit
`scripts/01_scene_template.py` (itu fallback legacy).

Cara pakai (dari folder mana pun):

    # default: bangun scene, simpan .blend, render preview.png
    blender -b --python production/<slug>/02-blender/scene.py

    # mode eksplisit (argumen setelah `--` milik script, bukan blender)
    blender -b --python .../scene.py -- none
    blender -b --python .../scene.py -- blend
    blender -b --python .../scene.py -- still --time 12.5
    blender -b --python .../scene.py -- still --frame 375 --out /tmp/f.png
    blender -b --python .../scene.py -- list --frames 1,20,40
    blender -b --python .../scene.py -- anim --range 1-300 --out-dir /tmp/plate
    blender -b --python .../scene.py -- none --dump /tmp/scene.json

Mode:

    build   bangun scene, simpan .blend, render preview.png (default)
    blend   bangun scene, simpan .blend saja
    none    bangun scene tanpa render (dipakai scripts/qa_scene.py)
    still   render satu frame (--time detik atau --frame nomor)
    list    render daftar frame (--frames 1,20,40)
    anim    render rentang frame (--range A-B / --start / --end)

Opsi render: `--out`, `--out-dir`, `--width`, `--height`, `--scale`,
`--samples`. Opsi `--dump PATH` menulis introspeksi scene (objek, material,
keyframe, jalur kamera, visibilitas, scale) untuk QA, tanpa bpy di sisi QA.
`--no-render` tetap didukung dan sama dengan mode `none`.

Output (relatif ke folder produksi tempat file ini tinggal):
    02-blender/preview.png       (preview mode build)
    02-blender/scene.blend       (untuk render animasi penuh)
    02-blender/stills/f_XXXX.png (mode still/list tanpa --out/--out-dir)
    03-plate/f_XXXX.png          (mode anim tanpa --out-dir)

Angka produksi (FPS, durasi, SPP) dibaca dari job.env lewat
`scripts/jobcfg.py`. Environment lama tetap didukung dan menang:
    PLATE_WIDTH, PLATE_HEIGHT, PLATE_SAMPLES, PLATE_FPS
    PREVIEW_FRAME (default 1)
"""

import argparse
import bpy
import json
import math
import os
import sys
import wave
from pathlib import Path

from mathutils import Vector


def _cari_repo(mulai: Path) -> Path:
    """Naik sampai menemukan scripts/jobcfg.py (root repo)."""
    for p in [mulai, *mulai.parents]:
        if (p / "scripts" / "jobcfg.py").is_file():
            return p
    raise SystemExit(
        "ERROR: scripts/jobcfg.py tidak ditemukan. "
        "Jalankan file ini dari dalam repo motion-graphics-pipeline."
    )


def argumen_skrip() -> list[str]:
    """Argumen setelah `--` (milik blender, bukan milik script).

    Tanpa `--` tidak ada argumen script sama sekali; jangan menganggap
    argumen Blender (`-b`, `--python`, path file) sebagai mode scene.
    """
    if "--" not in sys.argv:
        return []
    return sys.argv[sys.argv.index("--") + 1:]


MODE_SCENE = ("build", "blend", "none", "still", "list", "anim")


def parser_scene() -> argparse.ArgumentParser:
    """Parser argumen mode scene.

    Sengaja toleran terhadap pemanggilan lama: tanpa argumen berarti `build`,
    dan `--no-render` berarti `none`.
    """
    p = argparse.ArgumentParser(
        prog="scene.py",
        description="Bangun scene produksi dan render sesuai mode.",
    )
    p.add_argument("mode", nargs="?", default="build", choices=MODE_SCENE,
                   help="mode scene (default: build)")
    p.add_argument("--time", type=float,
                   help="mode still: detik narasi yang mau dirender")
    p.add_argument("--frame", type=int,
                   help="mode still: nomor frame yang mau dirender")
    p.add_argument("--frames", default="",
                   help="mode list: daftar frame, contoh 1,20,40")
    p.add_argument("--range", dest="rentang", default="",
                   help="mode anim: rentang frame A-B")
    p.add_argument("--start", type=int, help="mode anim: frame awal")
    p.add_argument("--end", type=int, help="mode anim: frame akhir")
    p.add_argument("--out", help="mode still: path file PNG")
    p.add_argument("--out-dir", dest="out_dir",
                   help="mode list/anim: folder output")
    p.add_argument("--width", type=int, help="override lebar render")
    p.add_argument("--height", type=int, help="override tinggi render")
    p.add_argument("--scale", type=float, default=1.0,
                   help="skala resolusi (0.25 = 270x480 dari 1080x1920)")
    p.add_argument("--samples", type=int, help="override EEVEE samples")
    p.add_argument("--duration", type=float,
                   help="override durasi narasi (detik)")
    p.add_argument("--dump", help="tulis introspeksi scene ke JSON")
    p.add_argument("--save-blend", action="store_true",
                   help="simpan .blend juga pada mode still/list/anim")
    p.add_argument("--no-render", action="store_true",
                   help="alias lama untuk mode none")
    return p


FILE = Path(__file__).resolve()
REPO_ROOT = _cari_repo(FILE.parent)
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from cues import Cues  # noqa: E402
from jobcfg import muat as muat_jobcfg  # noqa: E402

# ============================================================
# KONFIGURASI
# ============================================================
# Scene ini milik produksi tempat file tinggal:
# production/<slug>/02-blender/scene.py → ROOT = production/<slug>.
ROOT = FILE.parents[1]
if not (ROOT / "01-riset").is_dir():
    raise SystemExit(
        f"ERROR: {ROOT} bukan folder produksi (01-riset/ tidak ada).\n"
        "       Scene per produksi harus di production/<slug>/02-blender/."
    )
ROOT = str(ROOT)
BLEND_DIR = os.path.join(ROOT, "02-blender")
PREVIEW_PNG = os.path.join(BLEND_DIR, "preview.png")
BLEND_OUT = os.path.join(BLEND_DIR, "scene.blend")
WORDS_JSON = os.path.join(ROOT, "04-audio", "words.json")
SCRIPT_JSON = os.path.join(ROOT, "04-audio", "script.json")
NARASI_RAPI = os.path.join(ROOT, "04-audio", "narasi-rapi.wav")

KONFIG = muat_jobcfg(ROOT)
CLI = parser_scene().parse_args(argumen_skrip())
MODE = "none" if CLI.no_render else CLI.mode

RES_X = int(os.environ.get("PLATE_WIDTH", 1080))
RES_Y = int(os.environ.get("PLATE_HEIGHT", 1920))
# PLATE_FPS/PLATE_SAMPLES adalah nama lama; jobcfg sudah membaca FPS/SPP
# (environment menang atas job.env), jadi keduanya tetap kompatibel.
FPS = int(os.environ.get("PLATE_FPS", KONFIG["FPS"]))
SAMPLES = int(os.environ.get("PLATE_SAMPLES", KONFIG["SPP"]))
PREVIEW_FRAME = int(os.environ.get("PREVIEW_FRAME", 1))

# Posisi dua produk di atas meja studio.
# Dipisah cukup jauh supaya kamera close-up tidak saling menutup.
MONITOR_POS = (-1.15, 1.15, 0.0)
PRINTER_POS = (1.55, -1.55, 0.0)

# Warna (kode konsisten)
COL_BG      = (0.925, 0.905, 0.855)
COL_FLOOR   = (0.885, 0.865, 0.820)
COL_GRAPHITE = (0.105, 0.110, 0.125)
COL_GRAPHITE2 = (0.155, 0.162, 0.180)
COL_CREAM   = (0.905, 0.890, 0.845)
COL_PRINTER = (0.735, 0.690, 0.600)
COL_PRINTER_DARK = (0.145, 0.150, 0.160)
COL_WHITE   = (0.970, 0.965, 0.945)
COL_STEEL   = (0.630, 0.645, 0.665)
COL_RED     = (0.878, 0.180, 0.145)
COL_GREEN   = (0.055, 0.560, 0.290)
COL_BLUE    = (0.075, 0.245, 0.850)
COL_CYAN    = (0.000, 0.690, 0.820)
COL_MAGENTA = (0.880, 0.000, 0.420)
COL_YELLOW  = (1.000, 0.790, 0.000)
COL_BLACK   = (0.060, 0.060, 0.065)


# ============================================================
# UTIL
# ============================================================
def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_material(name, color, roughness=0.45, metallic=0.0,
                  emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission > 0:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def make_emissive(name, color, strength=1.0):
    """Material murni memancarkan warna; basis hitam supaya tidak
    tercampur cahaya studio."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.5
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def add_cube(size, location, material=None, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location, rotation=rot)
    obj = bpy.context.object
    obj.scale = size
    if bevel > 0:
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        mod = obj.modifiers.new("bevel", 'BEVEL')
        mod.width = bevel
        mod.segments = 3
        mod.limit_method = 'ANGLE'
    if material:
        obj.data.materials.append(material)
    return obj


def add_cylinder(radius, depth, location, vertices=48, material=None,
                 rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=radius, depth=depth, location=location,
        vertices=vertices, rotation=rot,
    )
    obj = bpy.context.object
    if material:
        obj.data.materials.append(material)
    return obj


def add_torus(major_radius, minor_radius, location, material=None,
              rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_radius, minor_radius=minor_radius,
        location=location, rotation=rot,
    )
    obj = bpy.context.object
    if material:
        obj.data.materials.append(material)
    return obj


def add_sphere(radius, location, material=None):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=location)
    obj = bpy.context.object
    if material:
        obj.data.materials.append(material)
    return obj


def parent_all(objects, root):
    for obj in objects:
        if obj is None:
            continue
        obj.parent = root
    return objects


def new_root(name, location):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    root.location = location
    return root


# ============================================================
# BAGIAN 1 — MONITOR
# ============================================================
def build_monitor(mats):
    """Monitor datar dengan layar strip RGB. Dibangun lokal di origin."""
    root = new_root("monitor_root", MONITOR_POS)
    objs = []

    # Badan belakang + bezel
    body = add_cube((2.90, 0.18, 1.72), (0, 0.02, 1.55),
                    mats["graphite"], bevel=0.055)
    objs.append(body)

    # Panel belakang sedikit lebih tebal di tengah
    back = add_cube((2.30, 0.10, 1.30), (0, 0.14, 1.55),
                    mats["graphite2"], bevel=0.045)
    objs.append(back)

    # Leher stand
    neck = add_cylinder(0.14, 0.62, (0, 0.10, 0.78),
                        vertices=32, material=mats["graphite2"])
    objs.append(neck)

    # Engsel
    hinge = add_cylinder(0.20, 0.42, (0, 0.10, 1.03),
                         vertices=32, material=mats["steel"],
                         rot=(0, math.radians(90), 0))
    objs.append(hinge)

    # Alas
    base = add_cube((1.05, 0.62, 0.07), (0, 0.10, 0.035),
                    mats["graphite2"], bevel=0.025)
    objs.append(base)

    # Layar gelap
    screen = add_cube((2.56, 0.018, 1.40), (0, -0.086, 1.55),
                      mats["screen_dark"], bevel=0.0)
    objs.append(screen)

    # Strip RGB: 24 bar vertikal. Dibuat sebagai geometri supaya
    # terlihat sebagai subpiksel saat kamera makro.
    bar_count = 24
    bar_w = 2.52 / bar_count
    for i in range(bar_count):
        color_key = ("red", "green", "blue")[i % 3]
        x = -1.26 + bar_w * (i + 0.5)
        bar = add_cube((bar_w * 0.92, 0.006, 1.32),
                       (x, -0.098, 1.55),
                       mats[color_key], bevel=0.0)
        objs.append(bar)

    # Bingkai layar tipis
    for x, z, sx, sz in [
        (0, 1.55 + 0.72, 2.64, 0.035),
        (0, 1.55 - 0.72, 2.64, 0.035),
        (-1.30, 1.55, 0.035, 1.44),
        (1.30, 1.55, 0.035, 1.44),
    ]:
        frame = add_cube((sx, 0.02, sz), (x, -0.093, z),
                         mats["graphite2"], bevel=0.0)
        objs.append(frame)

    # LED power kecil
    led = add_sphere(0.022, (1.22, -0.095, 0.86), mats["green"])
    objs.append(led)

    # Logo / strip bawah bezel
    logo = add_cube((0.34, 0.012, 0.035), (0, -0.096, 0.83),
                    mats["steel"], bevel=0.0)
    objs.append(logo)

    parent_all(objs, root)
    return root, objs


# ============================================================
# BAGIAN 2 — PRINTER (CUTAWAY / OPEN TOP)
# ============================================================
def build_printer(mats):
    """Printer inkjet open-top: empat kartrid CMYK terlihat jelas."""
    root = new_root("printer_root", PRINTER_POS)
    objs = []
    animated = []

    # Badan luar
    body = add_cube((2.62, 1.92, 0.86), (0, 0, 0.43),
                    mats["printer"], bevel=0.045)
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    bpy.ops.object.modifier_apply(modifier="bevel")
    objs.append(body)

    # Rongga dalam: boolean difference, membuka bagian atas.
    cutter = add_cube((2.26, 1.56, 1.10), (0, 0, 0.55))

    md = body.modifiers.new("cavity", 'BOOLEAN')
    md.operation = 'DIFFERENCE'
    md.object = cutter
    md.solver = 'EXACT'
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    bpy.ops.object.modifier_apply(modifier=md.name)
    cutter.hide_render = True
    cutter.hide_viewport = True

    # Dasar rongga
    floor = add_cube((2.22, 1.52, 0.04), (0, 0, 0.06),
                     mats["printer_dark"], bevel=0.0)
    objs.append(floor)

    # Kartrid CMYK: blok warna tanpa tutup gelap supaya warna terbaca.
    cartridge_specs = [
        (-0.78, "cyan"),
        (-0.26, "magenta"),
        (0.26, "yellow"),
        (0.78, "black"),
    ]
    for x, key in cartridge_specs:
        tank = add_cube((0.44, 0.86, 0.76), (x, 0.06, 0.44),
                        mats[key], bevel=0.025)
        objs.append(tank)

        # Konektor kecil di atas kartrid
        connector = add_cylinder(0.055, 0.08, (x, 0.06, 0.86),
                                 vertices=20, material=mats["printer_dark"])
        objs.append(connector)

        # Label putih di depan kartrid
        label = add_cube((0.28, 0.012, 0.20), (x, -0.38, 0.52),
                         mats["white"], bevel=0.006)
        objs.append(label)

    # Panel kontrol di depan (tidak menutupi kartrid)
    panel = add_cube((0.82, 0.035, 0.22), (0.62, -0.975, 0.60),
                     mats["printer_dark"], bevel=0.015)
    objs.append(panel)

    for i, key in enumerate(("green", "yellow", "red")):
        btn = add_cylinder(0.040, 0.025,
                           (0.42 + i * 0.18, -0.998, 0.63),
                           vertices=20, material=mats[key],
                           rot=(math.radians(90), 0, 0))
        objs.append(btn)

    # Strip merek di depan
    brand = add_cube((0.46, 0.012, 0.055), (-0.72, -0.972, 0.72),
                     mats["printer_dark"], bevel=0.006)
    objs.append(brand)

    # Slot keluaran kertas
    slot = add_cube((2.02, 0.06, 0.07), (0, -0.965, 0.30),
                    mats["black"], bevel=0.01)
    objs.append(slot)

    # Kertas keluar + pola cetak
    paper = add_cube((1.40, 0.80, 0.015), (0, -1.15, 0.22),
                     mats["paper"], bevel=0.0,
                     rot=(math.radians(7), 0, 0))
    objs.append(paper)

    # Bar warna di atas kertas (C M Y K)
    for i, key in enumerate(("cyan", "magenta", "yellow", "black")):
        chip = add_cube((0.22, 0.09, 0.008),
                        (-0.40 + i * 0.27, -1.02, 0.255),
                        mats[key], bevel=0.0,
                        rot=(math.radians(7), 0, 0))
        chip.parent = paper
        chip.location = (-0.40 + i * 0.27, 0.13, 0.040)

    parent_all(objs, root)
    return root, objs, animated


# ============================================================
# BAGIAN 3 — STUDIO
# ============================================================
def build_studio(mats):
    # Lantai
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    floor = bpy.context.object
    floor.data.materials.append(mats["floor"])
    return floor


# ============================================================
# BAGIAN 4 — KAMERA & CAHAYA
# ============================================================
def add_camera(name, location, target_location, ortho_scale):
    bpy.ops.object.camera_add(location=location)
    cam = bpy.context.object
    cam.name = name
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = ortho_scale

    target = bpy.data.objects.new(name + "_target", None)
    bpy.context.scene.collection.objects.link(target)
    target.location = target_location

    c = cam.constraints.new('TRACK_TO')
    c.target = target
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    return cam, target


def setup_cameras(cues, durasi):
    m = MONITOR_POS
    p = PRINTER_POS

    # A — hook monitor close (dari kiri, supaya printer tidak menutupi)
    cam_a, _ = add_camera(
        "cam_monitor_hook",
        (m[0] - 3.05, m[1] - 4.55, 2.85),
        (m[0], m[1], 1.50), 5.15,
    )
    # B — printer reveal
    cam_b, _ = add_camera(
        "cam_printer_reveal",
        (p[0] + 1.55, p[1] - 4.55, 3.55),
        (p[0], p[1], 0.55), 5.35,
    )
    # C — monitor macro (mata / aditif)
    cam_c, _ = add_camera(
        "cam_monitor_macro",
        (m[0] + 1.45, m[1] - 4.35, 2.05),
        (m[0], m[1], 1.55), 2.85,
    )
    # D — printer cutaway
    cam_d, _ = add_camera(
        "cam_printer_cutaway",
        (p[0] + 1.25, p[1] - 3.75, 3.45),
        (p[0], p[1], 0.65), 5.00,
    )
    # E — printer detail (kartrid)
    cam_e, _ = add_camera(
        "cam_printer_detail",
        (p[0] + 0.75, p[1] - 3.25, 3.05),
        (p[0] + 0.35, p[1], 0.72), 3.35,
    )
    # F — layar makro (subpiksel)
    cam_f, _ = add_camera(
        "cam_screen_macro",
        (m[0] + 0.02, m[1] - 4.10, 1.55),
        (m[0], m[1], 1.55), 1.25,
    )
    # G — wide kedua produk
    cam_g, _ = add_camera(
        "cam_wide",
        (3.20, -9.00, 4.60),
        (0.20, -0.20, 0.78), 9.70,
    )

    # Animasi kamera pelan (push-in / pull-out)
    def key_cam(cam, frames, scales, locs=None):
        for i, f in enumerate(frames):
            if locs:
                cam.location = locs[i]
                cam.keyframe_insert("location", frame=f)
            cam.data.ortho_scale = scales[i]
            cam.data.keyframe_insert("ortho_scale", frame=f)

    # frame numbers are resolved after duration is known
    # (diisi di main setelah frame_end diketahui)
    return {
        "A": (cam_a, cues.sentence("S01"), cues.sentence("S03")),
        "B": (cam_b, cues.sentence("S03"), cues.sentence("S05")),
        "C": (cam_c, cues.sentence("S05"), cues.sentence("S09")),
        "D": (cam_d, cues.sentence("S09"), cues.sentence("S13")),
        "E": (cam_e, cues.sentence("S13"), cues.sentence("S17")),
        "F": (cam_f, cues.sentence("S17"), cues.sentence("S19")),
        "G": (cam_g, cues.sentence("S19"), durasi),
    }


def animate_cameras(cams, frame_end):
    """Tiap kamera bergerak pelan selama segmennya aktif."""
    specs = {
        "A": ((5.15, 4.85), (None, None)),
        "B": ((5.35, 5.05), (None, None)),
        "C": ((2.85, 2.55), (None, None)),
        "D": ((5.00, 4.60), (None, None)),
        "E": ((3.35, 3.05), (None, None)),
        "F": ((1.25, 1.15), (None, None)),
        "G": ((9.70, 10.10), (None, None)),
    }

    for key, (cam, start_s, end_s) in cams.items():
        f0 = max(1, round(start_s * FPS))
        # Batas akhir shot mengikuti durasi nyata (jobcfg), bukan 60 dtk.
        f1 = min(frame_end, round(end_s * FPS))
        if f1 <= f0:
            f1 = f0 + 1

        scales = specs[key][0]
        cam.data.ortho_scale = scales[0]
        cam.data.keyframe_insert("ortho_scale", frame=f0)
        cam.data.ortho_scale = scales[1]
        cam.data.keyframe_insert("ortho_scale", frame=f1)

        # Hook: mulai dari makro subpiksel, lalu zoom-out ke monitor penuh.
        if key == "A":
            cam.data.ortho_scale = 1.20
            cam.data.keyframe_insert("ortho_scale", frame=f0)
            cam.data.ortho_scale = 5.15
            cam.data.keyframe_insert("ortho_scale", frame=f0 + round(2.0 * FPS))
            cam.data.ortho_scale = 5.15
            cam.data.keyframe_insert("ortho_scale", frame=f1)

        # Geser sedikit ke arah target supaya ada parallax halus.
        loc = cam.location.copy()
        if key == "G":
            direction = (loc - Vector((0.05, 0.0, 0.78))).normalized()
            cam.location = loc - direction * 0.25
        else:
            cam.location = loc + Vector((0.0, 0.08, 0.04))
        cam.keyframe_insert("location", frame=f0)
        cam.location = loc
        cam.keyframe_insert("location", frame=f1)


def setup_lights(target):
    lights = [
        ((4.5, -5.5, 7.0), 360, 5.5, (1.00, 0.98, 0.94)),
        ((-5.0, -2.0, 5.0), 150, 6.0, (0.82, 0.90, 1.00)),
        ((-1.5, 5.5, 6.0), 210, 5.0, (1.00, 0.94, 0.86)),
        ((0.0, 0.0, 7.5), 100, 4.0, (1.00, 1.00, 1.00)),
    ]
    for loc, energy, size, color in lights:
        bpy.ops.object.light_add(type='AREA', location=loc)
        light = bpy.context.object
        light.data.energy = energy
        light.data.size = size
        light.data.color = color
        c = light.constraints.new('TRACK_TO')
        c.target = target
        c.track_axis = 'TRACK_NEGATIVE_Z'
        c.up_axis = 'UP_Y'


# ============================================================
# BAGIAN 5 — RENDER SETTINGS
# ============================================================
def setup_render(frame_end):
    scene = bpy.context.scene
    engines = [
        item.identifier
        for item in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items
    ]
    scene.render.engine = (
        "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    )
    scene.eevee.taa_render_samples = SAMPLES
    scene.eevee.use_raytracing = True

    scene.render.resolution_x = RES_X
    scene.render.resolution_y = RES_Y
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS

    scene.frame_start = 1
    scene.frame_end = frame_end

    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = -0.15
    scene.view_settings.gamma = 1.0

    # Bloom halus untuk layar emissive dan highlight logam.
    try:
        scene.use_nodes = True
        tree = scene.node_tree
        tree.nodes.clear()
        rl = tree.nodes.new("CompositorNodeRLayers")
        glare = tree.nodes.new("CompositorNodeGlare")
        glare.glare_type = 'FOG_GLOW'
        glare.quality = 'HIGH'
        glare.threshold = 1.0
        glare.size = 7
        glare.mix = -0.55
        comp = tree.nodes.new("CompositorNodeComposite")
        tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
        tree.links.new(glare.outputs["Image"], comp.inputs["Image"])
    except Exception as err:
        print(f"[!] Compositor glare dilewati: {err}")


# ============================================================
# DURASI
# ============================================================
def durasi_override():
    """Override durasi dari `--duration` (argumen script setelah `--`)."""
    return CLI.duration


def durasi_narasi():
    override = durasi_override()
    if override:
        return override, "argumen --duration"

    # Angka utama dari jobcfg: OFFSET + words.dur + TAIL.
    if os.path.exists(WORDS_JSON):
        return KONFIG["DUR"], "jobcfg (words.json)"

    # Kompatibilitas lama: belum ada words.json tapi narasi sudah ada.
    if os.path.exists(NARASI_RAPI):
        try:
            with wave.open(NARASI_RAPI, "rb") as wav:
                detik = wav.getnframes() / wav.getframerate()
            return detik + 0.05, "narasi-rapi.wav"
        except (OSError, wave.Error) as err:
            print(f"[!] Gagal baca {NARASI_RAPI}: {err}")

    return KONFIG["DUR"], "jobcfg (TARGET_DUR, narasi belum ada)"


def animate_visibility(objects, visible_ranges, frame_end, durasi):
    """Sembunyikan objek di luar shot-nya supaya frame tetap bersih."""
    for obj in objects:
        obj.hide_render = True
        obj.keyframe_insert("hide_render", frame=1)
        for start_s, end_s in visible_ranges:
            f0 = max(1, round(start_s * FPS))
            if f0 > frame_end:
                continue
            obj.hide_render = False
            obj.keyframe_insert("hide_render", frame=f0)
            if end_s < durasi:
                f1 = min(frame_end, round(end_s * FPS))
                obj.hide_render = True
                obj.keyframe_insert("hide_render", frame=f1)
        obj.hide_render = False


# ============================================================
# MODE, DUMP, DAN RENDER
# ============================================================
def frame_dari_waktu(detik: float, frame_end: int) -> int:
    """Detik narasi → frame scene (frame 1 = detik 0, pola cue yang sama)."""
    return max(1, min(frame_end, round(float(detik) * FPS)))


def daftar_frame(teks: str, frame_end: int) -> list[int]:
    """Parse `1,20,40` / `1-5,20` menjadi daftar frame unik dan terurut."""
    hasil: list[int] = []
    for bagian in str(teks).split(","):
        bagian = bagian.strip()
        if not bagian:
            continue
        if "-" in bagian[1:]:
            awal, akhir = bagian.split("-", 1)
            a = int(awal)
            b = int(akhir)
            if b < a:
                a, b = b, a
            hasil.extend(range(a, b + 1))
        else:
            hasil.append(int(bagian))
    unik = sorted({max(1, min(frame_end, f)) for f in hasil})
    return unik


def rentang_anim(frame_end: int) -> tuple[int, int]:
    """Rentang mode anim dari --range A-B, --start/--end, atau penuh."""
    awal, akhir = 1, frame_end
    if CLI.rentang:
        teks = CLI.rentang.replace(":", "-")
        if "-" not in teks[1:]:
            raise SystemExit(
                f"ERROR: --range {CLI.rentang!r} harus berbentuk A-B."
            )
        a, b = teks.split("-", 1)
        awal, akhir = int(a), int(b)
    if CLI.start is not None:
        awal = CLI.start
    if CLI.end is not None:
        akhir = CLI.end
    awal = max(1, min(frame_end, awal))
    akhir = max(1, min(frame_end, akhir))
    if akhir < awal:
        awal, akhir = akhir, awal
    return awal, akhir


def terapkan_override_render(scene) -> None:
    """Resolusi/samples dari CLI; default mengikuti job.env."""
    skala = CLI.scale if CLI.scale and CLI.scale > 0 else 1.0
    lebar = CLI.width if CLI.width else round(RES_X * skala)
    tinggi = CLI.height if CLI.height else round(RES_Y * skala)
    scene.render.resolution_x = max(16, int(lebar))
    scene.render.resolution_y = max(16, int(tinggi))
    if CLI.samples:
        scene.eevee.taa_render_samples = max(1, int(CLI.samples))


def simpan_blend() -> None:
    os.makedirs(BLEND_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_OUT)
    print(f"[OK] scene:   {BLEND_OUT}")


def render_frame(scene, frame: int, path: str) -> str:
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    scene.frame_set(frame)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f"[OK] frame {frame} → {path}")
    return path


def path_still_default(frame: int) -> str:
    return os.path.join(BLEND_DIR, "stills", f"f_{frame:04d}.png")


def _punya_fcurve(obj, data_path: str) -> bool:
    ad = getattr(obj, "animation_data", None)
    act = getattr(ad, "action", None) if ad else None
    if act is None:
        return False
    try:
        return any(fc.data_path == data_path for fc in act.fcurves)
    except (AttributeError, RuntimeError):
        return False


def _parent_kamera(obj) -> str | None:
    induk = getattr(obj, "parent", None)
    while induk is not None:
        if getattr(induk, "type", "") == "CAMERA":
            return induk.name
        induk = getattr(induk, "parent", None)
    return None


def _jumlah_keyframe() -> int:
    total = 0
    for act in bpy.data.actions:
        try:
            total += sum(len(fc.keyframe_points) for fc in act.fcurves)
        except (AttributeError, RuntimeError):
            continue
    return total


def _mereka(vis: list[bool], frames: list[int]) -> list[dict]:
    """Transisi visibilitas (true = terlihat) untuk preview motion strip."""
    if not vis:
        return []
    hasil = []
    sebelumnya = vis[0]
    for f, nilai in zip(frames, vis):
        if nilai != sebelumnya:
            hasil.append({"frame": f, "visible": bool(nilai)})
            sebelumnya = nilai
    return hasil


def tulis_dump(path: str, scene, durasi: float, frame_end: int) -> None:
    """Tulis introspeksi scene ke JSON supaya QA tidak perlu impor bpy.

    Hanya objek yang punya animasi visibilitas/scale dan anak kamera yang
    disampel per frame; objek statis cukup dihitung jumlahnya.
    """
    frames = list(range(1, frame_end + 1))
    kams = [o for o in bpy.data.objects if o.type == "CAMERA"]

    vis_objs = []
    scale_objs = []
    hud_objs = []
    for obj in bpy.data.objects:
        if obj.type == "CAMERA":
            continue
        induk_kam = _parent_kamera(obj)
        if induk_kam or bool(obj.get("qa_hud", False)):
            hud_objs.append(obj)
        if _punya_fcurve(obj, "hide_render") or induk_kam or obj.get("qa_hud", False):
            vis_objs.append(obj)
        if _punya_fcurve(obj, "scale") or obj.get("qa_flash", False):
            scale_objs.append(obj)

    data_kam = {
        cam.name: {"name": cam.name, "location": [], "ortho": [], "rotation": []}
        for cam in kams
    }
    data_vis = {obj.name: [] for obj in vis_objs}
    data_scale = {obj.name: [] for obj in scale_objs}

    for f in frames:
        scene.frame_set(f)
        for cam in kams:
            item = data_kam[cam.name]
            loc = cam.matrix_world.translation
            item["location"].append([round(loc.x, 6), round(loc.y, 6),
                                     round(loc.z, 6)])
            item["ortho"].append(round(float(cam.data.ortho_scale), 6))
            quat = cam.matrix_world.to_quaternion()
            item["rotation"].append([round(quat.w, 6), round(quat.x, 6),
                                     round(quat.y, 6), round(quat.z, 6)])
        for obj in vis_objs:
            data_vis[obj.name].append(not bool(obj.hide_render))
        for obj in scale_objs:
            s = obj.scale
            data_scale[obj.name].append([round(s.x, 6), round(s.y, 6),
                                         round(s.z, 6)])

    objek = []
    for obj in bpy.data.objects:
        induk_kam = _parent_kamera(obj)
        is_hud = bool(induk_kam or obj.get("qa_hud", False))
        if obj.name not in data_vis and not is_hud and obj.name not in data_scale:
            continue
        item = {
            "name": obj.name,
            "type": obj.type,
            "parent": obj.parent.name if obj.parent else None,
            "parent_camera": induk_kam,
            "hud": is_hud,
        }
        if obj.name in data_vis:
            item["visibility"] = data_vis[obj.name]
            item["visibility_events"] = _mereka(data_vis[obj.name], frames)
        if obj.name in data_scale:
            item["scale"] = data_scale[obj.name]
            item["scale_keyed"] = True
        objek.append(item)

    markers = []
    for m in scene.timeline_markers:
        markers.append({
            "name": m.name,
            "frame": int(m.frame),
            "camera": m.camera.name if m.camera else None,
        })

    registri = []
    mentah = scene.get("flash_peaks_json", "[]")
    try:
        registri = json.loads(mentah) if isinstance(mentah, str) else list(mentah)
    except (TypeError, ValueError):
        print(f"[!] flash_peaks_json tidak valid: {mentah!r}")

    dump = {
        "ok": True,
        "scene": os.path.basename(FILE.name),
        "production": os.path.basename(ROOT),
        "fps": FPS,
        "dur": round(durasi, 4),
        "frame_start": 1,
        "frame_end": frame_end,
        "counts": {
            "objects": len(bpy.data.objects),
            "meshes": len([o for o in bpy.data.objects if o.type == "MESH"]),
            "materials": len(bpy.data.materials),
            "cameras": len(kams),
            "lights": len([o for o in bpy.data.objects if o.type == "LIGHT"]),
            "keyframes": _jumlah_keyframe(),
            "animated_objects": len([o for o in bpy.data.objects
                                     if getattr(o, "animation_data", None)]),
        },
        "cameras": [data_kam[c.name] for c in kams],
        "objects": objek,
        "markers": markers,
        "flash_peaks_registered": registri,
    }

    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dump, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"[OK] dump:    {path}")


# ============================================================
# MAIN
# ============================================================
def main():
    reset_scene()
    scene = bpy.context.scene

    durasi, sumber = durasi_narasi()
    frame_end = max(1, round(durasi * FPS))
    os.makedirs(BLEND_DIR, exist_ok=True)

    if not os.path.exists(WORDS_JSON):
        raise SystemExit(
            f"ERROR: {WORDS_JSON} belum ada. Jalankan tahap 2 (TTS/align) "
            "sebelum membangun scene."
        )
    cues = Cues(
        words_path=WORDS_JSON,
        script_path=SCRIPT_JSON if os.path.exists(SCRIPT_JSON) else None,
    )

    # World krem
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*COL_BG, 1.0)
    bg.inputs[1].default_value = 0.55

    mats = {
        "graphite": make_material("graphite", COL_GRAPHITE, 0.38, 0.15),
        "graphite2": make_material("graphite2", COL_GRAPHITE2, 0.42, 0.10),
        "screen_dark": make_material("screen_dark", (0.012, 0.014, 0.020), 0.28),
        "white": make_material("white", COL_WHITE, 0.52),
        "paper": make_material("paper", (0.985, 0.978, 0.955), 0.72),
        "steel": make_material("steel", COL_STEEL, 0.22, 0.85),
        "printer": make_material("printer", COL_PRINTER, 0.46, 0.0),
        "printer_dark": make_material("printer_dark", COL_PRINTER_DARK, 0.46, 0.05),
        "floor": make_material("floor", COL_FLOOR, 0.86),
        "red": make_emissive("red", COL_RED, 1.15),
        "green": make_emissive("green", COL_GREEN, 1.15),
        "blue": make_emissive("blue", COL_BLUE, 1.15),
        "cyan": make_material("cyan", COL_CYAN, 0.36, 0.0),
        "magenta": make_material("magenta", COL_MAGENTA, 0.36, 0.0),
        "yellow": make_material("yellow", COL_YELLOW, 0.36, 0.0),
        "black": make_material("black", COL_BLACK, 0.40, 0.0),
    }

    build_studio(mats)
    _, mon_objs = build_monitor(mats)
    _, prn_objs, animated = build_printer(mats)

    # Cahaya
    target = bpy.data.objects.new("light_target", None)
    scene.collection.objects.link(target)
    target.location = (0, 0, 1.0)
    setup_lights(target)

    # Kamera
    cams = setup_cameras(cues, durasi)
    animate_cameras(cams, frame_end)

    # Marker kamera: potongan shot mengikuti timeline narasi.
    boundaries = [
        ("shot_hook", cues.sentence("S01"), "A"),
        ("shot_printer_reveal", cues.sentence("S03"), "B"),
        ("shot_eye_additive", cues.sentence("S05"), "C"),
        ("shot_printer_cutaway", cues.sentence("S09"), "D"),
        ("shot_printer_detail", cues.sentence("S13"), "E"),
        ("shot_screen_macro", cues.sentence("S17"), "F"),
        ("shot_wide", cues.sentence("S19"), "G"),
    ]
    for name, sec, key in boundaries:
        marker = scene.timeline_markers.new(name, frame=max(1, round(sec * FPS)))
        marker.camera = cams[key][0]

    scene.camera = cams["A"][0]

    # Visibilitas: hanya objek yang relevan yang dirender di tiap shot.
    animate_visibility(
        mon_objs,
        [
            (cues.sentence("S01"), cues.sentence("S03")),
            (cues.sentence("S05"), cues.sentence("S09")),
            (cues.sentence("S17"), durasi),
        ],
        frame_end,
        durasi,
    )
    animate_visibility(
        prn_objs,
        [
            (cues.sentence("S03"), cues.sentence("S05")),
            (cues.sentence("S09"), cues.sentence("S17")),
            (cues.sentence("S19"), durasi),
        ],
        frame_end,
        durasi,
    )

    # Animasi objek printer
    for name, obj, axis, start, end, period in animated:
        idx = {"x": 0, "y": 1, "z": 2}[axis]
        base = getattr(obj, "location")[idx]
        for frame in range(1, frame_end + 1, max(1, round(period * FPS))):
            obj.location[idx] = start
            obj.keyframe_insert("location", index=idx, frame=frame)
            obj.location[idx] = end
            obj.keyframe_insert("location", index=idx, frame=frame + round(period * FPS / 2))
        obj.location[idx] = base

    setup_render(frame_end)
    if "flash_peaks_json" not in scene:
        # Registri flash: objek yang scale-nya memuncak 1–2 frame harus
        # dicatat di sini supaya qa_scene.py bisa membedakan flash disengaja
        # dari scale yang tidak diinginkan.
        scene["flash_peaks_json"] = "[]"

    if CLI.dump:
        tulis_dump(CLI.dump, scene, durasi, frame_end)

    if MODE == "none":
        print(f"[OK] mode none: scene dibangun tanpa render "
              f"({frame_end} frame @ {FPS}fps, {durasi:.2f}s)")
        return

    if MODE == "blend":
        simpan_blend()
        print(f"[OK] durasi:  {durasi:.2f}s → {frame_end} frame @ {FPS}fps ({sumber})")
        return

    if MODE == "build":
        scene.frame_set(min(PREVIEW_FRAME, frame_end))
        scene.render.filepath = PREVIEW_PNG
        bpy.ops.render.render(write_still=True)
        print(f"[OK] preview: {PREVIEW_PNG}")
        simpan_blend()
        print(f"[OK] durasi:  {durasi:.2f}s → {frame_end} frame @ {FPS}fps ({sumber})")
        return

    # Mode render terarah: still / list / anim.
    terapkan_override_render(scene)
    if CLI.save_blend:
        simpan_blend()

    if MODE == "still":
        if CLI.frame is not None:
            frame = max(1, min(frame_end, int(CLI.frame)))
        elif CLI.time is not None:
            frame = frame_dari_waktu(CLI.time, frame_end)
        else:
            frame = min(PREVIEW_FRAME, frame_end)
        path = CLI.out or path_still_default(frame)
        render_frame(scene, frame, path)
        print(f"[OK] durasi:  {durasi:.2f}s → {frame_end} frame @ {FPS}fps ({sumber})")
        return

    if MODE == "list":
        if not CLI.frames:
            raise SystemExit("ERROR: mode list butuh --frames 1,20,40.")
        frames = daftar_frame(CLI.frames, frame_end)
        out_dir = CLI.out_dir or os.path.join(BLEND_DIR, "stills")
        os.makedirs(out_dir, exist_ok=True)
        for frame in frames:
            render_frame(scene, frame,
                         os.path.join(out_dir, f"f_{frame:04d}.png"))
        print(f"[OK] {len(frames)} frame → {out_dir}")
        print(f"[OK] durasi:  {durasi:.2f}s → {frame_end} frame @ {FPS}fps ({sumber})")
        return

    if MODE == "anim":
        awal, akhir = rentang_anim(frame_end)
        out_dir = CLI.out_dir or os.path.join(ROOT, "03-plate")
        os.makedirs(out_dir, exist_ok=True)
        scene.frame_start = awal
        scene.frame_end = akhir
        # Blender menambahkan nomor frame 4 digit setelah prefiks ini.
        scene.render.filepath = os.path.join(out_dir, "f_")
        print(f"[OK] anim: frame {awal}–{akhir} → {out_dir}/f_####.png")
        bpy.ops.render.render(animation=True)
        print(f"[OK] durasi:  {durasi:.2f}s → {frame_end} frame @ {FPS}fps ({sumber})")
        return

    raise SystemExit(f"ERROR: mode {MODE!r} tidak dikenal.")


if __name__ == "__main__":
    main()
