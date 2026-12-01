"""
Scene Blender — "Kenapa belakang AC jendela panas?"

Content only: objects, colours, camera poses, timing from `words.json`.
Primitives, materials, camera, visibility, render, and dump live in
`scripts/scene_kit.py`; production numbers come from `job.env`.

Staging
-------
Bright silver studio diorama: a window-frame section (two wall stubs, head, sill) with
the AC unit sitting in the opening. Indoor vent faces -Y, outdoor fan +Y.

`ortho_scale` is the VISIBLE HEIGHT in this portrait frame (1080×1920), so a
helper converts a wanted visible width into the right scale.

Camera groups (orthographic, switched by timeline markers):
  hook    behind the outdoor side, the fan grille fills the frame;
  side    orbit around the wall section so both faces read in one shot;
  indoor  the indoor vent, then the whole unit with both arrows;
  cutaway the wall section is hidden, a pedestal appears, the shell halves
          open and the four parts are laid out left→right in one readable
          row: evaporator, compressor, condenser, expansion valve;
  room    wide from inside the room;
  hook    again for the last two beats.

Seam: N+1 frames are rendered and frame N+1 must equal frame 1. Rising heat /
drifting cold use an integer number of cycles over the film, so value and
velocity match at the seam; the cutaway set and internals are hidden there.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

FILE = Path(__file__).resolve()
for _parent in [FILE.parent, *FILE.parent.parents]:
    if (_parent / "scripts" / "scene_kit.py").is_file():
        sys.path.insert(0, str(_parent / "scripts"))
        break
else:
    raise SystemExit("ERROR: scripts/scene_kit.py not found.")

from scene_kit import COL_BG, run  # noqa: E402


# ------------------------------------------------------------
# Layout (world units; 1 unit ≈ 1 m)
# ------------------------------------------------------------
WALL_T = 0.075           # half thickness of the wall stubs
STUB_X = 0.30            # width of each wall stub beside the opening
OPEN_X = 0.60            # window half width
SILL_Z = 0.94            # window sill
HEAD_Z = 1.86            # window head
WALL_TOP = 3.30          # tall enough that its top edge never enters frame
WALL_BOTTOM = -7.0       # extends below frame: no world band at the frame base

UNIT_Z = SILL_Z + 0.02   # unit base
UNIT_SIZE = 1.18
UNIT_CUT_Z = 1.30        # shell split height (just above the fan centre)

FRAME_W = 1.0            # visible width used by the close-up cameras
PIVOT = (0.0, 0.0, 1.34)

FPS = 30
ASPECT = 1920 / 1080     # portrait: height / width


def ortho_for(width):
    """Orthographic scale that shows `width` metres across a portrait frame."""
    return width * ASPECT


# ------------------------------------------------------------
# Small helpers
# ------------------------------------------------------------
def _bbox(objs):
    pts = []
    for obj in objs:
        if obj.type != "MESH":
            continue
        for corner in obj.bound_box:
            pts.append(obj.matrix_world @ Vector(corner))
    if not pts:
        return None
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    return lo, hi


def _recolour(ref, mapping):
    for obj in ref.objects:
        if obj.type != "MESH":
            continue
        for slot in obj.material_slots:
            name = slot.material.name if slot.material else ""
            if name in mapping:
                slot.material = mapping[name]


def _fan_centre(meshes):
    """World centre of the faces that use the model's blade material."""
    for obj in meshes:
        me = obj.data
        # The model's material order is Body, Blade, Cage, Inside. After the
        # recolour two slots share the name "dark", so match by index, not name.
        idx = 1 if len(me.materials) > 1 else None
        if idx is None:
            continue
        pts = [obj.matrix_world @ poly.center
               for poly in me.polygons if poly.material_index == idx]
        if pts:
            n = len(pts)
            return (sum(p.x for p in pts) / n,
                    sum(p.y for p in pts) / n,
                    sum(p.z for p in pts) / n)
    raise SystemExit("ERROR: cannot locate the fan blades in the model.")


