/**
 * Shot s1 — hook: the hot back of the unit (S01 → S03).
 *
 * This file also hosts the small shot kit the other five shots import
 * (`prepShot`, `arrow`, `fanOmega`, `HOOK`). It lives here rather than in a new
 * module because the production's write scope is `scene.js` + `shots/s1..s6.js`.
 *
 * Camera: close three-quarter from the outdoor side, aimed at the *round grille
 * centre* (x 0.213, y 1.335, z −0.15), not the cabinet centre, so the grille
 * fills the frame instead of sitting off to one side. It holds for S01, orbits
 * ~40° toward the indoor side during S02, and settles side-on for S03 where the
 * blue indoor arrow and the orange outdoor arrow move in opposite directions.
 *
 * Beat fractions mirror `timeline.json` (S02 at 4.04 s, S03 at 7.34 s of a
 * 10.58 s shot). Fractions rather than absolute seconds keep the beats in
 * proportion if the narration is re-timed, which is all a shot can do without
 * reading the timeline at runtime.
 *
 * The fan spins about its own pivot on the grille axis (author put the pivot at
 * the cage centre). One constant angular velocity is shared by every shot so
 * the film seam has matching velocity; s6 shifts phase so its last frame lands
 * exactly on this shot's first frame.
 */
import { BLOOM_THRESHOLD, COL_BG, plateColor } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, lerp, smoothstep } from "@mgp/util.js";

/** Opening pose. s6 imports this so the loop seam cannot drift. */
export const HOOK = {
  az: 2.62, el: 0.14, height: 0.90, fill: 0.52,
  target: [0.213, 1.335, -0.15],
  offsetY: 90,
};

/**
 * Fan angular velocity for the film, in rad/s.
 *
 * Plan §3.5 rule 2 asks for periodic motion to complete whole cycles over the
 * film so the seam is continuous in value *and* velocity. A fixed 2.6 rad/s does
 * not: 2.6 × 60.402 is 24.99 turns, so the last frame of the film sits ~0.09 rad
 * past a whole turn and the loop step becomes ~7× an ordinary frame step — a
 * visible blade jump at the seam.
 *
 * Rounding the *turn count* instead of the speed fixes it: 25 turns over 60.402 s
 * is 2.6004 rad/s (0.02% different, invisible), the angle is 0 at t=0, and it is
 * exactly 2π·25 at t=TOTAL — i.e. 0 again, with the same slope. `total` comes
 * from the timeline, so a re-timed narration keeps the rule instead of quietly
 * breaking the seam.
 */
export function fanOmega(total, turns = 25) {
  return (TAU * turns) / total;
}

/** Barrier-free parts that belong to later shots only. */
export const CUTAWAY_PARTS = [
  "Tray", "Pedestal", "Evaporator_Coil", "Condenser_Coil", "Compressor",
  "Expansion_Valve", "Pipe_Cold_Gas", "Pipe_Hot_Gas", "Pipe_Liquid",
  "Pipe_Cold_In", "Flow_A", "Flow_B", "Flow_C", "Flow_D",
];

export const EFFECT_PARTS = [
  "Heat_0", "Heat_1", "Heat_2", "Heat_3", "Heat_4",
  "Cold_0", "Cold_1", "Cold_2",
];

/**
 * Render the wall section as the plate itself.
 *
 * The plate is a fixed contract (#e9ebee) and the caption sits on it, but a
 * lit 0.855-grey wall renders ~218 — it would eat the caption's contrast and
 * make the frame corner stop matching the plate. The old EEVEE scene solved
 * this with an emissive wall at a measured strength; here it is explicit:
 * `plateColor()` returns the linear value ACES maps back to #e9ebee, so a basic
 * material drawn with it is the plate, exactly. The window opening still reads
 * because `Trim` (a mid-grey frame line) is left lit.
 *
 * `castShadow` is off: a plate-coloured surface that casts would print a grey
 * shadow onto the set, which is the thing being avoided.
 */
