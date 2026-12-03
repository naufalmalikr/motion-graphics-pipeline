/**
 * Shot s4 — mechanism, three beats (S08 → S10, 13.04 s).
 *
 * S08 evaporator: blue fins, blue room air pushed through them, bubbles rising
 * in the cold pipe. S09 compressor: the suction pipe shakes, the body pulses,
 * and the arrow at its outlet flips blue → orange. S10 discharge: the hot pipe
 * glows and five heat lines rise off it.
 *
 * Beats come from `timeline.shots[3].sids[].offset` (0.00 / 5.10 / 9.52 s of
 * 13.04 s). The camera *holds* on its subject inside each beat and pans only in
 * the gap before the next sentence, which is the fix the old scene recorded: a
 * pan that runs during the line carries the subject off frame before the
 * narration names it.
 *
 * Seam: this shot is cut into, not looped, but every oscillation still uses a
 * whole number of cycles over the shot so no value is left mid-swing.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, lerp, smoothstep } from "@mgp/util.js";
import {
  arrow, fadeObj, fillFor, part, partMeta, placeSquiggle, prepShot, setArrow,
} from "./s1.js";

const DUR = 13.04;
const BEAT_S09 = 5.10 / DUR;
const BEAT_S10 = 9.52 / DUR;

/** Bench camera baseline: target and framing shared by all three beats. */
const Z = 1.30;

const HIDE = [
  "Unit_Body", "Unit_Fan", "Unit_Cage", "Unit_Inner",
  "Vent_Frame", "Vent_Slat",
  "Wall_Left", "Wall_Right", "Wall_Head", "Wall_Sill", "Trim", "Room_Floor",
  "Condenser_Coil", "Expansion_Valve", "Pipe_Liquid", "Pipe_Cold_In",
  "Flow_B", "Flow_C", "Flow_D",
  "Heat_0", "Heat_1", "Heat_2", "Heat_3", "Heat_4",
  "Cold_0", "Cold_1", "Cold_2",
];

