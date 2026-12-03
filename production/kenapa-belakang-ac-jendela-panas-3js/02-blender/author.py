#!/usr/bin/env python3
"""
Authoring — "Kenapa belakang AC jendela panas?" (Three.js plate).

Blender's job here is geometry only: shapes, materials, stable object names,
pivots → one GLB + `02-three/parts.json`. There is no camera, no light, no
keyframe, and no render; the Three.js runtime (`02-three/`) frames, animates,
lights, and renders every plate frame.

This file is a port of the old Blender scene
(`production/kenapa-belakang-ac-jendela-panas/02-blender/scene.py`) with
everything that belonged to the renderer removed. The physical layout is kept
1:1 in metres so `rig()` framing in the shots carries over unchanged: wall
stubs either side of a 1.20 m window opening, sill at 0.94 m, head at 1.86 m,
the 1.18 m unit in the opening, and the cutaway bench laid left→right at
Z = 1.30.

Coordinate contract (scripts/author_kit.py): Blender Z-up, exported as glTF
Y-up, `(x, y, z)_blender → (x, z, −y)_gltf`, so the indoor face (−Y here) is
+Z in the GLB. Units are metres, never scaled at runtime.

What is authored, and where it comes from:

- ``Unit_Body`` / ``Unit_Fan`` / ``Unit_Cage`` / ``Unit_Inner`` — the Poly
  Pizza window AC (CC BY 3.0, J-Toastie), one node with four materials in the
  GLB. It is split by material and each part is renamed; the shell keeps the
  imported geometry untouched (a later shot may ghost ``Unit_Body``).
- ``Vent_Frame`` / ``Vent_Slat`` — the indoor vent (the model's indoor face is
  blank), built from the old scene's bars, recess, slats, and control panel.
- ``Evaporator_Coil`` / ``Condenser_Coil`` / ``Compressor`` /
  ``Expansion_Valve`` / ``Pipe_*`` / ``Flow_*`` — the cutaway mechanism.
- ``Wall_*`` / ``Trim`` / ``Tray`` / ``Pedestal`` / ``Room_Floor`` — the set.
- ``Heat_0..4`` / ``Cold_0..2`` — illustration squiggles, converted to mesh so
  they survive the GLB export (a curve becomes an unnamed orphan node).

Roles: ``Unit_Body`` is ``ghost`` (the shell a cutaway may see through);
everything else is ``static``. Nothing is ``morph``: no shape key is authored,
so a ``morph`` role would be a lie that `check_parts.py` rejects.

Run (from the repo root):

    blender -b --python production/<slug>/02-blender/author.py
    blender -b --python .../author.py -- none      # validate, write nothing
    blender -b --python .../author.py -- --preview # + preview.png (debug)
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

FILE = Path(__file__).resolve()
for _parent in [FILE.parent, *FILE.parent.parents]:
    if (_parent / "scripts" / "author_kit.py").is_file():
        sys.path.insert(0, str(_parent / "scripts"))
        break
else:
    raise SystemExit("ERROR: scripts/author_kit.py not found.")

from author_kit import run  # noqa: E402


# ------------------------------------------------------------
# Layout (world units; 1 unit = 1 m) — unchanged from the old scene
# ------------------------------------------------------------
WALL_T = 0.075           # half thickness of the wall stubs
STUB_X = 0.30            # width of each wall stub beside the opening
OPEN_X = 0.60            # window half width
SILL_Z = 0.94            # window sill
HEAD_Z = 1.86            # window head
WALL_TOP = 3.30          # tall enough that its top edge never enters frame
WALL_BOTTOM = -7.0       # extends below frame: no world band at the frame base

UNIT_Z = SILL_Z + 0.02   # unit base
UNIT_SIZE = 1.18         # longest side of the imported model

Z = 1.30                 # centre line of the cutaway parts
TRAY_H = 0.34

# Imported-model material → (object name, palette entry).
SPLIT = {
    "Body": ("Unit_Body", "body"),
    "Blade": ("Unit_Fan", "dark"),
    "Cage": ("Unit_Cage", "cage"),
    "Inside": ("Unit_Inner", "dark"),
}


# ------------------------------------------------------------
# Small helpers
# ------------------------------------------------------------
def bounds(obj):
    """World-space (min, max) of a mesh object's bound box."""
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return (
        [min(p[i] for p in points) for i in range(3)],
        [max(p[i] for p in points) for i in range(3)],
    )


