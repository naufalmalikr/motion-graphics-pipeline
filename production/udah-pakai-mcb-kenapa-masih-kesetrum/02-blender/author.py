#!/usr/bin/env python3
"""
Authoring — "Udah pakai MCB, kenapa masih kesetrum?"

Blender builds geometry, materials, stable names, and pivots only; it exports
one GLB + `02-three/parts.json`. Camera, lights, motion, and pixels belong to
the Three.js plate renderer.

Two sets share one GLB and overlap in space; every shot hides the set it does
not use. That keeps both sets inside the stage's shadow frustum.

  House (S01/S02, S06-S08, S15/S16):
    cutaway living room + bedroom, central panel with three MCBs, table lamp
    with the shade removed (the bulb is being changed), exposed socket, wet
    floor, hand entering from the right, leak path segments.

  Product set (S03-S05, S09-S14):
    silver plate with a DIN rail, MCB hero with a current gauge, GFCI and ELCB
    modules, RCBO with a ghost housing / toroid internals, leak arrow, and the
    "life" side: hand icon + cross.

Coordinate contract: Blender Z-up -> glTF Y-up, `(x, y, z) -> (x, z, -y)`.
Shots read glTF coordinates, so the house back wall at Blender +Y is glTF -Z.
"""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Quaternion, Vector

FILE = Path(__file__).resolve()
# Repainted 0-25 A dial for the real 96 mm panel meter. Generated from the
# CC0 0-50 A dial: only the numerals change (10/20/30/40/50 -> 5/10/15/20/25);
# the printed arc, ticks, red mark at the old 40 (= new 20) and UVs stay put.
DIAL_25A = FILE.parent / "assets" / "panel-meter-dial-25a.png"
TINTED = FILE.parent / "assets" / "tinted"
for _parent in [FILE.parent, *FILE.parent.parents]:
    if (_parent / "scripts" / "author_kit.py").is_file():
        sys.path.insert(0, str(_parent / "scripts"))
        break
else:
    raise SystemExit("ERROR: scripts/author_kit.py not found.")

from author_kit import run  # noqa: E402


# ------------------------------------------------------------
# House layout (Blender coordinates, metres)
# ------------------------------------------------------------
FLOOR_TOP = 0.002
BACK_Y = 0.80                 # interior face of the back wall
WALL_H = 2.30
FLOOR_DEPTH = 2.30
FLOOR_CY = 0.84 - FLOOR_DEPTH / 2
# The living room is wider than the old 1.56 m cutaway: the three-seat sofa
# (1.72 m) and the TV cabinet need a real wall-to-wall composition. The extra
# width is on the left only, so the bedroom, panel, lamp and bed stay put.
LEFT_WALL_X = -2.00
HOUSE_W = 3.68                 # -2.00 .. +1.68
HOUSE_CX = (LEFT_WALL_X + 1.68) / 2
LIVING_X = -0.95               # centre line of the sofa / TV / coffee table
SIDE_TABLE_X = -0.16           # rice-cooker table, right of the TV cabinet
# The panel is the real 6-way board on the back wall, left of the bed, at
# head height. Its local +Y is the wall; +X is the room. The board's local
# origin is the cabinet back/base, so PANEL_Z is the base of the board.
PANEL_X, PANEL_Y, PANEL_Z = 0.29, 0.80, 1.113
# 9 cm to the right of the old spot. The cabinet is 370 mm wide and hinged on
# its left edge; at 20 cm the hinge sat inside the partition, so the door had
# to stop at 74.5 degrees or swing through the wall. Now the left edge clears
# the partition by 70 mm and the right edge clears the bed by 10 mm.
# Bedroom furniture: a real single bed (1.08 x 2.06 m) with the headboard
# against the back wall, and a side table at its head on the left.
BED_X, BED_Y = 1.02, -0.235
BED_SIZE = 2.06
TABLE_X, TABLE_Y = 0.25, 0.45
TABLE_SIZE = 0.55
TABLE_TOP = 0.55
# A ceiling pendant, raised clear of the bed. The black suspension cable from
# the imported lamp is trimmed off; a short off-white stem carries the globe
# from the ceiling rose, so no dark cord hangs into the room.
LAMP_X, LAMP_Y = 1.36, 0.50
LAMP_BOTTOM = 1.55
LAMP_CAP = 1.79
# The hand reaches up to the metal cap at the top of the globe, palm toward
# the camera, so the fingers read in silhouette instead of a wrist stub.
# The fingers touch the metal shade above the globe, not the white glass: the
# tan hand needs a darker backing to read as five separate digits.
SOCKET = (1.28, 0.37, 1.79)
WRIST = (1.44, 0.37, 1.67)
ARM_END = (1.66, 0.26, 1.49)

# Product layout
PLATE_Z = 0.002
RAIL_Y = 0.030
RAIL_Z = 0.160
DEV_Z = 0.160
MCB_X = -0.48
# The three residual devices sit next to each other like a real DIN row,
# not 18 cm apart with a rail gap between every unit.
GFCI_X = -0.083
ELCB_X = -0.045
RCBO_X = -0.007
RCBO_Y = 0.0


# ------------------------------------------------------------
# Helpers
# ------------------------------------------------------------
def bounds(obj):
    points = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return (
        [min(p[i] for p in points) for i in range(3)],
        [max(p[i] for p in points) for i in range(3)],
    )


def name_part(obj, name):
    obj.name = name
    obj.data.name = name
    return obj


def box(kit, name, size, location, material, bevel=0.0, rot=(0, 0, 0)):
    return name_part(
        kit.cube(size, location, material, rot=rot, bevel=bevel), name)


def display_patch(source, name, x0, x1, z0, z1, material, offset_y=-0.002):
    """Copy the source model's front-facing display faces as an emissive patch.

    The Mint TV has a curved 16:9 display recessed behind a soundbar. A flat
    or approximated quad either floats in front of the bezel or intersects the
    original screen (dark islands). This copies the real surface, inset from
    the bezel, and lifts it 2 mm toward the room.
    """
    import bmesh
    mw = source.matrix_world
    bm = bmesh.new()
    bm.from_mesh(source.data)
    keep = []
    for face in bm.faces:
        c = mw @ face.calc_center_median()
        n = (mw.to_3x3() @ face.normal).normalized()
        if n.y < -0.5 and x0 < c.x < x1 and z0 < c.z < z1:
            keep.append(face)
    out = bmesh.new()
    vmap = {}
    for face in keep:
        verts = []
        for vert in face.verts:
            if vert not in vmap:
                co = mw @ vert.co
                co.y += offset_y
                vmap[vert] = out.verts.new(co)
            verts.append(vmap[vert])
        try:
            out.faces.new(verts)
        except ValueError:
            pass
    mesh = bpy.data.meshes.new(name)
    out.to_mesh(mesh)
    out.free()
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    return name_part(obj, name)


def cyl(kit, name, radius, depth, location, material, vertices=32,
        rot=(0, 0, 0)):
    return name_part(
        kit.cylinder(radius, depth, location, vertices=vertices,
                     material=material, rot=rot), name)


def torus(kit, name, major, minor, location, material, rot=(0, 0, 0)):
    return name_part(
        kit.torus(major, minor, location, material=material, rot=rot), name)


def sphere(kit, name, radius, location, material):
    return name_part(kit.sphere(radius, location, material), name)


def spline(points, samples=10):
    """Catmull-Rom through control points; a smooth cable, not a polyline."""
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


def vert_curve(kit, name, points, radius, material, resolution=16):
    """Polyline with a round bevel, converted to a mesh so the GLB keeps it."""
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.resolution_u = resolution
    spline_data = curve.splines.new("POLY")
    spline_data.points.add(len(points) - 1)
    for point, (x, y, z) in zip(spline_data.points, points):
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


def cable(kit, name, points, radius, material, samples=10):
    return vert_curve(kit, name, spline(points, samples), radius, material)


def toroid_winding(kit, name, major, minor, location, turns, material,
                   wire=0.0008):
    """A helical copper winding lying on a toroid's surface.

    The toroid is in the XY plane, so the winding runs around the main
    axis in XY while wrapping `turns` times around the tube in Z.
    """
    steps = turns * 24
    pts = []
    for i in range(steps + 1):
        t = 2 * math.pi * i / steps
        phi = turns * t
        rr = minor + wire * 0.6
        pts.append((
            location[0] + (major + rr * math.cos(phi)) * math.cos(t),
            location[1] + (major + rr * math.cos(phi)) * math.sin(t),
            location[2] + rr * math.sin(phi),
        ))
    return vert_curve(kit, name, pts, wire, material, resolution=1)