/** Heat lines are re-aimed at the discharge pipe; the plots live at y≈1.85. */
const HEAT_ANCHOR = [0.10, 1.53, -0.02];

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 2.1, rim: 2.0, fill: 0.6, env: 0.34, hemi: 0.42,
      shadowSize: 1.0,
    });

    const root = prepShot(ctx, "s4", HIDE);
    // Look-ups first: a missing part fails here, by name, not as a blank frame.
    const evap = part(root, "s4", "Evaporator_Coil");
    const comp = part(root, "s4", "Compressor");
    const coldGas = part(root, "s4", "Pipe_Cold_Gas");
    const hotGas = part(root, "s4", "Pipe_Hot_Gas");
    const flowA = part(root, "s4", "Flow_A");
    part(root, "s4", "Tray");
    part(root, "s4", "Pedestal");
    part(root, "s4", "Condenser_Coil");

    // Authored rest poses: the rig writes absolute values every frame, so the
    // base has to be captured once, otherwise the wobble accumulates.
    const coldGasBase = coldGas.position.clone();

    // The heat lines are authored over the outdoor grille, not over the bench;
    // re-place them above the discharge pipe so S10's five lines belong to the
    // pipe they are describing.
    const heat = [];
    for (let i = 0; i < 5; i++) {
      const name = `Heat_${i}`;
      const obj = part(root, "s4", name);
      const meta = partMeta(ctx, "s4", name);
      placeSquiggle(obj, meta, 0.02 + i * 0.10, HEAT_ANCHOR[1], HEAT_ANCHOR[2]);
      obj.visible = true;
      fadeObj(obj, 0);
      heat.push(obj);
    }

    // Blue air arrow into the evaporator face (+Z of the coil): the room air the
    // evaporator is cooling.
    const coldAir = arrow(THREE, 0x2b7dff, 0.34, 0.040, 1.6);
    coldAir.rotation.x = -Math.PI / 2;         // point −Z, into the coil face
    coldAir.position.set(-0.34, 1.29, 0.30);
    scene.add(coldAir);

    // Outlet arrow at the compressor top: blue until S09's flip, then orange.
    const outlet = arrow(THREE, 0x2b7dff, 0.22, 0.030, 1.6);
    outlet.position.set(0.0, 1.52, 0.0);
    scene.add(outlet);

    // Bubbles in the cold pipe: three small spheres, deterministic offsets.
    const bubbleMat = new THREE.MeshStandardMaterial({
      color: 0xdfeaff, emissive: 0x2b7dff, emissiveIntensity: 1.2,
      roughness: 0.25, metalness: 0, transparent: true, opacity: 0,
    });
    const bubbles = [];
    for (let i = 0; i < 3; i++) {
      const b = new THREE.Mesh(new THREE.SphereGeometry(0.008 + i * 0.001, 10, 8), bubbleMat);
      scene.add(b);
      bubbles.push(b);
    }

    // One rig height for the whole shot: `rig()` captures its framing height
    // when it is built, so every pose below must express `fill` against this
    // same number or the subject would jump scale between beats.
    const height = 0.36;
    const r = rig(ctx, {
      fov: 26, height, fill: fillFor(height, 0.72),
      az: 0.10, el: 0.22, target: [-0.34, 1.30, 0.0], offsetY: 120,
    });

    // Beat poses, re-expressed from the old scene's pan rig: hold each subject
    // in the middle, move only between sentences. Widths are metres visible.
    // Elevation stays low for the same reason as s3: looking down at a
    // perspective bench turns the tray into a floor slab across the frame.
    const POSE = {
      evap: { az: 0.10, el: 0.20, fill: fillFor(height, 1.02), t: [-0.34, 1.30, 0.03] },
      comp: { az: 0.06, el: 0.24, fill: fillFor(height, 0.92), t: [0.00, 1.32, 0.0] },
      pipe: { az: 0.06, el: 0.26, fill: fillFor(height, 0.92), t: [0.28, 1.46, 0.0] },
    };

    const aim = new THREE.Vector3(POSE.evap.t[0], POSE.evap.t[1], POSE.evap.t[2]);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: hold, pan in the gap, hold, pan, hold -----------------
      const toComp = smoothstep(BEAT_S09 - 0.035, BEAT_S09 + 0.012, p);
      const toPipe = smoothstep(BEAT_S10 - 0.035, BEAT_S10 + 0.012, p);

      const a = lerp(POSE.evap.az, POSE.comp.az, toComp);
      const e = lerp(lerp(POSE.evap.el, POSE.comp.el, toComp), POSE.pipe.el, toPipe);
      const f = lerp(lerp(POSE.evap.fill, POSE.comp.fill, toComp), POSE.pipe.fill, toPipe);
      const tx = lerp(lerp(POSE.evap.t[0], POSE.comp.t[0], toComp), POSE.pipe.t[0], toPipe);
      const ty = lerp(lerp(POSE.evap.t[1], POSE.comp.t[1], toComp), POSE.pipe.t[1], toPipe);
      const tz = lerp(lerp(POSE.evap.t[2], POSE.comp.t[2], toComp), POSE.pipe.t[2], toPipe);
      aim.set(tx, ty, tz);
      r.set(a + 0.01 * Math.sin(TAU * 2 * p), e, f, aim, 120, 0);

      // ---- S08: cold air through the fins, bubbles in the pipe -----------
      const air = smoothstep(0.01, 0.10, p) * (1 - smoothstep(BEAT_S09 - 0.03, BEAT_S09 + 0.02, p));
      setArrow(coldAir, air);
      // Two whole cycles over the shot: the arrow breathes in and out without
      // leaving a velocity step behind.
      coldAir.position.z = 0.30 - 0.05 * air + Math.sin(TAU * 2 * p) * 0.02;

      bubbleMat.opacity = air * 0.85;
      for (let i = 0; i < bubbles.length; i++) {
        // Bubbles travel along the cold-gas run and wrap; the wrap is a sawtooth
        // in *cycle count*, so it is computed, not accumulated.
        const phase = (p * 3 + i / bubbles.length) % 1;
        bubbles[i].position.set(
          -0.19 + phase * 0.10,
          1.35 + phase * 0.10,
          -0.01 + phase * 0.02,
        );
        bubbles[i].visible = air > 0.02;
      }

      // ---- S09: compressor pulse, suction pipe shake, arrow colour flip ---
      const onComp = smoothstep(BEAT_S09 - 0.03, BEAT_S09 + 0.03, p)
                   * (1 - smoothstep(BEAT_S10 - 0.02, BEAT_S10 + 0.02, p));
      const pulse = 1 + 0.012 * onComp * Math.sin(TAU * 6 * p);
      comp.scale.set(pulse, 1 + (pulse - 1) * 0.5, pulse);

      // The suction pipe vibrates: a small offset from its authored rest pose,
      // gated by `onComp` so it is exactly still before and after S09.
      coldGas.position.set(
        coldGasBase.x,
        coldGasBase.y + onComp * 0.0012 * Math.sin(TAU * 18 * p),
        coldGasBase.z,
      );

      // Colour flips over a short ramp at S09's offset: the arrow is a single
      // mesh pair, so the flip is a material colour, not a swap.
      const hot = smoothstep(BEAT_S09 + 0.05, BEAT_S09 + 0.16, p);
      const om = outlet.userData.mat;
      om.color.setRGB(lerp(0.17, 1.0, hot), lerp(0.49, 0.35, hot), lerp(1.0, 0.08, hot));
      om.emissive.copy(om.color);
      setArrow(outlet, smoothstep(BEAT_S09 - 0.02, BEAT_S09 + 0.04, p));

      // ---- S10: hot pipe glows, five heat lines rise ----------------------
      const onPipe = smoothstep(BEAT_S10 - 0.02, BEAT_S10 + 0.06, p);
      // The pipe's own emissive is what "glows": orange at strength 0.0 → 0.9.
      hotGas.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          m.emissive.setRGB(1.0, 0.33, 0.05);
          m.emissiveIntensity = onPipe * 0.55;
        }
      });
      for (let i = 0; i < heat.length; i++) {
        // Four whole cycles over the shot, indexed phase per line: every line
        // returns to its start with the same slope, so the cut to s5 is clean.
        const ph = (TAU * 4 * p) + i * 0.7;
        heat[i].position.y = HEAT_ANCHOR[1] + 0.02 * Math.sin(ph * 2);
        heat[i].scale.setScalar(0.85 + 0.3 * (0.5 + 0.5 * Math.cos(ph)));
        fadeObj(heat[i], onPipe * 0.9);
      }

      // The obsidian flow arrow on the cold leg is only meaningful during S08/09.
      flowA.visible = p < BEAT_S10;

      // Evaporator stays blue-lit; give it a faint cold emissive in S08 so the
      // "fins are cold" reading does not depend on the palette alone.
      evap.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (!m.name || !/fin_cold/.test(m.name)) continue;
          m.emissive.setRGB(0.10, 0.28, 0.85);
          m.emissiveIntensity = 0.25 * (1 - smoothstep(BEAT_S09, BEAT_S09 + 0.05, p));
        }
      });
    });

    return { cam: r.cam, bloom: 0.55, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
