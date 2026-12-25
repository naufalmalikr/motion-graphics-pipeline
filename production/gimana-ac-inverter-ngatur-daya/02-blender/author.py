#!/usr/bin/env python3
"""
Authoring — "Gimana AC inverter ngatur daya?" (Three.js plate).

The set is a cutaway bedroom at night: a warm bed, nightstand, lamp, rug,
plant and curtains inside; the indoor unit on the shared wall; the outdoor
unit on the same wall from the outside; and a metal service room behind the
outdoor unit's service panel. The service room holds the real component
cutaways (relay, capacitor, inverter board, IPM, BLDC compressor); the
temperature sensor lives inside the indoor unit's panel box.

Blender only authors geometry, materials, names and pivots. It writes one GLB
and `02-three/parts.json`; the Three.js runtime frames, animates, lights and
renders every plate frame.

Coordinate contract (scripts/author_kit.py): Blender is Z-up, glTF is Y-up and
`(x, y, z)_blender -> (x, z, -y)_gltf`. In this file the shared wall is at
Blender y=+2.0, so the room is at y<2 (glTF +Z, the indoor camera side) and the
outdoor unit is at y>2 (glTF -Z, the outdoor camera side).

Run from the repo root:

    blender -b --python production/gimana-ac-inverter-ngatur-daya/02-blender/author.py
    blender -b --python .../author.py -- --preview
"""

import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

FILE = Path(__file__).resolve()
for _parent in [FILE.parent, *FILE.parent.parents]:
    if (_parent / "scripts" / "author_kit.py").is_file():
        sys.path.insert(0, str(_parent / "scripts"))
        break
else:
    raise SystemExit("ERROR: scripts/author_kit.py not found.")

from author_kit import run  # noqa: E402


# ------------------------------------------------------------
# Layout (metres)
# ------------------------------------------------------------
ROOM_X = 4.8                 # floor width
ROOM_Y = 4.0                 # floor depth
WALL_Y = 2.0                 # shared wall centre (interior below, outdoor above)
WALL_T = 0.02
WALL_H = 2.90
WIN = {                      # window opening in the shared wall
    "x0": -2.00, "x1": -0.60,
    "z0": 1.45, "z1": 2.45,
}
INDOOR = (0.95, 1.77, 2.05)  # body base centre (x, y, z)
# The model's own wall bracket sits on the exterior wall face (y = 2.01).
OUTDOOR = (0.95, 2.186, 1.35)

# Metal service room behind the outdoor unit's service panel. It is larger
# than the real cabinet; the film treats it as a cutaway interior, not a
# measured enclosure. The near side (y=SERVICE["y0"]) is left open for camera.
SERVICE = {
    "x0": -0.75, "x1": 2.75,
    "y0": 3.05, "y1": 5.45,
    "h": 2.55,
}
BENCH = (0.95, 4.18, 0.78)
COMPRESSOR = (2.15, 4.55, 0.0)

SCULTA = FILE.parents[1] / "02-blender" / "assets" / "sculta"


# ------------------------------------------------------------
# Small helpers
# ------------------------------------------------------------
def bounds(obj):
    """World-space (min, max) of a mesh object's current bound box."""
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return ([min(p[i] for p in points) for i in range(3)],
            [max(p[i] for p in points) for i in range(3)])


def finish(kit, obj, name, origin=None):
    """Stable name + a pivot inside the mesh bbox (the parts.json contract)."""
    obj.name = name
    obj.data.name = name
    point = kit.bbox_center(obj) if origin is None else origin
    kit.origin_to(obj, point)
    return obj


def box(kit, name, size, location, material, rot=(0, 0, 0), bevel=0.0):
    obj = kit.cube(size, location, material, rot=rot, bevel=bevel)
    if bevel > 0:
        kit.bake_modifiers(obj)
    return finish(kit, obj, name)


def cyl(kit, name, radius, depth, location, material, rot=(0, 0, 0),
        vertices=32):
    obj = kit.cylinder(radius, depth, location, vertices=vertices,
                       material=material, rot=rot)
    return finish(kit, obj, name)


def sphere(kit, name, radius, location, material):
    obj = kit.sphere(radius, location, material)
    return finish(kit, obj, name)


def vert_curve(kit, name, points, radius, material, resolution=8):
    """Polyline with a round bevel, converted to mesh (curves do not export)."""
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = resolution
    curve.resolution_u = 12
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
    return finish(kit, bpy.context.object, name)


