"""
Scene Blender produksi RGB:
"Kenapa layar monitor pakai RGB sedangkan printer pakai CMY?"

Gaya: isometrik, orthographic, latar krem, cutaway printer.
Bahasa visual: objek 3D solid + overlay tipografi di HyperFrames.

File ini hanya berisi konten film: objek, warna, teks, kamera, dan timing
cue. Primitif/material/kamera/visibilitas/render/dump ada di
`scripts/scene_kit.py`; angka produksi (FPS, durasi, SPP) dibaca dari
`job.env` lewat `scripts/jobcfg.py`. Environment lama tetap didukung:
`PLATE_WIDTH`, `PLATE_HEIGHT`, `PLATE_SAMPLES`, `PLATE_FPS`, `PREVIEW_FRAME`.

Cara pakai (dari folder mana pun):

    # default: bangun scene, simpan .blend, render preview.png
    blender -b --python production/<slug>/02-blender/scene.py

    # mode eksplisit (argumen setelah `--` milik script, bukan blender)
    blender -b --python .../scene.py -- none
    blender -b --python .../scene.py -- blend
    blender -b --python .../scene.py -- still --time 12.5
    blender -b --python .../scene.py -- list --frames 1,20,40
    blender -b --python .../scene.py -- anim --range 1-300 --out-dir /tmp/plate
    blender -b --python .../scene.py -- none --dump /tmp/scene.json

Mode (`build/blend/none/still/list/anim`), `--dump`, dan override render
ditangani `scene_kit.jalankan`; lihat docstring modul itu.

Output (relatif ke folder produksi):
    02-blender/preview.png       (preview mode build)
    02-blender/scene.blend       (untuk render animasi penuh)
    02-blender/stills/f_XXXX.png (mode still/list tanpa --out/--out-dir)
    03-plate/f_XXXX.png          (mode anim tanpa --out-dir)
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

FILE = Path(__file__).resolve()
for _induk in [FILE.parent, *FILE.parent.parents]:
    if (_induk / "scripts" / "scene_kit.py").is_file():
        sys.path.insert(0, str(_induk / "scripts"))
        break
else:
    raise SystemExit("ERROR: scripts/scene_kit.py tidak ditemukan.")

from scene_kit import jalankan  # noqa: E402

# ============================================================
# KONFIGURASI KONTEN
# ============================================================
# Posisi dua produk di atas meja studio.
# Dipisah cukup jauh supaya kamera close-up tidak saling menutup.
MONITOR_POS = (-1.15, 1.15, 0.0)
PRINTER_POS = (1.55, -1.55, 0.0)

# Warna (kode konsisten)
COL_BG          = (0.925, 0.905, 0.855)
COL_FLOOR       = (0.885, 0.865, 0.820)
COL_GRAPHITE    = (0.105, 0.110, 0.125)
COL_GRAPHITE2   = (0.155, 0.162, 0.180)
COL_CREAM       = (0.905, 0.890, 0.845)
COL_PRINTER     = (0.735, 0.690, 0.600)
COL_PRINTER_DARK = (0.145, 0.150, 0.160)
COL_WHITE       = (0.970, 0.965, 0.945)
COL_STEEL       = (0.630, 0.645, 0.665)
COL_RED         = (0.878, 0.180, 0.145)
COL_GREEN       = (0.055, 0.560, 0.290)
COL_BLUE        = (0.075, 0.245, 0.850)
COL_CYAN        = (0.000, 0.690, 0.820)
COL_MAGENTA     = (0.880, 0.000, 0.420)
COL_YELLOW      = (1.000, 0.790, 0.000)
COL_BLACK       = (0.060, 0.060, 0.065)


# ============================================================
# BAGIAN 1 — MONITOR
# ============================================================
def build_monitor(kit, mats):
    """Monitor datar dengan layar strip RGB. Dibangun lokal di origin."""
    root = kit.empty("monitor_root", MONITOR_POS)
    objs = []

    # Badan belakang + bezel
    body = kit.cube((2.90, 0.18, 1.72), (0, 0.02, 1.55),
                    mats["graphite"], bevel=0.055)
    objs.append(body)

    # Panel belakang sedikit lebih tebal di tengah
    back = kit.cube((2.30, 0.10, 1.30), (0, 0.14, 1.55),
                    mats["graphite2"], bevel=0.045)
    objs.append(back)

    # Leher stand
    neck = kit.cylinder(0.14, 0.62, (0, 0.10, 0.78),
                        vertices=32, material=mats["graphite2"])
    objs.append(neck)

    # Engsel
    hinge = kit.cylinder(0.20, 0.42, (0, 0.10, 1.03),
                         vertices=32, material=mats["steel"],
                         rot=(0, math.radians(90), 0))
    objs.append(hinge)

    # Alas
    base = kit.cube((1.05, 0.62, 0.07), (0, 0.10, 0.035),
                    mats["graphite2"], bevel=0.025)
    objs.append(base)

    # Layar gelap
    screen = kit.cube((2.56, 0.018, 1.40), (0, -0.086, 1.55),
                      mats["screen_dark"], bevel=0.0)
    objs.append(screen)

    # Strip RGB: 24 bar vertikal. Dibuat sebagai geometri supaya
    # terlihat sebagai subpiksel saat kamera makro.
    bar_count = 24
    bar_w = 2.52 / bar_count
    for i in range(bar_count):
        color_key = ("red", "green", "blue")[i % 3]
        x = -1.26 + bar_w * (i + 0.5)
        bar = kit.cube((bar_w * 0.92, 0.006, 1.32),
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
        frame = kit.cube((sx, 0.02, sz), (x, -0.093, z),
                         mats["graphite2"], bevel=0.0)
        objs.append(frame)

    # LED power kecil
    led = kit.sphere(0.022, (1.22, -0.095, 0.86), mats["green"])
    objs.append(led)

    # Logo / strip bawah bezel
    logo = kit.cube((0.34, 0.012, 0.035), (0, -0.096, 0.83),
                    mats["steel"], bevel=0.0)
    objs.append(logo)

    kit.parent_all(objs, root)
    return root, objs


# ============================================================
# BAGIAN 2 — PRINTER (CUTAWAY / OPEN TOP)
# ============================================================
def build_printer(kit, mats):
    """Printer inkjet open-top: empat kartrid CMYK terlihat jelas."""
    root = kit.empty("printer_root", PRINTER_POS)
    objs = []
    animated = []

    # Badan luar
    body = kit.cube((2.62, 1.92, 0.86), (0, 0, 0.43),
                    mats["printer"], bevel=0.045)
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    bpy.ops.object.modifier_apply(modifier="bevel")
    objs.append(body)

    # Rongga dalam: boolean difference, membuka bagian atas.
    cutter = kit.cube((2.26, 1.56, 1.10), (0, 0, 0.55))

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
    floor = kit.cube((2.22, 1.52, 0.04), (0, 0, 0.06),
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
        tank = kit.cube((0.44, 0.86, 0.76), (x, 0.06, 0.44),
                        mats[key], bevel=0.025)
        objs.append(tank)

        # Konektor kecil di atas kartrid
        connector = kit.cylinder(0.055, 0.08, (x, 0.06, 0.86),
                                 vertices=20, material=mats["printer_dark"])
        objs.append(connector)

        # Label putih di depan kartrid
        label = kit.cube((0.28, 0.012, 0.20), (x, -0.38, 0.52),
                         mats["white"], bevel=0.006)
        objs.append(label)

    # Panel kontrol di depan (tidak menutupi kartrid)
    panel = kit.cube((0.82, 0.035, 0.22), (0.62, -0.975, 0.60),
                     mats["printer_dark"], bevel=0.015)
    objs.append(panel)

    for i, key in enumerate(("green", "yellow", "red")):
        btn = kit.cylinder(0.040, 0.025,
                           (0.42 + i * 0.18, -0.998, 0.63),
                           vertices=20, material=mats[key],
                           rot=(math.radians(90), 0, 0))
        objs.append(btn)

    # Strip merek di depan
    brand = kit.cube((0.46, 0.012, 0.055), (-0.72, -0.972, 0.72),
                     mats["printer_dark"], bevel=0.006)
    objs.append(brand)

    # Slot keluaran kertas
    slot = kit.cube((2.02, 0.06, 0.07), (0, -0.965, 0.30),
                    mats["black"], bevel=0.01)
    objs.append(slot)

    # Kertas keluar + pola cetak
    paper = kit.cube((1.40, 0.80, 0.015), (0, -1.15, 0.22),
                     mats["paper"], bevel=0.0,
                     rot=(math.radians(7), 0, 0))
    objs.append(paper)

    # Bar warna di atas kertas (C M Y K)
    for i, key in enumerate(("cyan", "magenta", "yellow", "black")):
        chip = kit.cube((0.22, 0.09, 0.008),
                        (-0.40 + i * 0.27, -1.02, 0.255),
                        mats[key], bevel=0.0,
                        rot=(math.radians(7), 0, 0))
        chip.parent = paper
        chip.location = (-0.40 + i * 0.27, 0.13, 0.040)

    kit.parent_all(objs, root)
    return root, objs, animated


# ============================================================
# BAGIAN 3 — STUDIO
# ============================================================
def build_studio(kit, mats):
    return kit.plane(40, (0, 0, 0), mats["floor"])


# ============================================================
# BAGIAN 4 — KAMERA & CAHAYA
# ============================================================
def setup_cameras(kit, cues, durasi):
    m = MONITOR_POS
    p = PRINTER_POS

    # A — hook monitor close (dari kiri, supaya printer tidak menutupi)
    cam_a, _ = kit.kamera(
        "cam_monitor_hook",
        (m[0] - 3.05, m[1] - 4.55, 2.85),
        (m[0], m[1], 1.50), 5.15,
    )
    # B — printer reveal
    cam_b, _ = kit.kamera(
        "cam_printer_reveal",
        (p[0] + 1.55, p[1] - 4.55, 3.55),
        (p[0], p[1], 0.55), 5.35,
    )
    # C — monitor macro (mata / aditif)
    cam_c, _ = kit.kamera(
        "cam_monitor_macro",
        (m[0] + 1.45, m[1] - 4.35, 2.05),
        (m[0], m[1], 1.55), 2.85,
    )
    # D — printer cutaway
    cam_d, _ = kit.kamera(
        "cam_printer_cutaway",
        (p[0] + 1.25, p[1] - 3.75, 3.45),
        (p[0], p[1], 0.65), 5.00,
    )
    # E — printer detail (kartrid)
    cam_e, _ = kit.kamera(
        "cam_printer_detail",
        (p[0] + 0.75, p[1] - 3.25, 3.05),
        (p[0] + 0.35, p[1], 0.72), 3.35,
    )
    # F — layar makro (subpiksel)
    cam_f, _ = kit.kamera(
        "cam_screen_macro",
        (m[0] + 0.02, m[1] - 4.10, 1.55),
        (m[0], m[1], 1.55), 1.25,
    )
    # G — wide kedua produk
    cam_g, _ = kit.kamera(
        "cam_wide",
        (3.20, -9.00, 4.60),
        (0.20, -0.20, 0.78), 9.70,
    )

    # Frame numbers are resolved after duration is known
    # (dipakai animate_cameras setelah frame_end diketahui).
    return {
        "A": (cam_a, cues.sentence("S01"), cues.sentence("S03")),
        "B": (cam_b, cues.sentence("S03"), cues.sentence("S05")),
        "C": (cam_c, cues.sentence("S05"), cues.sentence("S09")),
        "D": (cam_d, cues.sentence("S09"), cues.sentence("S13")),
        "E": (cam_e, cues.sentence("S13"), cues.sentence("S17")),
        "F": (cam_f, cues.sentence("S17"), cues.sentence("S19")),
        "G": (cam_g, cues.sentence("S19"), durasi),
    }


def animate_cameras(kit, cams, frame_end):
    """Tiap kamera bergerak pelan selama segmennya aktif."""
    specs = {
        "A": (5.15, 4.85),
        "B": (5.35, 5.05),
        "C": (2.85, 2.55),
        "D": (5.00, 4.60),
        "E": (3.35, 3.05),
        "F": (1.25, 1.15),
        "G": (9.70, 10.10),
    }

    for key, (cam, start_s, end_s) in cams.items():
        f0 = max(1, round(start_s * kit.fps))
        # Batas akhir shot mengikuti durasi nyata (jobcfg), bukan 60 dtk.
        f1 = min(frame_end, round(end_s * kit.fps))
        if f1 <= f0:
            f1 = f0 + 1

        awal, akhir = specs[key]
        cam.data.ortho_scale = awal
        cam.data.keyframe_insert("ortho_scale", frame=f0)
        cam.data.ortho_scale = akhir
        cam.data.keyframe_insert("ortho_scale", frame=f1)

        # Hook: mulai dari makro subpiksel, lalu zoom-out ke monitor penuh.
        if key == "A":
            cam.data.ortho_scale = 1.20
            cam.data.keyframe_insert("ortho_scale", frame=f0)
            cam.data.ortho_scale = 5.15
            cam.data.keyframe_insert("ortho_scale",
                                     frame=f0 + round(2.0 * kit.fps))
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


def setup_lights(kit, target):
    lights = [
        ((4.5, -5.5, 7.0), 360, 5.5, (1.00, 0.98, 0.94)),
        ((-5.0, -2.0, 5.0), 150, 6.0, (0.82, 0.90, 1.00)),
        ((-1.5, 5.5, 6.0), 210, 5.0, (1.00, 0.94, 0.86)),
        ((0.0, 0.0, 7.5), 100, 4.0, (1.00, 1.00, 1.00)),
    ]
    for loc, energy, size, color in lights:
        kit.lampu(loc, energy, size, color, target)


# ============================================================
# KONTEN — objek, kamera, cue
# ============================================================
def bangun(kit, ktx):
    scene = ktx.scene
    durasi = ktx.durasi
    frame_end = ktx.frame_end
    cues = ktx.cues

    # World krem
    kit.dunia(COL_BG, 0.55)

    mats = {
        "graphite": kit.material("graphite", COL_GRAPHITE, 0.38, 0.15),
        "graphite2": kit.material("graphite2", COL_GRAPHITE2, 0.42, 0.10),
        "screen_dark": kit.material("screen_dark",
                                    (0.012, 0.014, 0.020), 0.28),
        "white": kit.material("white", COL_WHITE, 0.52),
        "paper": kit.material("paper", (0.985, 0.978, 0.955), 0.72),
        "steel": kit.material("steel", COL_STEEL, 0.22, 0.85),
        "printer": kit.material("printer", COL_PRINTER, 0.46, 0.0),
        "printer_dark": kit.material("printer_dark", COL_PRINTER_DARK,
                                     0.46, 0.05),
        "floor": kit.material("floor", COL_FLOOR, 0.86),
        "red": kit.emission("red", COL_RED, 1.15),
        "green": kit.emission("green", COL_GREEN, 1.15),
        "blue": kit.emission("blue", COL_BLUE, 1.15),
        "cyan": kit.material("cyan", COL_CYAN, 0.36, 0.0),
        "magenta": kit.material("magenta", COL_MAGENTA, 0.36, 0.0),
        "yellow": kit.material("yellow", COL_YELLOW, 0.36, 0.0),
        "black": kit.material("black", COL_BLACK, 0.40, 0.0),
    }

    build_studio(kit, mats)
    _, mon_objs = build_monitor(kit, mats)
    _, prn_objs, animated = build_printer(kit, mats)

    # Cahaya
    target = kit.empty("light_target", (0, 0, 1.0))
    setup_lights(kit, target)

    # Kamera
    cams = setup_cameras(kit, cues, durasi)
    animate_cameras(kit, cams, frame_end)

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
        kit.marker(name, sec, cams[key][0])

    scene.camera = cams["A"][0]

    # Visibilitas: hanya objek yang relevan yang dirender di tiap shot.
    kit.visibilitas(
        mon_objs,
        [
            (cues.sentence("S01"), cues.sentence("S03")),
            (cues.sentence("S05"), cues.sentence("S09")),
            (cues.sentence("S17"), durasi),
        ],
        frame_end,
        durasi,
    )
    kit.visibilitas(
        prn_objs,
        [
            (cues.sentence("S03"), cues.sentence("S05")),
            (cues.sentence("S09"), cues.sentence("S17")),
            (cues.sentence("S19"), durasi),
        ],
        frame_end,
        durasi,
    )

    # Animasi objek printer (kosong di film ini; helper tetap tersedia).
    for name, obj, axis, start, end, period in animated:
        kit.geser_berulang(obj, axis, start, end, period, frame_end)

    # EEVEE + resolusi/FPS dari job.env, plus glare compositor.
    kit.setup_render(frame_end)


if __name__ == "__main__":
    jalankan(bangun, __file__, butuh_cues=True)