def _tray(kit, name_prefix, size, location, wall, material_bottom,
          material_side, open_front=True):
    """Open box ("baki") for the cutaway: floor + back + two sides.

    The imported model's normals are inverted, so a boolean DIFFERENCE on it
    reads as an intersection. A primitive tray is deterministic and reads
    better as a diagram anyway.
    """
    sx, sy, sz = size
    cx, cy, cz = location
    parts = []
    parts.append(kit.cube((sx, sy, 0.02), (cx, cy, cz), material_bottom))
    parts.append(kit.cube((sx, 0.02, sz), (cx, cy + sy / 2, cz + sz / 2),
                          material_side))
    parts.append(kit.cube((0.02, sy, sz), (cx - sx / 2, cy, cz + sz / 2),
                          material_side))
    parts.append(kit.cube((0.02, sy, sz), (cx + sx / 2, cy, cz + sz / 2),
                          material_side))
    if not open_front:
        parts.append(kit.cube((sx, 0.02, sz), (cx, cy - sy / 2, cz + sz / 2),
                              material_side))
    for part in parts:
        part.name = f"{name_prefix}_{len(parts)}"
    return parts


def _curve(kit, name, points, radius, material):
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
    return obj


def _flow(kit, name, point, direction, material, length=0.058,
          radius=0.020):
    """An arrowhead lying on the pipe, pointing along `direction`.

    Position and direction are given in world space on purpose. Deriving them
    from a fraction of the run put the cone on a bend, and a wide base read as
    a funnel coupling instead of an arrowhead. Kept close to the tube diameter
    so it sits on the pipe rather than on top of it.
    """
    vec = Vector(direction).normalized()
    rot = vec.to_track_quat("Z", "Y").to_euler()
    return _cone(kit, name, tuple(point), tuple(rot), material, length, radius)


def _spline(points, samples=10):
    """Catmull-Rom through the control points: smooth copper tubing.

    Straight segments joined by short arcs read as a faceted kink at render
    size; sampling a Catmull-Rom curve gives a continuous tangent, which is
    what a pipe looks like.
    """
    pts = [Vector(p) for p in points]
    if len(pts) < 3:
        return [tuple(p) for p in pts]
    # duplicate the ends so the curve passes through the first/last point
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


def _pose(az_deg, el_deg, radius=2.6, pivot=PIVOT):
    """Camera location for an orbit. az 0 = indoor (-Y), 180 = outdoor (+Y)."""
    az = math.radians(az_deg)
    el = math.radians(el_deg)
    return (
        pivot[0] + radius * math.sin(az) * math.cos(el),
        pivot[1] - radius * math.cos(az) * math.cos(el),
        pivot[2] + radius * math.sin(el),
    )


def _cone(kit, name, loc, rot, material, length=0.09, radius=0.030):
    bpy.ops.mesh.primitive_cone_add(
        radius1=radius, radius2=0.0, depth=length,
        location=loc, rotation=rot, vertices=24)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material)
    return obj


def _squiggle(kit, name, origin, material, height=0.16, amp=0.012, turns=1.5,
              radius=0.006):
    """A thin vertical wave: reads as rising heat / drifting cold air."""
    x, y, z = origin
    pts = []
    steps = 14
    for i in range(steps + 1):
        t = i / steps
        pts.append((
            x + amp * math.sin(2 * math.pi * turns * t),
            y + amp * 0.5 * math.cos(2 * math.pi * turns * t),
            z + height * t,
        ))
    return _curve(kit, name, pts, radius, material)