def join_model(kit, ref, name):
    """Join one imported model's meshes, bake the root transform, rename."""
    meshes = list(kit.model_objects(ref))
    if not meshes:
        raise SystemExit(f"ERROR: model {ref.id!r} has no mesh")
    extra_names = [o.name for o in ref.objects if o.type != "MESH"]
    src_root = ref.root.name if ref.root else None
    obj = kit.join(meshes, name)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for extra_name in extra_names:
        extra = bpy.data.objects.get(extra_name)
        if extra is not None:
            bpy.data.objects.remove(extra, do_unlink=True)
    if src_root:
        extra = bpy.data.objects.get(src_root)
        if extra is not None:
            bpy.data.objects.remove(extra, do_unlink=True)
    return finish(kit, obj, name)


def model(kit, model_id, name, location, size, rotation=(0, 0, 0)):
    ref = kit.model(model_id, location=location, size=size,
                    rotation=rotation, name=f"__src_{name}")
    return join_model(kit, ref, name)


def import_sculta(kit, filename, root_name, location, scale,
                  rotation=(0, 0, 0)):
    """Import a Sculta GLB and bake placement into every mesh.

    The GLB/parts contract compares each mesh node's own transform against the
    world bbox. A parent empty would carry the scale and the comparison would
    see the unscaled local mesh, so placement is applied to the mesh data here
    rather than left on a transform parent.
    """
    path = SCULTA / filename
    if not path.is_file():
        raise SystemExit(f"ERROR: missing Sculta asset: {path}")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects
           if o not in before and o.type == "MESH"]
    if not new:
        raise SystemExit(f"ERROR: {path} produced no mesh")
    m = (Matrix.Translation(Vector(location))
         @ Euler(rotation, "XYZ").to_matrix().to_4x4()
         @ Matrix.Scale(scale, 4))
    for obj in new:
        # Preserve the node transform the glTF importer created (identical
        # boxes such as the four rectifier diodes share one mesh and carry
        # their position on the node), then add the set placement.
        obj.matrix_world = m @ obj.matrix_world
    bpy.ops.object.select_all(action="DESELECT")
    for obj in new:
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        obj.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.context.view_layer.update()
    for obj in new:
        finish(kit, obj, obj.name)
    return None, new


def reorigin(kit, obj, world_point):
    return kit.origin_to(obj, world_point)


