/**
 * Shot s2 — cause: the wall, the window, and both air paths (S04 → S06).
 *
 * The camera pulls back from the side until the whole wall section reads, so
 * the window opening is clearly one hole through one wall with the unit
 * straddling it. Blue air crosses the wall into the vent; orange leaves the
 * rear grille.
 *
 * Beats (timeline.json): S04 at 0.00 s, S05 at 4.58 s, S06 at 6.68 s of a
 * 9.56 s shot. S05 is the "breath": every arrow fades out and the fan stops.
 * S06 brings back one big orange arrow plus a thin blue intake arrow.
 *
 * Seam: the arrows fade up from nothing and go back to nothing inside the shot,
 * and the fan's velocity ramp is an explicit closed form, so this shot carries
 * no leftover motion across the cut.
 */
import { BLOOM_THRESHOLD, COL_BG, plateColor } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, lerp, smoothstep } from "@mgp/util.js";
import { arrow, fillFor, part, plateWalls, prepShot, setArrow, CUTAWAY_PARTS, EFFECT_PARTS, fanOmega } from "./s1.js";

const BEAT_S05 = 4.58 / 9.56;
const BEAT_S06 = 6.68 / 9.56;

/** s2 starts at 10.58 s in `timeline.json`; the fan angle is anchored there. */
const SHOT_START = 10.58;

/**
 * Fan angle with a velocity ramp to zero and back, anchored to film time.
 *
 * v(p) = 1 − rampDown(p) + rampUp(p), and the angle is the *integral* of v, so
 * the blades visibly stop without any frame carrying state. The two ramps are
 * smoothsteps and their integrals have a closed form (∫smoothstep = t³ − ½t⁴),
 * which is why this is arithmetic rather than a lookup table.
 *
 * The shot starts at film time `t0`, so the angle is anchored to `omega·t0`:
 * s1 left the fan at `omega·10.58` and this shot continues from there instead of
 * snapping back to zero at the cut. The two ramps subtract exactly the amount of
 * rotation they suppress, so the angle still advances monotonically.
 */
