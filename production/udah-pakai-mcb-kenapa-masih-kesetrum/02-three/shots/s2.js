/**
 * Shot s2 — cause: the panel MCB measures current, then trips on a short.
 *
 * S03 0.00–0.27  the real panel cover opens; close-up of the 6-way board
 * S04 0.30–0.59  the panel ammeter holds 10 A, below the C16 rating
 * S05 0.62–0.96  the needle slams to 25 A, the KAMAR toggle drops
 *
 * The MCB is the one in the house panel, not a floating product copy: its
 * position is the same box the viewer saw closed at the hook. No surface
 * cable is shown; the needle and the trip carry the short-circuit beat.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HOUSE, TOGGLE_DOWN, TOGGLE_UP,
  lerp, meterAngle, part, prepShot, setToggle, smoothstep, useSet,
} from "./common.js";

const BOX = {
  // Matches the last pose of s1: the closed panel, same side, same height.
  az: 0.15, el: 0.03, height: 0.95, fill: 1.0,
  target: [0.27, 1.38, -0.72], offsetY: 0,
};
const MCB = {
  az: 0.03, el: 0.02, height: 0.26, fill: 1.0,
  target: [0.32, 1.565, -0.69], offsetY: 0,
};
const METER = {
  az: 0.03, el: 0.02, height: 0.17, fill: 1.0,
  target: [0.29, 1.30, -0.69], offsetY: 0,
};
const TRIP = {
  az: 0.03, el: 0.02, height: 0.16, fill: 1.0,
  target: [0.32, 1.56, -0.69], offsetY: 0,
};

function mixPose(a, b, t) {
  return {
    az: lerp(a.az, b.az, t),
    el: lerp(a.el, b.el, t),
    height: lerp(a.height, b.height, t),
    target: [
      lerp(a.target[0], b.target[0], t),
      lerp(a.target[1], b.target[1], t),
      lerp(a.target[2], b.target[2], t),
    ],
  };
}

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;
    ctx.stage.apply(scene, {
      key: 1.9, rim: 2.1, fill: 0.75, env: 0.36, hemi: 0.46,
      shadowSize: 1.15,
    });

    const root = prepShot(ctx, "s2");
    useSet(root, HOUSE);

    const cover = part(root, "s2", "Panel_Cover");
    const tamu = part(root, "s2", "Panel_MCB_Tamu_Toggle");
    const kamar = part(root, "s2", "Panel_MCB_Kamar_Toggle");
    const mandi = part(root, "s2", "Panel_MCB_Mandi_Toggle");
    const needle = part(root, "s2", "Panel_Meter_Needle");

    // State carried from s1: the living breaker has tripped, the bedroom and
    // bathroom circuits are still up. The short trips KAMAR at S05.
    setToggle(tamu, TOGGLE_DOWN);
    setToggle(kamar, TOGGLE_UP);
    setToggle(mandi, TOGGLE_UP);

    const r = rig(ctx, {
      fov: 26, height: 1.0, fill: 1.0 / MCB.height,
      az: MCB.az, el: MCB.el, target: MCB.target, offsetY: 0,
    });
    const aim = new THREE.Vector3(...MCB.target);
    const baseCover = cover.rotation.y;
    // 96 degrees. The panel now sits 7 cm clear of the partition, so the
    // left-hinged door can open just past square without entering the wall.
    const COVER_OPEN = -1.676;

    anim.onUpdate((tLocal, p) => {
      // The cover opens exactly when S03 starts naming the MCB. It stays open
      // for the mechanism shots and is closed again by s7 at S16.
      const open = smoothstep(0.0, 0.08, p);
      cover.rotation.y = baseCover + COVER_OPEN * open;

      // Keep the frame on the relevant part of the panel: the MCB row first,
      // then the ammeter, then the KAMAR toggle for the trip. This avoids a
      // wide shot of the empty panel interior while staying on the real box.
      // Start on the closed box so the S03 cut is not a grey wall; the door
      // opens, then the camera pushes in to the real MCB row by 8.5 s.
      const push = smoothstep(0.05, 0.12, p);
      const toMeter = smoothstep(0.30, 0.38, p);
      // Hold the meter through the spike (S05 starts at 15.14 s) and only
      // then move to the KAMAR toggle. The old 0.70 start left the meter
      // before the viewer could read the peg.
      const toTrip = smoothstep(0.82, 0.92, p);
      let pose = mixPose(BOX, MCB, push);
      pose = mixPose(pose, METER, toMeter);
      pose = mixPose(pose, TRIP, toTrip);
      aim.set(...pose.target);
      r.set(pose.az, pose.el, 1.0 / pose.height, aim, 0, 0);

      // Gauge: a safe ~10 A household load (C16 holds 16 A), then the short
      // pegs the 0-25 A meter at full scale, past the red mark at 20 A.
      // After the trip the current stops and the needle falls back to zero.
      const load = lerp(9.6, 10.0, smoothstep(0.0, 0.30, p));
      const short = smoothstep(0.62, 0.70, p);
      const drop = smoothstep(0.955, 1.0, p);
      const amps = lerp(lerp(load, 25, short), 0, drop);
      needle.rotation.z = meterAngle(amps);

      // Trip on "jepret" (S05): fast, no bounce.
      const trip = smoothstep(0.955, 0.985, p);
      setToggle(kamar, lerp(TOGGLE_UP, TOGGLE_DOWN, trip));
    });

    return {
      cam: r.cam, bloom: 0.42, bloomRadius: 0.42,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
