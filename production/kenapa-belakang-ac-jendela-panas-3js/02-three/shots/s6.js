/**
 * Shot s6 — effect → loop (S13 → S15, 14.402 s).
 *
 * S13 back inside the room: cool blue, the unit in the window, one orange arrow
 * leaving through the wall. S14 returns to the outdoor hook — round grille
 * filling two thirds of the frame, heat lines rising, fan turning slowly. S15
 * pulls back to the opening pose and lets the balanced arrows fade out.
 *
 * The last frame must be the first frame of the film. That is enforced exactly,
 * not approximately:
 *
 *   - the camera lands on `HOOK` (imported from s1) at p≈0.90 and holds;
 *   - the fan angle is the film's single definition, `fanOmega · absoluteTime`,
 *     and `fanOmega` is exactly 25 turns over TOTAL — so the final frame is at
 *     angle 0 with the same slope, i.e. an ordinary one-frame step from frame 1;
 *   - heat lines and arrows fade to zero and are dropped from the draw list,
 *     which is s1's state at frame 1.
 *
 * Lighting uses s1's exact stage values for the same reason: a different key
 * would make the seam a visible brightness step even with the pose matching.
 */
import { BLOOM_THRESHOLD, COL_BG, plateColor } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, clamp01, lerp, smoothstep } from "@mgp/util.js";
import {
  arrow, fadeObj, fillFor, HOOK, fanOmega, part, partMeta, plateWalls,
  placeSquiggle, prepShot, setArrow,
} from "./s1.js";

const DUR = 14.402;

/** s6 starts at 46.0 s in `timeline.json`; the fan angle is anchored there. */
const SHOT_START = 46.0;

// Beat offsets from timeline.json (S14 4.06 s, S15 8.68 s of 14.402 s).
const BEAT_S14 = 4.06 / DUR;
const BEAT_S15 = 8.68 / DUR;

/**
 * Indoor wide pose (S13) — the room side, wall opening and unit in one frame.
 *
 * 2.2 m visible width is what it takes to hold both wall edges (±0.9 m) *and*
 * the orange plume leaving through the wall; at 1.3 m the plume and the right
 * wall were both off-frame, so the beat read as a close-up of a vent and the
 * storyboard's "panah oranye keluar menembus dinding" was not on screen.
 */
const INDOOR = {
  az: 0.42, el: 0.26,
  fill: fillFor(HOOK.height, 2.20),
  target: [0.0, 1.34, 0.05],
};

/** S14 is the outdoor hook again, a touch tighter; S15 pulls back to HOOK. */
const CLOSE = { az: HOOK.az, el: HOOK.el, fill: 0.50, target: HOOK.target };

