/**
 * Shot s1 — hook: the low-battery phone (S01 → S02).
 *
 * S01 is a macro three-quarter of the phone lying on the desk, screen red and
 * the battery glyph pulsing. S02 pulls back to the medium set: the wall socket
 * above the desk, the lamp, the charger, and the power bank, with the phone
 * still the nearest object. The last frame is the hook pose for s8.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HIDDEN_SET, lerp, part, prepShot, smoothstep,
  tintPhoneScreen,
} from "./common.js";

/** Opening pose. s8 imports this so the loop seam cannot drift. */
export const HOOK = {
  az: -0.62, el: 0.52, height: 0.24, fill: 0.76,
  target: [-0.020, 0.808, 0.120], offsetY: 80,
};

/** Medium set pose at the end of S02. */
const WIDE = {
  az: 0.08, el: 0.22, target: [0.030, 0.860, 0.020], offsetY: 30,
  // same rig height as HOOK; visible width 0.90 m holds the socket (x -0.28)
  // and the lamp (x 0.42) with a margin, without shrinking the cast too far.
  fill: (HOOK.height * (1080 / 1920)) / 0.90,
};

const BEAT_S02 = 0.38;

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.5, rim: 2.0, fill: 0.50, env: 0.28, hemi: 0.32,
      shadowSize: 0.95,
    });

    const root = prepShot(ctx, "s1", HIDDEN_SET);
    tintPhoneScreen(root, "s1", 0x8a0d08, 0.5);
    const icon = part(root, "s1", "LowBatt_Icon");
    // The coiled spare cable reads as "the charger is here, not connected".
    part(root, "s1", "Spare_Cable");
    part(root, "s1", "Charger_Body");
    part(root, "s1", "PB_Body");

    // A practical warm pool under the lamp. Same values in s8: the seam is a
    // pixel comparison at the end, so the lamp cannot change between them.
    const lamp = new THREE.PointLight(0xffb060, 0.85, 1.6, 2);
    lamp.position.set(0.42, 1.10, -0.06);
    scene.add(lamp);

    const r = rig(ctx, {
      fov: 26, height: HOOK.height, fill: HOOK.fill,
      az: HOOK.az, el: HOOK.el, target: HOOK.target, offsetY: HOOK.offsetY,
    });
    const aim = new THREE.Vector3(...HOOK.target);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: hold the phone, then pull back to the set -----------
      const push = smoothstep(0.06, 0.42, p);
      const pull = smoothstep(BEAT_S02, 0.73, p);
      const fill = lerp(lerp(HOOK.fill, 0.82, push), WIDE.fill, pull);
      const az = lerp(lerp(HOOK.az, -0.68, push), WIDE.az, pull);
      const el = lerp(lerp(HOOK.el, 0.56, push), WIDE.el, pull);
      aim.set(
        lerp(lerp(HOOK.target[0], -0.020, push), WIDE.target[0], pull),
        lerp(lerp(HOOK.target[1], 0.810, push), WIDE.target[1], pull),
        lerp(lerp(HOOK.target[2], 0.120, push), WIDE.target[2], pull),
      );
      const offY = lerp(lerp(HOOK.offsetY, 86, push), WIDE.offsetY, pull);
      r.set(az, el, fill, aim, offY, 0);

      // ---- low-battery glyph: two whole pulses per shot ----------------
      const pulse = 0.5 + 0.5 * Math.sin(2 * Math.PI * 2 * p - Math.PI / 2);
      icon.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (!m.emissive) continue;
          m.emissiveIntensity = 1.4 + 1.8 * pulse;
        }
      });
      // The screen breathes with the same phase, not an independent one.
      const screen = part(root, "s1", "HP_Screen");
      screen.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (m && String(m.name).toLowerCase().includes("display showing")) {
            m.emissiveIntensity = 0.35 + 0.18 * pulse;
          }
        }
      });
    });

    return {
      cam: r.cam, bloom: 0.4, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
