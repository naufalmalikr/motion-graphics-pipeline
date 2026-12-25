/**
 * Shot s1 — S01–S02: the indoor hook.
 *
 * The film opens inside the cutaway bedroom: the white indoor unit on the
 * shared wall, warm lamp and bed behind it, green status LED pulsing. At the
 * end of S02 the camera pushes toward the unit and the wall, handing off to
 * the outdoor panel in s2. s8 returns to `HOOK` exactly, so the loop seam is
 * the same frame, not a near-miss.
 *
 * This file also owns the shared shot kit (`prepShot`, `part`, `hide`,
 * `hidePrefixes`, `glow`, hide sets, and the three camera poses reused across
 * shots) used by s2–s8.
 */
import { BLOOM_THRESHOLD, TONE_EXPOSURE } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { lerp, smoothstep } from "@mgp/util.js";

/** Hook exposure multiplier; s8 ends on this exact value for the loop seam. */
export const HOOK_EXPOSURE = 0.49;

/** Per-shot exposure; set every frame because the renderer is shared. */
export function setExposure(ctx, mult) {
  ctx.renderer.toneMappingExposure = TONE_EXPOSURE * mult;
}

/** First and last frame of the film. s8 imports this and ends on it. */
export const HOOK = {
  az: 0.42, el: 0.12, height: 3.50, fill: 0.85,
  target: [0.46, 1.42, -1.80],
  offsetY: 20,
};

/** s1's push-in; the cut to the outdoor panel follows. */
export const S1_END = {
  az: 0.42, el: 0.07, height: 1.10, fill: 0.72,
  target: [0.86, 2.04, -1.82],
  offsetY: 55,
};

/** Wide section from the open right side; reused by s6, s7 and s8. */
export const WIDE = {
  az: Math.PI / 2, el: 0.10, height: 2.30, fill: 0.98,
  target: [0.55, 1.62, -2.00],
  offsetY: 40,
};

/**
 * Clone the GLB per shot. Materials are cloned too: shots live in one page,
 * so an emissive write in s4 must not leak into s7.
 */
export function prepShot(ctx, shotId) {
  const root0 = ctx.assets && ctx.assets.root;
  if (!root0) throw new Error(`shot ${shotId} needs the GLB, but ctx.assets.root is null`);
  const root = root0.clone(true);
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true;
    o.receiveShadow = true;
    const src = Array.isArray(o.material) ? o.material : [o.material];
    const mats = src.map((m) => m.clone());
    o.material = Array.isArray(o.material) ? mats : mats[0];
  });
  ctx.scene.add(root);
  return root;
}

/** Named part of a shot's private GLB copy; throws loudly when absent. */
export function part(root, shotId, name) {
  const o = root.getObjectByName(name);
  if (!o) throw new Error(`shot ${shotId}: part "${name}" is missing from the GLB (see parts.json)`);
  return o;
}

/** Hide exact part names. Missing names are a typo, not a silent gap. */
export function hide(root, shotId, names) {
  for (const name of names) {
    const o = root.getObjectByName(name);
    if (!o) throw new Error(`shot ${shotId}: cannot hide missing part "${name}"`);
    o.visible = false;
  }
}

/** Hide every mesh whose name starts with one of these prefixes. */
export function hidePrefixes(root, shotId, prefixes) {
  const found = new Set();
  root.traverse((o) => {
    if (!o.isMesh) return;
    if (prefixes.some((p) => o.name.startsWith(p))) {
      o.visible = false;
      found.add(o.name);
    }
  });
  if (!found.size) {
    throw new Error(`shot ${shotId}: hidePrefixes(${prefixes.join(", ")}) matched no mesh`);
  }
}

/** Emissive arrow (shaft + head); +Y points along it. */
export function arrow(THREE, color, length = 0.28, radius = 0.03, intensity = 1.5) {
  const mat = new THREE.MeshStandardMaterial({
    color, emissive: color, emissiveIntensity: intensity,
    roughness: 0.38, metalness: 0,
    transparent: true, opacity: 0, depthWrite: false,
  });
  const g = new THREE.Group();
  const shaft = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, length * 0.62, 14), mat);
  shaft.position.y = -length * 0.19;
  const head = new THREE.Mesh(
    new THREE.ConeGeometry(radius * 2.1, length * 0.38, 18), mat);
  head.position.y = length * 0.31;
  g.add(shaft, head);
  g.userData.mat = mat;
  g.visible = false;
  return g;
}