def cyl_between(kit, name, start, end, radius, material, vertices=12):
    """A cylinder whose local Z axis is aligned with start -> end."""
    a, b = Vector(start), Vector(end)
    delta = b - a
    length = delta.length
    if length < 1e-6:
        raise SystemExit(f"ERROR: {name} has zero length")
    obj = kit.cylinder(radius, length, tuple((a + b) / 2), vertices=vertices,
                       material=material)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = delta.to_track_quat("Z", "Y")
    name_part(obj, name)
    bpy.context.view_layer.update()
    return obj


def segmented_path(kit, prefix, points, radius, material, segments=12,
                   close=False):
    """One mesh per sampled segment; shots reveal them in order."""
    pts = spline(points, samples=max(4, segments))
    if close:
        pts.append(pts[0])
    objs = []
    count = min(segments, len(pts) - 1)
    for i in range(count):
        a = pts[int(round(i * (len(pts) - 1) / count))]
        b = pts[int(round((i + 1) * (len(pts) - 1) / count))]
        objs.append(
            cyl_between(kit, f"{prefix}_{i:02d}", a, b, radius, material,
                        vertices=10)
        )
    return objs


def bake_ref(kit, ref):
    """Clear parent, bake transforms, remove the model root."""
    meshes = list(kit.model_objects(ref))
    for obj in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        bpy.ops.object.transform_apply(location=True, rotation=True,
                                       scale=True)
    for obj in list(ref.objects):
        if obj.type == "EMPTY" and obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    return meshes


def import_single(kit, model_id, name, location, size, rotation=(0, 0, 0),
                  align_data="base"):
    """Import a one-mesh CC0 model, bake it, join it, and name it.

    The Mint/Poly Pizza models are a single mesh with embedded textures.
    `size` is the longest side, as in `kit.model`; `align_data="base"` puts
    the lowest point on the floor at the requested location.
    """
    ref = kit.model(model_id, location=location, size=size,
                    rotation=rotation, align_data=align_data, center=True)
    obj = kit.join(bake_ref(kit, ref), name)
    kit.origin_to(obj, kit.bbox_center(obj))
    return obj