# ------------------------------------------------------------
# Set
# ------------------------------------------------------------
def build_room(kit, materials):
    wall = materials["wall"]
    trim = materials["trim"]
    wood = materials["wood_dark"]
    mat_floor = materials["floor"]

    box(kit, "Room_Floor", (ROOM_X, ROOM_Y, 0.12),
        (0.0, 0.0, -0.06), mat_floor)
    box(kit, "Room_LeftWall", (0.16, ROOM_Y, WALL_H),
        (-ROOM_X / 2, 0.0, WALL_H / 2), wall)
    box(kit, "Room_Back_Left", (0.40, WALL_T, WALL_H),
        (-2.20, WALL_Y, WALL_H / 2), wall)
    box(kit, "Room_Back_Right", (3.00, WALL_T, WALL_H),
        (0.90, WALL_Y, WALL_H / 2), wall)
    box(kit, "Room_Back_Below", (1.40, WALL_T, WIN["z0"]),
        (-1.30, WALL_Y, WIN["z0"] / 2), wall)
    box(kit, "Room_Back_Above", (1.40, WALL_T, WALL_H - WIN["z1"]),
        (-1.30, WALL_Y, (WALL_H + WIN["z1"]) / 2), wall)

    # Baseboards: a thin line makes the cutaway read as a room, not a box.
    box(kit, "Baseboard_Back", (ROOM_X, 0.025, 0.14),
        (0.0, 1.975, 0.07), trim)
    box(kit, "Baseboard_Left", (0.025, ROOM_Y, 0.14),
        (-2.39, 0.0, 0.07), trim)

    # Window: frame, warm pane, blinds, sill.
    fw = 0.055
    wc = (-1.30, 1.95)
    box(kit, "Window_Frame_L", (fw, 0.10, WIN["z1"] - WIN["z0"] + 2 * fw),
        (WIN["x0"] + fw / 2, 1.98, (WIN["z0"] + WIN["z1"]) / 2), trim)
    box(kit, "Window_Frame_R", (fw, 0.10, WIN["z1"] - WIN["z0"] + 2 * fw),
        (WIN["x1"] - fw / 2, 1.98, (WIN["z0"] + WIN["z1"]) / 2), trim)
    box(kit, "Window_Frame_T", (WIN["x1"] - WIN["x0"], 0.10, fw),
        (wc[0], 1.98, WIN["z1"] - fw / 2), trim)
    box(kit, "Window_Frame_B", (WIN["x1"] - WIN["x0"], 0.10, fw),
        (wc[0], 1.98, WIN["z0"] + fw / 2), trim)
    box(kit, "Window_Mullion", (0.035, 0.06, WIN["z1"] - WIN["z0"]),
        (wc[0], 1.97, (WIN["z0"] + WIN["z1"]) / 2), trim)
    box(kit, "Window_Sill", (WIN["x1"] - WIN["x0"] + 0.18, 0.24, 0.045),
        (wc[0], 1.90, WIN["z0"] - 0.02), trim)
    box(kit, "Window_Pane", (WIN["x1"] - WIN["x0"] - 0.10, 0.018,
                            WIN["z1"] - WIN["z0"] - 0.10),
        (wc[0], 1.995, (WIN["z0"] + WIN["z1"]) / 2), materials["window_glow"])

    blinds = []
    for i in range(6):
        z = WIN["z0"] + 0.12 + i * 0.17
        blinds.append(kit.cube((WIN["x1"] - WIN["x0"] - 0.16, 0.012, 0.018),
                               (wc[0], 1.985, z), materials["blind"]))
    blinds_obj = kit.join(blinds, "Window_Blinds")
    finish(kit, blinds_obj, "Window_Blinds")

    # Curtains (CC BY, Poly by Google): rod and two panels in front of the pane.
    curtains = model(kit, "curtains", "Window_Curtains",
                     (-1.30, 1.82, 1.00), (1.90, 0.16, 1.55))
    # The source rod is bright red and the panels cool grey. Retint them for the
    # warm bedroom palette; the geometry and license stay the same.
    if len(curtains.data.materials) >= 3:
        curtains.data.materials[0] = kit.material(
            "Curtain_Rod_Dark", (0.08, 0.065, 0.055), 0.48)
        for i in (1, 2):
            curtains.data.materials[i] = kit.material(
                "Curtain_Linen", (0.76, 0.68, 0.55), 0.85)

    # A small framed print fills the wall between window and indoor unit.
    box(kit, "Wall_Art_Frame", (0.46, 0.035, 0.58),
        (-0.15, 1.972, 2.22), wood)
    box(kit, "Wall_Art_Print", (0.38, 0.012, 0.50),
        (-0.15, 1.955, 2.22), trim)
    box(kit, "Wall_Art_Block_A", (0.16, 0.010, 0.22),
        (-0.25, 1.947, 2.27), materials["art_rust"])
    box(kit, "Wall_Art_Block_B", (0.13, 0.010, 0.16),
        (-0.10, 1.947, 2.15), materials["art_teal"])
    box(kit, "Wall_Art_Block_C", (0.10, 0.010, 0.10),
        (-0.08, 1.947, 2.36), materials["art_sand"])

    # The cut edge at +X is left visible: it is the section through the wall.
    box(kit, "Wall_Cut_Edge", (0.018, 0.10, WALL_H),
        (2.405, WALL_Y, WALL_H / 2), wood)


def build_bedroom(kit, materials):
    model(kit, "bed", "Bed", (-1.35, 0.82, 0.0), (1.55, 2.05, 1.12))
    model(kit, "nightstand", "Nightstand", (-0.30, 1.55, 0.0),
          (0.48, 0.42, 0.55))
    model(kit, "lamp", "Lamp", (-0.30, 1.55, 0.55), (0.38, 0.38, 0.40))
    model(kit, "rug", "Rug", (-0.90, -0.20, 0.008), (2.00, 2.60, 0.028))
    model(kit, "plant", "Plant", (-2.08, -1.42, 0.0), (0.65, 0.65, 0.82))

    # Warm bulb inside the shade; the shots add a real point light.
    sphere(kit, "Lamp_Bulb", 0.035, (-0.30, 1.55, 0.86),
           materials["lamp_glow"])


