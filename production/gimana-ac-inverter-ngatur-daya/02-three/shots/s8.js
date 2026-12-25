/**
 * Shot s8 — S15: leave the wide section and return to the indoor hook.
 *
 * The camera starts at s7's wide pose and travels around the open front-right
 * corner into the room, ending on `HOOK` exactly. The final frame uses s1's
 * camera and lighting, so the N→1 seam is the same view.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { lerp, smoothstep } from "@mgp/util.js";
import {
  HOOK, HOOK_EXPOSURE, SERVICE_PREFIXES, WIDE, hide, hidePrefixes,
  prepShot, setExposure,
} from "./s1.js";
import { EXTERIOR_PANEL_PROPS } from "./s6.js";

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    const lights = ctx.stage.apply(scene, {
      key: 0.45, rim: 1.20, fill: 0.35, env: 0.24, hemi: 0.27,
      shadowSize: 1.6,
    });

    const lamp = new THREE.PointLight(0xffb060, 1.0, 3.2, 2);
    lamp.position.set(-0.30, 0.92, -1.48);
    scene.add(lamp);
    const outdoor = new THREE.PointLight(0x9fc4ff, 0.8, 3.4, 2);
    outdoor.position.set(2.10, 2.35, -2.70);
    scene.add(outdoor);
    const root = prepShot(ctx, "s8");
    hidePrefixes(root, "s8", [...SERVICE_PREFIXES, "Thermistor_", "Wall_Pipe_Hole"]);
    hide(root, "s8", [...EXTERIOR_PANEL_PROPS, "Indoor_Pipe_Cover",
                     "Outdoor_Pipe_A", "Outdoor_Pipe_B",
                     "Outdoor_Pipe_Insulation"]);

    const r = rig(ctx, { fov: 26, ...WIDE });
    const aim = new THREE.Vector3(...WIDE.target);

    anim.onUpdate((tLocal, p) => {
      // The push starts after the last sentence has begun, and lands on the
      // hook with enough hold for the caption to clear.
      const push = smoothstep(0.08, 0.64, p);
      const az = lerp(WIDE.az, HOOK.az, push);
      const el = lerp(WIDE.el, HOOK.el, push);
      const v = lerp(WIDE.height / WIDE.fill, HOOK.height / HOOK.fill, push);
      const fill = WIDE.height / v;
      const offY = lerp(WIDE.offsetY, HOOK.offsetY, push);
      aim.set(
        lerp(WIDE.target[0], HOOK.target[0], push),
        lerp(WIDE.target[1], HOOK.target[1], push),
        lerp(WIDE.target[2], HOOK.target[2], push),
      );
      r.set(az, el, fill, aim, offY, 0);

      // Ramp the wide-section exposure to s1's hook exposure so the last
      // frame matches frame 1 exactly.
      const toHook = smoothstep(0.15, 0.72, p);
      setExposure(ctx, lerp(1.12, HOOK_EXPOSURE, toHook));
      lights.key.intensity = lerp(0.45, 1.35, toHook);
      lights.rim.intensity = lerp(1.20, 1.55, toHook);
      lights.fill.intensity = lerp(0.35, 0.40, toHook);
      lights.hemi.intensity = lerp(0.27, 0.30, toHook);
      lamp.intensity = lerp(1.0, 2.6, toHook);
      const outside = 1 - smoothstep(0.35, 0.75, p);
      outdoor.intensity = 0.8 * outside;
      outdoor.visible = outside > 0.01;

    });

    return { cam: r.cam, bloom: 0.20, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