def name_part(obj, name):
    """Give a mesh one stable object name and the same mesh-data name."""
    obj.name = name
    obj.data.name = name
    return obj


def set_material(obj, material):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    return obj


def vert_curve(kit, name, points, radius, material):
    """Polyline with a round bevel, converted to a mesh.

    The GLB has no curve node type: an unconverted curve exports as an
    unnamed node that parts.json cannot address, so it is converted here.
    """
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.resolution_u = 16
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, (x, y, z) in zip(spline.points, points):
        point.co = (x, y, z, 1.0)
    obj = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(material)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.object
    return name_part(obj, name)


def spline(points, samples=10):
    """Catmull-Rom through the control points: smooth copper tubing.

    Straight segments joined by short arcs read as a faceted kink at frame
    size; a sampled Catmull-Rom curve has a continuous tangent, which is what
    a pipe looks like.
    """
    pts = [Vector(p) for p in points]
    if len(pts) < 3:
        return [tuple(p) for p in pts]
    ext = [pts[0] - (pts[1] - pts[0])] + pts + [pts[-1] + (pts[-1] - pts[-2])]
    out = []
    for i in range(len(ext) - 3):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        steps = samples if i < len(ext) - 4 else samples + 1
        for s in range(steps):
            t = s / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k])
                       + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in range(3)
            ))
    return out


def squiggle(kit, name, origin, material, height=0.16, amp=0.012,
             turns=1.5, radius=0.006):
    """A thin vertical wave: reads as rising heat / drifting cold air."""
    x, y, z = origin
    steps = 14
    points = []
    for i in range(steps + 1):
        t = i / steps
        points.append((
            x + amp * math.sin(2 * math.pi * turns * t),
            y + amp * 0.5 * math.cos(2 * math.pi * turns * t),
            z + height * t,
        ))
    return vert_curve(kit, name, points, radius, material)


def cone(kit, name, location, rotation, material, length=0.09, radius=0.030):
    """Arrowhead cone (the kit has no cone primitive)."""
    bpy.ops.mesh.primitive_cone_add(
        radius1=radius, radius2=0.0, depth=length,
        location=location, rotation=rotation, vertices=24)
    obj = bpy.context.object
    obj.data.materials.append(material)
    return name_part(obj, name)


def flow_arrow(kit, name, point, direction, material, length=0.058,
               radius=0.020):
    """An arrowhead lying on the pipe, pointing along `direction`.

    Position and direction are explicit world values: deriving them from a
    fraction of the run put the cone on a bend.
    """
    vec = Vector(direction).normalized()
    rot = vec.to_track_quat("Z", "Y").to_euler()
    return cone(kit, name, tuple(point), tuple(rot), material, length, radius)


def fin_stack(kit, out, x0, width, count, material, y=0.0, height=0.16,
              thick=0.008, depth=0.15):
    """A vertical fin stack centred on the cutaway line Z."""
    for i in range(count):
        x = x0 + i * (width / max(1, count - 1))
        out.append(kit.cube((thick, depth, height), (x, y, Z), material))


def tray_parts(kit, size, location, material_bottom, material_side):
    """Open box ("baki") for the cutaway: floor + back + two sides.

    A boolean is not used on the imported shell: its normals are mixed, so a
    DIFFERENCE reads as an intersection. A primitive tray is deterministic.
    """
    sx, sy, sz = size
    cx, cy, cz = location
    return [
        kit.cube((sx, sy, 0.02), (cx, cy, cz), material_bottom),
        kit.cube((sx, 0.02, sz), (cx, cy + sy / 2, cz + sz / 2),
                 material_side),
        kit.cube((0.02, sy, sz), (cx - sx / 2, cy, cz + sz / 2),
                 material_side),
        kit.cube((0.02, sy, sz), (cx + sx / 2, cy, cz + sz / 2),
                 material_side),
    ]