# ------------------------------------------------------------
# Build
# ------------------------------------------------------------
def build(kit, ktx):
    scene = ktx.scene
    cues = ktx.cues

    # --- palette ---------------------------------------------------------
    # Bright silver studio set (#e9ebee). The wall is emissive so every
    # camera angle reads the same flat silver as the world; a diffuse wall
    # clipped to white in the indoor close-up where the key light hits it.
    m_wall = kit.emission("wall", COL_BG, 1.566)
    m_trim = kit.material("trim", (0.640, 0.655, 0.680), 0.70)
    m_body = kit.material("body", (0.520, 0.545, 0.590), 0.32, metallic=0.55)
    m_cage = kit.material("cage", (0.245, 0.262, 0.290), 0.26, metallic=0.80)
    m_dark = kit.material("dark", (0.040, 0.045, 0.055), 0.44, metallic=0.30)
    m_steel = kit.material("steel", (0.500, 0.520, 0.550), 0.24, metallic=0.88)
    m_copper = kit.material("copper", (0.620, 0.270, 0.095), 0.24, metallic=0.92)
    m_fin_cold = kit.material("fin_cold", (0.330, 0.470, 0.640), 0.34, metallic=0.60)
    m_fin_hot = kit.material("fin_hot", (0.640, 0.400, 0.245), 0.34, metallic=0.60)
    m_vent = kit.material("vent", (0.615, 0.605, 0.585), 0.46, metallic=0.25)
    m_pedestal = kit.material("pedestal", (0.470, 0.455, 0.432), 0.62)
    m_tray = kit.material("tray", (0.520, 0.515, 0.505), 0.50, metallic=0.35)
    # A single neutral floor-shadow strip under the unit. It is a prop, not
    # the backdrop; the wall and world carry the silver.
    m_furn = kit.material("furniture", (0.400, 0.400, 0.400), 0.70)

    m_blue = kit.emission("blue", (0.10, 0.36, 0.95), 1.8)
    m_orange = kit.emission("orange", (0.97, 0.28, 0.05), 1.8)
    m_heat = kit.emission("heat", (0.97, 0.44, 0.10), 0.75)
    m_cold = kit.emission("cold", (0.22, 0.52, 1.00), 0.75)
    # Arrowheads on the refrigerant runs. Obsidian reads as ink on both the
    # blue and the orange tube and stays visible against the silver bench;
    # white-on-silver and same-colour-on-pipe both made the arrow disappear.
    m_flow = kit.material("flow", (0.090, 0.100, 0.120), 0.42, metallic=0.20)

    # Flat silver air, no backdrop geometry: an orthographic camera against a
    # uniform world renders a flat background with no horizon. A floor plane, a
    # cyclorama, a dome, and studio walls were each tried and each left a
    # visible band or seam.
    #
    # The strength is a measured calibration, not a guess: exposure -0.72
    # multiplies linear light by 2**-0.72 = 0.607, so COL_BG needs a 1.647
    # world strength to reach #e9ebee on screen. Re-measure if exposure changes.
    kit.world(COL_BG, 1.647)

    # --- window-frame section (diagram, not a full wall) -----------------
    wall = []
    full_h = WALL_TOP - WALL_BOTTOM
    full_mid = (WALL_TOP + WALL_BOTTOM) / 2
    wall.append(kit.cube((STUB_X, WALL_T * 2, full_h),
                         (-(OPEN_X + STUB_X / 2), 0.0, full_mid), m_wall))
    wall.append(kit.cube((STUB_X, WALL_T * 2, full_h),
                         (OPEN_X + STUB_X / 2, 0.0, full_mid), m_wall))
    wall.append(kit.cube((OPEN_X * 2, WALL_T * 2, WALL_TOP - HEAD_Z),
                         (0.0, 0.0, (HEAD_Z + WALL_TOP) / 2), m_wall))
    wall.append(kit.cube((OPEN_X * 2, WALL_T * 2, SILL_Z - WALL_BOTTOM),
                         (0.0, 0.0, (WALL_BOTTOM + SILL_Z) / 2), m_wall))


    trim = []
    for sign in (-1, 1):
        y = sign * (WALL_T + 0.012)
        trim.append(kit.cube((OPEN_X * 2 + 0.09, 0.024, 0.045),
                             (0.0, y, HEAD_Z + 0.014), m_trim))
        trim.append(kit.cube((OPEN_X * 2 + 0.09, 0.024, 0.045),
                             (0.0, y, SILL_Z - 0.014), m_trim))
        trim.append(kit.cube((0.045, 0.024, HEAD_Z - SILL_Z),
                             (-OPEN_X - 0.014, y, (SILL_Z + HEAD_Z) / 2), m_trim))
        trim.append(kit.cube((0.045, 0.024, HEAD_Z - SILL_Z),
                             (OPEN_X + 0.014, y, (SILL_Z + HEAD_Z) / 2), m_trim))

    # --- AC unit (open-source model) -------------------------------------
    ref = kit.model("ac_jendela", location=(0.0, 0.0, UNIT_Z), size=UNIT_SIZE,
                    rotation=(0.0, 0.0, math.radians(90)))
    _recolour(ref, {"Body": m_body, "Cage": m_cage,
                    "Blade": m_dark, "Inside": m_dark})
    lo, hi = _bbox(ref.objects)
    print(f"[INFO] unit bbox x={lo[0]:.3f}..{hi[0]:.3f} "
          f"y={lo[1]:.3f}..{hi[1]:.3f} z={lo[2]:.3f}..{hi[2]:.3f}")

    mesh_objs = [o for o in ref.objects if o.type == "MESH"]

    # indoor vent: the model's indoor face is blank
    vent = []
    vx = 0.49
    vz0 = UNIT_Z + 0.06
    vz1 = hi[2] - 0.045
    vy = lo[1] - 0.005
    vent.append(kit.cube((vx * 2, 0.022, 0.036), (0, vy, vz1), m_vent))
    vent.append(kit.cube((vx * 2, 0.022, 0.036), (0, vy, vz0), m_vent))
    vent.append(kit.cube((0.036, 0.022, vz1 - vz0),
                         (-vx, vy, (vz0 + vz1) / 2), m_vent))
    vent.append(kit.cube((0.036, 0.022, vz1 - vz0),
                         (vx, vy, (vz0 + vz1) / 2), m_vent))
    vent.append(kit.cube((vx * 1.92, 0.012, vz1 - vz0 - 0.09),
                         (0, vy + 0.014, (vz0 + vz1) / 2), m_dark))
    for i in range(7):
        z = vz0 + 0.07 + i * (vz1 - vz0 - 0.14) / 6
        vent.append(kit.cube((vx * 1.88, 0.012, 0.024),
                             (0, vy - 0.007, z), m_vent))
    vent.append(kit.cube((0.26, 0.018, 0.075),
                         (0.30, vy + 0.002, vz1 - 0.05), m_dark))

    closed = [*wall, *trim, *mesh_objs, *vent, ref.root]

    # The cutaway opens on a hard camera cut, not on a lift. The old lifting
    # lid needed 1.6 s to clear frame, and for most of that time a 1.18 m slab
    # hung across the top of the shot — it read as a second, floating prop and
    # it covered the evaporator header the first pipe run leaves from. With a
    # cut, the cutaway simply starts open: no lid, nothing to remove.
    Z = 1.30               # centre line of the parts
    unit_w = hi[0] - lo[0]
    unit_d = hi[1] - lo[1]
    tray_h = 0.34
    tray = _tray(
        kit, "cut_tray", (unit_w, unit_d, tray_h),
        (0.0, 0.0, UNIT_Z + 0.01), 0.020,
        m_tray, m_tray, open_front=True)

    # --- cutaway set -----------------------------------------------------
    pedestal = kit.cube((1.30, 0.66, 0.05),
                        (0.0, 0.0, UNIT_Z - 0.03), m_pedestal)
    pedestal.name = "cut_pedestal"

    # Internals are laid out left→right across the open bowl so one frontal
    # camera can pan from part to part and the viewer reads the cycle.
    internals = []

    def fin_stack(x0, width, count, mat, y=0.0, height=0.16, thick=0.008,
                  depth=0.15):
        for i in range(count):
            x = x0 + i * (width / max(1, count - 1))
            internals.append(kit.cube((thick, depth, height), (x, y, Z), mat))

    # dark plate behind each coil so the fins read against it
    internals.append(kit.cube((0.30, 0.006, 0.185), (-0.34, 0.06, Z), m_dark))
    internals.append(kit.cube((0.30, 0.006, 0.185), (0.31, -0.06, Z), m_dark))

    # evaporator (left)
    fin_stack(-0.47, 0.26, 15, m_fin_cold, y=-0.010, depth=0.16)
    internals.append(kit.cube((0.30, 0.026, 0.026), (-0.34, -0.010, Z + 0.092), m_copper))
    internals.append(kit.cube((0.30, 0.026, 0.026), (-0.34, -0.010, Z - 0.092), m_copper))

    # compressor (centre)
    internals.append(kit.cylinder(0.105, 0.235, (0.00, 0.0, Z - 0.005),
                                  vertices=40, material=m_dark))
    internals.append(kit.cylinder(0.038, 0.055, (0.00, 0.0, Z + 0.140),
                                  vertices=24, material=m_steel))

    # condenser (right)
    fin_stack(0.18, 0.26, 15, m_fin_hot, y=0.010, depth=0.16)
    internals.append(kit.cube((0.30, 0.026, 0.026), (0.31, 0.010, Z + 0.092), m_copper))
    internals.append(kit.cube((0.30, 0.026, 0.026), (0.31, 0.010, Z - 0.092), m_copper))

    # expansion valve: one small vertical body, with the colour change
    # happening at the valve itself. The old version stacked four rings under
    # a block that sat on top of them, which read as a pile, not a coil; the
    # narration only needs orange-in / blue-out, so the body carries it.
    internals.append(kit.cube((0.070, 0.062, 0.090),
                              (-0.34, -0.045, Z - 0.225), m_copper,
                              bevel=0.006))

    # refrigerant loop: one colour-coded run per leg of the cycle, each run
    # starting and ending inside a real connection (header or stub) so no pipe
    # floats in the air. Blue = cold side (valve→evaporator→compressor inlet),
    # orange = hot side (compressor outlet→condenser→valve inlet).
    runs = (
        # Blue suction: evaporator top header (right end) → compressor body.
        # Enters just left of the discharge stub and stops INSIDE the shell
        # radius, so the tube is occluded by the body and reads as connected.
        ("pipe_cold_gas", m_blue, 0.014, _spline([
            (-0.190, -0.010, Z + 0.092),
            (-0.190, -0.010, Z + 0.205),
            (-0.062, -0.020, Z + 0.205),
            (-0.062, -0.020, Z + 0.030),
        ])),
        # Orange discharge: compressor top stub → condenser top header (right
        # end), one clean inverted-U over the bench.
        ("pipe_hot_gas", m_orange, 0.014, _spline([
            (0.000, 0.000, Z + 0.168),
            (0.000, 0.000, Z + 0.225),
            (0.455, 0.010, Z + 0.225),
            (0.455, 0.010, Z + 0.092),
        ])),
        # Orange liquid: condenser bottom header → valve right face, along the
        # front edge of the bench.
        ("pipe_liquid", m_orange, 0.013, _spline([
            (0.455, 0.010, Z - 0.092),
            (0.455, 0.010, Z - 0.235),
            (-0.300, -0.045, Z - 0.235),
        ])),
        # Blue cold: valve left face → evaporator bottom header (left end).
        ("pipe_cold_in", m_blue, 0.013, _spline([
            (-0.375, -0.045, Z - 0.225),
            (-0.500, -0.045, Z - 0.225),
            (-0.500, -0.010, Z - 0.092),
        ])),
    )
    for name, mat, radius, pts in runs:
        internals.append(_curve(kit, name, pts, radius, mat))

    # Arrowheads on straight stretches of the run, in a contrasting ink so
    # each leg reads as "this way" at a glance. Positions are explicit world
    # points: deriving them from the curve put cones on the bends.
    internals.append(_flow(kit, "flow_a",
                           (-0.190, -0.010, Z + 0.150),
                           (0, 0, 1), m_flow))
    internals.append(_flow(kit, "flow_b",
                           (0.240, 0.005, Z + 0.225),
                           (1, 0, 0), m_flow))
    internals.append(_flow(kit, "flow_c",
                           (0.060, -0.020, Z - 0.235),
                           (-1, 0, 0), m_flow))
    internals.append(_flow(kit, "flow_d",
                           (-0.500, -0.028, Z - 0.160),
                           (0, 0, 1), m_flow))

    # The fan inside the outdoor cage is left static: at this scale the cage
    # hides the blades, and separating them from the imported mesh moved the
    # pivot off-centre. The heat/cold illustration carries the motion instead.

    # --- illustration: heat above the outdoor grille, cold at the vent ---
    heat = []
    for i, x in enumerate((-0.42, -0.21, 0.00, 0.21, 0.42)):
        heat.append(_squiggle(kit, "heat_%d" % i, (x, 0.215, hi[2] + 0.02),
                              m_heat, height=0.15 + 0.03 * (i % 2),
                              amp=0.011, turns=1.4 + 0.2 * (i % 3)))

    cold = []
    for i, x in enumerate((-0.28, 0.02, 0.32)):
        cold.append(_squiggle(kit, "cold_%d" % i, (x, -0.215, UNIT_Z + 0.16),
                              m_cold, height=0.15, amp=0.009, turns=1.2))
        cold.append(_cone(kit, "cold_arrow_%d" % i, (x, -0.30, UNIT_Z + 0.20),
                          (math.radians(-90), 0, 0), m_cold, 0.085, 0.026))

    # --- room silhouettes for the wide shot ------------------------------
    # A single soft horizontal shadow band on the room side reads as a floor
    # meeting the wall; loose box props read as debris and were removed.
    room = [
        kit.cube((1.80, 0.40, 0.02), (0.0, -0.42, 0.005), m_furn),
    ]

    # --- cameras ---------------------------------------------------------
    start = {f"S{i:02d}": cues.sentence(f"S{i:02d}") for i in range(1, 16)}
    stop = {f"S{i:02d}": cues.sentence(f"S{i:02d}", end=True) for i in range(1, 16)}

    def make(name, az, el, width, pivot=PIVOT):
        cam, target = kit.camera(name, _pose(az, el, pivot=pivot), pivot,
                                 ortho_for(width))
        return cam, target

    cam_hook, tgt_hook = make("cam_hook", 176.0, 8.0, 1.62)
    cam_side, tgt_side = make("cam_side", 118.0, 11.0, 2.30)
    cam_in, tgt_in = make("cam_in", 22.0, 9.0, 1.10)
    cam_cut, tgt_cut = make("cam_cut", 2.0, 19.0, 1.30)
    cam_room, tgt_room = make("cam_room", 12.0, 4.0, 1.62)
    tgt_room.location = (0.0, 0.0, 1.36)

    def key(cam, data_path, keys, index=-1):
        for seconds, value in keys:
            frame = max(1, round(seconds * FPS))
            if data_path == "ortho_scale":
                cam.data.ortho_scale = value
                cam.data.keyframe_insert("ortho_scale", frame=frame)
            else:
                cam.location = value
                cam.keyframe_insert("location", frame=frame)

    # side: a three-quarter orbit. An edge-on angle (≈90° azimuth) collapsed
    # the unit into a 0.35 m sliver across 11 s of film, so the camera stays in
    # the 55–135° band where both faces read as a unit.
    key(cam_side, "location", [
        (start["S02"], _pose(138.0, 10.0)),
        (stop["S03"], _pose(124.0, 10.0)),
        (stop["S04"], _pose(120.0, 10.0)),
    ])
    key(cam_side, "ortho_scale", [
        (start["S02"], ortho_for(1.42)),
        (start["S03"], ortho_for(1.55)),
        (start["S04"], ortho_for(1.85)),
        (stop["S04"], ortho_for(1.85)),
    ])

    # indoor: tight on the vent, then open to show both arrows
    key(cam_in, "ortho_scale", [
        (start["S05"], ortho_for(1.34)),
        (start["S06"], ortho_for(1.44)),
        (stop["S06"], ortho_for(1.44)),
    ])

    # cutaway: slide the whole rig sideways so the target and camera keep the
    # same relative framing; the target never rotates on its own.
    #
    # Each shot HOLDS on its part from sentence start to sentence end. The
    # move happens in the ~0.4 s gap between sentences, because panning during
    # the line (the old behaviour) carried the subject off frame: by the time
    # the narration said "kondensor" the camera was already halfway to the
    # expansion valve. A 2 cm drift inside the shot keeps it from going dead.
    CUT_Z = Z - 0.14          # tray centre: keeps the parts mid-frame
    rig = [
        (start["S07"], 0.00, CUT_Z),
        (stop["S07"], 0.00, CUT_Z),
        (start["S08"], -0.36, CUT_Z),
        (stop["S08"], -0.34, CUT_Z),
        (start["S09"], 0.00, CUT_Z),
        (stop["S09"], 0.01, CUT_Z),
        (start["S10"], 0.01, CUT_Z + 0.05),
        (stop["S10"], 0.02, CUT_Z + 0.05),
        (start["S11"], 0.29, CUT_Z),
        (stop["S11"], 0.31, CUT_Z),
        (start["S12"], -0.36, CUT_Z - 0.10),
        (stop["S12"], -0.34, CUT_Z - 0.10),
    ]
    cut_cam_base = Vector(cam_cut.location)
    cut_tgt_base = Vector(tgt_cut.location)
    for seconds, dx, dz in rig:
        frame = max(1, round(seconds * FPS))
        tgt_cut.location = (cut_tgt_base.x + dx, cut_tgt_base.y,
                            cut_tgt_base.z + (dz - cut_tgt_base.z))
        tgt_cut.keyframe_insert("location", frame=frame)
        cam_cut.location = (cut_cam_base.x + dx, cut_cam_base.y,
                            cut_cam_base.z + (dz - cut_tgt_base.z))
        cam_cut.keyframe_insert("location", frame=frame)
    key(cam_cut, "ortho_scale", [
        # wide enough that the whole bench fits: at 1.16 the condenser was
        # clipped by the right edge of the frame for the entire opening shot
        (start["S07"], ortho_for(1.30)),
        (stop["S07"], ortho_for(1.30)),
        (start["S08"], ortho_for(1.02)),
        (stop["S08"], ortho_for(1.00)),
        (start["S09"], ortho_for(0.92)),
        (stop["S09"], ortho_for(0.92)),
        (start["S10"], ortho_for(0.92)),
        (stop["S10"], ortho_for(0.92)),
        (start["S11"], ortho_for(1.02)),
        (stop["S11"], ortho_for(1.02)),
        (start["S12"], ortho_for(1.00)),
        (stop["S12"], ortho_for(1.00)),
    ])

    kit.marker("hook", start["S01"], cam_hook)
    kit.marker("side", start["S02"], cam_side)
    kit.marker("indoor", start["S05"], cam_in)
    kit.marker("cutaway", start["S07"], cam_cut)
    kit.marker("room", start["S13"], cam_room)
    kit.marker("hook_return", start["S14"], cam_hook)
    scene.camera = cam_hook

    # --- visibility ------------------------------------------------------
    def vis(objs, ranges):
        kit.visibility(objs, ranges, ktx.frame_end, ktx.duration)

    vis(closed, [(0.0, stop["S06"]), (start["S13"], ktx.duration)])
    # Cutaway objects must stay until the room shot is actually on screen.
    # `stop["S12"]` is the last SPOKEN second of the sentence; the camera cut to
    # the room happens at `start["S13"]`, which is ~0.36 s later. Ending the
    # visibility at stop["S12"] left 12 frames (0.4 s) of an empty silver
    # stage in the film, and no QA check caught it because every frame is a
    # valid image. The cutaway set now runs to the start of S13.
    vis([pedestal], [(start["S07"], start["S13"])])
    vis(tray, [(start["S07"], start["S13"])])
    vis(internals, [(start["S07"], start["S13"])])
    vis(heat, [(0.0, stop["S03"]), (start["S06"], stop["S06"]),
               (start["S13"], stop["S13"]), (start["S14"], ktx.duration)])
    vis(cold, [(start["S02"], stop["S06"]), (start["S13"], stop["S13"])])
    vis(room, [(start["S13"], stop["S13"])])

    # --- cyclic illustration motion (integer cycles → seam-safe) ---------
    for idx, obj in enumerate(heat):
        base = Vector(obj.location)
        phase = idx * 0.7
        for frame in range(1, ktx.frame_end + 1):
            t = (frame - 1) / max(1, ktx.frame_end - 1)
            a = 2 * math.pi * 4 * t + phase
            obj.location = (base.x + 0.008 * math.sin(a),
                            base.y,
                            base.z + 0.022 * math.sin(a * 2))
            obj.scale = (1.0, 1.0, 0.85 + 0.30 * (0.5 + 0.5 * math.cos(a)))
            obj.keyframe_insert("location", frame=frame)
            obj.keyframe_insert("scale", frame=frame)

    for idx, obj in enumerate(cold):
        base = Vector(obj.location)
        phase = idx * 1.1
        for frame in range(1, ktx.frame_end + 1):
            t = (frame - 1) / max(1, ktx.frame_end - 1)
            a = 2 * math.pi * 5 * t + phase
            obj.location = (base.x, base.y - 0.030 * math.sin(a),
                            base.z - 0.010 * math.sin(a * 2))
            obj.keyframe_insert("location", frame=frame)

    # --- light + render --------------------------------------------------
    key_light = kit.lamp((2.6, -3.6, 4.6), 165, 4.8, (1.00, 0.97, 0.92), tgt_cut)
    kit.lamp((-2.4, -2.6, 2.2), 130, 4.2, (0.84, 0.90, 1.00), tgt_cut)
    kit.lamp((1.8, 3.8, 3.0), 115, 3.2, (1.00, 0.90, 0.78), tgt_cut)

    kit.setup_render(ktx.frame_end, exposure=-0.72, raytracing=False,
                     glare=False)

    # --- close the seam ---------------------------------------------------
    # QA samples frames 1, 2, N and N+1. The guard must equal frame 1 and the
    # step N -> 1 must carry the same velocity as 1 -> 2, so the rig is pinned
    # on those four frames:
    #   frames 1, 2      = frame-1 pose   (start delta 0)
    #   frames N, N+1    = frame-1 pose   (end delta 0)
    # Between the edges each shot moves exactly as scripted. Rig objects are
    # invisible outside their shot, so pinning them costs no visible motion.
    last_video = ktx.frame_end - 1          # N
    pins = (1, 2, last_video, ktx.frame_end)

    for obj in bpy.data.objects:
        is_target = obj.type == "EMPTY" and obj.name.endswith("_target")
        if obj.type not in ("CAMERA", "LIGHT") and not is_target:
            continue
        ad = getattr(obj, "animation_data", None)
        obj_anim = ad is not None and ad.action is not None
        data_ad = getattr(getattr(obj, "data", None), "animation_data", None)
        data_anim = data_ad is not None and data_ad.action is not None
        if not (obj_anim or data_anim):
            continue

        scene.frame_set(1)
        home_loc = obj.location.copy()
        home_rot = obj.rotation_euler.copy()
        home_ortho = (obj.data.ortho_scale if obj.type == "CAMERA" else None)

        for frame in pins:
            # A camera can be static while its lens is animated (cam_in), so
            # the object and its data are pinned independently.
            if obj_anim:
                obj.location = home_loc
                obj.keyframe_insert("location", frame=frame)
                obj.rotation_euler = home_rot
                obj.keyframe_insert("rotation_euler", frame=frame)
            if data_anim and home_ortho is not None:
                obj.data.ortho_scale = home_ortho
                obj.data.keyframe_insert("ortho_scale", frame=frame)

    # hide_render: pin the frame-1 state at both edges. This is measured while
    # the scene sits on frame 1, so "visible at the seam" is what gets pinned.
    scene.frame_set(1)
    states = {}
    for obj in bpy.data.objects:
        ad = getattr(obj, "animation_data", None)
        if ad is None or ad.action is None:
            continue
        if any(fc.data_path == "hide_render" for fc in ad.action.fcurves):
            states[obj.name] = bool(obj.hide_render)
    for name, hidden in states.items():
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        for frame in pins:
            obj.hide_render = hidden
            obj.keyframe_insert("hide_render", frame=frame)

    # Linear interpolation everywhere: Bezier handles overshoot at the first
    # and last keys, which is what made the guard frame differ by a fraction.
    for obj in bpy.data.objects:
        for holder in (obj, getattr(obj, "data", None)):
            ad = getattr(holder, "animation_data", None)
            if ad is None or ad.action is None:
                continue
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"


if __name__ == "__main__":
    run(build, __file__, need_cues=True)
