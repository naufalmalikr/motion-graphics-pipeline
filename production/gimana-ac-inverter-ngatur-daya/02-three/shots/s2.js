/**
 * Shot s2 — S03: "the answer is on the outdoor unit's board."
 *
 * The camera stays outside and pushes along the service panel. The wall stays
 * in frame behind the unit, so the cabinet is grounded; the warm bedroom
 * window is the only interior detail kept on the left. The red LED pulses
 * as the board behind the panel works. s3 cuts through the panel into the
 * metal service room.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, lerp, smoothstep } from "@mgp/util.js";
import {
  OUTDOOR_HIDE_EXACT, OUTDOOR_HIDE_PREFIXES, glow, hide, hidePrefixes,
  part, prepShot, setExposure,
} from "./s1.js";

const START = {
  az: Math.PI - 0.30, el: 0.10, height: 1.55, fill: 0.75,
  target: [0.95, 1.66, -2.20], offsetY: 40,
};
const PANEL = {
  az: Math.PI - 0.36, el: 0.08, height: 1.15, fill: 0.80,
  target: [0.98, 1.65, -2.18], offsetY: 42,
};

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.35, rim: 2.10, fill: 0.46, env: 0.26, hemi: 0.32,
      shadowSize: 1.2,
    });

    // Cool security light above the outdoor unit; the warm window does the
    // colour contrast on the left edge.
    const service = new THREE.PointLight(0x9fc4ff, 2.4, 4.0, 2);
    service.position.set(1.75, 2.55, -3.15);
    scene.add(service);

    const root = prepShot(ctx, "s2");
    hidePrefixes(root, "s2", OUTDOOR_HIDE_PREFIXES);
    hide(root, "s2", OUTDOOR_HIDE_EXACT);

    const led = part(root, "s2", "Unit_Outdoor_LED");

    const r = rig(ctx, { fov: 26, ...START });
    const aim = new THREE.Vector3(...START.target);

    anim.onUpdate((tLocal, p) => {
      setExposure(ctx, 1.0);
      // A slow push, then a small settle: the panel is the subject.
      const push = smoothstep(0.10, 0.66, p);
      const settle = smoothstep(0.72, 0.94, p);
      const az = lerp(START.az, PANEL.az, push) + settle * 0.012;
      const el = lerp(START.el, PANEL.el, push);
      const v = lerp(START.height / START.fill, PANEL.height / PANEL.fill, push);
      const fill = START.height / v + settle * 0.008;
      const offY = lerp(START.offsetY, PANEL.offsetY, push);
      aim.set(
        lerp(START.target[0], PANEL.target[0], push),
        lerp(START.target[1], PANEL.target[1], push),
        lerp(START.target[2], PANEL.target[2], push),
      );
      r.set(az, el, fill, aim, offY, 0);

      // The red LED pulses slowly. Zero at p=1 so the cut lands calm.
      const pulse = 0.5 + 0.5 * Math.sin(TAU * 2 * p - Math.PI / 2);
      glow(led, 0xff1608, 1.4 + 0.6 * pulse);
    });

    return { cam: r.cam, bloom: 0.55, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