# ------------------------------------------------------------
# The imported unit: split one node into four named meshes
# ------------------------------------------------------------
def import_unit(kit, palette):
    """Import the window AC, bake its transform, split it by material."""
    ref = kit.model("ac_jendela", location=(0.0, 0.0, UNIT_Z),
                    size=UNIT_SIZE,
                    rotation=(0.0, 0.0, math.radians(90)),
                    name="__UnitSource")
    meshes = [o for o in kit.model_objects(ref) if o.type == "MESH"]
    if len(meshes) != 1:
        raise SystemExit(
            f"ERROR: expected one mesh node in ac_jendela, got {len(meshes)}; "
            "the split-by-material code assumes a single node."
        )

    obj = meshes[0]
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    # Bake the model's placement into the vertices so the four split parts
    # live in world space with identity transforms; parts.json then reads the
    # same numbers Blender shows.
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="MATERIAL")
    bpy.ops.object.mode_set(mode="OBJECT")

    parts = {}
    for part in [o for o in bpy.data.objects if o.type == "MESH"]:
        if not part.data.materials:
            raise SystemExit(
                f"ERROR: split part {part.name!r} has no material")
        source = part.data.materials[0].name
        if source not in SPLIT:
            raise SystemExit(
                f"ERROR: unexpected model material {source!r} on "
                f"{part.name!r}; expected one of {', '.join(SPLIT)}."
            )
        part_name, palette_key = SPLIT[source]
        set_material(part, palette[palette_key])
        parts[part_name] = name_part(part, part_name)

    bpy.data.objects.remove(ref.root, do_unlink=True)
    # Drop only the model's own materials; the palette materials exist but are
    # not assigned to anything yet, so a blanket `users == 0` sweep would
    # delete them too.
    for mat in list(bpy.data.materials):
        if mat.name in SPLIT and mat.users == 0:
            bpy.data.materials.remove(mat)

    missing = sorted(set(name for name, _ in SPLIT.values()) - set(parts))
    if missing:
        raise SystemExit(f"ERROR: split missed {', '.join(missing)}")
    print(f"[OK] unit split: {', '.join(sorted(parts))}")
    return parts


