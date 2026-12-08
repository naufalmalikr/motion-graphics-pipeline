#!/usr/bin/env python3
"""
Authoring — "Kenapa isi daya HP harus pake charger?"

Blender builds geometry, materials, stable names, and pivots only; it exports
one GLB + `02-three/parts.json`. Camera, lights, motion, and pixels belong to
the Three.js plate renderer.

Set (metres, real-world scale):
  - silver floor, light-grey wall, wooden desk with its back edge on the wall;
  - 6.7-inch phone lying screen-up on a dark desk mat;
  - white USB charger on the desk with an AC cord to the wall socket and a
    USB-C cable to the phone;
  - black 10,000 mAh power bank, coiled spare cable, industrial desk lamp;
  - wall socket above the desk (1.18 m base, table top 0.80 m).

Diagram parts (also real size, not scaled up):
  - AC/DC wave tubes, gold flow beads, heat squiggles, low-battery icon;
  - open charger with PCB, diode bridge, capacitor, transformer, switching IC;
  - open phone with battery cell, charge board, charge IC, charge switch;
  - open power bank with two Li-ion cells.

Coordinate contract: Blender Z-up -> glTF Y-up, `(x, y, z) -> (x, z, -y)`.
The shots read glTF coordinates, so the wall at Blender +Y is glTF -Z.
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
# Layout (Blender coordinates, metres)
# ------------------------------------------------------------
WALL_Y = 0.355                 # front face of the wall
WALL_T = 0.08
TABLE_TOP = 0.7995
MAT_TOP = 0.801
PHONE_X, PHONE_Y = -0.020, -0.120
PHONE_SIZE = 0.1609            # longest side (height of the phone)
PHONE_Z = MAT_TOP + 0.0097 / 2

CHARGER_X, CHARGER_Y = -0.220, -0.150
PB_X, PB_Y = 0.200, -0.160
LAMP_X, LAMP_Y = 0.420, 0.120
SOCKET_X, SOCKET_Z = -0.280, 1.180

# Phone part names from the Innerscene GLB -> stable names in our contract.
PHONE_NAMES = {
    "Aluminium frame with antenna bands": "HP_Frame",
    "Back glass": "HP_Back",
    "Camera island": "HP_Camera_Island",
    "Camera lens cover glass": "HP_Camera_Cover",
    "Camera lens elements": "HP_Camera_Lenses",
    "Camera lens rings": "HP_Camera_Rings",
    "Display panel": "HP_Screen",
    "Earpiece slot": "HP_Earpiece",
    "Flash and rear microphone": "HP_Flash",
    "Front cover glass": "HP_Glass",
    "Side key gaps": "HP_Key_Gaps",
    "Side keys": "HP_Keys",
    "SIM tray": "HP_SIM",
    "USB-C receptacle": "HP_Port",
}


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


def cyl(kit, name, radius, depth, location, material, vertices=32,
        rot=(0, 0, 0)):
    return name_part(
        kit.cylinder(radius, depth, location, vertices=vertices,
                     material=material, rot=rot), name)


def torus(kit, name, major, minor, location, material, rot=(0, 0, 0)):
    return name_part(
        kit.torus(major, minor, location, material=material, rot=rot), name)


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


def vert_curve(kit, name, points, radius, material):
    """Polyline with a round bevel, converted to a mesh so the GLB keeps it."""
    curve = bpy.data.curves.new(name, type="CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 4
    curve.resolution_u = 16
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


def sine_wave(kit, name, length, amplitude, cycles, radius, material,
              ripple=0.0, samples=72):
    points = []
    for i in range(samples + 1):
        t = i / samples
        x = (t - 0.5) * length
        z = amplitude * math.sin(2 * math.pi * cycles * t)
        if ripple:
            z += ripple * math.sin(2 * math.pi * 7 * t)
        points.append((x, 0.0, z))
    return vert_curve(kit, name, points, radius, material)


def squiggle(kit, name, origin, material, height=0.055, amp=0.0035,
             turns=1.4, radius=0.0012):
    x, y, z = origin
    points = []
    steps = 18
    for i in range(steps + 1):
        t = i / steps
        points.append((
            x + amp * math.sin(2 * math.pi * turns * t),
            y,
            z + height * t,
        ))
    return vert_curve(kit, name, points, radius, material)


# ------------------------------------------------------------
# Imported models
# ------------------------------------------------------------
def bake_ref(kit, ref):
    """Clear parent, bake transforms, remove the model root."""
    meshes = list(kit.model_objects(ref))
    for obj in meshes:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for obj in list(ref.objects):
        if obj.type == "EMPTY" and obj.name in bpy.data.objects:
            bpy.data.objects.remove(obj, do_unlink=True)
    return meshes


def import_model(kit, model_id, location, size, rotation=(0, 0, 0),
                 align="base", names=None):
    ref = kit.model(
        model_id, location=(0.0, 0.0, 0.0), size=size,
        rotation=rotation, align_data=align, center=True,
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
# Build
# ------------------------------------------------------------
def build(kit, ctx):
    kit.world((0.82, 0.84, 0.88), 1.0)

    # --- palette ---------------------------------------------------------
    m_floor = kit.material("Floor_Silver", (0.460, 0.480, 0.520), 0.38,
                           metallic=0.45)
    m_wall = kit.material("Wall_Grey", (0.330, 0.350, 0.390), 0.90)
    m_mat = kit.material("Desk_Mat", (0.190, 0.200, 0.220), 0.92)
    m_white = kit.material("Plastic_White", (0.880, 0.890, 0.910), 0.36)
    m_offwhite = kit.material("Plastic_OffWhite", (0.820, 0.820, 0.800), 0.44)
    m_dark = kit.material("Plastic_Dark", (0.035, 0.040, 0.050), 0.44)
    m_rubber = kit.material("Rubber_Dark", (0.020, 0.022, 0.026), 0.86)
    m_pcb = kit.material("PCB_Green", (0.020, 0.085, 0.055), 0.52)
    m_copper = kit.material("Copper", (0.620, 0.280, 0.095), 0.28,
                            metallic=0.92)
    m_silver = kit.material("Metal_Silver", (0.620, 0.640, 0.680), 0.26,
                            metallic=0.88)
    m_ferrite = kit.material("Ferrite", (0.065, 0.065, 0.075), 0.40,
                             metallic=0.35)
    m_cap = kit.material("Capacitor_Blue", (0.055, 0.150, 0.330), 0.30,
                         metallic=0.25)
    m_battery = kit.material("Battery_Blue", (0.150, 0.300, 0.540), 0.34,
                             metallic=0.28)
    m_battery_top = kit.material("Battery_Silver", (0.580, 0.620, 0.680),
                                 0.24, metallic=0.85)
    m_gold = kit.material("Gold_Contact", (0.850, 0.620, 0.180), 0.24,
                          metallic=0.90)

    m_led_blue = kit.emission("LED_Blue", (0.10, 0.45, 1.00), 2.0)
    m_led_green = kit.emission("LED_Green", (0.10, 0.80, 0.35), 2.2)
    m_ac = kit.emission("AC_Orange", (0.95, 0.45, 0.08), 2.0)
    m_dc = kit.emission("DC_Blue", (0.10, 0.38, 1.00), 2.0)
    m_flow = kit.emission("Flow_Gold", (1.00, 0.78, 0.22), 2.4)
    m_heat = kit.emission("Heat_Red", (0.95, 0.18, 0.06), 1.9)
    m_safe = kit.emission("Safe_Green", (0.10, 0.75, 0.30), 1.9)
    m_low = kit.emission("Low_Red", (0.95, 0.12, 0.08), 2.2)
    m_lamp = kit.emission("Lamp_Warm", (1.00, 0.72, 0.38), 0.75)
    m_fill = kit.emission("Charge_Fill", (0.10, 0.55, 1.00), 1.25)
    m_red = kit.material("Cable_Red", (0.560, 0.060, 0.040), 0.40)

    # --- the room --------------------------------------------------------
    box(kit, "Floor", (4.0, 3.0, 0.02), (0.0, 0.0, -0.010), m_floor)
    box(kit, "Wall", (3.2, WALL_T, 3.0), (0.0, WALL_Y + WALL_T / 2, 1.5),
        m_wall)

    # --- desk (Poly Haven, CC0, 1.134 x 0.706 x 0.800 m) -----------------
    import_model(kit, "meja", (0.0, 0.0, 0.0), 1.1344,
                 names={"wooden_table_02": "Meja"})
    box(kit, "Desk_Mat", (0.640, 0.380, 0.0015), (0.0, -0.090, MAT_TOP - 0.00075),
        m_mat)

    # --- wall socket + AC plug -------------------------------------------
    socket_meshes = import_model(
        kit, "stopkontak", (SOCKET_X, WALL_Y, SOCKET_Z), 0.115,
        names={
            "Wall plate and screws": "Socket_Plate",
            "Device face": "Socket_Face",
            "Slots": "Socket_Slots",
        })
    # `center=True` centres the 7.4 mm plate depth on y=0.355, which lifts its
    # front face 3.7 mm too far back. Shift it so the back sits on the wall.
    for obj in socket_meshes:
        obj.location.y -= 0.0037
    box(kit, "Socket_Plug", (0.030, 0.020, 0.026),
        (SOCKET_X, WALL_Y - 0.014, SOCKET_Z + 0.062), m_white, bevel=0.003)
    for i, x in enumerate((-0.006, 0.006)):
        box(kit, f"Socket_Pin_{i}", (0.003, 0.012, 0.0025),
            (SOCKET_X + x, WALL_Y - 0.004, SOCKET_Z + 0.062), m_silver)

    # --- phone (Innerscene, CC0, 78.45 x 9.71 x 160.9 mm) ----------------
    import_model(
        kit, "hp", (PHONE_X, PHONE_Y, PHONE_Z), PHONE_SIZE,
        rotation=(math.radians(-90), 0.0, 0.0), align="center",
        names=PHONE_NAMES,
    )

    # Low-battery glyph on the screen: outline + one red bar. It is a graphic,
    # not text, and it floats 0.8 mm above the glass.
    ICON_Z = PHONE_Z + 0.0097 / 2 + 0.0008
    icon_parts = [
        box(kit, "icon_l", (0.0012, 0.012, 0.0008),
            (PHONE_X - 0.011, PHONE_Y, ICON_Z), m_low),
        box(kit, "icon_r", (0.0012, 0.012, 0.0008),
            (PHONE_X + 0.011, PHONE_Y, ICON_Z), m_low),
        box(kit, "icon_t", (0.023, 0.0012, 0.0008),
            (PHONE_X, PHONE_Y - 0.006, ICON_Z), m_low),
        box(kit, "icon_b", (0.023, 0.0012, 0.0008),
            (PHONE_X, PHONE_Y + 0.006, ICON_Z), m_low),
        box(kit, "icon_n", (0.003, 0.002, 0.0008),
            (PHONE_X + 0.0125, PHONE_Y, ICON_Z), m_low),
        box(kit, "icon_bar", (0.0035, 0.006, 0.0009),
            (PHONE_X - 0.008, PHONE_Y, ICON_Z + 0.0001), m_low),
    ]
    name_part(kit.join(icon_parts, "LowBatt_Icon"), "LowBatt_Icon")

    # --- charger (Innerscene, CC0, 52 x 36 x 40 mm) ----------------------
    import_model(kit, "charger", (CHARGER_X, CHARGER_Y, MAT_TOP), 0.052,
                 names={
                     "Body": "Charger_Body",
                     "Plug pin": "Charger_Pin_A",
                     "Plug pin.001": "Charger_Pin_B",
                 })

    # --- power bank (Innerscene, CC0, 140 x 70 x 15.3 mm) ----------------
    import_model(
        kit, "powerbank", (PB_X, PB_Y, MAT_TOP), 0.140,
        rotation=(0.0, 0.0, math.radians(180)),
        names={
            "Body": "PB_Body",
            "LED": "PB_LED_0",
            "LED.001": "PB_LED_1",
            "LED.002": "PB_LED_2",
            "LED.003": "PB_LED_3",
        },
    )

    # --- spare cable + lamp ----------------------------------------------
    import_model(kit, "kabel", (-0.440, 0.080, MAT_TOP), 0.11174,
                 names={
                     "Cable": "Spare_Cable",
                     "Plug housing": "Spare_Plug_A",
                     "Plug housing.001": "Spare_Plug_B",
                     "Plug metal": "Spare_Plug_Metal_A",
                     "Plug metal.001": "Spare_Plug_Metal_B",
                 })
    import_model(kit, "lampu", (LAMP_X, LAMP_Y, TABLE_TOP), 0.3641,
                 names={
                     "industrial_pipe_lamp": "Lamp_Body",
                     "industrial_pipe_lamp_bulb": "Lamp_Bulb",
                     "industrial_pipe_lamp_switch": "Lamp_Switch",
                 })
    # Bulb glow: a small emissive sphere inside the glass.
    kit.sphere(0.011, (LAMP_X, LAMP_Y - 0.0619, TABLE_TOP + 0.2996), m_lamp)
    name_part(bpy.context.object, "Lamp_Glow")

    # --- AC cord: socket plug -> charger ---------------------------------
    cable(kit, "AC_Cord", [
        (SOCKET_X, WALL_Y - 0.024, SOCKET_Z + 0.050),
        (SOCKET_X - 0.010, WALL_Y - 0.012, SOCKET_Z - 0.030),
        (SOCKET_X - 0.040, WALL_Y - 0.010, 0.930),
        (SOCKET_X - 0.055, 0.250, 0.812),
        (SOCKET_X + 0.020, 0.040, 0.804),
        (SOCKET_X + 0.060, -0.110, 0.804),
        (CHARGER_X - 0.010, CHARGER_Y + 0.002, 0.815),
    ], 0.0024, m_white, samples=12)
    box(kit, "Cord_Gland", (0.006, 0.010, 0.010),
        (CHARGER_X - 0.024, CHARGER_Y, 0.815), m_white, bevel=0.002)

    # --- USB-C cable: charger -> phone (shown from S07 on) ---------------
    cable(kit, "Active_Cable", [
        (CHARGER_X + 0.026, CHARGER_Y, 0.818),
        (CHARGER_X + 0.040, CHARGER_Y - 0.035, 0.810),
        (CHARGER_X + 0.085, CHARGER_Y - 0.085, 0.8035),
        (-0.120, -0.235, 0.8030),
        (-0.070, -0.235, 0.8030),
        (PHONE_X, PHONE_Y - 0.0805, 0.8065),
    ], 0.0022, m_white, samples=12)
    box(kit, "Cable_Plug_Charger", (0.012, 0.008, 0.0065),
        (CHARGER_X + 0.026, CHARGER_Y, 0.818), m_white, bevel=0.002)
    box(kit, "Cable_Plug_Phone", (0.010, 0.007, 0.0055),
        (PHONE_X, PHONE_Y - 0.0805, 0.8065), m_white, bevel=0.002)

    # --- USB-C cable: power bank -> phone (S14 only) --------------------
    cable(kit, "PB_Cable", [
        (PB_X - 0.070, PB_Y, 0.8085),
        (PB_X - 0.105, PB_Y - 0.035, 0.8060),
        (0.080, -0.225, 0.8030),
        (0.010, -0.235, 0.8030),
        (PHONE_X, PHONE_Y - 0.0805, 0.8065),
    ], 0.0022, m_white, samples=12)
    box(kit, "PB_Cable_Plug", (0.010, 0.007, 0.0055),
        (PHONE_X, PHONE_Y - 0.0805, 0.8065), m_white, bevel=0.002)

    # --- lamp cord: base -> wall, then out of frame ----------------------
    cable(kit, "Lamp_Cable", [
        (LAMP_X + 0.060, LAMP_Y, 0.8030),
        (0.500, 0.200, 0.8030),
        (0.540, WALL_Y - 0.010, 0.860),
        (0.540, WALL_Y - 0.010, 1.050),
    ], 0.0022, m_offwhite, samples=12)

    # --- hypothetical direct AC cable: socket -> phone (S06 only) --------
    cable(kit, "Direct_Cable", [
        (SOCKET_X, WALL_Y - 0.024, SOCKET_Z + 0.050),
        (SOCKET_X - 0.020, WALL_Y - 0.012, SOCKET_Z - 0.040),
        (SOCKET_X - 0.060, 0.180, 0.960),
        (SOCKET_X - 0.070, -0.020, 0.880),
        (-0.180, -0.220, 0.825),
        (-0.090, -0.245, 0.806),
        (PHONE_X, PHONE_Y - 0.0805, 0.8065),
    ], 0.0026, m_red, samples=12)
    box(kit, "Direct_Plug", (0.012, 0.008, 0.0065),
        (PHONE_X, PHONE_Y - 0.0805, 0.8065), m_red, bevel=0.002)

    # ------------------------------------------------------------
    # Open charger (diagram; real 52 x 36 x 40 mm footprint)
    # ------------------------------------------------------------
    CX, CY = CHARGER_X, CHARGER_Y
    box(kit, "Charger_Open_Base", (0.052, 0.036, 0.003),
        (CX, CY, MAT_TOP + 0.0015), m_white)
    walls = (
        ("Charger_Open_Wall_L", (0.002, 0.036, 0.030), (CX - 0.025, CY, MAT_TOP + 0.017)),
        ("Charger_Open_Wall_R", (0.002, 0.036, 0.030), (CX + 0.025, CY, MAT_TOP + 0.017)),
        ("Charger_Open_Wall_F", (0.052, 0.002, 0.030), (CX, CY - 0.017, MAT_TOP + 0.017)),
        ("Charger_Open_Wall_B", (0.052, 0.002, 0.030), (CX, CY + 0.017, MAT_TOP + 0.017)),
    )
    for name, size, loc in walls:
        box(kit, name, size, loc, m_white)
    box(kit, "Charger_Open_Lid", (0.052, 0.036, 0.002),
        (CX, CY, MAT_TOP + 0.035), m_white, bevel=0.002)
    box(kit, "Charger_PCB", (0.046, 0.030, 0.0015),
        (CX, CY, MAT_TOP + 0.0045), m_pcb)

    PCB_Z = MAT_TOP + 0.0053
    # AC terminals at the -X end
    for i, y in enumerate((-0.006, 0.006)):
        box(kit, f"AC_Terminal_{i}", (0.004, 0.003, 0.006),
            (CX - 0.020, CY + y, MAT_TOP + 0.008), m_silver)
    # diode bridge package
    box(kit, "Diode_Bridge", (0.010, 0.009, 0.004),
        (CX - 0.010, CY, MAT_TOP + 0.0085), m_dark, bevel=0.001)
    for i, (x, y) in enumerate(((-0.004, -0.004), (0.004, -0.004),
                                (-0.004, 0.004), (0.004, 0.004))):
        box(kit, f"Diode_Leg_{i}", (0.0012, 0.0012, 0.003),
            (CX - 0.010 + x, CY + y, MAT_TOP + 0.0060), m_silver)
    # electrolytic capacitor
    cyl(kit, "Capacitor", 0.0046, 0.012,
        (CX - 0.001, CY - 0.0065, MAT_TOP + 0.0125), m_cap)
    cyl(kit, "Capacitor_Top", 0.0046, 0.0008,
        (CX - 0.001, CY - 0.0065, MAT_TOP + 0.0189), m_silver)
    # transformer: ferrite core + two copper coils
    box(kit, "Transformer", (0.016, 0.013, 0.012),
        (CX + 0.011, CY + 0.003, MAT_TOP + 0.011), m_ferrite, bevel=0.001)
    for side, y in (("A", CY - 0.006), ("B", CY + 0.012)):
        cyl(kit, f"Transformer_Coil_{side}", 0.0048, 0.006,
            (CX + 0.011, y, MAT_TOP + 0.011), m_copper, vertices=24,
            rot=(0, math.radians(90), 0))
        for ring in range(3):
            torus(kit, f"Transformer_Ring_{side}{ring}", 0.0048, 0.0007,
                  (CX + 0.011 + (ring - 1) * 0.002, y, MAT_TOP + 0.011),
                  m_copper, rot=(0, math.radians(90), 0))
    # switching IC and USB output
    box(kit, "Switch_IC", (0.006, 0.005, 0.002),
        (CX + 0.020, CY - 0.009, MAT_TOP + 0.0065), m_dark)
    box(kit, "USB_Out", (0.005, 0.010, 0.005),
        (CX + 0.023, CY, MAT_TOP + 0.008), m_silver, bevel=0.001)
    box(kit, "USB_Out_Slot", (0.001, 0.006, 0.0025),
        (CX + 0.0255, CY, MAT_TOP + 0.008), m_dark)
    # copper traces on the PCB (thin, under the parts)
    cable(kit, "Trace_A", [
        (CX - 0.021, CY - 0.010, PCB_Z),
        (CX - 0.016, CY - 0.010, PCB_Z),
        (CX - 0.014, CY - 0.004, PCB_Z),
    ], 0.00045, m_copper, samples=6)
    cable(kit, "Trace_B", [
        (CX - 0.006, CY + 0.004, PCB_Z),
        (CX - 0.002, CY + 0.004, PCB_Z),
        (CX + 0.001, CY - 0.003, PCB_Z),
    ], 0.00045, m_copper, samples=6)
    cable(kit, "Trace_C", [
        (CX + 0.004, CY - 0.003, PCB_Z),
        (CX + 0.006, CY - 0.003, PCB_Z),
        (CX + 0.008, CY + 0.003, PCB_Z),
    ], 0.00045, m_copper, samples=6)
    cable(kit, "Trace_D", [
        (CX + 0.017, CY, PCB_Z),
        (CX + 0.019, CY, PCB_Z),
        (CX + 0.021, CY, PCB_Z),
    ], 0.00045, m_copper, samples=6)

    # ------------------------------------------------------------
    # Open phone (diagram inside the real frame)
    # ------------------------------------------------------------
    box(kit, "Phone_Inner", (0.072, 0.150, 0.0012),
        (PHONE_X, PHONE_Y, MAT_TOP + 0.0030), m_dark)
    box(kit, "Battery_Cell", (0.062, 0.100, 0.0045),
        (PHONE_X, PHONE_Y + 0.015, MAT_TOP + 0.0055), m_battery, bevel=0.002)
    box(kit, "Battery_Top", (0.060, 0.098, 0.0008),
        (PHONE_X, PHONE_Y + 0.015, MAT_TOP + 0.00805), m_battery_top)
    for i, x in enumerate((-0.020, 0.020)):
        box(kit, f"Battery_Tab_{i}", (0.010, 0.004, 0.0010),
            (PHONE_X + x, PHONE_Y + 0.067, MAT_TOP + 0.0083), m_gold)
    # fill plane, pivot at its bottom edge (set after all parts exist)
    box(kit, "Battery_Fill", (0.058, 0.094, 0.0006),
        (PHONE_X, PHONE_Y + 0.015, MAT_TOP + 0.00835), m_fill)
    box(kit, "Charge_Board", (0.070, 0.038, 0.0015),
        (PHONE_X, PHONE_Y - 0.061, MAT_TOP + 0.0038), m_pcb)
    box(kit, "Charge_IC", (0.010, 0.010, 0.0020),
        (PHONE_X + 0.015, PHONE_Y - 0.061, MAT_TOP + 0.0055), m_dark)
    box(kit, "Charge_Switch", (0.008, 0.002, 0.0020),
        (PHONE_X - 0.005, PHONE_Y - 0.055, MAT_TOP + 0.0060), m_copper)
    box(kit, "Phone_Port_Inner", (0.009, 0.006, 0.0030),
        (PHONE_X, PHONE_Y - 0.0805, MAT_TOP + 0.0045), m_silver)
    box(kit, "Phone_Port_Slot", (0.005, 0.0015, 0.0015),
        (PHONE_X, PHONE_Y - 0.0835, MAT_TOP + 0.0045), m_dark)

    # ------------------------------------------------------------
    # Open power bank (diagram)
    # ------------------------------------------------------------
    PX, PY = PB_X, PB_Y
    box(kit, "PB_Open_Base", (0.140, 0.070, 0.003),
        (PX, PY, MAT_TOP + 0.0015), m_dark)
    pb_walls = (
        ("PB_Open_Wall_L", (0.002, 0.070, 0.012), (PX - 0.069, PY, MAT_TOP + 0.009)),
        ("PB_Open_Wall_R", (0.002, 0.070, 0.012), (PX + 0.069, PY, MAT_TOP + 0.009)),
        ("PB_Open_Wall_F", (0.140, 0.002, 0.012), (PX, PY - 0.034, MAT_TOP + 0.009)),
        ("PB_Open_Wall_B", (0.140, 0.002, 0.012), (PX, PY + 0.034, MAT_TOP + 0.009)),
    )
    for name, size, loc in pb_walls:
        box(kit, name, size, loc, m_dark)
    box(kit, "PB_Open_Lid", (0.140, 0.070, 0.002),
        (PX, PY, MAT_TOP + 0.018), m_dark, bevel=0.002)
    for i, x in enumerate((-0.020, 0.040)):
        box(kit, f"PB_Cell_{i}", (0.050, 0.056, 0.008),
            (PX + x, PY, MAT_TOP + 0.008), m_battery, bevel=0.002)
        box(kit, f"PB_Cell_Top_{i}", (0.048, 0.054, 0.0008),
            (PX + x, PY, MAT_TOP + 0.0124), m_battery_top)
    box(kit, "PB_PCB", (0.018, 0.056, 0.002),
        (PX - 0.058, PY, MAT_TOP + 0.0065), m_pcb)
    box(kit, "PB_Port", (0.008, 0.020, 0.006),
        (PX - 0.067, PY, MAT_TOP + 0.0075), m_silver, bevel=0.001)
    for i, y in enumerate((-0.012, -0.004, 0.004, 0.012)):
        box(kit, f"PB_LED_Open_{i}", (0.004, 0.002, 0.0008),
            (PX - 0.056, PY + y, MAT_TOP + 0.0080), m_led_blue)

    # ------------------------------------------------------------
    # Diagram elements: waves, beads, heat, ring
    # ------------------------------------------------------------
    sine_wave(kit, "AC_Wave", 0.180, 0.028, 2.0, 0.0018, m_ac)
    sine_wave(kit, "PWM_Wave", 0.180, 0.020, 12.0, 0.0016, m_ac)
    sine_wave(kit, "DC_Wave", 0.180, 0.0008, 1.0, 0.0018, m_dc,
              ripple=0.0022)
    kit.sphere(0.0028, (0, 0, 0), m_flow)
    name_part(bpy.context.object, "Flow_Bead")
    for i in range(5):
        squiggle(kit, f"Heat_{i}", (-0.060 + i * 0.030, 0.0, 0.0), m_heat)
    torus(kit, "Green_Ring", 0.020, 0.0018, (0, 0, 0), m_safe)

    # ------------------------------------------------------------
    # Pivots
    # ------------------------------------------------------------
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for obj in meshes:
        if obj.name == "Charge_Switch":
            lo, hi = bounds(obj)
            kit.origin_to(obj, (lo[0] + 0.0004, (lo[1] + hi[1]) / 2,
                                (lo[2] + hi[2]) / 2))
        elif obj.name == "Battery_Fill":
            lo, hi = bounds(obj)
            kit.origin_to(obj, ((lo[0] + hi[0]) / 2, lo[1] + 0.0004,
                                (lo[2] + hi[2]) / 2))
        else:
            kit.origin_to(obj, kit.bbox_center(obj))

    # ------------------------------------------------------------
    # Roles, anchors, required names
    # ------------------------------------------------------------
    for obj in meshes:
        kit.role(obj, "static")

    def anchor(name, key, point):
        kit.anchor(bpy.data.objects[name], key, point)

    anchor("HP_Frame", "screen", (PHONE_X, PHONE_Y,
                                  MAT_TOP + 0.0097))
    anchor("Battery_Cell", "top", (PHONE_X, PHONE_Y + 0.015,
                                   MAT_TOP + 0.0080))
    anchor("Charger_Body", "port", (CHARGER_X + 0.026, CHARGER_Y,
                                    MAT_TOP + 0.020))
    anchor("USB_Out", "usb", (CX + 0.023, CY, MAT_TOP + 0.008))
    anchor("Socket_Face", "front", (SOCKET_X, WALL_Y - 0.006,
                                    SOCKET_Z + 0.058))
    anchor("PB_Body", "port", (PB_X - 0.070, PB_Y, MAT_TOP + 0.008))
    anchor("PB_Port", "port", (PX - 0.067, PY, MAT_TOP + 0.008))
    anchor("Lamp_Bulb", "glow", (LAMP_X, LAMP_Y - 0.0619,
                                 TABLE_TOP + 0.2996))
    anchor("Meja", "top", (0.0, 0.0, TABLE_TOP))
    anchor("AC_Wave", "start", (-0.090, 0.0, 0.0))
    anchor("AC_Wave", "end", (0.090, 0.0, 0.0))
    anchor("DC_Wave", "start", (-0.090, 0.0, 0.0))
    anchor("DC_Wave", "end", (0.090, 0.0, 0.0))

    kit.require(
        # set
        "Floor", "Wall", "Meja", "Desk_Mat",
        "Socket_Plate", "Socket_Face", "Socket_Slots", "Socket_Plug",
        "Socket_Pin_0", "Socket_Pin_1", "AC_Cord", "Cord_Gland",
        # phone exterior
        "HP_Frame", "HP_Back", "HP_Screen", "HP_Glass", "HP_Keys",
        "HP_Key_Gaps", "HP_SIM", "HP_Port", "HP_Camera_Island",
        "HP_Camera_Cover", "HP_Camera_Lenses", "HP_Camera_Rings",
        "HP_Earpiece", "HP_Flash", "LowBatt_Icon",
        # charger / power bank / lamp / cables
        "Charger_Body", "Charger_Pin_A", "Charger_Pin_B",
        "PB_Body", "PB_LED_0", "PB_LED_1", "PB_LED_2", "PB_LED_3",
        "Lamp_Body", "Lamp_Bulb", "Lamp_Switch", "Lamp_Glow", "Lamp_Cable",
        "Spare_Cable", "Spare_Plug_A", "Spare_Plug_B",
        "Active_Cable", "Cable_Plug_Charger", "Cable_Plug_Phone",
        "PB_Cable", "PB_Cable_Plug", "Direct_Cable", "Direct_Plug",
        # open charger
        "Charger_Open_Base", "Charger_Open_Wall_L", "Charger_Open_Wall_R",
        "Charger_Open_Wall_F", "Charger_Open_Wall_B", "Charger_Open_Lid",
        "Charger_PCB", "AC_Terminal_0", "AC_Terminal_1", "Diode_Bridge",
        "Diode_Leg_0", "Diode_Leg_1", "Diode_Leg_2", "Diode_Leg_3",
        "Capacitor", "Capacitor_Top", "Transformer",
        "Transformer_Coil_A", "Transformer_Coil_B", "Switch_IC", "USB_Out",
        "USB_Out_Slot", "Trace_A", "Trace_B", "Trace_C", "Trace_D",
        # open phone
        "Phone_Inner", "Battery_Cell", "Battery_Top", "Battery_Tab_0",
        "Battery_Tab_1", "Battery_Fill", "Charge_Board", "Charge_IC",
        "Charge_Switch", "Phone_Port_Inner", "Phone_Port_Slot",
        # open power bank
        "PB_Open_Base", "PB_Open_Wall_L", "PB_Open_Wall_R",
        "PB_Open_Wall_F", "PB_Open_Wall_B", "PB_Open_Lid",
        "PB_Cell_0", "PB_Cell_1", "PB_Cell_Top_0", "PB_Cell_Top_1",
        "PB_PCB", "PB_Port", "PB_LED_Open_0", "PB_LED_Open_1",
        "PB_LED_Open_2", "PB_LED_Open_3",
        # diagram
        "AC_Wave", "PWM_Wave", "DC_Wave", "Flow_Bead", "Heat_0", "Heat_1",
        "Heat_2", "Heat_3", "Heat_4", "Green_Ring",
    )

    tris = 0
    for obj in meshes:
        obj.data.calc_loop_triangles()
        tris += len(obj.data.loop_triangles)
    print(f"[INFO] mesh objects: {len(meshes)}, triangles: {tris}")


if __name__ == "__main__":
    run(build, __file__)