export function plateWalls(THREE, ctx, root, plateColor, colBg) {
  const mat = new THREE.MeshBasicMaterial({ color: plateColor(colBg) });
  for (const name of ["Wall_Left", "Wall_Right", "Wall_Head", "Wall_Sill"]) {
    const obj = part(root, ctx.shot, name);
    obj.traverse((o) => {
      if (!o.isMesh) return;
      o.material = mat;
      // The wall still casts: a plate-coloured surface that casts is how the
      // window opening reads at all (the old EEVEE set did the same with an
      // emissive wall). It must not *receive*, or it would shade off-plate.
      o.castShadow = true;
      o.receiveShadow = false;
    });
  }
  return mat;
}

/**
 * Build a shot-private copy of the GLB.
 *
 * Every shot gets its own copy and its own material instances: shots run in the
 * same page, so sharing one GLB root would let one shot's opacity/emissive
 * writes leak into another's frame.
 */
export function prepShot(ctx, shotId, hide) {
  const root0 = ctx.assets && ctx.assets.root;
  if (!root0) throw new Error(`shot ${shotId} needs the GLB, but ctx.assets.root is null`);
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
    if (!o) throw new Error(`shot ${shotId}: part "${name}" is missing from the GLB (see parts.json)`);
    o.visible = false;
  }
  ctx.scene.add(root);
  return root;
}

/** Named part of a shot's private GLB copy; throws loudly when absent. */
export function part(root, shotId, name) {
  const o = root.getObjectByName(name);
  if (!o) throw new Error(`shot ${shotId}: part "${name}" is missing from the GLB (see parts.json)`);
  return o;
}

/**
 * Emissive arrow (shaft + head); +Y points along it.
 *
 * Transparent from construction: flipping `transparent` per frame would
 * recompile the shader mid-shot, which reads as a hitch.
 */