# ------------------------------------------------------------
# Build
# ------------------------------------------------------------
def build(kit, ctx):
    # --- palette ---------------------------------------------------------
    # The old scene painted the wall emissive so every Blender camera read the
    # same flat silver as the world. That trick belonged to EEVEE; the Three.js
    # stage lights the set, so the wall is a plain light-grey material here.
    m_wall = kit.material("wall", (0.855, 0.865, 0.885), 0.78)
    m_trim = kit.material("trim", (0.640, 0.655, 0.680), 0.70)
    m_body = kit.material("body", (0.520, 0.545, 0.590), 0.32, metallic=0.55)
    m_cage = kit.material("cage", (0.245, 0.262, 0.290), 0.26, metallic=0.80)
    m_dark = kit.material("dark", (0.040, 0.045, 0.055), 0.44, metallic=0.30)
    m_steel = kit.material("steel", (0.500, 0.520, 0.550), 0.24, metallic=0.88)
    m_copper = kit.material("copper", (0.620, 0.270, 0.095), 0.24,
                            metallic=0.92)
    m_fin_cold = kit.material("fin_cold", (0.330, 0.470, 0.640), 0.34,
                              metallic=0.60)
    m_fin_hot = kit.material("fin_hot", (0.640, 0.400, 0.245), 0.34,
                             metallic=0.60)
    m_vent = kit.material("vent", (0.615, 0.605, 0.585), 0.46, metallic=0.25)
    m_pedestal = kit.material("pedestal", (0.470, 0.455, 0.432), 0.62)
    m_tray = kit.material("tray", (0.520, 0.515, 0.505), 0.50, metallic=0.35)
    m_furn = kit.material("furniture", (0.400, 0.400, 0.400), 0.70)

    m_blue = kit.emission("blue", (0.10, 0.36, 0.95), 1.8)
    m_orange = kit.emission("orange", (0.97, 0.28, 0.05), 1.8)
    m_heat = kit.emission("heat", (0.97, 0.44, 0.10), 0.75)
    m_cold = kit.emission("cold", (0.22, 0.52, 1.00), 0.75)
    # Obsidian ink reads on both the blue and the orange tube and stays visible
    # against the silver bench; same-colour arrowheads disappeared on the pipe.
    m_flow = kit.material("flow", (0.090, 0.100, 0.120), 0.42, metallic=0.20)

    palette = {
        "body": m_body, "cage": m_cage, "dark": m_dark, "steel": m_steel,
        "copper": m_copper, "fin_cold": m_fin_cold, "fin_hot": m_fin_hot,
        "vent": m_vent, "pedestal": m_pedestal, "tray": m_tray,
        "furniture": m_furn,
    }
    # Preview only: the plate background belongs to the Three.js stage.
    kit.world((0.85, 0.87, 0.90), 1.0)

    # --- the AC unit (open-source model, split by material) --------------
    unit = import_unit(kit, palette)
    unit_lo, unit_hi = bounds(unit["Unit_Body"])
    unit_top = unit_hi[2]
    unit_min_y = unit_lo[1]
    unit_w = unit_hi[0] - unit_lo[0]
    unit_d = unit_hi[1] - unit_lo[1]
    print(f"[INFO] unit bbox x={unit_lo[0]:.3f}..{unit_hi[0]:.3f} "
          f"y={unit_lo[1]:.3f}..{unit_hi[1]:.3f} "
          f"z={unit_lo[2]:.3f}..{unit_hi[2]:.3f}")

    # --- indoor vent (the model's indoor face is blank) ------------------
    vent_x = 0.49
    vent_z0 = UNIT_Z + 0.06
    vent_z1 = unit_top - 0.045
    vent_y = unit_min_y - 0.005
    vent_frame = [
        kit.cube((vent_x * 2, 0.022, 0.036), (0, vent_y, vent_z1), m_vent),
        kit.cube((vent_x * 2, 0.022, 0.036), (0, vent_y, vent_z0), m_vent),
        kit.cube((0.036, 0.022, vent_z1 - vent_z0),
                 (-vent_x, vent_y, (vent_z0 + vent_z1) / 2), m_vent),
        kit.cube((0.036, 0.022, vent_z1 - vent_z0),
                 (vent_x, vent_y, (vent_z0 + vent_z1) / 2), m_vent),
        # recess behind the slats + the small control panel on the right
        kit.cube((vent_x * 1.92, 0.012, vent_z1 - vent_z0 - 0.09),
                 (0, vent_y + 0.014, (vent_z0 + vent_z1) / 2), m_dark),
        kit.cube((0.26, 0.018, 0.075),
                 (0.30, vent_y + 0.002, vent_z1 - 0.05), m_dark),
    ]
    vent_slats = []
    for i in range(7):
        z = vent_z0 + 0.07 + i * (vent_z1 - vent_z0 - 0.14) / 6
        vent_slats.append(kit.cube((vent_x * 1.88, 0.012, 0.024),
                                   (0, vent_y - 0.007, z), m_vent))
    name_part(kit.join(vent_frame, "Vent_Frame"), "Vent_Frame")
    name_part(kit.join(vent_slats, "Vent_Slat"), "Vent_Slat")

    # --- window-frame section (diagram, not a full wall) -----------------
    full_h = WALL_TOP - WALL_BOTTOM
    full_mid = (WALL_TOP + WALL_BOTTOM) / 2
    name_part(kit.cube((STUB_X, WALL_T * 2, full_h),
                       (-(OPEN_X + STUB_X / 2), 0.0, full_mid), m_wall),
              "Wall_Left")
    name_part(kit.cube((STUB_X, WALL_T * 2, full_h),
                       (OPEN_X + STUB_X / 2, 0.0, full_mid), m_wall),
              "Wall_Right")
    name_part(kit.cube((OPEN_X * 2, WALL_T * 2, WALL_TOP - HEAD_Z),
                       (0.0, 0.0, (HEAD_Z + WALL_TOP) / 2), m_wall),
              "Wall_Head")
    name_part(kit.cube((OPEN_X * 2, WALL_T * 2, SILL_Z - WALL_BOTTOM),
                       (0.0, 0.0, (WALL_BOTTOM + SILL_Z) / 2), m_wall),
              "Wall_Sill")

    trim = []
    for sign in (-1, 1):
        y = sign * (WALL_T + 0.012)
        trim.append(kit.cube((OPEN_X * 2 + 0.09, 0.024, 0.045),
                             (0.0, y, HEAD_Z + 0.014), m_trim))
        trim.append(kit.cube((OPEN_X * 2 + 0.09, 0.024, 0.045),
                             (0.0, y, SILL_Z - 0.014), m_trim))
        trim.append(kit.cube((0.045, 0.024, HEAD_Z - SILL_Z),
                             (-OPEN_X - 0.014, y, (SILL_Z + HEAD_Z) / 2),
                             m_trim))
        trim.append(kit.cube((0.045, 0.024, HEAD_Z - SILL_Z),
                             (OPEN_X + 0.014, y, (SILL_Z + HEAD_Z) / 2),
                             m_trim))
    name_part(kit.join(trim, "Trim"), "Trim")

    # --- cutaway bench ---------------------------------------------------
    # Footprint and rim height are the old scene's. The tray floor centre is
    # lowered 10 mm: at UNIT_Z + 0.010 the slab spanned 0.960–0.980, i.e. its
    # underside and the unit's base were coplanar over the whole footprint,
    # which z-fights where a ghosted `Unit_Body` meets the bench. Spanning
    # 0.950–0.970 instead makes the slab overlap both the pedestal top (0.955)
    # and the unit base, so no two faces in the set are coplanar.
    name_part(kit.join(
        tray_parts(kit, (unit_w, unit_d, TRAY_H), (0.0, 0.0, UNIT_Z),
                   m_tray, m_tray), "Tray"), "Tray")
    name_part(kit.cube((1.30, 0.66, 0.05), (0.0, 0.0, UNIT_Z - 0.03),
                       m_pedestal), "Pedestal")

    # --- internals, laid left → right across the open bowl --------------
    # dark plates behind the coils so the fins read against them
    evap_back = kit.cube((0.30, 0.006, 0.185), (-0.34, 0.06, Z), m_dark)
    cond_back = kit.cube((0.30, 0.006, 0.185), (0.31, -0.06, Z), m_dark)

    evap = [evap_back]
    fin_stack(kit, evap, -0.47, 0.26, 15, m_fin_cold, y=-0.010, depth=0.16)
    evap.append(kit.cube((0.30, 0.026, 0.026),
                         (-0.34, -0.010, Z + 0.092), m_copper))
    evap.append(kit.cube((0.30, 0.026, 0.026),
                         (-0.34, -0.010, Z - 0.092), m_copper))
    name_part(kit.join(evap, "Evaporator_Coil"), "Evaporator_Coil")

    cond = [cond_back]
    fin_stack(kit, cond, 0.18, 0.26, 15, m_fin_hot, y=0.010, depth=0.16)
    cond.append(kit.cube((0.30, 0.026, 0.026),
                         (0.31, 0.010, Z + 0.092), m_copper))
    cond.append(kit.cube((0.30, 0.026, 0.026),
                         (0.31, 0.010, Z - 0.092), m_copper))
    name_part(kit.join(cond, "Condenser_Coil"), "Condenser_Coil")

    compressor = [
        kit.cylinder(0.105, 0.235, (0.00, 0.0, Z - 0.005), vertices=40,
                     material=m_dark),
        kit.cylinder(0.038, 0.055, (0.00, 0.0, Z + 0.140), vertices=24,
                     material=m_steel),
    ]
    name_part(kit.join(compressor, "Compressor"), "Compressor")

    # One small vertical body; the colour change happens at the valve itself.
    valve = kit.cube((0.070, 0.062, 0.090), (-0.34, -0.045, Z - 0.225),
                     m_copper, bevel=0.006)
    name_part(valve, "Expansion_Valve")
    kit.bake_modifiers(valve)
    # The baked bevel writes a different UV layout on every run, which made the
    # GLB byte-unstable (scene.glb differed between two identical authoring
    # runs). No material in this production has a texture, so the UV layer is
    # dead weight: dropping it keeps the export reproducible.
    while valve.data.uv_layers:
        valve.data.uv_layers.remove(valve.data.uv_layers[0])

    # --- refrigerant loop: one colour-coded run per leg ------------------
    # Blue = cold side (valve → evaporator → compressor inlet); orange = hot
    # side (compressor outlet → condenser → valve inlet). Each run starts and
    # ends inside a real connection so no pipe floats.
    runs = (
        # Blue suction: evaporator top header → compressor body, entering just
        # left of the discharge stub and stopping inside the shell radius so
        # the tube reads as connected. Both ends sit ~15 mm inside their
        # fitting, not on its surface: a pipe that ends exactly on a face
        # z-fights in the close-up.
        ("Pipe_Cold_Gas", m_blue, 0.014, spline([
            (-0.205, -0.010, Z + 0.092),
            (-0.190, -0.010, Z + 0.205),
            (-0.062, -0.020, Z + 0.205),
            (-0.062, -0.020, Z + 0.030),
        ])),
        # Orange discharge: compressor top stub → condenser top header.
        ("Pipe_Hot_Gas", m_orange, 0.014, spline([
            (0.000, 0.000, Z + 0.150),
            (0.000, 0.000, Z + 0.225),
            (0.455, 0.010, Z + 0.225),
            (0.455, 0.010, Z + 0.092),
        ])),
        # Orange liquid: condenser bottom header → valve right face. The end
        # point is INSIDE the valve body (−0.305 is its right face) so the
        # joint reads connected in the S12 close-up instead of leaving a gap.
        ("Pipe_Liquid", m_orange, 0.013, spline([
            (0.455, 0.010, Z - 0.092),
            (0.455, 0.010, Z - 0.235),
            (-0.330, -0.045, Z - 0.235),
        ])),
        # Blue cold: valve left face → evaporator bottom header, both ends
        # inside their fitting (−0.375 is the valve's left face, the header
        # ends at x = −0.490).
        ("Pipe_Cold_In", m_blue, 0.013, spline([
            (-0.350, -0.045, Z - 0.225),
            (-0.500, -0.045, Z - 0.225),
            (-0.470, -0.010, Z - 0.092),
        ])),
    )
    for name, material, radius, points in runs:
        vert_curve(kit, name, points, radius, material)

    # Arrowheads on straight stretches, in a contrasting ink.
    flow_arrow(kit, "Flow_A", (-0.190, -0.010, Z + 0.150), (0, 0, 1), m_flow)
    flow_arrow(kit, "Flow_B", (0.240, 0.005, Z + 0.225), (1, 0, 0), m_flow)
    flow_arrow(kit, "Flow_C", (0.060, -0.020, Z - 0.235), (-1, 0, 0), m_flow)
    flow_arrow(kit, "Flow_D", (-0.500, -0.028, Z - 0.160), (0, 0, 1), m_flow)

    # --- illustration: heat over the grille, cold at the vent ------------
    # Positions and wave parameters are the old scene's; the runtime animates
    # them, so no keyframes here.
    for i, x in enumerate((-0.42, -0.21, 0.00, 0.21, 0.42)):
        squiggle(kit, f"Heat_{i}", (x, 0.215, unit_top + 0.02), m_heat,
                 height=0.15 + 0.03 * (i % 2), amp=0.011,
                 turns=1.4 + 0.2 * (i % 3))
    for i, x in enumerate((-0.28, 0.02, 0.32)):
        squiggle(kit, f"Cold_{i}", (x, -0.215, UNIT_Z + 0.16), m_cold,
                 height=0.15, amp=0.009, turns=1.2)

    # --- room silhouettes for the wide shot ------------------------------
    name_part(kit.cube((1.80, 0.40, 0.02), (0.0, -0.42, 0.005), m_furn),
              "Room_Floor")

    # --- pivots ----------------------------------------------------------
    # Imported origins sat outside their own bbox and joined objects inherit
    # the first object's origin; parts.json needs every pivot inside the bbox.
    for obj in [o for o in bpy.data.objects if o.type == "MESH"]:
        kit.origin_to(obj, kit.bbox_center(obj))

    # The fan and its drum turn on the grille's axis, not their own bbox
    # centre. The cage is a true disc: a least-squares circle fit on its rim
    # during authoring landed on its bbox centre to within 0.1 mm, whereas the
    # blade mesh is rotationally symmetric only about that same axis and its
    # bbox centre sits ~5 mm off it — enough to show as a wobble when a shot
    # spins the fan. Keep each part's own depth; take X/Z from the grille.
    cage_centre = kit.bbox_center(unit["Unit_Cage"])
    for part in ("Unit_Fan", "Unit_Inner"):
        obj = unit[part]
        own = kit.bbox_center(obj)
        kit.origin_to(obj, (cage_centre[0], own[1], cage_centre[2]))

    # --- contract: roles, anchors, required names -----------------------
    kit.role(unit["Unit_Body"], "ghost")   # the shell a cutaway may ghost
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.name not in ("Unit_Body",):
            kit.role(obj, "static")

    def anchor(obj_name, key, point):
        kit.anchor(bpy.data.objects[obj_name], key, point)

    body_lo, body_hi = bounds(unit["Unit_Body"])
    body_mid = [(body_lo[i] + body_hi[i]) / 2 for i in range(3)]
    anchor("Unit_Body", "indoor", (0.0, body_lo[1] + 0.002, body_mid[2]))
    anchor("Unit_Body", "outdoor", (0.0, body_hi[1] - 0.002, body_mid[2]))

    cage_lo, cage_hi = bounds(unit["Unit_Cage"])
    cage_mid = [(cage_lo[i] + cage_hi[i]) / 2 for i in range(3)]
    anchor("Unit_Cage", "face", (cage_mid[0], cage_hi[1] - 0.002, cage_mid[2]))

    for obj_name, key in (("Evaporator_Coil", "front"),
                          ("Condenser_Coil", "face"),
                          ("Compressor", "outlet"),
                          ("Expansion_Valve", "body"),
                          ("Vent_Frame", "front"),
                          ("Tray", "floor"),
                          ("Pedestal", "top")):
        lo, hi = bounds(bpy.data.objects[obj_name])
        mid = [(lo[i] + hi[i]) / 2 for i in range(3)]
        point = {
            "front": (mid[0], lo[1] + 0.002, mid[2]),
            "face": (mid[0], hi[1] - 0.002, mid[2]),
            "outlet": (mid[0], mid[1], hi[2] - 0.002),
            "body": (mid[0], mid[1], mid[2]),
            "floor": (mid[0], mid[1], lo[2] + 0.002),
            "top": (mid[0], mid[1], hi[2] - 0.002),
        }[key]
        anchor(obj_name, key, point)

    kit.require(
        "Unit_Body", "Unit_Fan", "Unit_Cage", "Unit_Inner",
        "Vent_Frame", "Vent_Slat",
        "Evaporator_Coil", "Condenser_Coil", "Compressor", "Expansion_Valve",
        "Pipe_Cold_Gas", "Pipe_Hot_Gas", "Pipe_Liquid", "Pipe_Cold_In",
        "Flow_A", "Flow_B", "Flow_C", "Flow_D",
        "Wall_Left", "Wall_Right", "Wall_Head", "Wall_Sill", "Trim",
        "Tray", "Pedestal",
        "Heat_0", "Heat_1", "Heat_2", "Heat_3", "Heat_4",
        "Cold_0", "Cold_1", "Cold_2",
        "Room_Floor",
    )

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    tris = 0
    for obj in meshes:
        obj.data.calc_loop_triangles()
        tris += len(obj.data.loop_triangles)
    print(f"[INFO] mesh objects: {len(meshes)}, triangles: {tris}")


if __name__ == "__main__":
    run(build, __file__)
