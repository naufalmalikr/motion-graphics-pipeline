/**
 * Shot s3 — S04–S05: the metal service room.
 *
 * The cut goes through the open panel into the room behind it. The camera
 * starts on the conventional board (relay clicking, capacitor cutaway
 * turning) and pans right to the inverter board as S05 introduces the extra
 * module. The fan grille and copper pair stay behind the bench.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, lerp, smoothstep } from "@mgp/util.js";
import {
  ROOM_HIDE_EXACT, ROOM_HIDE_PREFIXES, glow, glowIntensity, hide,
  hidePrefixes, part, prepShot, setExposure,
} from "./s1.js";

const IPM_DETAIL = [
  "IPM_Baseplate", "IPM_Bond", "IPM_Case", "IPM_DBC", "IPM_Driver",
  "IPM_GateResistors", "IPM_Heatsink", "IPM_IGBT_1", "IPM_IGBT_2",
  "IPM_IGBT_3", "IPM_IGBT_4", "IPM_IGBT_5", "IPM_IGBT_6",
  "IPM_Terminals", "IPM_Traces",
];

const START = {
  az: 0.16, el: 0.42, height: 1.55, fill: 0.90,
  target: [0.26, 0.95, -4.22], offsetY: 55,
};
const END = {
  az: 0.12, el: 0.72, height: 0.70, fill: 0.92,
  target: [1.07, 0.90, -4.16], offsetY: 48,
};

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.25, rim: 1.55, fill: 0.52, env: 0.24, hemi: 0.32,
      shadowSize: 1.4,
    });

    // Cool service practicals: one over the bench, one washing the far wall.
    const benchLight = new THREE.PointLight(0xbfd6ff, 3.0, 3.6, 2);
    benchLight.position.set(1.00, 2.25, -4.75);
    scene.add(benchLight);
    const wallLight = new THREE.PointLight(0x7fa8e0, 1.1, 3.0, 2);
    wallLight.position.set(0.00, 1.55, -5.05);
    scene.add(wallLight);

    const root = prepShot(ctx, "s3");
    hidePrefixes(root, "s3", ROOM_HIDE_PREFIXES);
    hide(root, "s3", [...ROOM_HIDE_EXACT, ...IPM_DETAIL]);

    const arm = part(root, "s3", "Relay_Armature");
    const roll = part(root, "s3", "Capacitor_Roll");
    const traceAc = part(root, "s3", "Trace_AC");
    const traceDc = part(root, "s3", "Trace_DC");
    const traceU = part(root, "s3", "Trace_Phase_U");
    const traceV = part(root, "s3", "Trace_Phase_V");
    const traceW = part(root, "s3", "Trace_Phase_W");

    const r = rig(ctx, { fov: 26, ...START });
    const aim = new THREE.Vector3(...START.target);

    anim.onUpdate((tLocal, p) => {
      setExposure(ctx, 1.75);
      // S05 starts at the middle of this shot: the pan begins there. The
      // small settle keeps the last second from freezing.
      const toInverter = smoothstep(0.46, 0.68, p);
      const settle = smoothstep(0.76, 0.94, p);
      const az = lerp(START.az, END.az, toInverter) + settle * 0.010;
      const el = lerp(START.el, END.el, toInverter);
      const v = lerp(START.height / START.fill, END.height / END.fill, toInverter);
      const fill = START.height / v + settle * 0.005;
      const offY = lerp(START.offsetY, END.offsetY, toInverter);
      aim.set(
        lerp(START.target[0], END.target[0], toInverter),
        lerp(START.target[1], END.target[1], toInverter),
        lerp(START.target[2], END.target[2], toInverter),
      );
      r.set(az, el, fill, aim, offY, 0);

      // S04: the relay clicks; the capacitor cutaway turns while it is the
      // subject. Both stop as the camera leaves the conventional board.
      const clickWindow = 1 - smoothstep(0.48, 0.60, p);
      arm.rotation.y = clickWindow * 0.10 * Math.sin(TAU * 4 * p);
      roll.rotation.z = TAU * 0.35 * p;

      // S05: the inverter board wakes up; red AC input, blue DC bus and the
      // three phase traces brighten without changing their authored hue.
      const onBoard = smoothstep(0.46, 0.66, p);
      glowIntensity(traceAc, 0.15 + 1.6 * onBoard);
      glowIntensity(traceDc, 0.15 + 1.8 * onBoard);
      glowIntensity(traceU, 0.12 + 1.3 * onBoard);
      glowIntensity(traceV, 0.12 + 1.3 * onBoard);
      glowIntensity(traceW, 0.12 + 1.3 * onBoard);
      glow(part(root, "s3", "Control_IC"), 0x3cff9a, 0.2 + 0.9 * onBoard);
    });

    return { cam: r.cam, bloom: 0.5, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