function rampedAngle(p, omega, shotDur, t0, stopAt, startAt) {
  const ramp = 0.14;
  const intSmooth = (u) => {            // ∫₀ᵘ smoothstep, u clamped 0..1
    const x = Math.min(1, Math.max(0, u));
    return x * x * x - 0.5 * x * x * x * x;
  };
  const down = intSmooth((p - (stopAt - ramp)) / ramp) * ramp;
  const up = intSmooth((p - (startAt - ramp)) / ramp) * ramp;
  // ∫(1 − down + up) dp over 0..p, expressed in shot fractions.
  return omega * (t0 + shotDur * (p - down + up));
}

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    // More fill than s1: this shot looks into the indoor (+Z) face, which is
    // the key's shadow side by design. The fill keeps it a readable grey rather
    // than a black slab against the plate.
    ctx.stage.apply(scene, {
      key: 2.0, rim: 2.2, fill: 0.70, env: 0.34, hemi: 0.42,
      shadowSize: 1.6,
    });

    // The near wall stub (Wall_Right) is cut away. This is a section drawing,
    // not a photo: the stub is 3.3 m tall and ~1.5 m from a camera 5–7 m out,
    // so in perspective it grows over the whole frame. The old scene could keep
    // it because an orthographic camera does not grow near geometry; the
    // perspective rig cannot. Wall_Left, head, sill and trim still draw the wall
    // and its opening, so the "one hole through one wall" read survives.
    const root = prepShot(ctx, "s2", [...CUTAWAY_PARTS, ...EFFECT_PARTS, "Wall_Right"]);
    const fan = part(root, "s2", "Unit_Fan");
    plateWalls(THREE, ctx, root, plateColor, COL_BG);

    // S04 pair: blue into the vent (+Z), orange out of the grille (−Z).
    const blueIn = arrow(THREE, 0x1a6bff, 0.34, 0.036);
    blueIn.rotation.x = -Math.PI / 2;    // +Y → −Z: flow into the vent
    blueIn.position.set(0.10, 1.32, 0.52);
    scene.add(blueIn);

    const orangeOut = arrow(THREE, 0xff5a14, 0.34, 0.036);
    orangeOut.rotation.x = -Math.PI / 2;  // points −Z, out of the back
    orangeOut.position.set(0.30, 1.42, -0.34);
    scene.add(orangeOut);

    // S06: the big outdoor plume and the thin indoor intake.
    const bigOut = arrow(THREE, 0xff6a1e, 0.62, 0.058, 1.7);
    bigOut.rotation.x = -Math.PI / 2;
    bigOut.position.set(0.30, 1.40, -0.42);
    scene.add(bigOut);

    const thinIn = arrow(THREE, 0x2b7dff, 0.40, 0.022);
    thinIn.rotation.x = Math.PI / 2;      // +Z: room air pushed into the vent
    thinIn.position.set(0.18, 1.30, 0.44);
    scene.add(thinIn);

    // Three poses, matching the storyboard's three beats. S05 is not a pull
    // back — it holds *close on the indoor vent* — so the camera has to come
    // round to the room side. The old scene hard-cut a marker here; with one
    // continuous timeline the honest equivalent is a fast whip over ~0.5 s,
    // which is what `toRoom` does. Nothing is animated on the frames either
    // side of it, so the move reads as a cut, not as drift.
    const WALL = {
      az: 2.35, el: 0.10, fill: fillFor(1.60, 1.95), t: [0.0, 1.36, 0.0],
    };
    const VENT = {
      az: 0.28, el: 0.06, fill: fillFor(1.60, 0.95), t: [0.0, 1.365, 0.14],
    };
    // S06 needs both air paths: 108° is the old scene's proven side angle where
    // the indoor vent and the rear grille are both visible and neither face
    // collapses to a sliver.
    const BOTH = {
      az: 2.03, el: 0.11, fill: fillFor(1.60, 1.75), t: [0.10, 1.36, 0.0],
    };

    const r = rig(ctx, {
      fov: 26, height: 1.60, fill: WALL.fill,
      az: WALL.az, el: WALL.el, target: WALL.t, offsetY: 80,
    });
    const aim = new THREE.Vector3(...WALL.t);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: wall → whip to the vent → open for both arrows --------
      // The whip is split into two drivers on purpose. The camera must be at
      // the wide radius BEFORE it swings, or the orbit cuts through the unit
      // and fills the frame with the cabinet's inside: `toWide` finishes the
      // pull-back first, then `toBoth` sweeps the angle at that radius.
      const toRoom = smoothstep(BEAT_S05 - 0.045, BEAT_S05 + 0.012, p);
      const toWide = smoothstep(BEAT_S06 - 0.075, BEAT_S06 - 0.02, p);
      const toBoth = smoothstep(BEAT_S06 - 0.030, BEAT_S06 + 0.020, p);
      // S04 also pulls back a little as the wall opens up.
      const back = smoothstep(0.02, 0.42, p);

      const azWall = lerp(WALL.az, WALL.az - 0.06 * back, back);
      const azVent = lerp(azWall, VENT.az, toRoom);
      const az2 = lerp(azVent, BOTH.az, toBoth);
      const el = lerp(lerp(WALL.el, VENT.el, toRoom), BOTH.el, toBoth);
      const fill = lerp(
        lerp(WALL.fill, VENT.fill, toRoom),
        BOTH.fill, toWide,
      );
      // The target follows the same order as the fill: move the aim at the wide
      // radius, not while the camera is still close.
      const tz0 = lerp(
        lerp(WALL.t[2], VENT.t[2], toRoom),
        BOTH.t[2], toWide,
      );
      const tx0 = lerp(
        lerp(WALL.t[0], VENT.t[0], toRoom),
        BOTH.t[0], toWide,
      );
      aim.set(tx0, lerp(lerp(WALL.t[1], VENT.t[1], toRoom), BOTH.t[1], toWide), tz0);
      r.set(az2, el, fill, aim, 80, 0);

      // ---- fan: runs, stops for the breath, runs again -------------------
      fan.rotation.z = rampedAngle(
        p, fanOmega(ctx.total), 9.56, SHOT_START,
        BEAT_S05 + 0.08, BEAT_S06 - 0.06,
      );

      // ---- arrows ---------------------------------------------------------
      const a04 = smoothstep(0.02, 0.14, p)
                * (1 - smoothstep(BEAT_S05 - 0.10, BEAT_S05 + 0.02, p));
      const drift = Math.sin(TAU * 2 * p) * 0.06;
      setArrow(blueIn, a04);
      blueIn.position.z = 0.52 - 0.10 * a04 + drift;
      setArrow(orangeOut, a04);
      orangeOut.position.z = -0.34 - 0.10 * a04 - drift;

      const a06 = smoothstep(BEAT_S06, BEAT_S06 + 0.16, p)
                * (1 - smoothstep(0.97, 1.0, p));
      setArrow(bigOut, a06);
      bigOut.position.z = -0.42 - 0.12 * a06;
      setArrow(thinIn, a06 * 0.9);
      thinIn.position.z = 0.44 + 0.08 * a06;
    });

    return { cam: r.cam, bloom: 0.55, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
