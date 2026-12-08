/**
 * Shot s7 — S12 → S13: current tapers, then charging stops.
 *
 * S12: still overhead on the opened phone. Gold beads start fast and slow to a
 * stop as the cell fill rises; the charge IC keeps regulating. S13: the switch
 * opens, the beads stop, a green ring lights on the cell, and the camera pulls
 * back a little. The whole shot is one slow push-and-release.
 *
 * Beat offset: S13 starts at 4.68 s of 8.84 s (0.529).
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HIDDEN_SET, PHONE_OPEN, PHONE_SHELL_HIDE, TAU, bead,
  batteryWell, fadeObj, hide, lerp, liftBattery, part, prepShot, setEmissive,
  show, smoothstep,
} from "./common.js";

const BEAT_S13 = 0.529;

const H = 0.12;
const START = {
  az: 0.10, el: 0.95, fill: 0.58,
  target: [-0.020, 0.812, 0.140], offY: 40,
};

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.8, rim: 2.1, fill: 0.55, env: 0.34, hemi: 0.38,
      shadowSize: 0.30,
    });

    const root = prepShot(ctx, "s7", HIDDEN_SET);
    show(root, PHONE_OPEN);
    hide(root, [...PHONE_SHELL_HIDE, "Battery_Top"]);
    liftBattery(root, "s7");
    batteryWell(THREE, root);

    part(root, "s7", "Battery_Cell").material.color.setHex(0x17365c);
    const fill = part(root, "s7", "Battery_Fill");
    fill.material.emissiveIntensity = 0.55;
    const FILL_Z = fill.scale.z;
    fill.scale.z = FILL_Z * 0.45;

    part(root, "s7", "Charge_Board").traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (!m) continue;
        m.color.setHex(0x030705);
        m.metalness = 0.2;
        m.roughness = 0.70;
        if (m.emissive) {
          m.emissive.setHex(0x000000);
          m.emissiveIntensity = 0;
        }
      }
    });
    const ic = part(root, "s7", "Charge_IC");
    const sw = part(root, "s7", "Charge_Switch");
    setEmissive(sw, 0x18c04a, 0.0);

    // Green ring: authored flat in XZ; place it on the cell's top face.
    const ring = part(root, "s7", "Green_Ring");
    ring.position.set(-0.020, 0.8165, 0.105);
    ring.scale.setScalar(0.4);
    ring.visible = true;
    fadeObj(ring, 0);

    const beads = [];
    for (let i = 0; i < 9; i++) {
      const b = bead(THREE, 0xffc83a, 0.0023);
      scene.add(b);
      beads.push(b);
    }

    const r = rig(ctx, {
      fov: 26, height: H, fill: START.fill,
      az: START.az, el: START.el, target: START.target, offsetY: START.offY,
    });
    const aim = new THREE.Vector3(...START.target);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: push in with S12, release on S13 ---------------------
      const push = smoothstep(0.02, 0.50, p);
      const pull = smoothstep(0.57, 0.95, p);
      const fillNow = lerp(lerp(0.58, 0.66, push), 0.59, pull);
      r.set(
        0.10 + 0.04 * push,
        lerp(0.95, 0.92, push),
        fillNow,
        aim.set(
          -0.020,
          lerp(0.812, 0.810, push),
          lerp(lerp(0.140, 0.132, push), 0.120, pull),
        ),
        40, 0,
      );

      // ---- current tapers to zero before S13 ----------------------------
      // Speed is a smooth function of p; multiplying by tLocal keeps the bead
      // phase continuous while the velocity falls to zero at 0.50.
      const speed = 0.45 * (1 - smoothstep(0.18, 0.50, p));
      for (let i = 0; i < beads.length; i++) {
        const u = (i / beads.length + tLocal * speed) % 1;
        beads[i].position.set(
          -0.020, 0.858 + 0.002 * Math.sin(TAU * 5 * u), 0.196 - 0.140 * u);
        beads[i].userData.mat.emissiveIntensity = 2.0 * (speed > 0.002 ? 1 : 0);
        beads[i].visible = speed > 0.002;
      }

      // ---- cell fills, IC regulates -------------------------------------
      const fillUp = smoothstep(0.02, 0.50, p);
      fill.scale.z = FILL_Z * (0.45 + 0.55 * fillUp);
      const icPulse = 0.5 + 0.5 * Math.sin(TAU * 4 * p);
      ic.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) m.emissiveIntensity = 0.15 + 0.55 * icPulse;
      });

      // ---- S13: switch open, green ring ---------------------------------
      const safe = smoothstep(BEAT_S13 - 0.005, BEAT_S13 + 0.06, p);
      sw.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) {
          m.emissive.setHex(0x18ff6a);
          m.emissiveIntensity = safe * (1.2 + 0.8 * Math.sin(TAU * 2 * p));
        }
      });

      fadeObj(ring, safe);
      const ringScale = 0.4 + 0.8 * safe;
      ring.scale.setScalar(ringScale);
      ring.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) {
          m.emissive.setHex(0x00d84a);
          m.emissiveIntensity = safe * (0.9 + 0.45 * Math.sin(TAU * 2 * p));
        }
      });
    });

    return {
      cam: r.cam, bloom: 0.38, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