def build_service_room(kit, materials):
    """Metal service room behind the outdoor unit's panel.

    The near side is open for the camera; the far wall carries a faint fan
    grille and the copper pair. The component bench sits in the middle so the
    s3 pan can travel from the conventional board to the inverter board.
    """
    sx0, sx1 = SERVICE["x0"], SERVICE["x1"]
    sy0, sy1 = SERVICE["y0"], SERVICE["y1"]
    sh = SERVICE["h"]
    cx = (sx0 + sx1) / 2
    cy = (sy0 + sy1) / 2
    wall_t = 0.12

    box(kit, "Service_Floor", (sx1 - sx0, sy1 - sy0, 0.12),
        (cx, cy, -0.06), materials["svc_floor"])
    box(kit, "Service_BackWall", (sx1 - sx0, wall_t, sh),
        (cx, sy1, sh / 2), materials["svc_wall"])
    box(kit, "Service_LeftWall", (wall_t, sy1 - sy0, sh),
        (sx0, cy, sh / 2), materials["svc_wall"])
    box(kit, "Service_RightWall", (wall_t, sy1 - sy0, sh),
        (sx1, cy, sh / 2), materials["svc_wall"])

    # Top frame only: the room is a cutaway, not a sealed box, so the stage
    # key light can still reach the bench.
    box(kit, "Service_Beam_Front", (sx1 - sx0, 0.09, 0.11),
        (cx, sy0, sh - 0.02), materials["svc_beam"])
    box(kit, "Service_Beam_Back", (sx1 - sx0, 0.09, 0.11),
        (cx, sy1 - 0.10, sh - 0.02), materials["svc_beam"])
    for i, x in enumerate((sx0 + 0.05, sx1 - 0.05)):
        box(kit, f"Service_Post_{i}", (0.08, 0.08, sh),
            (x, sy0 + 0.04, sh / 2), materials["svc_beam"])

    # Panel seams on the back wall: horizontal and vertical dark lines make
    # the room read as bolted metal instead of a flat box.
    for i, z in enumerate((0.72, 1.42, 2.10)):
        box(kit, f"Service_Panel_Seam_H_{i}", (sx1 - sx0 - 0.16, 0.012, 0.012),
            (cx, sy1 - 0.068, z), materials["svc_seam"])
    for i, x in enumerate((sx0 + 0.72, sx1 - 0.72)):
        box(kit, f"Service_Panel_Seam_V_{i}", (0.012, 0.012, sh - 0.12),
            (x, sy1 - 0.068, sh / 2), materials["svc_seam"])

    # Faint fan grille on the far wall, low enough to sit behind the bench in
    # the s3 two-board framing.
    grille = (1.85, sy1 - 0.085, 1.55)
    ring = kit.torus(0.30, 0.022, grille, materials["svc_grille"],
                     rot=(math.pi / 2, 0, 0))
    finish(kit, ring, "Service_Fan_Ring")
    box(kit, "Service_Fan_Disc", (0.56, 0.012, 0.56),
        (grille[0], sy1 - 0.075, grille[2]), materials["svc_grille_dark"])
    for i, dz in enumerate((-0.18, -0.06, 0.06, 0.18)):
        box(kit, f"Service_Fan_Slat_{i}", (0.54, 0.018, 0.022),
            (grille[0], sy1 - 0.062, grille[2] + dz), materials["svc_slat"])

    # Cool service light: a small strip above the bench, plus a soft wall
    # wash. The shots add the actual point light.
    box(kit, "Service_Lamp_Housing", (0.62, 0.12, 0.06),
        (cx, sy1 - 0.36, sh - 0.18), materials["svc_beam"])
    box(kit, "Service_Lamp", (0.52, 0.08, 0.018),
        (cx, sy1 - 0.36, sh - 0.205), materials["svc_lamp"])
    box(kit, "Service_Light_Strip", (sx1 - sx0 - 0.30, 0.016, 0.016),
        (cx, sy1 - 0.075, 0.30), materials["svc_strip"])

    # Floor plate seams and a skirting line make the room read as a built
    # space, not a bench floating on the plate.
    for i, y in enumerate((3.62, 4.18, 4.74)):
        box(kit, f"Service_Floor_Seam_{i}", (sx1 - sx0 - 0.10, 0.014, 0.006),
            (cx, y, 0.003), materials["svc_seam"])
    box(kit, "Service_Skirting", (sx1 - sx0 - 0.08, 0.030, 0.080),
        (cx, sy1 - 0.075, 0.040), materials["svc_beam"])
    box(kit, "Service_Drain", (0.20, 0.20, 0.008),
        (sx0 + 0.55, sy0 + 0.35, 0.004), materials["svc_grille"])

    # Copper pair along the far wall and down behind the bench.
    vert_curve(kit, "Service_Pipe_A",
               [(0.10, sy1 - 0.10, 2.35), (0.10, sy1 - 0.10, 0.55),
                (0.36, sy1 - 0.16, 0.42)], 0.018, materials["copper"])
    vert_curve(kit, "Service_Pipe_B",
               [(0.22, sy1 - 0.10, 2.35), (0.22, sy1 - 0.10, 1.42),
                (1.48, sy1 - 0.12, 1.42), (1.48, sy1 - 0.12, 0.72)],
               0.014, materials["copper"])

    # A narrow cabinet on the left keeps the room from reading empty when the
    # camera pans wide, but stays out of the two-board framing.
    box(kit, "Service_Cabinet", (0.52, 0.40, 0.86),
        (sx0 + 0.34, sy1 - 0.34, 0.43), materials["svc_cabinet"])
    for i, z in enumerate((0.18, 0.44, 0.70)):
        box(kit, f"Service_Cabinet_Line_{i}", (0.44, 0.012, 0.012),
            (sx0 + 0.34, sy1 - 0.545, z), materials["svc_seam"])

    # Bench and compressor plinth (the old bedroom bench, now in service).
    bx, by, bz = BENCH
    box(kit, "Bench_Top", (1.52, 0.82, 0.065), (bx, by, bz - 0.0325),
        materials["wood_dark"])
    for i, (ox, oy) in enumerate([(-0.66, -0.32), (0.66, -0.32),
                                  (-0.66, 0.32), (0.66, 0.32)]):
        box(kit, f"Bench_Leg_{i}", (0.055, 0.055, 0.72),
            (bx + ox, by + oy, 0.36), materials["metal_dark"])
    box(kit, "Bench_Mat", (1.40, 0.70, 0.015), (bx, by, bz + 0.0075),
        materials["mat"])

    cx2, cy2, cz2 = COMPRESSOR
    box(kit, "Compressor_Base", (0.58, 0.58, 0.055), (cx2, cy2, 0.0275),
        materials["metal_dark"])


