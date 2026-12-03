/**
 * Shot s5 — mechanism: condenser, then the expansion valve (S11 → S12, 8.94 s).
 *
 * S11 looks at the condenser from behind the bench with the round outdoor
 * grille visible past it; the fan spins faster than in the hero shots and the
 * hot fins release orange heat. S12 cuts closer to the expansion valve, where
 * the refrigerant flips orange → blue as it passes the body, with a faint cold
 * mist.
 *
 * Beats from `timeline.shots[4].sids[].offset` (S12 at 5.12 s of 8.94 s). The
 * camera holds on each subject and pans in the gap, same rule as s4.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, lerp, smoothstep } from "@mgp/util.js";
import {
  arrow, fadeObj, fillFor, fanOmega, part, partMeta, placeSquiggle, prepShot, setArrow,
} from "./s1.js";

const DUR = 8.94;
const BEAT_S12 = 5.12 / DUR;

/** s5 starts at 37.06 s in `timeline.json`; the fan angle is anchored there. */
const SHOT_START = 37.06;

/** Faster fan for "the condenser is dumping heat" — 4× the film rate. */
const FAN_FAST_TURNS = 100;

const HIDE = [
  "Unit_Body", "Unit_Inner", "Vent_Frame", "Vent_Slat",
  "Wall_Left", "Wall_Right", "Wall_Head", "Wall_Sill", "Trim", "Room_Floor",
  "Evaporator_Coil", "Compressor", "Pipe_Cold_Gas", "Pipe_Cold_In",
  "Flow_A", "Flow_D",
];

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 2.1, rim: 2.1, fill: 0.6, env: 0.34, hemi: 0.42,
      shadowSize: 1.0,
    });

    const root = prepShot(ctx, "s5", HIDE);
    // Look-ups by name so a renamed part fails loudly.
    const fan = part(root, "s5", "Unit_Fan");
    part(root, "s5", "Unit_Cage");
    const cond = part(root, "s5", "Condenser_Coil");
    const valve = part(root, "s5", "Expansion_Valve");
    const liquid = part(root, "s5", "Pipe_Liquid");
    const hotGas = part(root, "s5", "Pipe_Hot_Gas");
    part(root, "s5", "Tray");
    part(root, "s5", "Pedestal");
    part(root, "s5", "Pipe_Cold_Gas");

    // Five heat lines above the condenser: the authored plots sit over the
    // outdoor grille, so they are re-placed over the hot fins here.
    const heat = [];
    for (let i = 0; i < 5; i++) {
      const name = `Heat_${i}`;
      const obj = part(root, "s5", name);
      placeSquiggle(obj, partMeta(ctx, "s5", name), 0.18 + i * 0.065, 1.42, -0.01);
      obj.visible = true;
      fadeObj(obj, 0);
      heat.push(obj);
    }

    // Cold mist after the valve: the three authored cold squiggles, re-placed
    // below the valve body and faded in with S12.
    const mist = [];
    for (let i = 0; i < 3; i++) {
      const name = `Cold_${i}`;
      const obj = part(root, "s5", name);
      placeSquiggle(obj, partMeta(ctx, "s5", name), -0.42 + i * 0.08, 0.99, 0.06);
      obj.visible = true;
      fadeObj(obj, 0);
      mist.push(obj);
    }

    // Direction arrow on the hot leg, and the blue arrow leaving the valve.
    const hotArrow = arrow(THREE, 0xff5a14, 0.24, 0.032, 1.7);
    hotArrow.rotation.z = -Math.PI / 2;    // +Y → −X: flow toward the valve
    hotArrow.position.set(-0.20, 1.10, 0.02);
    scene.add(hotArrow);

    const coldArrow = arrow(THREE, 0x2b7dff, 0.24, 0.032, 1.7);
    coldArrow.rotation.x = Math.PI / 2;    // +Y → +Z, out toward the camera
    coldArrow.position.set(-0.40, 1.02, 0.10);
    scene.add(coldArrow);

    // Visible-width framing rather than hand-tuned fill: the condenser is a
    // 0.30 m block, the valve a 0.07 m body, and each beat is authored in the
    // metres it should span.
    // Widths are the old ortho scene's basin but a little tighter than its
    // 1.00 m: at 1.00 m the 0.07 m valve body was 7% of the frame and did not
    // read as a close-up. 0.80 m still holds both pipe connections (the liquid
    // leg ends at x −0.33, the cold leg starts at −0.35).
    const POSES = {
      // S11 looks at the condenser from its own side (+x), not from the bench
      // front: from the front the round grille sits directly behind the coil and
      // the two read as one grey mass. From +x the hot coil is in front and the
      // grille is the disc behind it, which is the storyboard's "kisi di
      // belakang".
      cond: { az: -0.55, el: 0.20, fill: fillFor(0.42, 1.02), t: [0.34, 1.30, -0.06] },
      valve: { az: 0.10, el: 0.24, fill: fillFor(0.42, 0.80), t: [-0.40, 1.12, 0.04] },
    };

    const r = rig(ctx, {
      fov: 26, height: 0.42, fill: POSES.cond.fill,
      az: POSES.cond.az, el: POSES.cond.el, target: POSES.cond.t, offsetY: 120,
    });

    const aim = new THREE.Vector3(POSES.cond.t[0], POSES.cond.t[1], POSES.cond.t[2]);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: hold on the condenser, pan to the valve in the gap -----
      const toValve = smoothstep(BEAT_S12 - 0.03, BEAT_S12 + 0.015, p);
      aim.set(
        lerp(POSES.cond.t[0], POSES.valve.t[0], toValve),
        lerp(POSES.cond.t[1], POSES.valve.t[1], toValve),
        lerp(POSES.cond.t[2], POSES.valve.t[2], toValve),
      );
      r.set(
        lerp(POSES.cond.az, POSES.valve.az, toValve),
        lerp(POSES.cond.el, POSES.valve.el, toValve),
        lerp(POSES.cond.fill, POSES.valve.fill, toValve),
        aim,
        120, 0,
      );

      // ---- fan: runs fast throughout S11, eases back for the S12 close-up --
      // 4× the film rate during S11 so the blades read as moving fast, then the
      // ordinary rate for the valve close-up (where the fan is barely in frame).
      // Both rates are whole-turn rates over the film (25 and 100 turns), so the
      // angle stays a continuous function of film time.
      const speed = lerp(fanOmega(ctx.total, FAN_FAST_TURNS), fanOmega(ctx.total), toValve);
      fan.rotation.z = speed * (SHOT_START + tLocal);

      // ---- S11: hot fins release heat -------------------------------------
      const onCond = smoothstep(0.01, 0.08, p) * (1 - smoothstep(BEAT_S12 - 0.02, BEAT_S12 + 0.03, p));
      for (let i = 0; i < heat.length; i++) {
        // Four whole cycles over the shot: value and slope return to zero at
        // both edges regardless of where the cut lands.
        const ph = TAU * 4 * p + i * 0.8;
        heat[i].position.y = 1.42 + 0.02 * Math.sin(ph * 2);
        heat[i].scale.setScalar(0.85 + 0.3 * (0.5 + 0.5 * Math.cos(ph)));
        fadeObj(heat[i], onCond * 0.9);
      }
      // A faint orange wash on the hot fins: "this is where the heat leaves".
      cond.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (!m.name || !/fin_hot/.test(m.name)) continue;
          m.emissive.setRGB(1.0, 0.30, 0.05);
          m.emissiveIntensity = onCond * 0.30;
        }
      });

      // ---- S12: the colour flips orange → blue at the valve ----------------
      const onValve = smoothstep(BEAT_S12, BEAT_S12 + 0.06, p);
      setArrow(hotArrow, onValve * (1 - smoothstep(BEAT_S12 + 0.02, BEAT_S12 + 0.08, p)));
      setArrow(coldArrow, smoothstep(BEAT_S12 + 0.04, BEAT_S12 + 0.12, p));
      // The liquid leg cools in place: orange to blue on the same mesh, so the
      // change reads as the refrigerant changing, not a new pipe appearing.
      const cold = smoothstep(BEAT_S12 + 0.02, BEAT_S12 + 0.14, p);
      liquid.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          m.emissive.setRGB(lerp(1.0, 0.10, cold), lerp(0.29, 0.36, cold), lerp(0.05, 1.0, cold));
          m.emissiveIntensity = 0.55;
        }
      });
      // The valve body itself gets the same tint at half strength.
      valve.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          m.emissive.setRGB(lerp(1.0, 0.10, cold), lerp(0.29, 0.36, cold), lerp(0.05, 1.0, cold));
          m.emissiveIntensity = 0.18 * cold;
        }
      });

      // ---- cold mist: fades up after the valve -----------------------------
      for (let i = 0; i < mist.length; i++) {
        // Three whole cycles: the mist never freezes mid-drift.
        const ph = TAU * 3 * p + i * 1.1;
        mist[i].position.x = -0.42 + i * 0.08 + 0.006 * Math.sin(ph);
        mist[i].position.y = 0.99 - 0.012 * Math.sin(ph * 2);
        fadeObj(mist[i], cold * 0.42);
      }

      // The hot-gas run stays orange through S11 and dims at the valve beat so
      // it does not compete with the blue the shot is pointing at.
      hotGas.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) m.emissiveIntensity = 0.35 * (1 - 0.7 * cold);
      });
    });

    return { cam: r.cam, bloom: 0.65, bloomRadius: 0.55, bloomThreshold: BLOOM_THRESHOLD };
  },
};
