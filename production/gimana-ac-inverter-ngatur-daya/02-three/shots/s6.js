/**
 * Shot s6 — S12–S13: the indoor panel sensor, then the wide section.
 *
 * S12 starts on the indoor unit's front panel box: the sensor is inside the
 * unit, so green signal rings pulse from the display panel (no external
 * probe). At S13 the camera pulls back to the open right side, where the
 * indoor and outdoor units sit on opposite sides of the same wall.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { lerp, smoothstep } from "@mgp/util.js";
import {
  SERVICE_PREFIXES, WIDE, hide, hidePrefixes, prepShot,
  setExposure,
} from "./s1.js";

/** Exterior-panel scale props that read as debris from the cutaway side. */
export const EXTERIOR_PANEL_PROPS = [
  "Exterior_Conduit", "Exterior_Junction_Box",
  "Wall_Exterior_Seam_H_0", "Wall_Exterior_Seam_H_1",
];

const START = {
  az: 0.30, el: 0.03, height: 0.80, fill: 0.92,
  target: [1.22, 2.24, -1.62], offsetY: 10,
};

/** Panel box: the indoor unit's front display area. */
const SIGNAL_ORIGIN = [1.20, 2.265, -1.578];

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 0.45, rim: 1.20, fill: 0.35, env: 0.24, hemi: 0.27,
      shadowSize: 1.6,
    });

    const lamp = new THREE.PointLight(0xffb060, 1.0, 3.0, 2);
    lamp.position.set(-0.30, 0.92, -1.48);
    scene.add(lamp);
    const outdoor = new THREE.PointLight(0x9fc4ff, 0.8, 3.0, 2);
    outdoor.position.set(2.10, 2.35, -2.70);
    scene.add(outdoor);

    const root = prepShot(ctx, "s6");
    hidePrefixes(root, "s6", [...SERVICE_PREFIXES, "Thermistor_"]);
    hide(root, "s6", [...EXTERIOR_PANEL_PROPS, "Indoor_Pipe_Cover", "Wall_Pipe_Hole"]);

    const rings = [];
    for (let i = 0; i < 3; i++) {
      const mat = new THREE.MeshBasicMaterial({
        color: 0x00d95a, transparent: true, opacity: 0, depthWrite: false,
        side: THREE.DoubleSide, toneMapped: false,
      });
      const ring = new THREE.Mesh(new THREE.RingGeometry(0.022, 0.036, 64), mat);
      ring.position.set(...SIGNAL_ORIGIN);
      scene.add(ring);
      rings.push(ring);
    }

    const r = rig(ctx, { fov: 26, ...START });
    const aim = new THREE.Vector3(...START.target);

    anim.onUpdate((tLocal, p) => {
      // S12 holds the panel box; S13 pulls back to the wide section. The pull
      // starts a little before the sentence lands so the units are already
      // in place when the narration names the room.
      const pull = smoothstep(0.36, 0.74, p);
      setExposure(ctx, lerp(0.55, 0.95, pull));
      const az = lerp(START.az, WIDE.az, pull);
      const el = lerp(START.el, WIDE.el, pull);
      const v = lerp(START.height / START.fill, WIDE.height / WIDE.fill, pull);
      const fill = START.height / v;
      const offY = lerp(START.offsetY, WIDE.offsetY, pull);
      aim.set(
        lerp(START.target[0], WIDE.target[0], pull),
        lerp(START.target[1], WIDE.target[1], pull),
        lerp(START.target[2], WIDE.target[2], pull),
      );
      r.set(az, el, fill, aim, offY, 0);

      // Signal rings radiate from the panel box in the close-up only; their
      // phase is a pure function of p so frames can render in any order.
      const showSignal = 1 - smoothstep(0.32, 0.50, p);
      for (let i = 0; i < rings.length; i++) {
        const u = (p * 4 + i / rings.length + 0.10) % 1;
        rings[i].scale.setScalar(0.5 + 2.6 * u);
        rings[i].material.opacity = showSignal * 0.95 *
          Math.min(1, (1 - u) * 2.5) * smoothstep(0.0, 0.10, u);
        rings[i].visible = rings[i].material.opacity > 0.01;
      }
    });

    return { cam: r.cam, bloom: 0.20, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
