/**
 * Shared shot helpers for "Kenapa isi daya HP harus pake charger?".
 *
 * Every shot gets a private clone of the GLB and private material instances:
 * shots share one page, so a material write in one shot must not leak into
 * another shot's frame. Parts are addressed by the names in `parts.json`.
 *
 * Coordinate reminder: the authored GLB is Y-up, `+Z` is the front of the set.
 * The wall is at negative Z; the phone is at +Z (Blender y = -0.12).
 */
import { BLOOM_THRESHOLD, COL_BG } from "@mgp/stage.js";

export { BLOOM_THRESHOLD, COL_BG };
export const TAU = Math.PI * 2;

/** Build a shot-private copy of the GLB. */
export function prepShot(ctx, shotId, hide = []) {
  const root0 = ctx.assets && ctx.assets.root;
  if (!root0) {
    throw new Error(`shot ${shotId} needs the GLB, but ctx.assets.root is null`);
  }
  const root = root0.clone(true);
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true;
    o.receiveShadow = true;
    const src = Array.isArray(o.material) ? o.material : [o.material];
    const mat = src.map((m) => m.clone());
    o.material = Array.isArray(o.material) ? mat : mat[0];
  });
  for (const name of hide) {
    const o = root.getObjectByName(name);
    if (!o) {
      throw new Error(
        `shot ${shotId}: part "${name}" is missing from the GLB (see parts.json)`,
      );
    }
    o.visible = false;
  }
  ctx.scene.add(root);
  return root;
}

/** Named part of a shot's private GLB copy; throws loudly when absent. */
export function part(root, shotId, name) {
  const o = root.getObjectByName(name);
  if (!o) {
    throw new Error(
      `shot ${shotId}: part "${name}" is missing from the GLB (see parts.json)`,
    );
  }
  return o;
}

/** A clone of a part, added under `parent` (defaults to the shot root). */
export function clonePart(THREE, root, shotId, name, parent = null) {
  const src = part(root, shotId, name);
  const copy = src.clone(true);
  copy.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    const cloned = mats.map((m) => m.clone());
    o.material = Array.isArray(o.material) ? cloned : cloned[0];
  });
  (parent || root).add(copy);
  return copy;
}

/** Fade a mesh's own materials; drops it out of the draw list at zero. */
export function fadeObj(obj, opacity) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      m.transparent = true;
      m.opacity = opacity;
      m.depthWrite = false;
    }
  });
  obj.visible = opacity > 0.002;
}

/**
 * Lift the battery stack a few millimetres above the phone frame.
 * The authored cell is nearly flush with the glass; from above that reads as a
 * lit screen, not as a cutaway. A small exploded lift gives the cell a visible
 * side wall and a contact shadow inside the frame.
 */
export function liftBattery(root, shotId, dy = 0.006) {
  for (const name of ["Battery_Cell", "Battery_Top", "Battery_Tab_0",
                      "Battery_Tab_1", "Battery_Fill"]) {
    const o = root.getObjectByName(name);
    if (!o) {
      throw new Error(
        `shot ${shotId}: part "${name}" is missing from the GLB (see parts.json)`,
      );
    }
    o.position.y += dy;
  }
}

/** A raised rim and a dark well around the lifted cell: a real cavity. */
export function batteryWell(THREE, root, color = 0xaab0b8) {
  const mat = new THREE.MeshStandardMaterial({
    color, metalness: 0.40, roughness: 0.52,
  });
  const g = new THREE.Group();
  const add = (w, h, d, x, z, y = 0.8145, m = mat) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m);
    mesh.position.set(x, y, z);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    g.add(mesh);
  };
  // Rim sits 6 mm above the lifted cell top (0.81475): a visible lip.
  add(0.002, 0.013, 0.114, -0.0535, 0.105);
  add(0.002, 0.013, 0.114, 0.0135, 0.105);
  add(0.069, 0.013, 0.002, -0.020, 0.0525);
  add(0.069, 0.013, 0.002, -0.020, 0.1575);
  // Dark floor under the cell, 3 mm below it: a contact shadow gap.
  const dark = new THREE.MeshStandardMaterial({
    color: 0x0d1117, metalness: 0.1, roughness: 0.85,
  });
  add(0.068, 0.004, 0.108, -0.020, 0.105, 0.807, dark);
  root.add(g);
  return g;
}

/** Raised lip around the opened power-bank cells; hides with the cutaway. */
export function powerBankWell(THREE, root, color = 0x8b9099) {
  const mat = new THREE.MeshStandardMaterial({
    color, metalness: 0.6, roughness: 0.35,
  });
  const g = new THREE.Group();
  const add = (w, h, d, x, z) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
    mesh.position.set(x, 0.810, z);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    g.add(mesh);
  };
  add(0.140, 0.010, 0.003, 0.200, 0.1265);
  add(0.140, 0.010, 0.003, 0.200, 0.1935);
  add(0.003, 0.010, 0.068, 0.1315, 0.160);
  add(0.003, 0.010, 0.068, 0.2685, 0.160);
  root.add(g);
  return g;
}