// Everything the closed hook frame does not show. Unit_Inner stays visible:
// s1 shows it, and hiding it here would change the interior of the fan drum at
// the very frame that has to equal frame 1.
const HIDE = [
  "Tray", "Pedestal", "Evaporator_Coil", "Condenser_Coil", "Compressor",
  "Expansion_Valve", "Pipe_Cold_Gas", "Pipe_Hot_Gas", "Pipe_Liquid",
  "Pipe_Cold_In", "Flow_A", "Flow_B", "Flow_C", "Flow_D",
];

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    // Same stage values as s1 — the seam is a pixel comparison at the end. The
    // returned lights are animated for the indoor beat only (see onUpdate): the
    // key sits on the +X/+Z side, so the indoor face is directly lit and washes
    // out to within 28 luminance of the plate. Dropping the fill for S13 puts a
    // shadow side on that face without touching the palette in author.py, and
    // the values are back on s1's numbers before the hook returns.
    const lights = ctx.stage.apply(scene, {
      key: 1.9, rim: 2.6, fill: 0.45, env: 0.32, hemi: 0.36,
      shadowSize: 0.9,
    });
    const FILL = 0.45;
    const RIM = 2.6;

    const root = prepShot(ctx, "s6", HIDE);
    const fan = part(root, "s6", "Unit_Fan");
    part(root, "s6", "Room_Floor");
    plateWalls(THREE, ctx, root, plateColor, COL_BG);

    // Heat lines (outdoor grille, as authored) fade in for S14 and out by the
    // end so the final frame equals frame 1.
    const heat = [];
    for (let i = 0; i < 5; i++) {
      const name = `Heat_${i}`;
      const obj = part(root, "s6", name);
      placeSquiggle(obj, partMeta(ctx, "s6", name), -0.42 + i * 0.21, 1.775, -0.215);
      obj.visible = true;
      fadeObj(obj, 0);
      heat.push(obj);
    }

    // Cold squiggles at the vent for the indoor beat only.
    const cold = [];
    for (let i = 0; i < 3; i++) {
      const name = `Cold_${i}`;
      const obj = part(root, "s6", name);
      placeSquiggle(obj, partMeta(ctx, "s6", name), -0.28 + i * 0.30, 1.115, 0.215);
      obj.visible = true;
      fadeObj(obj, 0);
      cold.push(obj);
    }

    // Blue air out of the vent into the room (+Z); orange through the wall (−Z).
    const blue = arrow(THREE, 0x1a6bff, 0.30, 0.032);
    blue.rotation.x = Math.PI / 2;           // +Y → +Z: into the room
    blue.position.set(-0.18, 1.24, 0.30);
    scene.add(blue);

    const blue2 = arrow(THREE, 0x1a6bff, 0.30, 0.032);
    blue2.rotation.x = Math.PI / 2;
    blue2.position.set(0.22, 1.46, 0.30);
    scene.add(blue2);

    const orange = arrow(THREE, 0xff5a14, 0.40, 0.044, 1.7);
    orange.rotation.x = -Math.PI / 2;        // +Y → −Z: through the wall
    orange.position.set(0.30, 1.40, -0.30);
    scene.add(orange);

    // S13's plume has to leave through the wall, i.e. start indoors and point
    // −Z, so it is a second arrow rather than a reposition of the S14 one (a
    // single arrow flipping direction mid-shot reads as a glitch, not a flow).
    const through = arrow(THREE, 0xff5a14, 0.46, 0.050, 1.7, true);
    through.rotation.x = -Math.PI / 2;
    through.position.set(0.16, 1.28, 0.06);
    scene.add(through);

    // One rig height for the whole shot (HOOK's), so every pose's `fill` is
    // expressed against the same number and the subject never jumps scale.
    const r = rig(ctx, {
      fov: 26, height: HOOK.height, fill: INDOOR.fill,
      az: INDOOR.az, el: INDOOR.el, target: INDOOR.target, offsetY: 80,
    });

    const aim = new THREE.Vector3(INDOOR.target[0], INDOOR.target[1], INDOOR.target[2]);

    anim.onUpdate((tLocal, p) => {
      // ---- beat weights ---------------------------------------------------
      // Declared first: the camera and the key light both read `indoor`, and a
      // const referenced before its declaration is a TDZ throw at frame 1.
      const indoor = (1 - smoothstep(BEAT_S14 - 0.01, BEAT_S14 + 0.02, p));

      // ---- camera: indoor wide → sweep to the hook → pull back ------------
      // The sweep is short (0.024 of p ≈ 0.35 s) because the beat change is a
      // cut in the old scene too; it is eased so the two ends are still.
      const toHook = smoothstep(BEAT_S14 - 0.006, BEAT_S14 + 0.018, p);
      const toOpen = smoothstep(BEAT_S15, BEAT_S15 + 0.30, p);

      const az = lerp(INDOOR.az, CLOSE.az, toHook);
      const el = lerp(INDOOR.el, CLOSE.el, toHook);
      const fill = lerp(
        lerp(INDOOR.fill, CLOSE.fill, toHook),
        HOOK.fill, toOpen,
      );
      const tx = lerp(INDOOR.target[0], CLOSE.target[0], toHook);
      const ty = lerp(INDOOR.target[1], CLOSE.target[1], toHook);
      const tz = lerp(INDOOR.target[2], CLOSE.target[2], toHook);
      const offY = lerp(80, HOOK.offsetY, toHook);
      aim.set(tx, ty, tz);
      r.set(az, el, fill, aim, offY, 0);

      // ---- indoor key: put a shadow side on the vent face -----------------
      // Only during S13. Ramping back to s1's exact values by the hook return
      // keeps the loop seam a pixel match; the ramp is a smoothstep of `indoor`,
      // so it is a pure function of time like everything else.
      lights.fill.intensity = lerp(FILL, 0.16, indoor);
      lights.rim.intensity = lerp(RIM, 3.1, indoor);

      // ---- fan: one continuous function of film time ---------------------
      // The film's fan angle is `fanOmega · absoluteTime` (defined in s1). s6
      // starts at 46.0 s, so the absolute time is SHOT_START + tLocal. At the
      // final frame this is fanOmega · TOTAL = exactly 25 turns = angle 0 with
      // the same slope, which is why the N→1 step is an ordinary frame step.
      fan.rotation.z = fanOmega(ctx.total) * (SHOT_START + tLocal);

      // ---- indoor beat (S13) ----------------------------------------------
      setArrow(blue, indoor);
      setArrow(blue2, indoor * 0.85);
      setArrow(through, indoor);
      // Two whole cycles: the pulse is symmetric at both edges.
      const pulse = Math.sin(TAU * 2 * p) * 0.03;
      blue.position.z = 0.30 + 0.10 * indoor + pulse;
      blue2.position.z = 0.30 + 0.10 * indoor + pulse;
      through.position.z = 0.06 - 0.22 * indoor;
      for (let i = 0; i < cold.length; i++) {
        const ph = TAU * 3 * p + i * 1.1;
        cold[i].position.x = -0.28 + i * 0.30 + 0.006 * Math.sin(ph);
        fadeObj(cold[i], indoor * 0.35);
      }

      // ---- outdoor beat (S14) and the loop (S15) --------------------------
      // Heat rises from the grille, then fades out so the final frame matches
      // s1, which has no heat lines.
      const outdoor = smoothstep(BEAT_S14 + 0.01, BEAT_S14 + 0.06, p);
      const fadeOut = 1 - smoothstep(BEAT_S15 + 0.16, BEAT_S15 + 0.30, p);
      for (let i = 0; i < heat.length; i++) {
        const ph = TAU * 4 * p + i * 0.7;
        heat[i].position.y = 1.775 + 0.022 * Math.sin(ph * 2);
        heat[i].scale.setScalar(0.85 + 0.3 * (0.5 + 0.5 * Math.cos(ph)));
        fadeObj(heat[i], outdoor * fadeOut * 0.9);
      }

      // The orange plume carries from the room beat through the outdoor beats
      // and fades with the heat, so both arrows leave together in S15.
      setArrow(orange, clamp01(indoor + outdoor * fadeOut));
      orange.position.z = -0.30 - 0.10 * (1 - clamp01(indoor));
    });

    return { cam: r.cam, bloom: 0.5, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