export function arrow(THREE, color, length = 0.28, radius = 0.03, intensity = 1.5, overlay = false) {
  const mat = new THREE.MeshStandardMaterial({
    color, emissive: color, emissiveIntensity: intensity,
    roughness: 0.38, metalness: 0,
    transparent: true, opacity: 0, depthWrite: false,
    // `overlay` draws the arrow over set geometry. Used only where the
    // illustration must cross a solid wall (S13's plume leaving the room):
    // from indoors there is no line of sight to the outdoor side, and the film's
    // established language is a diagram arrow crossing the wall (S04 does the
    // same in three dimensions).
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

/**
 * `fill` that makes `visibleWidth` metres span the plate width for a rig whose
 * framing `height` is `rigHeight`.
 *
 * The plate is 9:16, so width — not height — is the tight dimension. Authoring
 * in "metres of visible width" (as the old ortho scenes did) keeps a subject
 * framed the same way in the perspective rig instead of hand-tuning `fill`.
 * `rig()` captures `height` per instance and only `fill` is mutable, so always
 * pass the same `rigHeight` the shot's rig was built with.
 */
export function fillFor(rigHeight, visibleWidth) {
  const ASPECT = 1080 / 1920;
  return (rigHeight * ASPECT) / visibleWidth;
}

/** `parts.json` entry for a part; throws by name when absent. */
export function partMeta(ctx, shotId, name) {
  const objects = ctx.assets && ctx.assets.parts && ctx.assets.parts.objects;
  const meta = objects && objects[name];
  if (!meta) throw new Error(`shot ${shotId}: parts.json has no entry for "${name}"`);
  return meta;
}

/**
 * Stand a heat/cold squiggle upright at (x, baseY, z).
 *
 * The squiggles were authored over the outdoor grille, but the same mesh is
 * reused over the bench and over the vent. Their pivot is the bbox centre, so
 * the placement uses the authored bbox height instead of guessing: the bottom
 * of the wave lands exactly on `baseY`.
 */
export function placeSquiggle(obj, meta, x, baseY, z) {
  const lo = meta.bbox[0];
  const hi = meta.bbox[1];
  const height = hi[1] - lo[1];
  obj.position.set(x, baseY + height / 2, z);
}

/** Fade a mesh's own materials (used for the emissive squiggles). */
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

const BEAT_S02 = 4.04 / 10.58;
const BEAT_S03 = 7.34 / 10.58;

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    // Lower key than the template: the cabinet is mid-grey and the plate is
    // fixed, so a softer key keeps the shell clearly darker than the silver
    // instead of washing the indoor face out at the S03 side angle.
    ctx.stage.apply(scene, {
      key: 1.9, rim: 2.6, fill: 0.45, env: 0.32, hemi: 0.36,
      shadowSize: 0.9,
    });

    const root = prepShot(ctx, "s1", [...CUTAWAY_PARTS, ...EFFECT_PARTS]);
    const fan = part(root, "s1", "Unit_Fan");
    plateWalls(THREE, ctx, root, plateColor, COL_BG);

    // Blue leaves the indoor vent (+Z); orange leaves the rear grille (−Z).
    // +Y rotated +90° about X points +Z; −90° points −Z.
    const blue = arrow(THREE, 0x1a6bff, 0.26, 0.030);
    blue.rotation.x = Math.PI / 2;
    blue.position.set(-0.18, 1.24, 0.24);
    scene.add(blue);

    const orange = arrow(THREE, 0xff5a14, 0.26, 0.030);
    orange.rotation.x = -Math.PI / 2;        // point −Z (out of the back)
    orange.position.set(0.46, 1.36, -0.30);
    scene.add(orange);

    // `height` is the framing reference (0.90 m ≈ the unit's height plus a
    // margin); `fill` 0.52 makes that 0.52 of the frame height, i.e. a visible
    // width of ~0.97 m — the 0.67 m grille then spans about two thirds of the
    // frame, which is the storyboard's hook.
    const r = rig(ctx, { fov: 26, height: HOOK.height, ...HOOK });
    // One target vector, re-set in place each frame: rig.set() clones it, so
    // allocating a fresh array per frame would also be wrong (`[x,y,z]` has no
    // `.clone`). Absolute values only.
    const aim = new THREE.Vector3(HOOK.target[0], HOOK.target[1], HOOK.target[2]);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: hold → 40° orbit → settle side-on -------------------
      // 150° → 112° (S02's orbit) → 100° (side-on for S03). A little extra
      // width as it settles keeps both arrows inside the frame.
      const u2 = smoothstep(BEAT_S02, BEAT_S02 + 0.22, p);
      const u3 = smoothstep(BEAT_S03, BEAT_S03 + 0.13, p);
      const az = lerp(lerp(HOOK.az, 1.96, u2), 1.75, u3);
      const el = lerp(lerp(HOOK.el, 0.10, u2), 0.08, u3);
      const fill = lerp(lerp(HOOK.fill, 0.44, u2), 0.33, u3);
      // Aim drifts from the grille centre to the cabinet centre as we go
      // side-on, so the split frame (front/back arrows) stays balanced.
      aim.set(
        lerp(HOOK.target[0], 0.06, u3),
        lerp(HOOK.target[1], 1.34, u3),
        lerp(HOOK.target[2], 0.0, u3),
      );
      r.set(az, el, fill, aim, HOOK.offsetY, 0);

      // ---- fan: one continuous function of film time ---------------------
      // s1 starts the film, so shot-local time *is* film time here. This is the
      // only definition of the fan angle in the film; s2/s5/s6 continue from it
      // and s6 lands on it exactly at the end (see fanOmega).
      fan.rotation.z = fanOmega(ctx.total) * tLocal;

      // ---- air arrows ----------------------------------------------------
      // They come up with S02 and slide outward on a whole number of cycles
      // over the shot, so their value and slope are continuous at both edges.
      const vis = smoothstep(BEAT_S02 - 0.02, BEAT_S02 + 0.12, p);
      const slide = Math.sin(TAU * 2 * p) * 0.045;
      setArrow(blue, vis);
      blue.position.set(-0.18, 1.24, 0.24 + 0.10 * vis + slide);
      setArrow(orange, vis);
      orange.position.set(0.46, 1.36, -0.30 - 0.10 * vis - slide);
    });

    return { cam: r.cam, bloom: 0.5, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