/** Square pulse train (5 cycles) for the switching stage. */
export function pulseTrain(THREE, {
  x = 0, y = 0, z = 0, length = 0.026, height = 0.012, cycles = 5,
  color = 0xff7a16, intensity = 2.0,
} = {}) {
  const mat = new THREE.MeshStandardMaterial({
    color, emissive: color, emissiveIntensity: intensity,
    roughness: 0.4, metalness: 0,
  });
  const g = new THREE.Group();
  const half = length / (cycles * 2);
  const th = 0.0012;
  const add = (w, h, px, py) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, th), mat);
    m.position.set(px, py, 0);
    g.add(m);
  };
  for (let i = 0; i < cycles; i++) {
    const x0 = -length / 2 + i * 2 * half;
    add(half * 0.86, 0.0012, x0 + half * 0.5, height / 2);
    add(half * 0.86, 0.0012, x0 + half * 1.5, -height / 2);
    add(0.0012, height, x0, 0);
    add(0.0012, height, x0 + half, 0);
  }
  g.position.set(x, y, z);
  g.userData.mat = mat;
  return g;
}

/** Clean sine tube in the XZ plane, for macro diagrams. */
export function sineLine(THREE, {
  length = 0.03, amplitude = 0.004, cycles = 2, radius = 0.0009,
  color = 0x1a6bff, intensity = 2.6, segments = 48,
} = {}) {
  const pts = [];
  for (let i = 0; i <= segments; i++) {
    const u = i / segments;
    pts.push(new THREE.Vector3(
      -length / 2 + length * u, 0, amplitude * Math.sin(TAU * cycles * u),
    ));
  }
  const curve = new THREE.CatmullRomCurve3(pts);
  const geo = new THREE.TubeGeometry(curve, segments, radius, 6, false);
  const mat = new THREE.MeshStandardMaterial({
    color, emissive: color, emissiveIntensity: intensity,
    roughness: 0.4, metalness: 0,
  });
  return new THREE.Mesh(geo, mat);
}

/** Straight emissive bar in the XZ plane (the flat DC output). */
export function flatLine(THREE, {
  length = 0.02, thickness = 0.0018,
  color = 0x1a6bff, intensity = 2.8,
} = {}) {
  const mat = new THREE.MeshStandardMaterial({
    color, emissive: color, emissiveIntensity: intensity,
    roughness: 0.4, metalness: 0,
  });
  return new THREE.Mesh(
    new THREE.BoxGeometry(length, thickness, thickness), mat);
}

/** Re-enable named parts that `prepShot` hid. */
export function show(root, names) {
  for (const name of names) part(root, "show", name).visible = true;
}

/** Hide named parts after `prepShot`. */
export function hide(root, names) {
  for (const name of names) part(root, "hide", name).visible = false;
}

/** Fade a list of parts to one opacity (used for a cutaway switch). */
export function setGroupOpacity(list, opacity) {
  for (const obj of list) fadeObj(obj, opacity);
}

/** Set emissive colour/intensity on every material of a mesh/group. */
export function setEmissive(obj, hex, intensity = 1.0) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m.emissive) continue;
      m.emissive.setHex(hex);
      m.emissiveIntensity = intensity;
    }
  });
}

/** Tint the phone's lock-screen material (red for low battery). */
export function tintPhoneScreen(root, shotId, hex = 0x8a0d08, intensity = 0.45) {
  const screen = part(root, shotId, "HP_Screen");
  screen.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m) continue;
      if (String(m.name).toLowerCase().includes("display showing")) {
        // A low-batt phone is dim, not a bright lock screen. Dropping the
        // wallpaper texture and drawing a near-black panel makes the red
        // battery glyph readable against the desk and the bloom.
        m.map = null;
        m.color.setHex(0x07080a);
        m.emissive.setHex(0x1a0300);
        m.emissiveIntensity = 0.22;
      }
    }
  });
}

/**
 * Emissive arrow (shaft + head); +Y points along it.
 * Transparent from construction: flipping `transparent` per frame recompiles
 * the shader and reads as a hitch.
 */
export function arrow(THREE, color, length = 0.06, radius = 0.006,
                      intensity = 1.8, overlay = false) {
  const mat = new THREE.MeshStandardMaterial({
    color, emissive: color, emissiveIntensity: intensity,
    roughness: 0.38, metalness: 0,
    transparent: true, opacity: 0, depthWrite: false,
    depthTest: !overlay,
  });
  const g = new THREE.Group();
  const shaft = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, length * 0.62, 14), mat);
  shaft.position.y = -length * 0.19;
  const head = new THREE.Mesh(
    new THREE.ConeGeometry(radius * 2.1, length * 0.38, 18), mat);
  head.position.y = length * 0.31;
  if (overlay) {
    shaft.renderOrder = 10;
    head.renderOrder = 10;
  }
  g.add(shaft, head);
  g.userData.mat = mat;
  g.visible = false;
  return g;
}

