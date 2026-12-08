/**
 * Shot s3 — mechanism: the cutaway bench (S07 only, 3.88 s).
 *
 * A hard cut, no lifting lid. The wall, the shell and the indoor vent are
 * hidden; the tray, the pedestal and the internals are shown as one diagram
 * laid left → right: evaporator, compressor, condenser, expansion valve, joined
 * by one colour-coded pipe loop (blue = cold leg, orange = hot leg) with
 * obsidian arrowheads for direction.
 *
 * Framing is authored in metres of visible width, like the old ortho scene, so
 * the whole bench fits without the condenser sliding off the right edge.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { fillFor, part, prepShot } from "./s1.js";

/** Parts of the closed set that must not appear in the cutaway. */
const HIDE = [
  "Unit_Body", "Unit_Fan", "Unit_Cage", "Unit_Inner",
  "Vent_Frame", "Vent_Slat",
  "Wall_Left", "Wall_Right", "Wall_Head", "Wall_Sill", "Trim",
  "Room_Floor",
  "Heat_0", "Heat_1", "Heat_2", "Heat_3", "Heat_4",
  "Cold_0", "Cold_1", "Cold_2",
];

const SHOWN = [
  "Tray", "Pedestal",
  "Evaporator_Coil", "Condenser_Coil", "Compressor", "Expansion_Valve",
  "Pipe_Cold_Gas", "Pipe_Hot_Gas", "Pipe_Liquid", "Pipe_Cold_In",
  "Flow_A", "Flow_B", "Flow_C", "Flow_D",
];

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    // Flat frontal light for a diagram: key high and slightly right, weaker rim
    // than the hero shots so the silhouette of the bench does not glow.
    ctx.stage.apply(scene, {
      key: 2.2, rim: 1.6, fill: 0.75, env: 0.34, hemi: 0.44,
      shadowSize: 0.9,
    });

    const root = prepShot(ctx, "s3", HIDE);
    // Every shown part is looked up, so a renamed part fails here by name
    // instead of leaving a gap in the diagram.
    for (const name of SHOWN) part(root, "s3", name);

    // 0.50 m of subject, 1.34 m of visible width: the bench is wider than it is
    // tall, so width is what has to fit. Elevation is deliberately low (0.16,
    // ≈9°) — the old ortho camera could look down at 19° and still draw the tray
    // as a thin band, but a perspective camera at that height fills the bottom
    // third of the plate with the tray and hides the fins.
    const height = 0.50;
    const r = rig(ctx, {
      fov: 26, height, fill: fillFor(height, 1.34),
      az: 0.12, el: 0.16, target: [0.0, 1.24, 0.01], offsetY: 150,
    });
    const aim = new THREE.Vector3(0.0, 1.24, 0.01);

    anim.onUpdate((tLocal, p) => {
      // A slow 3 cm drift across the hold. It is a half-cosine, so it starts and
      // ends at zero velocity: the hard cut into s4 never lands on a moving
      // frame, and the hold does not look like a frozen still.
      const drift = (1 - Math.cos(Math.PI * p)) * 0.015;
      r.set(0.12 + drift, 0.16, fillFor(height, 1.34), aim, 150, 0);
    });

    // The fan is *not* spun in s3: the cutaway shows the bench with the shell
    // hidden, so there is no grille on screen. s3 exists between s2 and s4, both
    // of which anchor their angle to film time, so skipping it costs nothing.
    return { cam: r.cam, bloom: 0.45, bloomRadius: 0.45, bloomThreshold: BLOOM_THRESHOLD };
  },
};