def build_window_light(kit, materials):
    # The pane material already glows. This small diffuser box adds a soft
    # inner edge so the window keeps its shape at an angle.
    box(kit, "Window_InnerGlow", (1.28, 0.012, 0.88),
        (-1.30, 1.975, 1.95), materials["window_inner"])


# ------------------------------------------------------------
# AC units
# ------------------------------------------------------------
def build_indoor(kit, materials):
    # Mint "Wall Air Conditioner" (CC0): a modern rounded split indoor unit
    # with a real louvered discharge on the underside. The source material is
    # fully metallic; make it white plastic while keeping the base-color
    # texture (the louvers are painted into it).
    indoor = model(kit, "ac_indoor", "Unit_Indoor", INDOOR, 1.00)
    for mat in indoor.data.materials:
        if not mat:
            continue
        mat.use_nodes = True
        bsdf = next(
            (n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"),
            None,
        )
        if not bsdf:
            continue
        for socket in ("Metallic", "Roughness"):
            for link in list(bsdf.inputs[socket].links):
                mat.node_tree.links.remove(link)
        bsdf.inputs["Metallic"].default_value = 0.0
        bsdf.inputs["Roughness"].default_value = 0.55

    x, y, z = INDOOR
    # The unit is 1.00 m wide, 0.381 m high and 0.316 m deep after the uniform
    # scale. Its back sits at y=1.928, just off the wall at y=1.94.
    box(kit, "Indoor_Mount_Plate", (0.88, 0.020, 0.30),
        (x, 1.938, z + 0.18), materials["metal_dark"])

    # Small display and status LED on the flat front face, right of centre.
    # The face's vertical strip is at z 2.16-2.20 (front y=1.613); above it
    # the top slopes back, so the parts sit here flush instead of floating.
    box(kit, "Indoor_Display", (0.15, 0.012, 0.045),
        (x + 0.24, y - 0.162, z + 0.131), materials["display"])

    # Pipe trunking from the right end of the unit down to the wall sleeve.
    box(kit, "Indoor_Pipe_Cover", (0.105, 0.085, 0.84),
        (1.50, 1.87, 1.64), materials["trim"])
    cyl(kit, "Wall_Pipe_Hole", 0.055, 0.19, (1.50, 1.995, 1.23),
        materials["vent"], rot=(math.pi / 2, 0, 0), vertices=24)

    # Thermistor probe on the return-air side, with its cable tucked into the
    # unit. It is small in wide shots and becomes the subject in S12.
    import_sculta(kit, "thermistor.glb", "Thermistor_Root",
                  (1.18, 1.60, 2.02), 0.20, rotation=(0, 0, 0.35))

    # A small wall cover and cable raceway give the close-up a readable
    # surface below the probe instead of a blank wall.
    box(kit, "Thermistor_Cover", (0.20, 0.014, 0.28),
        (1.30, 1.982, 1.80), materials["trim"], bevel=0.006)
    vert_curve(kit, "Thermistor_Cable",
               [(1.30, 1.982, 1.93), (1.30, 1.982, 1.84)],
               0.006, materials["vent"])


def build_outdoor(kit, materials):
    # Poly Haven clean variant; the rusted double is deleted before joining.
    # The glTF contains the clean and the rusted unit side by side. `size` is
    # the combined longest side (1.80 m with the gap), so it makes the clean
    # unit 0.80 m wide and 0.928 m high.
    ref = kit.model("ac_outdoor", location=OUTDOOR, size=1.80,
                    rotation=(0, 0, math.pi), name="__src_Unit_Outdoor")
    meshes = list(kit.model_objects(ref))
    mesh_names = [o.name for o in meshes]
    extra_names = [o.name for o in ref.objects if o.type != "MESH"]
    src_root = ref.root.name if ref.root else None
    rusted_names = [o.name for o in meshes if "rusted" in o.name.lower()]
    for name in rusted_names:
        obj = bpy.data.objects.get(name)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
    clean = [bpy.data.objects.get(n) for n in mesh_names if n not in rusted_names]
    clean = [o for o in clean if o is not None]
    if not clean:
        raise SystemExit("ERROR: no clean outdoor-unit mesh after removing rusted")
    obj = kit.join(clean, "Unit_Outdoor")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for extra_name in extra_names:
        extra = bpy.data.objects.get(extra_name)
        if extra is not None:
            bpy.data.objects.remove(extra, do_unlink=True)
    if src_root:
        extra = bpy.data.objects.get(src_root)
        if extra is not None:
            bpy.data.objects.remove(extra, do_unlink=True)
    bpy.context.view_layer.update()
    lo, hi = bounds(obj)
    # The Poly Haven model has a thin drain hose hanging ~0.31 m below the
    # cabinet; drop it so the cabinet itself sits on the authored drip tray.
    cutoff = lo[2] + 0.30
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    mw = obj.matrix_world.copy()
    dead = [v for v in bm.verts if (mw @ v.co).z < cutoff]
    bmesh.ops.delete(bm, geom=dead, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    bpy.context.view_layer.update()
    lo, hi = bounds(obj)
    obj.location.x += OUTDOOR[0] - (lo[0] + hi[0]) / 2
    obj.location.y += OUTDOOR[1] - (lo[1] + hi[1]) / 2
    obj.location.z += OUTDOOR[2] - lo[2]
    bpy.context.view_layer.update()
    finish(kit, obj, "Unit_Outdoor")

    x, y, z = OUTDOOR

    # Exterior wall lines give the panel shot scale: without them the wall
    # reads as a flat grey void behind the cabinet.
    for i, z in enumerate((0.58, 2.72)):
        box(kit, f"Wall_Exterior_Seam_H_{i}", (ROOM_X, 0.012, 0.020),
            (0.0, WALL_Y + WALL_T / 2 + 0.008, z), materials["trim"])
    box(kit, "Exterior_Junction_Box", (0.16, 0.10, 0.22),
        (1.62, WALL_Y + WALL_T / 2 + 0.055, 1.02), materials["svc_cabinet"])
    cyl(kit, "Exterior_Conduit", 0.018, 0.62, (1.62, 2.10, 0.68),
        materials["metal_dark"], vertices=16)

    # Status LED on the front face; the outdoor panel shot pulses it. The
    # front surface at this spot is 3.4 cm behind the old z, so keep it flush.
    sphere(kit, "Unit_Outdoor_LED", 0.012, (x + 0.34, y + 0.153, 1.63),
           materials["led_red"])

    # Copper pair from the wall sleeve to the outdoor unit.
    p0 = (1.50, 2.085, 1.23)
    p1 = (1.50, 2.20, 1.36)
    p2 = (1.36, 2.27, 1.36)
    vert_curve(kit, "Outdoor_Pipe_A", [p0, p1, p2], 0.014,
               materials["copper"])
    vert_curve(kit, "Outdoor_Pipe_B",
               [(1.50, 2.085, 1.18), (1.50, 2.14, 1.28),
                (1.36, 2.235, 1.30)], 0.012, materials["copper"])
    vert_curve(kit, "Outdoor_Pipe_Insulation",
               [(1.50, 2.085, 1.18), (1.50, 2.14, 1.28),
                (1.36, 2.235, 1.30)], 0.020, materials["foam"])


# ------------------------------------------------------------
# Components on the bench
# ------------------------------------------------------------
def build_components(kit, materials):
    bx, by, bz = BENCH

    # Traditional control board, a simple green PCB with terminals and a
    # contactor. It sits on the left half of the service bench.
    box(kit, "Board_Traditional", (0.48, 0.32, 0.022),
        (0.26, 4.22, bz + 0.034), materials["pcb_old"])
    box(kit, "Traditional_Terminal", (0.18, 0.08, 0.07),
        (0.12, 4.13, bz + 0.08), materials["terminal_blue"])
    box(kit, "Traditional_Contactor", (0.10, 0.07, 0.10),
        (0.40, 4.17, bz + 0.095), materials["contactor"])
    box(kit, "Traditional_Contactor_Label", (0.06, 0.008, 0.035),
        (0.40, 4.135, bz + 0.105), materials["label"])

    # Relay cutaway on the near edge, armature hinged at its left end.
    _, rmeshes = import_sculta(kit, "relay.glb", "Relay_Root",
                               (0.18, 3.99, bz + 0.015), 0.115)
    arm = bpy.data.objects["Relay_Armature"]
    hinge = (Vector((0.18, 3.99, bz + 0.015))
             + Vector((-0.19, 0.02, 0.655)) * 0.115)
    reorigin(kit, arm, hinge)

    # Capacitor cutaway: rolled foil visible through the half shell.
    _, cmeshes = import_sculta(kit, "capacitor.glb", "Capacitor_Root",
                               (0.40, 3.96, bz + 0.015), 0.095)

    # Inverter board on the right half. Scale 0.275 makes it 0.605 m wide —
    # a service-board mockup, large enough for a macro shot.
    _, bmeshes = import_sculta(kit, "board.glb", "Board_Inverter_Root",
                               (1.10, 4.18, bz + 0.015), 0.275)

    # IPM cutaway, lifted above the board's own IPM footprint.
    import_sculta(kit, "ipm.glb", "IPM_Root",
                  (1.24, 4.18, bz + 0.325), 0.22)

    # BLDC compressor cutaway on its plinth, on the floor at the right.
    _, pmeshes = import_sculta(kit, "compressor.glb", "Compressor_Root",
                               (COMPRESSOR[0], COMPRESSOR[1], 0.055), 0.32)

    # A small label plate on the bench front, deliberately blank.
    box(kit, "Bench_ID_Plate", (0.18, 0.11, 0.008),
        (1.10, 3.82, bz + 0.020), materials["label"])


# ------------------------------------------------------------
# Materials
# ------------------------------------------------------------
def make_materials(kit):
    m = {}
    m["wall"] = kit.material("Wall_Warm", (0.30, 0.27, 0.24), 0.82)
    m["trim"] = kit.material("Trim_White", (0.62, 0.58, 0.52), 0.55)
    m["floor"] = kit.material("Floor_Oak", (0.24, 0.14, 0.08), 0.68)
    m["wood_dark"] = kit.material("Wood_Dark", (0.16, 0.095, 0.055), 0.58)
    m["metal_dark"] = kit.material("Metal_Dark", (0.09, 0.10, 0.11), 0.38,
                                   metallic=0.55)
    m["mat"] = kit.material("AntiStatic_Mat", (0.040, 0.055, 0.065), 0.72)
    m["vent"] = kit.material("Vent_Dark", (0.025, 0.032, 0.038), 0.55)
    m["display"] = kit.material("Display_Black", (0.015, 0.018, 0.022), 0.32,
                                emission=0.02)
    m["blind"] = kit.material("Blind_Warm", (0.30, 0.21, 0.14), 0.65)
    m["copper"] = kit.material("Copper", (0.68, 0.34, 0.13), 0.28,
                               metallic=0.85)
    m["foam"] = kit.material("Pipe_Foam", (0.06, 0.07, 0.08), 0.82)
    m["pcb_old"] = kit.material("PCB_Old", (0.07, 0.20, 0.10), 0.62)
    m["terminal_blue"] = kit.material("Terminal_Blue", (0.05, 0.18, 0.42), 0.42)
    m["contactor"] = kit.material("Contactor_White", (0.52, 0.52, 0.48), 0.55)
    m["label"] = kit.material("Label_Brass", (0.55, 0.43, 0.22), 0.35,
                              metallic=0.6)
    m["lamp_glow"] = kit.emission("Lamp_Glow", (1.0, 0.62, 0.26), 2.0)
    m["window_glow"] = kit.emission("Window_Warm", (1.0, 0.62, 0.30), 0.35)
    m["window_inner"] = kit.emission("Window_Inner", (1.0, 0.72, 0.44), 0.12)
    m["led_red"] = kit.emission("LED_Red", (1.0, 0.08, 0.03), 1.8)
    m["art_rust"] = kit.material("Art_Rust", (0.35, 0.12, 0.06), 0.7)
    m["art_teal"] = kit.material("Art_Teal", (0.05, 0.16, 0.18), 0.7)
    m["art_sand"] = kit.material("Art_Sand", (0.45, 0.34, 0.18), 0.7)

    # Service room: gunmetal walls, dark floor, cold practical light. The
    # near-black grille and seam lines are deliberately quieter than the
    # glowing traces, so the eye stays on the boards.
    m["svc_floor"] = kit.material("Service_Floor", (0.055, 0.060, 0.065), 0.72,
                                  metallic=0.25)
    m["svc_wall"] = kit.material("Service_Wall", (0.105, 0.115, 0.125), 0.55,
                                 metallic=0.45)
    m["svc_beam"] = kit.material("Service_Beam", (0.17, 0.18, 0.19), 0.42,
                                 metallic=0.60)
    m["svc_seam"] = kit.material("Service_Seam", (0.030, 0.034, 0.038), 0.65)
    m["svc_grille"] = kit.material("Service_Grille", (0.020, 0.024, 0.028),
                                   0.55, metallic=0.35)
    m["svc_grille_dark"] = kit.material("Service_Grille_Dark",
                                        (0.010, 0.012, 0.015), 0.70)
    m["svc_slat"] = kit.material("Service_Slat", (0.055, 0.060, 0.068), 0.45,
                                 metallic=0.55)
    m["svc_cabinet"] = kit.material("Service_Cabinet", (0.13, 0.14, 0.15),
                                    0.50, metallic=0.45)
    m["svc_lamp"] = kit.emission("Service_Lamp", (0.72, 0.86, 1.0), 3.2)
    m["svc_strip"] = kit.emission("Service_Light_Strip", (0.45, 0.70, 1.0),
                                  1.8)
    return m


# ------------------------------------------------------------
# Build
# ------------------------------------------------------------
def build(kit, ctx):
    kit.world((0.85, 0.87, 0.90), 0.7)
    materials = make_materials(kit)

    build_room(kit, materials)
    build_window_light(kit, materials)
    build_bedroom(kit, materials)
    build_indoor(kit, materials)
    build_outdoor(kit, materials)
    build_service_room(kit, materials)
    build_components(kit, materials)

    # Names the eight shots depend on. A rename fails here, not at render.
    kit.require(
        "Room_Floor", "Room_LeftWall", "Room_Back_Left", "Room_Back_Right",
        "Window_Frame_L", "Window_Frame_R", "Window_Frame_T", "Window_Frame_B",
        "Window_Pane", "Window_Curtains", "Wall_Art_Frame", "Wall_Art_Print",
        "Bed", "Nightstand", "Lamp", "Lamp_Bulb", "Rug", "Plant",
        "Service_Floor", "Service_BackWall", "Service_LeftWall",
        "Service_RightWall", "Service_Beam_Front", "Service_Beam_Back",
        "Service_Fan_Ring", "Service_Fan_Disc",
        "Service_Fan_Slat_0", "Service_Fan_Slat_1", "Service_Fan_Slat_2",
        "Service_Fan_Slat_3", "Service_Lamp", "Service_Lamp_Housing",
        "Service_Light_Strip", "Service_Cabinet", "Service_Pipe_A",
        "Service_Pipe_B",
        "Bench_Top", "Bench_Mat",
        "Unit_Indoor", "Indoor_Display", "Indoor_Pipe_Cover",
        "Unit_Outdoor", "Unit_Outdoor_LED",
        "Board_Traditional", "Traditional_Contactor",
        "Relay_Armature", "Relay_Case", "Relay_Coil",
        "Capacitor_Can", "Capacitor_Roll",
        "Board_PCB", "Trace_AC", "Trace_DC", "Trace_Phase_U",
        "Trace_Phase_V", "Trace_Phase_W", "Rectifier_D1",
        "Rectifier_D2", "Rectifier_D3", "Rectifier_D4",
        "Capacitor_Bank", "Capacitor_Bank_Tops", "Reactor_Core",
        "Reactor_Coil", "IPM_Board", "Heatsink_Base", "Heatsink_Fins",
        "Terminal_AC", "Terminal_U", "Terminal_V", "Terminal_W",
        "IPM_Case", "IPM_Baseplate", "IPM_DBC", "IPM_Heatsink",
        "IPM_IGBT_1", "IPM_IGBT_2", "IPM_IGBT_3",
        "IPM_IGBT_4", "IPM_IGBT_5", "IPM_IGBT_6",
        "Compressor_Shell", "Compressor_Stator", "Compressor_Coils",
        "Compressor_Rotor", "Compressor_Shaft", "Compressor_Magnet_N",
        "Compressor_Magnet_S", "Thermistor_Probe", "Thermistor_Bead",
    )

    kit.role(bpy.data.objects["Unit_Outdoor"], "static")
    kit.role(bpy.data.objects["Window_Pane"], "static")
    kit.role(bpy.data.objects["Window_Curtains"], "static")

    # Anchors are Blender-space points; parts.json converts them once. They
    # give the runtime exact pipe/hole positions without magic numbers.
    kit.anchor(bpy.data.objects["Unit_Indoor"], "front",
               (0.95, 1.625, 2.22))
    kit.anchor(bpy.data.objects["Unit_Outdoor"], "grille",
               (0.88, 2.336, 1.50))
    kit.anchor(bpy.data.objects["Unit_Outdoor"], "panel",
               (1.34, 2.336, 1.46))
    kit.anchor(bpy.data.objects["Window_Pane"], "centre",
               (-1.30, 1.995, 1.95))
    kit.anchor(bpy.data.objects["Board_PCB"], "ipm",
               (1.24, 4.18 - 0.275 * 0.16, 0.795 + 0.275 * 0.04))


if __name__ == "__main__":
    run(build, __file__)