/** Set an arrow's fade; also drops it out of the draw list at zero. */
export function setArrow(a, opacity) {
  a.userData.mat.opacity = opacity;
  a.visible = opacity > 0.002;
}

/** `fill` that makes `visibleWidth` metres span the plate width. */
export function fillFor(rigHeight, visibleWidth) {
  const ASPECT = 1080 / 1920;
  return (rigHeight * ASPECT) / visibleWidth;
}

/** Parts that belong only to the opened charger diagram. */
export const CHARGER_OPEN = [
  "Charger_Open_Base", "Charger_Open_Wall_L", "Charger_Open_Wall_R",
  "Charger_Open_Wall_F", "Charger_Open_Wall_B", "Charger_Open_Lid",
  "Charger_PCB", "AC_Terminal_0", "AC_Terminal_1", "Diode_Bridge",
  "Diode_Leg_0", "Diode_Leg_1", "Diode_Leg_2", "Diode_Leg_3",
  "Capacitor", "Capacitor_Top", "Transformer", "Transformer_Coil_A",
  "Transformer_Coil_B", "Transformer_Ring_A0", "Transformer_Ring_A1",
  "Transformer_Ring_A2", "Transformer_Ring_B0", "Transformer_Ring_B1",
  "Transformer_Ring_B2", "Switch_IC", "USB_Out", "USB_Out_Slot",
  "Trace_A", "Trace_B", "Trace_C", "Trace_D",
];

/** Parts that belong only to the opened phone diagram. */
export const PHONE_OPEN = [
  "Phone_Inner", "Battery_Cell", "Battery_Top", "Battery_Tab_0",
  "Battery_Tab_1", "Battery_Fill", "Charge_Board", "Charge_IC",
  "Charge_Switch", "Phone_Port_Inner", "Phone_Port_Slot",
];

/** Phone exterior pieces that are removed for the cutaway. */
export const PHONE_SHELL_HIDE = [
  "HP_Back", "HP_Screen", "HP_Glass", "HP_Camera_Island",
  "HP_Camera_Cover", "HP_Camera_Lenses", "HP_Camera_Rings",
  "HP_Earpiece", "HP_Flash", "LowBatt_Icon",
];

/** Closed charger / power-bank pieces replaced by their cutaways. */
export const CLOSED_CHARGER = ["Charger_Body", "Charger_Pin_A",
                               "Charger_Pin_B"];
export const CLOSED_PB = ["PB_Body", "PB_LED_0", "PB_LED_1", "PB_LED_2",
                          "PB_LED_3"];

/** Parts that belong only to the opened power-bank diagram. */
export const PB_OPEN = [
  "PB_Open_Base", "PB_Open_Wall_L", "PB_Open_Wall_R", "PB_Open_Wall_F",
  "PB_Open_Wall_B", "PB_Open_Lid", "PB_Cell_0", "PB_Cell_1",
  "PB_Cell_Top_0", "PB_Cell_Top_1", "PB_PCB", "PB_Port",
  "PB_LED_Open_0", "PB_LED_Open_1", "PB_LED_Open_2", "PB_LED_Open_3",
];

/** Diagram-only parts. */
export const DIAGRAM = [
  "AC_Wave", "PWM_Wave", "DC_Wave", "Flow_Bead", "Heat_0", "Heat_1",
  "Heat_2", "Heat_3", "Heat_4", "Green_Ring",
];

/** Cables that are only shown in specific beats. */
export const CABLES = [
  "Active_Cable", "Cable_Plug_Charger", "Cable_Plug_Phone",
  "PB_Cable", "PB_Cable_Plug", "Direct_Cable", "Direct_Plug",
];

/** Everything not in the closed desk set. */
export const HIDDEN_SET = [...CHARGER_OPEN, ...PHONE_OPEN, ...PB_OPEN,
                          ...DIAGRAM, ...CABLES];

/**
 * Place an authored wave at a world position and orientation.
 * The authored wave runs along local X in the XZ plane; rotate about Y to
 * swing it into a camera-facing plane, and scale X/Z for length/amplitude.
 */
export function placeWave(obj, { x = 0, y = 0, z = 0, rx = 0, ry = 0,
                                 rz = 0, sx = 1, sz = 1 } = {}) {
  obj.position.set(x, y, z);
  obj.rotation.set(rx, ry, rz);
  obj.scale.set(sx, 1, sz);
  obj.visible = true;
}

/** A small emissive bead; caller sets its position each frame. */
export function bead(THREE, color, radius = 0.0028) {
  const mat = new THREE.MeshStandardMaterial({
    color, emissive: color, emissiveIntensity: 2.4,
    roughness: 0.3, metalness: 0,
    transparent: true, opacity: 1, depthWrite: false,
  });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 12, 10), mat);
  mesh.userData.mat = mat;
  return mesh;
}

/** Smooth 0..1 ramp with zero slope at both ends. */
export function smoothstep(a, b, x) {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
}

export function clamp01(x) {
  return Math.min(1, Math.max(0, x));
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}