export function setArrow(a, opacity) {
  a.userData.mat.opacity = opacity;
  a.visible = opacity > 0.002;
}

/** Traverse a mesh and set every material's emissive colour/intensity. */
export function glow(obj, color, intensity) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m || !m.emissive) continue;
      m.emissive.set(color);
      m.emissiveIntensity = intensity;
    }
  });
}

/** Set emissive intensity while keeping the authored emissive hue. */
export function glowIntensity(obj, intensity) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m || !m.emissive) continue;
      m.emissiveIntensity = intensity;
    }
  });
}

/**
 * Everything in the metal service room. Hidden for any shot that lives in
 * the bedroom or on the outdoor wall.
 */
export const SERVICE_PREFIXES = [
  "Service_", "Bench_", "Board_", "Traditional_", "Relay_",
  "Capacitor_", "Rectifier_", "Trace_", "Terminal_", "Reactor_",
  "Control_IC", "Heatsink_", "IPM_", "Compressor_",
];

/** The room, wall and indoor side, hidden for service-room shots. */
export const ROOM_HIDE_PREFIXES = [
  "Room_", "Baseboard_", "Window_", "Wall_", "Bed", "Nightstand",
  "Lamp", "Rug", "Plant", "Indoor_", "Thermistor_",
  "Unit_Outdoor", "Outdoor_",
];
export const ROOM_HIDE_EXACT = ["Unit_Indoor"];

/** Interior-only parts hidden for the exterior panel shot (s2). */
export const OUTDOOR_HIDE_PREFIXES = [
  ...SERVICE_PREFIXES,
  "Bed", "Nightstand", "Lamp", "Rug", "Plant", "Indoor_", "Thermistor_",
];
export const OUTDOOR_HIDE_EXACT = [
  "Unit_Indoor", "Outdoor_Pipe_A", "Outdoor_Pipe_B",
  "Outdoor_Pipe_Insulation", "Wall_Pipe_Hole",
];

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.35, rim: 1.55, fill: 0.40, env: 0.24, hemi: 0.30,
      shadowSize: 1.6,
    });

    // The bedside lamp is the warm source; the stage key is deliberately
    // low so the room reads as night, not daylight.
    const lamp = new THREE.PointLight(0xffb060, 2.6, 3.4, 2);
    lamp.position.set(-0.30, 0.92, -1.48);
    scene.add(lamp);

    const root = prepShot(ctx, "s1");
    hidePrefixes(root, "s1", [...SERVICE_PREFIXES, "Unit_Outdoor", "Outdoor_", "Thermistor_", "Wall_Pipe_Hole"]);
    hide(root, "s1", ["Indoor_Pipe_Cover"]);

    const r = rig(ctx, { fov: 26, ...HOOK });
    const aim = new THREE.Vector3(...HOOK.target);

    anim.onUpdate((tLocal, p) => {
      setExposure(ctx, HOOK_EXPOSURE);
      // Hold the hook for S01, then push toward the unit as the question lands.
      const push = smoothstep(0.38, 0.82, p);
      const az = lerp(HOOK.az, S1_END.az, push);
      const el = lerp(HOOK.el, S1_END.el, push);
      const v = lerp(HOOK.height / HOOK.fill, S1_END.height / S1_END.fill, push);
      const fill = HOOK.height / v;
      const offY = lerp(HOOK.offsetY, S1_END.offsetY, push);
      aim.set(
        lerp(HOOK.target[0], S1_END.target[0], push),
        lerp(HOOK.target[1], S1_END.target[1], push),
        lerp(HOOK.target[2], S1_END.target[2], push),
      );
      r.set(az, el, fill, aim, offY, 0);
    });

    return { cam: r.cam, bloom: 0.20, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