def tint(obj, image=None, metallic=None, roughness=None):
    """Give a model a pre-tinted albedo texture and optional PBR values.

    The Mint studio textures are intentionally bright. Multiplying them in
    Blender with a MixRGB does not survive the glTF exporter, so the tinted
    JPEGs in `assets/tinted/` are generated once (same UVs, same detail) and
    swapped into the material's image node here. `image=None` only sets PBR.
    """
    img = None
    if image is not None:
        img = bpy.data.images.load(str(image), check_existing=True)
        img.colorspace_settings.name = "sRGB"
    stack = [obj]
    while stack:
        node = stack.pop()
        stack.extend(node.children)
        if node.type != "MESH":
            continue
        for m in node.data.materials:
            if not m or not m.use_nodes:
                continue
            bsdf = next((n for n in m.node_tree.nodes
                         if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf is None:
                continue
            base = bsdf.inputs.get("Base Color")
            if img is not None and base is not None and base.is_linked:
                src = base.links[0].from_node
                if src.type == "TEX_IMAGE":
                    src.image = img
            if metallic is not None:
                bsdf.inputs["Metallic"].default_value = metallic
            if roughness is not None:
                bsdf.inputs["Roughness"].default_value = roughness


def import_model(kit, model_id, location, size, rotation=(0, 0, 0),
                 align_data="base", center=True, names=None):
    ref = kit.model(
        model_id, location=(0.0, 0.0, 0.0), size=size,
        rotation=rotation, align_data=align, center=center,
    )
    meshes = bake_ref(kit, ref)
    delta = Vector(location)
    for obj in meshes:
        obj.location += delta
    if names:
        for obj in meshes:
            target = names.get(obj.name)
            if target is None:
                print(f"[WARN] unmapped {model_id} mesh: {obj.name!r}")
            else:
                name_part(obj, target)
    bpy.context.view_layer.update()
    return meshes


# ------------------------------------------------------------
# Breakers (imported MCB / RCBO -> body + separate toggle)
# ------------------------------------------------------------
def import_breaker(kit, model_id, stem, x, y, z, toggle_source,
                   body_name=None, toggle_name=None):
    """Import a real-size DIN breaker; split the toggle for a hinge pivot.

    The imported front face is -Y. The body is every non-toggle mesh joined
    into one stable object; the toggle keeps its own object so the shot can
    rotate it around the hinge.
    """
    ref = kit.model(
        model_id, location=(0.0, 0.0, 0.0), size=0.088,
        rotation=(0.0, 0.0, 0.0), align_data="none", center=False,
    )
    meshes = bake_ref(kit, ref)
    toggles = [o for o in meshes if o.name == toggle_source]
    if len(toggles) != 1:
        raise SystemExit(
            f"ERROR: {model_id}: expected one {toggle_source!r}, "
            f"found {[o.name for o in toggles]}"
        )
    body_parts = [o for o in meshes if o not in toggles]
    body = kit.join(body_parts, body_name or f"{stem}_Body")
    toggle = toggles[0]
    name_part(toggle, toggle_name or f"{stem}_Toggle")

    for obj in (body, toggle):
        obj.location.x += x
        obj.location.y += y
        obj.location.z += z
    bpy.context.view_layer.update()

    # Hinge at the lower/front edge of the toggle, inside the bbox by 1 mm.
    lo, hi = bounds(toggle)
    hinge = ((lo[0] + hi[0]) / 2, lo[1] + 0.001, lo[2] + 0.001)
    kit.origin_to(toggle, hinge)
    kit.origin_to(body, kit.bbox_center(body))
    return body, toggle


# ------------------------------------------------------------
# Panel ammeter (real 96 x 96 mm analogue panel meter)
# ------------------------------------------------------------
def build_panel_ammeter(kit, m, prefix, body_center, size=0.101):
    """Import the real 0-50 A panel meter, split the needle, place it.

    The source faces -Y. The needle is separated from its pivot cap and zero
    adjuster so the shot can rotate only the pointer. The dial stays fixed.
    """
    ref = kit.model("ammeter", location=(0.0, 0.0, 0.0), size=size,
                    align_data="none", center=False)
    meshes = bake_ref(kit, ref)

    # Swap the printed 0-50 A dial for the repainted 0-25 A face. The mesh,
    # UVs, pointer pivot and red mark are untouched, so the existing needle
    # calibration only needs its labels remapped (see s2.js).
    if not DIAL_25A.is_file():
        raise SystemExit(f"ERROR: repainted dial missing: {DIAL_25A}")
    dial_img = bpy.data.images.load(str(DIAL_25A), check_existing=True)
    dial_img.colorspace_settings.name = "sRGB"
    dial = next(o for o in meshes if o.name.startswith("Dial"))
    for mat in dial.data.materials:
        if not mat or not mat.use_nodes:
            continue
        for node in mat.node_tree.nodes:
            if node.type == "TEX_IMAGE":
                node.image = dial_img

    # The source window is a 20%-white alpha pane. Over the cream dial it
    # turns the black print and needle into soft grey, which is unreadable in
    # the S04/S05 close-up. A real meter's glass is clear; drop the pane so
    # the printed 0-50 A scale and the pointer stay black and crisp.
    windows = [o for o in meshes if o.name.lower().startswith("window")]
    for obj in windows:
        meshes.remove(obj)
        bpy.data.objects.remove(obj, do_unlink=True)

    # Normalize: centre XY, base at z=0. The source origin is not guaranteed
    # to sit at the meter centre, so measure the actual meshes.
    lo = [float("inf")] * 3
    hi = [float("-inf")] * 3
    for obj in meshes:
        blo, bhi = bounds(obj)
        for i in range(3):
            lo[i] = min(lo[i], blo[i])
            hi[i] = max(hi[i], bhi[i])
    shift = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    for obj in meshes:
        obj.location += shift
    bpy.context.view_layer.update()

    pointer = next(o for o in meshes if o.name.startswith("Pointer"))
    bpy.ops.object.select_all(action="DESELECT")
    pointer.select_set(True)
    bpy.context.view_layer.objects.active = pointer
    bpy.ops.mesh.separate(type="LOOSE")
    pointer_parts = [o for o in bpy.data.objects if o.type == "MESH"
                     and (o.name == pointer.name
                          or o.name.startswith(pointer.name + "."))]
    if not pointer_parts:
        pointer_parts = [pointer]

    def diag(o):
        blo, bhi = bounds(o)
        return (Vector(bhi) - Vector(blo)).length

    dial = next(o for o in meshes if o.name.startswith("Dial"))
    dc = Vector(kit.bbox_center(dial))
    dlo, dhi = bounds(dial)

    # The real pivot is the small bearing ring about 15 mm above the dial's
    # bottom edge, not the dial's bounding-box centre. Rotating around the
    # centre makes the pointer sweep like a slash across the face. Pick the
    # small loose part nearest that bearing centre; the zero adjuster sits
    # lower and well to the side, so it cannot win.
    bearing = Vector((dc[0], 0.0, dlo[2] + 0.015))
    small = [o for o in pointer_parts if diag(o) < 0.012] or pointer_parts
    pivot_cap = min(
        small, key=lambda o: (Vector(kit.bbox_center(o)) - bearing).length)
    pc = Vector(kit.bbox_center(pivot_cap))

    # The pointer mesh is modelled as several long layers plus a pivot cap
    # and zero adjuster. Keeping only one long layer in the needle leaves
    # the others fixed in the body and reads as a second needle/crack on the
    # dial. Join every long layer into the moving needle.
    needle_parts = [o for o in pointer_parts if diag(o) > 0.02]
    if not needle_parts:
        needle_parts = [max(pointer_parts, key=diag)]
    needle = kit.join(needle_parts, f"{prefix}_Needle")
    name_part(needle, f"{prefix}_Needle")
    # A black pointer, not the imported texture lifted to grey by the stage
    # key. This is the one line the viewer tracks from 10 A to 50 A.
    needle.data.materials.clear()
    needle.data.materials.append(m.text_dark)
    for poly in needle.data.polygons:
        poly.material_index = 0

    body_parts = [o for o in meshes if o not in pointer_parts] + [
        o for o in pointer_parts if o not in needle_parts
    ]
    body = kit.join(body_parts, f"{prefix}_Body")
    kit.origin_to(body, kit.bbox_center(body))

    # The needle is a flat 2D part; the dial centre is a few mm behind its
    # plane. Put the pivot on the needle plane at the dial's x/z centre.
    nlo, nhi = bounds(needle)
    pivot = Vector((pc[0], (nlo[1] + nhi[1]) / 2, pc[2]))
    kit.origin_to(needle, tuple(pivot))

    body_center = Vector(body_center)
    body_bc = Vector(kit.bbox_center(body))
    delta = body_center - body_bc
    for obj in (body, needle):
        obj.location += delta

    kit.origin_to(needle, tuple(pivot + delta))
    bpy.context.view_layer.update()
    return body, needle


# ------------------------------------------------------------
# House
# ------------------------------------------------------------
def build_panel(kit, m):
    """The real 6-way board, with our three 2P MCBs and a panel ammeter.

    The source board is already in metres and faces -Y. Its cabinet back is
    the local origin plane, so the root sits on the wall.
    """
    ref = kit.model("distribution_board", location=(0.0, 0.0, 0.0),
                    size=0.577, align_data="none", center=False)
    meshes = bake_ref(kit, ref)

    def pick(*keys, exclude=()):
        hits = [o for o in meshes
                if all(k.lower() in o.name.lower() for k in keys)
                and not any(e.lower() in o.name.lower() for e in exclude)]
        if not hits:
            raise SystemExit(f"ERROR: board part not found: {keys}")
        return hits

    cabinet = pick("Distribution board cabinet")
    # The source door is the real sheet-steel cover. It is shown open in the
    # model; keep it as a separate part so the film can close it at the hook /
    # seam and open it when the narration first says "MCB" (S03).
    door_parts = [o for o in meshes if o.name.lower().startswith("door")]
    door_knuckles = [o for o in meshes if "door knuckle" in o.name.lower()]
    hinge_parts = [o for o in meshes if "hinge" in o.name.lower()
                   and o not in door_knuckles and o not in door_parts]
    earth = pick("earth bar") + pick("earth bar screw") + pick(
        "earth bar standoff")
    neutral = pick("neutral bar") + pick("neutral bar screw") + pick(
        "neutral bar standoff")
    incomer = pick("incomer main switch")
    rail = pick("DIN rail 1")

    # Hinge axis and closing angle from the real hardware. The door is shown
    # open in the source; rotate it around the vertical hinge by the angle of
    # the lock relative to +X to put it back on the cabinet front.
    pin = next(o for o in hinge_parts if "pin" in o.name.lower())
    p_lo, p_hi = bounds(pin)
    hinge_x = (p_lo[0] + p_hi[0]) / 2
    hinge_y = (p_lo[1] + p_hi[1]) / 2
    lock = next(o for o in door_parts if "lock" in o.name.lower())
    lock_c = Vector(kit.bbox_center(lock))
    close_angle = -math.atan2(lock_c.y - hinge_y, lock_c.x - hinge_x)

    remove = []
    remove += [o for o in meshes if "gland" in o.name.lower()]
    remove += [o for o in meshes if o.name.lower().startswith("way ")]
    remove += [o for o in meshes if "comb" in o.name.lower()]
    remove += pick("DIN rail 2")
    remove_names = {o.name for o in set(remove)}
    meshes = [o for o in meshes if o.name not in remove_names]
    for name in remove_names:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)

    cabinet = kit.join(cabinet + hinge_parts, "Panel_Cabinet")
    cover = kit.join(door_parts + door_knuckles, "Panel_Cover")
    cover_center = kit.bbox_center(cover)
    kit.origin_to(cover, (hinge_x, hinge_y, cover_center[2]))
    cover.rotation_mode = "XYZ"
    cover.rotation_euler[2] = close_angle
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    cover.select_set(True)
    bpy.context.view_layer.objects.active = cover
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    earth = kit.join(earth, "Panel_Earth_Bar")
    neutral = kit.join(neutral, "Panel_Neutral_Bar")
    incomer = kit.join(incomer, "Panel_Main_Switch")
    rail = kit.join(rail, "Panel_DIN_Rail")
    for o in (cabinet, earth, neutral, incomer, rail):
        kit.origin_to(o, kit.bbox_center(o))

    panel_parts = [cabinet, cover, earth, neutral, incomer, rail]
    root = kit.empty("Panel_Root")
    kit.parent_all(panel_parts, root)
    root.location = (PANEL_X, PANEL_Y, PANEL_Z)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for o in panel_parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = panel_parts[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.data.objects.remove(root, do_unlink=True)

    # Put the cover pivot on the real left hinge, in final world space. The
    # closing rotation above is already baked into the mesh, so this is only
    # the animation pivot used by Three.js.
    c_lo, c_hi = bounds(cover)
    target_pivot = (c_lo[0] + 0.001, (c_lo[1] + c_hi[1]) / 2,
                    (c_lo[2] + c_hi[2]) / 2)
    kit.origin_to(cover, target_pivot)

    # Three 2P MCBs on the source DIN rail, under the labels.
    rail_z = PANEL_Z + 0.399
    rail_y = PANEL_Y - 0.041
    for x, label in zip((-0.010, 0.030, 0.070),
                        ("Tamu", "Kamar", "Mandi")):
        body, toggle = import_breaker(
            kit, "mcb", f"Panel_MCB_{label}", PANEL_X + x, rail_y, rail_z,
            "Linked_toggle_handles",
            body_name=f"Panel_MCB_{label}_Body",
            toggle_name=f"Panel_MCB_{label}_Toggle",
        )
        # A white label strip above the breaker row, with black 3D text.
        # It must clear the toggle: at rail_z+0.053 it sits on the breaker
        # face and reads as a floating comb.
        plate = box(kit, f"Panel_LabelPlate_{label}", (0.034, 0.002, 0.011),
                    (PANEL_X + x, PANEL_Y - 0.070, rail_z + 0.112),
                    m.offwhite, bevel=0.001)
        text = kit.text(label.upper(),
                        (PANEL_X + x - 0.012, PANEL_Y - 0.074,
                         rail_z + 0.108),
                        m.text_dark, size=0.0075,
                        rot=(math.radians(90), 0, 0))
        name_part(text, f"Panel_Label_{label}")
        kit.origin_to(text, kit.bbox_center(text))

    # A real comb busbar above the breakers, with copper pins into the top
    # terminals. Put the bar on the breaker front plane so it is visible from
    # the room, and let the pins bridge down into the top terminals.
    box(kit, "Panel_Busbar", (0.130, 0.004, 0.006),
        (PANEL_X + 0.030, PANEL_Y - 0.110, rail_z + 0.094),
        m.copper, bevel=0.001)
    for i, x in enumerate((-0.010, 0.030, 0.070)):
        box(kit, f"Panel_Busbar_Pin_{i}", (0.005, 0.004, 0.018),
            (PANEL_X + x, PANEL_Y - 0.110, rail_z + 0.086), m.copper)

    # The ammeter sits below the breakers, inside the cabinet. It must clear
    # the closed door: at the old depth its black bezel pressed through the
    # sheet-steel cover and read as a black square on the hook. Recess it
    # 28 mm behind the door back face; the open-panel close-ups still see it
    # straight on.
    build_panel_ammeter(kit, m, "Panel_Meter",
                        (PANEL_X, PANEL_Y - 0.052, 1.300))


def build_house(kit, m):
    m = SimpleNamespace(**m)
    # --- shell ---------------------------------------------------------
    box(kit, "Floor", (HOUSE_W, FLOOR_DEPTH, 0.040),
        (HOUSE_CX, FLOOR_CY, -0.018), m.floor)
    box(kit, "Back_Wall", (HOUSE_W, 0.080, WALL_H),
        (HOUSE_CX, 0.84, WALL_H / 2), m.wall)
    box(kit, "Left_Wall", (0.080, FLOOR_DEPTH, WALL_H),
        (LEFT_WALL_X, FLOOR_CY, WALL_H / 2), m.wall)
    box(kit, "Partition", (0.060, FLOOR_DEPTH, WALL_H),
        (0.0, FLOOR_CY, WALL_H / 2), m.wall)
    box(kit, "Baseboard_Back", (HOUSE_W - 0.02, 0.020, 0.070),
        (HOUSE_CX, 0.785, 0.045), m.trim)
    box(kit, "Baseboard_Left", (0.020, FLOOR_DEPTH - 0.02, 0.070),
        (LEFT_WALL_X + 0.035, FLOOR_CY, 0.045), m.trim)
    box(kit, "Rug_Living", (1.70, 1.45, 0.006), (LIVING_X, -0.35, 0.005),
        m.rug, bevel=0.01)
    box(kit, "Rug_Bedroom", (0.70, 0.42, 0.006), (0.62, 0.30, 0.005),
        m.rug_b, bevel=0.01)

    # --- living room ---------------------------------------------------
    # Real CC0 furniture replaces the old boxes. The sofa faces the TV, the
    # coffee table sits between them, and the AC + rice cooker make the
    # "banyak elektronik" load read as a real household.
    sofa = import_single(kit, "sofa", "Sofa", (LIVING_X, -0.55, 0.0),
                         1.72, rotation=(0, 0, math.pi))
    tint(sofa, TINTED / "sofa-base.jpg", roughness=0.92)
    coffee = import_single(kit, "coffee_table", "Coffee_Table",
                           (LIVING_X, 0.12, 0.0), 0.92)
    tint(coffee, TINTED / "coffee_table-base.jpg", roughness=0.62)
    coffee_top = bounds(coffee)[1][2]

    cabinet = import_single(kit, "tv_cabinet", "TV_Cabinet",
                            (LIVING_X, 0.68, 0.0), 1.10)
    tint(cabinet, TINTED / "tv_cabinet-base.jpg", roughness=0.65)
    cabinet_top = bounds(cabinet)[1][2]

    # The Mint TV is a closed model with a soundbar that projects ~7 cm in
    # front of the convex display. A flat plane at the bbox front (the old
    # build) floated in front of the bezel and covered the bottom bar. Rotate
    # the TV 180° so the display faces the room, then author a shallow curved
    # panel on the real display surface. The screen is the only material the
    # shots animate.
    tv = import_single(kit, "tv", "TV", (LIVING_X, 0.64, cabinet_top),
                       0.98, rotation=(0, 0, math.pi))
    # The Mint body is 20.8 cm deep; from the 3/4 hook its side/top faces
    # read as a thick, asymmetric bezel. Slim it to a realistic ~6 cm panel
    # so the visible border is set by the screen inset, not the body depth.
    bpy.ops.object.select_all(action="DESELECT")
    tv.select_set(True)
    bpy.context.view_layer.objects.active = tv
    tv.scale.y = 0.30
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    tv_lo, tv_hi = bounds(tv)
    tv_w = tv_hi[0] - tv_lo[0]
    tv_h = tv_hi[2] - tv_lo[2]
    tv_depth = tv_hi[1] - tv_lo[1]
    # The real display is 7 cm behind the soundbar. Place a clean emissive
    # panel 4 mm in front of the centre of the screen surface, not at the
    # bbox front: the bezel/soundbar hid or floated the old plane. The panel
    # is inset (95% width, 80% height) so the left/top/right bezel is as thin
    # as the bottom bar; its small depth offset at the curved edges is hidden
    # by the black frame at the hook angle.
    box(kit, "TV_Screen", (0.95 * tv_w, 0.002, 0.80 * tv_h),
        (LIVING_X, tv_lo[1] + 0.344 * tv_depth - 0.004,
         tv_lo[2] + 0.56 * tv_h), m.screen_blue)

    # Wall-mounted split AC above the TV. The Mint model's vent faces -Y,
    # exactly the room; a tiny emissive LED on the right is the "on" cue.
    ac = import_single(kit, "ac", "AC", (LIVING_X, 0.74, 1.90), 0.88)
    tint(ac, roughness=0.55)
    ac_lo, ac_hi = bounds(ac)
    box(kit, "AC_LED", (0.008, 0.002, 0.004),
        (ac_hi[0] - 0.10, ac_lo[1] - 0.001, (ac_lo[2] + ac_hi[2]) / 2),
        m.led_green)

    # Rice-cooker table: the same CC0 side table used at the bed, scaled down
    # and placed right of the TV cabinet, against the partition.
    side = import_single(kit, "nightstand", "Side_Table_Living",
                         (SIDE_TABLE_X, 0.66, 0.0), 0.38)
    tint(side, roughness=0.60)
    side_top = bounds(side)[1][2]
    rice = import_single(kit, "rice_cooker", "Rice_Cooker",
                         (SIDE_TABLE_X, 0.66, side_top), 0.28)
    tint(rice, roughness=0.38)
    rice_lo, rice_hi = bounds(rice)
    box(kit, "Rice_Cooker_LED", (0.006, 0.002, 0.006),
        (rice_lo[0] + 0.38 * (rice_hi[0] - rice_lo[0]),
         rice_lo[1] - 0.001,
         rice_lo[2] + 0.47 * (rice_hi[2] - rice_lo[2])),
        m.led_red)

    # Laptop and phone on the coffee table. The old x offset hung the laptop
    # 8 cm over the table's left edge; move it toward the centre and add a
    # lit display that follows the open lid (17.6° back, yawed 10°).
    laptop = import_single(kit, "laptop", "Laptop",
                           (LIVING_X - 0.20, 0.12, coffee_top),
                           0.34, rotation=(0, 0, math.radians(10)))
    lap_lo, lap_hi = bounds(laptop)
    # Source display centre relative to the model bbox, scaled and yawed:
    # (0.0006, 0.140, 0.057) -> (-0.024, 0.138, 0.057) after the 10° turn.
    lap_screen = laptop.matrix_world @ Vector((-0.0243, 0.138, 0.057))
    # The lid front is 0.3358 x 0.2369 m. A 0.320 m panel leaves a 7.9 mm
    # side bezel. The bottom hinge makes an equal margin look thinner than the
    # sides, so trim 2 mm more from the bottom with the top edge fixed.
    up = Vector((-0.0525, 0.2978, 0.9532))
    normal = Vector((0.1655, -0.9387, 0.3024))
    lap_center = lap_screen + up * -0.0518 + normal * 0.004
    box(kit, "Laptop_Screen", (0.320, 0.002, 0.2162),
        (lap_center.x, lap_center.y, lap_center.z),
        m.screen_blue, rot=(math.radians(-17.6), 0, math.radians(10)))
    box(kit, "Laptop_LED", (0.004, 0.002, 0.002),
        (lap_lo[0] + 0.16 * (lap_hi[0] - lap_lo[0]),
         lap_lo[1] - 0.001, coffee_top + 0.012),
        m.led_green)

    box(kit, "Phone_Living", (0.052, 0.095, 0.008),
        (LIVING_X + 0.30, 0.24, coffee_top + 0.004),
        m.dark, rot=(0, 0, math.radians(-22)))
    box(kit, "Phone_Screen", (0.045, 0.086, 0.002),
        (LIVING_X + 0.30, 0.24, coffee_top + 0.009),
        m.screen_blue_b, rot=(0, 0, math.radians(-22)))

    box(kit, "Router_Body", (0.12, 0.09, 0.035),
        (LIVING_X + 0.45, 0.69, cabinet_top + 0.018),
        m.dark, bevel=0.006)
    for i, x in enumerate((LIVING_X + 0.41, LIVING_X + 0.45,
                           LIVING_X + 0.49)):
        box(kit, f"Router_LED_{i}", (0.006, 0.003, 0.004),
            (x, 0.645, cabinet_top + 0.035), m.led_green)

    # --- bedroom -------------------------------------------------------
    # A real single bed at real size: 1.08 x 2.06 m, headboard against the
    # back wall. The source materials, duvet, pillow, and frame are kept.
    ref = kit.model("single_bed", location=(BED_X, BED_Y, 0.0),
                    size=BED_SIZE, align_data="base", center=True)
    bed = kit.join(bake_ref(kit, ref), "Bed")
    kit.origin_to(bed, kit.bbox_center(bed))

    # A real side table at the head of the bed, under the panel.
    ref = kit.model("nightstand", location=(TABLE_X, TABLE_Y, 0.0),
                    size=TABLE_SIZE, align_data="base", center=True)
    nightstand = kit.join(bake_ref(kit, ref), "Nightstand")
    kit.origin_to(nightstand, kit.bbox_center(nightstand))
    table_top = bounds(nightstand)[1][2]

    box(kit, "Book_0", (0.12, 0.08, 0.014),
        (TABLE_X - 0.030, TABLE_Y + 0.020, table_top + 0.007),
        m.book_red, bevel=0.003, rot=(0, 0, math.radians(12)))
    box(kit, "Book_1", (0.10, 0.07, 0.011),
        (TABLE_X - 0.025, TABLE_Y + 0.025, table_top + 0.019),
        m.book_blue, bevel=0.003, rot=(0, 0, math.radians(12)))

    # --- ceiling pendant -------------------------------------------------
    # The imported pendant is split by material: the globe is the practical,
    # the metal body is the cap/rod. It hangs from the ceiling over the table.
    ref = kit.model("ceiling_lamp", location=(LAMP_X, LAMP_Y, LAMP_BOTTOM),
                    size=(0.30, 0.30, 0.62), align_data="base", center=True)
    lamp_meshes = bake_ref(kit, ref)
    lamp_obj = next(o for o in lamp_meshes if o.type == "MESH")
    bpy.ops.object.select_all(action="DESELECT")
    lamp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lamp_obj
    bpy.ops.mesh.separate(type="MATERIAL")
    parts = [o for o in bpy.data.objects if o.type == "MESH"
             and (o.name == lamp_obj.name or o.name.startswith(lamp_obj.name))]
    globe_parts = []
    body_parts = []
    for o in parts:
        mats = [m.name for m in o.data.materials if m]
        (globe_parts if any("globe" in n or "glass" in n for n in mats)
         else body_parts).append(o)
    lamp_globe = kit.join(globe_parts, "Lamp_Globe")
    lamp_body = kit.join(body_parts, "Lamp_Body")

    # The imported pendant includes a long black cable and ceiling canopy
    # between the metal cap and the rose. Split the body into loose parts and
    # keep only the cap: the room gets a clean shade, not a hanging cable.
    bpy.ops.object.select_all(action="DESELECT")
    lamp_body.select_set(True)
    bpy.context.view_layer.objects.active = lamp_body
    bpy.ops.mesh.separate(type="LOOSE")
    body_loose = [o for o in bpy.data.objects if o.type == "MESH"
                  and (o.name == lamp_body.name
                       or o.name.startswith(lamp_body.name))]
    cap_parts = [o for o in body_loose
                 if bounds(o)[1][2] <= LAMP_CAP + 0.01]
    if not cap_parts:
        raise SystemExit("ERROR: lamp cap not found after loose split")
    for o in body_loose:
        if o not in cap_parts:
            bpy.data.objects.remove(o, do_unlink=True)
    lamp_body = kit.join(cap_parts, "Lamp_Body")

    for mat in lamp_globe.data.materials:
        if mat and mat.use_nodes:
            bsdf = mat.node_tree.nodes.get("Principled BSDF")
            if bsdf:
                bsdf.inputs["Emission Color"].default_value = (
                    1.0, 0.72, 0.40, 1.0)
                bsdf.inputs["Emission Strength"].default_value = 1.0
    # A short off-white stem, not a black cable. It bridges the cap to the
    # ceiling rose and leaves the pendant visually light.
    cyl(kit, "Lamp_Rod", 0.0070, 2.294 - LAMP_CAP,
        (LAMP_X, LAMP_Y, (2.294 + LAMP_CAP) / 2), m.offwhite, vertices=16)
    cyl(kit, "Ceiling_Rose", 0.040, 0.016,
        (LAMP_X, LAMP_Y, 2.294), m.offwhite, vertices=32)

    # --- back-wall distribution panel, left of the bed ------------------
    # The real 6-way board: cabinet, DIN rail, earth/neutral bars, main
    # switch, our three 2P MCBs, and the real panel ammeter.
    build_panel(kit, m)

    # --- wall socket -----------------------------------------------------
    # The branch circuit is inside the wall, so only the socket plate is
    # visible. No surface cable, clips, or gland lead enters the room.
    box(kit, "Wall_Socket_Plate", (0.080, 0.012, 0.120),
        (0.320, 0.793, 0.620), m.offwhite, bevel=0.004)
    box(kit, "Wall_Socket_Slot_0", (0.012, 0.004, 0.020),
        (0.320, 0.786, 0.635), m.dark)
    box(kit, "Wall_Socket_Slot_1", (0.012, 0.004, 0.020),
        (0.320, 0.786, 0.605), m.dark)

    # --- hand + sleeve --------------------------------------------------
    # The Mint hand is a single textured mesh (no rig, no control sphere).
    # It enters from the right, palm toward the camera, fingers pointing at
    # the pendant cap. A real cuff hides the flat wrist cap.
    hand_ref = kit.model("hand", location=(0.0, 0.0, 0.0), size=0.210,
                         align_data="none", center=False)
    hand_meshes = bake_ref(kit, hand_ref)
    hand = max(hand_meshes, key=lambda o: (
        (Vector(bounds(o)[1]) - Vector(bounds(o)[0])).length))
    name_part(hand, "Hand")
    for obj in list(bpy.data.objects):
        if obj.type == "EMPTY":
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.view_layer.update()

    lo, hi = bounds(hand)
    axis = max(range(3), key=lambda i: hi[i] - lo[i])
    center = (Vector(lo) + Vector(hi)) / 2
    wrist = Vector(center)
    wrist[axis] = lo[axis] + 0.012
    kit.origin_to(hand, tuple(wrist))

    target_dir = (Vector(SOCKET) - Vector(WRIST)).normalized()
    hand.rotation_mode = "QUATERNION"
    # Local +Z runs wrist -> fingers. Local +Y is the back of the hand, so
    # the palm faces -Y, toward the camera. This keeps all five fingers
    # silhouetted against the dark cap instead of a wrist stub.
    hand.rotation_quaternion = target_dir.to_track_quat("Z", "Y")
    hand.location = WRIST
    bpy.context.view_layer.update()

    # A tapered sleeve + folded cuff; the hand's wrist cap sits inside it.
    cuff_center = Vector(WRIST) + target_dir * 0.020
    cyl_between(kit, "Arm_Sleeve", ARM_END, cuff_center,
                0.052, m.sleeve, vertices=24)
    cyl_between(kit, "Sleeve_Cuff", cuff_center,
                Vector(WRIST) + target_dir * 0.004,
                0.047, m.sleeve_light, vertices=24)
    cyl_between(kit, "Sleeve_Fold",
                cuff_center - target_dir * 0.003,
                cuff_center + target_dir * 0.003,
                0.050, m.sleeve_light, vertices=24)

    # The old blue leak path (lamp -> hand -> floor) is deliberately gone.
    # The shock is sold by the yellow contact flash + hand shake + SFX, not
    # by a drawn current line. Keep the wet floor as set dressing only.

    # A tiny spark at the pendant cap in the hook, hidden at the seam.
    for i, (dx, dy, dz) in enumerate(((0.020, 0.0, 0.012),
                                      (-0.018, 0.004, 0.018),
                                      (0.004, 0.018, 0.024))):
        cyl_between(kit, f"Socket_Spark_{i}",
                    (SOCKET[0], SOCKET[1], SOCKET[2] + 0.006),
                    (SOCKET[0] + dx, SOCKET[1] + dy, SOCKET[2] + 0.006 + dz),
                    0.0016, m.spark, vertices=6)

    # --- wet floor ------------------------------------------------------
    cyl(kit, "Puddle_0", 0.28, 0.004, (1.10, 0.06, 0.004), m.water,
        vertices=64)
    cyl(kit, "Puddle_1", 0.18, 0.004, (0.98, 0.12, 0.004), m.water,
        vertices=64)
    cyl(kit, "Puddle_2", 0.15, 0.004, (1.28, 0.12, 0.004), m.water,
        vertices=64)
    cyl(kit, "Glass_Tipped", 0.035, 0.095, (1.05, 0.02, 0.037), m.glass,
        vertices=32, rot=(0, math.radians(90), math.radians(20)))
    cyl(kit, "Glass_Water", 0.028, 0.070, (1.05, 0.02, 0.037), m.water,
        vertices=32, rot=(0, math.radians(90), math.radians(20)))



# ------------------------------------------------------------
# Product set
# ------------------------------------------------------------
def build_product(kit, m):
    m = SimpleNamespace(**m)
    box(kit, "Plate", (1.40, 0.90, 0.040), (0.0, 0.0, -0.018),
        m.plate, bevel=0.012)
    box(kit, "Rail_Base", (0.900, 0.035, 0.006), (-0.10, RAIL_Y, RAIL_Z),
        m.rail)
    box(kit, "Rail_Top", (0.900, 0.006, 0.030), (-0.10, RAIL_Y - 0.014,
                                                 RAIL_Z + 0.012), m.rail)
    box(kit, "Rail_Lip", (0.900, 0.026, 0.006), (-0.10, RAIL_Y - 0.020,
                                                 RAIL_Z - 0.010), m.rail)
    box(kit, "Plinth", (0.110, 0.110, 0.040), (MCB_X, 0.0, 0.140), m.plinth,
        bevel=0.006)

    import_breaker(kit, "mcb", "MCB", MCB_X, 0.0, DEV_Z,
                   "Linked_toggle_handles")
    import_breaker(kit, "rcbo", "RCBO", RCBO_X, RCBO_Y, DEV_Z,
                   "Toggle_handle")

    # --- real panel ammeter directly below the MCB ---------------------
    # Same instrument as the house panel. The meter top almost touches the
    # MCB bottom through a gasket; the stand is a vertical backboard, not a
    # separate pedestal in front of the wall.
    box(kit, "Ammeter_Stand", (0.100, 0.080, 0.057),
        (MCB_X, 0.005, 0.0285), m.plinth, bevel=0.003)
    build_panel_ammeter(kit, m, "Ammeter", (MCB_X, 0.005, 0.105))
    box(kit, "Ammeter_Gasket", (0.100, 0.030, 0.006),
        (MCB_X, 0.005, 0.156), m.plinth, bevel=0.001)
    # --- GFCI: real MCB body + test/reset face buttons -----------------
    # A GFCI breaker shares the MCB envelope. Keep the imported moulded
    # housing, terminals, and linked toggle; add only the two face buttons
    # and a small label that make it a residual device, not a plain MCB.
    import_breaker(
        kit, "mcb", "GFCI", GFCI_X, 0.0, DEV_Z, "Linked_toggle_handles",
        body_name="GFCI_Body", toggle_name="GFCI_Toggle",
    )
    cyl(kit, "GFCI_Test", 0.0045, 0.004,
        (GFCI_X + 0.010, -0.069, DEV_Z + 0.027), m.test_red,
        vertices=20, rot=(math.radians(90), 0, 0))
    text = kit.text("GFCI", (GFCI_X - 0.0065, -0.068, DEV_Z + 0.006),
                    m.text_dark, size=0.0065, rot=(math.radians(90), 0, 0))
    name_part(text, "GFCI_Label")
    kit.origin_to(text, kit.bbox_center(text))

    # --- ELCB: real DIN-rail RCD 2P (CC0) ------------------------------
    # The RCD already has a wide toggle, a test button, a trip indicator,
    # printed ratings, cage terminals, and a TH35 clip. No primitive shell.
    import_breaker(
        kit, "rcd", "ELCB", ELCB_X, 0.0, DEV_Z, "Wide_toggle_handle",
        body_name="ELCB_Body", toggle_name="ELCB_Toggle",
    )

    # --- RCBO interior: toroid + PCB + trip solenoid + earth path ------
    # The housing stays as a real shell; the shot opens a window in its
    # front cover. Everything below sits inside that shell: PCB at the
    # back, toroid around the two conductors, solenoid and earth terminal
    # at the bottom. No loose parts on the plate.
    # The shader cut has no wall thickness; this 3 mm lip gives the
    # opening a real edge and hides the hard discard line.
    # The lip is the cut edge of the 8.7 mm front cover: flush with the
    # cover face, not a separate cage standing proud of it. The window
    # starts 8 mm above the device bottom so the bottom bar is an edge, not
    # a rail under the whole face.
    box(kit, "RCBO_Window_Left", (0.003, 0.008, 0.074),
        (RCBO_X - 0.014, -0.0645, DEV_Z + 0.045), m.offwhite, bevel=0.0005)
    box(kit, "RCBO_Window_Right", (0.003, 0.008, 0.074),
        (RCBO_X + 0.014, -0.0645, DEV_Z + 0.045), m.offwhite, bevel=0.0005)
    box(kit, "RCBO_Window_Top", (0.031, 0.008, 0.003),
        (RCBO_X, -0.0645, DEV_Z + 0.082), m.offwhite, bevel=0.0005)
    box(kit, "RCBO_Window_Bottom", (0.031, 0.008, 0.003),
        (RCBO_X, -0.0645, DEV_Z + 0.008), m.offwhite, bevel=0.0005)

    box(kit, "RCBO_PCB", (0.030, 0.006, 0.060),
        (RCBO_X, -0.004, DEV_Z + 0.040), m.pcb)
    box(kit, "RCBO_Chip_0", (0.010, 0.003, 0.010),
        (RCBO_X - 0.008, -0.007, DEV_Z + 0.050), m.dark)
    box(kit, "RCBO_Chip_1", (0.008, 0.003, 0.008),
        (RCBO_X + 0.008, -0.007, DEV_Z + 0.030), m.dark)
    cyl(kit, "RCBO_Cap_0", 0.003, 0.008,
        (RCBO_X + 0.012, -0.006, DEV_Z + 0.050), m.dark_metal,
        vertices=16, rot=(math.radians(90), 0, 0))
    cyl(kit, "RCBO_Cap_1", 0.003, 0.008,
        (RCBO_X - 0.012, -0.006, DEV_Z + 0.030), m.dark_metal,
        vertices=16, rot=(math.radians(90), 0, 0))
    box(kit, "RCBO_Relay", (0.012, 0.008, 0.010),
        (RCBO_X + 0.011, -0.006, DEV_Z + 0.018), m.offwhite)
    sphere(kit, "RCBO_LED", 0.0018,
           (RCBO_X - 0.012, -0.010, DEV_Z + 0.018), m.led_blue)

    # The toroid lies in the horizontal plane so the two vertical
    # conductors really pass through its hole. A helical copper winding
    # follows the ferrite surface; the ring is not a plain plastic donut.
    torus(kit, "RCBO_Toroid", 0.0095, 0.0022,
          (RCBO_X, -0.046, DEV_Z + 0.044), m.toroid)
    toroid_winding(kit, "RCBO_Toroid_Coil", 0.0095, 0.0022,
                   (RCBO_X, -0.046, DEV_Z + 0.044), 6, m.copper,
                   wire=0.0005)

    # The conductors end above the DIN rail at DEV_Z+0.035; they do not
    # pierce the rail and read as croquet hoops under the device.
    cable(kit, "RCBO_Line_Conductor", [
        (RCBO_X - 0.004, -0.006, DEV_Z + 0.082),
        (RCBO_X - 0.004, -0.036, DEV_Z + 0.060),
        (RCBO_X - 0.004, -0.046, DEV_Z + 0.044),
        (RCBO_X - 0.004, -0.024, DEV_Z + 0.035),
    ], 0.0022, m.copper, samples=12)
    cable(kit, "RCBO_Neutral_Conductor", [
        (RCBO_X + 0.004, -0.006, DEV_Z + 0.082),
        (RCBO_X + 0.004, -0.036, DEV_Z + 0.060),
        (RCBO_X + 0.004, -0.046, DEV_Z + 0.044),
        (RCBO_X + 0.004, -0.024, DEV_Z + 0.035),
    ], 0.0022, m.copper, samples=12)

    # The trip solenoid: a dark coil body with copper end rings, and a
    # steel plunger that the shot drives upward at "jepret".
    coil = cyl(kit, "RCBO_Solenoid_Coil", 0.006, 0.022,
               (RCBO_X + 0.005, -0.040, DEV_Z + 0.012), m.solenoid,
               vertices=24)
    rings = []
    for i in range(5):
        rings.append(torus(kit, f"RCBO_Solenoid_Ring_{i}", 0.0062, 0.0009,
                          (RCBO_X + 0.005, -0.040,
                           DEV_Z + 0.004 + i * 0.004), m.copper))
    kit.join([coil] + rings, "RCBO_Solenoid_Coil")
    # Dark plunger so its travel is readable against the white shell.
    cyl(kit, "RCBO_Solenoid_Plunger", 0.0025, 0.014,
        (RCBO_X + 0.005, -0.046, DEV_Z + 0.027), m.dark_metal,
        vertices=16)

    # The RCBO's own earth terminal. The house PE conductor is inside the
    # wall, so no surface green/yellow cable is modelled here.
    box(kit, "RCBO_Earth_Terminal", (0.012, 0.010, 0.010),
        (RCBO_X + 0.005, -0.010, DEV_Z + 0.078), m.dark_metal, bevel=0.001)
    cyl(kit, "RCBO_Earth_Screw", 0.0022, 0.008,
        (RCBO_X + 0.005, -0.016, DEV_Z + 0.078), m.metal,
        vertices=12, rot=(math.radians(90), 0, 0))

    # A small red trip flag beside the RCBO lever, inside the window.
    # It is the unambiguous state cue in the 30 mA macro.
    box(kit, "RCBO_Trip_Flag", (0.008, 0.005, 0.014),
        (RCBO_X + 0.006, -0.052, DEV_Z + 0.065), m.red)

    # --- real hand for the verdict shot --------------------------------
    # The Mint hand is the same CC0 asset used in the hook. Import it into
    # the product set, put the pivot at the wrist, and turn the palm toward
    # the camera with the fingers up. The shot decides where it sits.
    ref = kit.model("hand", location=(0.0, 0.0, 0.0), size=0.140,
                    align_data="none", center=False)
    hand_meshes = bake_ref(kit, ref)
    hand = max(hand_meshes, key=lambda o: (
        (Vector(bounds(o)[1]) - Vector(bounds(o)[0])).length))
    name_part(hand, "Hand_Product")
    for obj in list(bpy.data.objects):
        if obj.type == "EMPTY":
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.view_layer.update()

    lo, hi = bounds(hand)
    axis = max(range(3), key=lambda i: hi[i] - lo[i])
    center = (Vector(lo) + Vector(hi)) / 2
    wrist = Vector(center)
    wrist[axis] = lo[axis] + 0.012
    kit.origin_to(hand, tuple(wrist))
    hand.rotation_mode = "QUATERNION"
    # Blender is Z-up: local +Z is wrist -> fingers, local +Y is the back
    # of the hand. With no rotation the fingers point up (+Z) and the palm
    # faces the product camera (-Y).
    hand.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
    hand.location = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    # A short dark cuff hides the scanned wrist cap. The hand is a diagram
    # gesture above the row, not an arm entering the frame, so it does not
    # need a long sleeve that would cover the devices.
    cuff = cyl_between(kit, "Hand_Product_Cuff",
                       (0.0, 0.0, -0.012), (-0.008, -0.002, -0.048),
                       0.024, m.sleeve_light, vertices=32)
    kit.origin_to(cuff, (0.0, 0.0, -0.012))

# ------------------------------------------------------------
# Build
# ------------------------------------------------------------
def build(kit, ctx):
    kit.world((0.84, 0.86, 0.90), 1.0)

    # --- palette -------------------------------------------------------
    m_floor = kit.material("Floor_Wood", (0.34, 0.26, 0.18), 0.55)
    m_wall = kit.material("Wall_Cream", (0.62, 0.60, 0.55), 0.88)
    m_trim = kit.material("Trim_Cream", (0.76, 0.74, 0.68), 0.62)
    m_rug = kit.material("Rug_Teal", (0.06, 0.13, 0.15), 0.92)
    m_rug_b = kit.material("Rug_Rust", (0.22, 0.10, 0.06), 0.92)
    m_sofa = kit.material("Sofa_Navy", (0.08, 0.11, 0.18), 0.88)
    m_sofa_light = kit.material("Sofa_Seat", (0.12, 0.16, 0.24), 0.86)
    m_cushion = kit.material("Cushion_Ochre", (0.42, 0.25, 0.08), 0.90)
    m_wood = kit.material("Wood", (0.30, 0.19, 0.10), 0.52)
    m_wood_dark = kit.material("Wood_Dark", (0.13, 0.08, 0.045), 0.55)
    m_dark = kit.material("Plastic_Dark", (0.025, 0.028, 0.034), 0.46)
    m_metal = kit.material("Metal_Alu", (0.48, 0.50, 0.53), 0.30,
                           metallic=0.80)
    m_dark_metal = kit.material("Metal_Dark", (0.10, 0.11, 0.13), 0.32,
                                metallic=0.70)
    m_offwhite = kit.material("Plastic_OffWhite", (0.80, 0.79, 0.74), 0.42)
    m_linen = kit.material("Linen_White", (0.72, 0.69, 0.62), 0.88)
    m_duvet = kit.material("Duvet_Blue", (0.18, 0.24, 0.32), 0.90)
    m_pillow = kit.material("Pillow_White", (0.78, 0.76, 0.70), 0.94)
    m_throw = kit.material("Throw_Slate", (0.26, 0.31, 0.36), 0.94)
    m_book_red = kit.material("Book_Red", (0.34, 0.06, 0.05), 0.72)
    m_book_blue = kit.material("Book_Blue", (0.05, 0.12, 0.28), 0.72)
    m_brass = kit.material("Brass", (0.72, 0.52, 0.20), 0.24,
                           metallic=0.92)
    m_copper = kit.material("Copper", (0.62, 0.28, 0.10), 0.28,
                            metallic=0.92)
    m_cable_white = kit.material("Cable_White", (0.74, 0.73, 0.68), 0.52)
    m_cable_blue = kit.material("Cable_Blue", (0.02, 0.055, 0.16), 0.55)
    m_cable_green = kit.material("Cable_Green", (0.010, 0.028, 0.016), 0.68)
    m_sleeve = kit.material("Sleeve_Teal", (0.04, 0.12, 0.14), 0.82)
    m_sleeve_light = kit.material("Sleeve_Cuff", (0.14, 0.25, 0.27), 0.84)
    m_water = kit.material("Water", (0.01, 0.045, 0.065), 0.06,
                           metallic=0.20)
    m_glass = kit.material("Glass", (0.30, 0.48, 0.52), 0.08,
                           metallic=0.10)
    m_panel = kit.material("Panel_Grey", (0.26, 0.28, 0.30), 0.62)
    m_panel_trim = kit.material("Panel_Trim", (0.18, 0.19, 0.21), 0.52)
    m_rail = kit.material("DIN_Rail", (0.22, 0.23, 0.25), 0.30,
                          metallic=0.75)
    m_text_dark = kit.material("Text_Dark", (0.015, 0.015, 0.018), 0.50)
    m_needle = kit.material("Needle_Red", (0.75, 0.04, 0.02), 0.34)
    m_red = kit.material("Red_Zone", (0.50, 0.03, 0.02), 0.40)
    m_plinth = kit.material("Plinth_Black", (0.03, 0.03, 0.035), 0.40)
    m_plate = kit.material("Plate_Silver", (0.55, 0.57, 0.60), 0.38,
                           metallic=0.55)
    m_gfci = kit.material("GFCI_Body", (0.78, 0.77, 0.72), 0.42)
    m_gfci_front = kit.material("GFCI_Front", (0.86, 0.85, 0.80), 0.38)
    m_elcb = kit.material("ELCB_Body", (0.28, 0.29, 0.31), 0.48)
    m_elcb_front = kit.material("ELCB_Front", (0.38, 0.39, 0.41), 0.44)
    m_toggle = kit.material("Toggle_Black", (0.02, 0.02, 0.025), 0.38)
    m_test_red = kit.material("Test_Red", (0.55, 0.04, 0.03), 0.40)
    m_text_light = kit.material("Text_Light", (0.86, 0.86, 0.82), 0.44)

    m_screen_blue = kit.emission("Screen_Blue", (0.10, 0.35, 0.85), 1.5)
    m_screen_blue_b = kit.emission("Screen_Blue_B", (0.08, 0.28, 0.70), 1.2)
    m_screen_cyan = kit.emission("Screen_Cyan", (0.10, 0.55, 0.80), 1.4)
    m_screen_cyan_b = kit.emission("Screen_Cyan_B", (0.08, 0.42, 0.62), 1.1)
    m_led_green = kit.emission("LED_Green", (0.10, 0.85, 0.35), 2.0)
    m_led_red = kit.emission("LED_Red", (1.00, 0.04, 0.02), 2.0)
    m_bulb = kit.emission("Bulb_Warm", (1.00, 0.72, 0.40), 3.0)
    m_leak = kit.emission("Leak_Blue", (0.08, 0.42, 1.00), 2.8)
    m_spark = kit.emission("Spark_Orange", (1.00, 0.32, 0.04), 4.0)
    m_green = kit.emission("Safe_Green", (0.06, 0.90, 0.30), 2.2)
    m_ring = kit.emission("Ring_Green", (0.02, 0.35, 0.06), 0.5)
    m_toroid = kit.material("Toroid_Ferrite", (0.025, 0.022, 0.020), 0.90,
                            metallic=0.08)
    m_ghost = kit.emission("Ghost_Line", (0.28, 0.38, 0.55), 0.6)
    m_life = kit.emission("Life_Green", (0.06, 0.85, 0.28), 2.2)
    m_earth = kit.material("Earth_Green", (0.03, 0.45, 0.04), 0.5,
                           emission=1.5)
    m_pcb = kit.material("PCB_Green", (0.018, 0.095, 0.045), 0.55)
    m_earth_cable = kit.material("Earth_Cable", (0.30, 0.42, 0.025), 0.62)
    m_earth_terminal = kit.material("Earth_Terminal", (0.03, 0.22, 0.05), 0.60)
    m_solenoid = kit.material("Solenoid_Copper", (0.45, 0.20, 0.06), 0.30,
                              metallic=0.85)
    m_led_blue = kit.emission("LED_Blue", (0.10, 0.38, 1.0), 2.0)

    # --- build both sets ----------------------------------------------
    before = set(bpy.data.objects)
    build_house(kit, dict(
        floor=m_floor, wall=m_wall, trim=m_trim, rug=m_rug, rug_b=m_rug_b,
        sofa=m_sofa, sofa_light=m_sofa_light, cushion=m_cushion,
        wood=m_wood, wood_dark=m_wood_dark, dark=m_dark, metal=m_metal,
        dark_metal=m_dark_metal,
        offwhite=m_offwhite, linen=m_linen, duvet=m_duvet, pillow=m_pillow,
        throw=m_throw,
        book_red=m_book_red, book_blue=m_book_blue, brass=m_brass,
        copper=m_copper, cable_white=m_cable_white, cable_blue=m_cable_blue,
        earth_cable=m_earth_cable, sleeve=m_sleeve, sleeve_light=m_sleeve_light,
        water=m_water, glass=m_glass, panel=m_panel,
        panel_trim=m_panel_trim, rail=m_rail, text_dark=m_text_dark,
        needle=m_needle, red=m_red, plinth=m_plinth,
        screen_blue=m_screen_blue, screen_blue_b=m_screen_blue_b,
        screen_cyan=m_screen_cyan, screen_cyan_b=m_screen_cyan_b,
        led_green=m_led_green, led_red=m_led_red, bulb=m_bulb, leak=m_leak,
        spark=m_spark, test_red=m_test_red,
    ))
    house_objects = [o for o in bpy.data.objects
                     if o not in before and o.type == "MESH"]

    before = set(bpy.data.objects)
    build_product(kit, dict(
        dark=m_dark, dark_metal=m_dark_metal, metal=m_metal,
        brass=m_brass, offwhite=m_offwhite, red=m_red, needle=m_needle,
        copper=m_copper, green=m_green, ring=m_ring,
        cable_green=m_cable_green,
        gfci=m_gfci,
        gfci_front=m_gfci_front, elcb=m_elcb, elcb_front=m_elcb_front,
        toggle=m_toggle, test_red=m_test_red, text_light=m_text_light,
        text_dark=m_text_dark,
        plate=m_plate, rail=m_rail, plinth=m_plinth, toroid=m_toroid,
        sleeve=m_sleeve, sleeve_light=m_sleeve_light,
        leak=m_leak, earth=m_earth, ghost=m_ghost, life=m_life,
        led_green=m_led_green, pcb=m_pcb, earth_cable=m_earth_cable,
        earth_terminal=m_earth_terminal, solenoid=m_solenoid,
        led_blue=m_led_blue,
    ))
    product_objects = [o for o in bpy.data.objects
                       if o not in before and o.type == "MESH"]

    # One transform parent per set: a shot can hide/show a whole set with one
    # node instead of touching 180 meshes.
    house_root = kit.empty("House_Root")
    product_root = kit.empty("Product_Root")
    kit.parent_all(house_objects, house_root)
    kit.parent_all(product_objects, product_root)
    bpy.context.view_layer.update()

    # --- pivots / roles / anchors -------------------------------------
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for obj in meshes:
        if obj.name.endswith("_Toggle"):
            continue
        if obj.name in {"Hand", "Hand_Product", "Hand_Product_Cuff"}:
            continue
        if obj.name in {"Ammeter_Needle", "Panel_Meter_Needle"}:
            continue
        if obj.name == "Panel_Cover":
            continue  # hinge pivot, not the bbox centre
        kit.origin_to(obj, kit.bbox_center(obj))

    for obj in meshes:
        kit.role(obj, "static")

    # RCBO body is the ghost in the mechanism shot; metadata only.
    bpy.data.objects["RCBO_Body"].name = "RCBO_Body"
    kit.role(bpy.data.objects["RCBO_Body"], "ghost")

    def anchor(name, key, point):
        kit.anchor(bpy.data.objects[name], key, point)

    anchor("Lamp_Globe", "glow", (LAMP_X, LAMP_Y, LAMP_BOTTOM + 0.15))
    anchor("Lamp_Body", "socket", (LAMP_X, LAMP_Y, LAMP_CAP))
    for label in ("Tamu", "Kamar", "Mandi"):
        toggle = bpy.data.objects[f"Panel_MCB_{label}_Toggle"]
        anchor(f"Panel_MCB_{label}_Body", "toggle",
               tuple(kit.bbox_center(toggle)))
    anchor("Panel_Meter_Body", "face",
           tuple(kit.bbox_center(bpy.data.objects["Panel_Meter_Body"])))
    anchor("Ammeter_Body", "needle",
           tuple(kit.bbox_center(bpy.data.objects["Ammeter_Body"])))
    anchor("MCB_Body", "toggle", (MCB_X, 0.0, DEV_Z + 0.043))
    anchor("RCBO_Body", "toroid", (RCBO_X, -0.022, DEV_Z + 0.044))
    anchor("RCBO_Body", "toggle", (RCBO_X - 0.009, 0.0, DEV_Z + 0.043))
    anchor("Plate", "center", (0.0, 0.0, PLATE_Z))

    kit.require(
        # house shell + living room
        "Floor", "Back_Wall", "Left_Wall", "Partition", "Baseboard_Back",
        "Baseboard_Left", "Rug_Living", "Rug_Bedroom",
        "Sofa", "Coffee_Table", "TV_Cabinet", "TV", "TV_Screen",
        "Laptop", "Laptop_Screen", "Laptop_LED", "Phone_Living", "Phone_Screen",
        "Router_Body", "Router_LED_0", "Router_LED_1", "Router_LED_2",
        "AC", "AC_LED", "Side_Table_Living", "Rice_Cooker",
        "Rice_Cooker_LED",
        # bedroom
        "Bed", "Nightstand", "Book_0", "Book_1",
        "Lamp_Globe", "Lamp_Body", "Lamp_Rod", "Ceiling_Rose",
        "Wall_Socket_Plate", "Wall_Socket_Slot_0", "Wall_Socket_Slot_1",
        # panel
        "Panel_Cabinet", "Panel_Cover", "Panel_Earth_Bar",
        "Panel_Neutral_Bar", "Panel_Main_Switch", "Panel_DIN_Rail",
        "Panel_MCB_Tamu_Body", "Panel_MCB_Tamu_Toggle",
        "Panel_MCB_Kamar_Body", "Panel_MCB_Kamar_Toggle",
        "Panel_MCB_Mandi_Body", "Panel_MCB_Mandi_Toggle",
        "Panel_LabelPlate_Tamu", "Panel_LabelPlate_Kamar",
        "Panel_LabelPlate_Mandi",
        "Panel_Label_Tamu", "Panel_Label_Kamar", "Panel_Label_Mandi",
        "Panel_Meter_Body", "Panel_Meter_Needle",
        "Panel_Busbar", "Panel_Busbar_Pin_0", "Panel_Busbar_Pin_1",
        "Panel_Busbar_Pin_2",
        # hand + wet floor
        "Hand", "Arm_Sleeve", "Sleeve_Cuff", "Sleeve_Fold",
        "Puddle_0", "Puddle_1", "Puddle_2",
        "Glass_Tipped", "Glass_Water",
        "Socket_Spark_0", "Socket_Spark_1", "Socket_Spark_2",
        # product
        "Plate", "Rail_Base", "Rail_Top", "Rail_Lip", "Plinth",
        "Ammeter_Stand", "Ammeter_Body", "Ammeter_Needle",
        "Ammeter_Gasket",
        "MCB_Body", "MCB_Toggle",
        "GFCI_Body", "GFCI_Toggle", "GFCI_Test", "GFCI_Label",
        "ELCB_Body", "ELCB_Toggle",
        "RCBO_Body", "RCBO_Toggle",
        "RCBO_Window_Left", "RCBO_Window_Right",
        "RCBO_Window_Top", "RCBO_Window_Bottom",
        "RCBO_PCB", "RCBO_Chip_0", "RCBO_Chip_1",
        "RCBO_Cap_0", "RCBO_Cap_1", "RCBO_Relay", "RCBO_LED",
        "RCBO_Toroid", "RCBO_Toroid_Coil",
        "RCBO_Line_Conductor", "RCBO_Neutral_Conductor",
        "RCBO_Solenoid_Coil", "RCBO_Solenoid_Plunger",
        "RCBO_Earth_Terminal", "RCBO_Earth_Screw",
        "RCBO_Trip_Flag", "Hand_Product", "Hand_Product_Cuff",
    )
    # Every exported mesh is part of the contract, including small set
    # pieces added later. This keeps parts.json 1:1 with the GLB.
    kit.require(*[o.name for o in meshes if o.name not in kit.required])

    tris = 0
    for obj in meshes:
        obj.data.calc_loop_triangles()
        tris += len(obj.data.loop_triangles)
    print(f"[INFO] mesh objects: {len(meshes)}, triangles: {tris}")


if __name__ == "__main__":
    run(build, __file__)
