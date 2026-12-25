/**
 * Shot s4 — S06–S07: the inverter board's power path.
 *
 * A macro pass over the inverter board in the service room. S06 follows the
 * red AC input through the four rectifier diodes and out onto the blue DC
 * bus; S07 settles on the capacitor bank, whose cans breathe as the bus is
 * smoothed. No numbers: the path and the glow carry the explanation.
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
const CAP_CUT = [
  "Capacitor_Band", "Capacitor_Bottom", "Capacitor_Can", "Capacitor_Roll",
  "Capacitor_Terminal_A", "Capacitor_Terminal_B", "Capacitor_Top",
  "Capacitor_Vent",
];

const START = {
  az: 0.14, el: 0.72, height: 0.70, fill: 0.90,
  target: [0.99, 0.88, -4.31], offsetY: 70,
};
const END = {
  az: 0.10, el: 0.72, height: 0.55, fill: 0.92,
  target: [1.09, 0.90, -4.09], offsetY: 70,
};

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.45, rim: 1.60, fill: 0.55, env: 0.26, hemi: 0.34,
      shadowSize: 0.8,
    });

    const benchLight = new THREE.PointLight(0xcfe2ff, 2.6, 3.0, 2);
    benchLight.position.set(1.05, 2.05, -4.20);
    scene.add(benchLight);

    const root = prepShot(ctx, "s4");
    hidePrefixes(root, "s4", ROOM_HIDE_PREFIXES);
    hide(root, "s4", [...ROOM_HIDE_EXACT, ...CAP_CUT, ...IPM_DETAIL]);

    const traceAc = part(root, "s4", "Trace_AC");
    const traceDc = part(root, "s4", "Trace_DC");
    const capBank = part(root, "s4", "Capacitor_Bank");
    const capTops = part(root, "s4", "Capacitor_Bank_Tops");
    const reactor = part(root, "s4", "Reactor_Coil");
    const ic = part(root, "s4", "Control_IC");
    const diodes = ["Rectifier_D1", "Rectifier_D2", "Rectifier_D3", "Rectifier_D4"]
      .map((n) => part(root, "s4", n));

    // Two carriers: red on the AC side, blue on the DC side. They are
    // illustration only and sit just above the board traces.
    const acDotMat = new THREE.MeshStandardMaterial({
      color: 0xff3a18, emissive: 0xff2208, emissiveIntensity: 2.2,
      roughness: 0.3, transparent: true, opacity: 0,
    });
    const dcDotMat = new THREE.MeshStandardMaterial({
      color: 0x56c8ff, emissive: 0x1a7fff, emissiveIntensity: 2.2,
      roughness: 0.3, transparent: true, opacity: 0,
    });
    const acDot = new THREE.Mesh(new THREE.SphereGeometry(0.010, 14, 10), acDotMat);
    const dcDot = new THREE.Mesh(new THREE.SphereGeometry(0.012, 14, 10), dcDotMat);
    scene.add(acDot, dcDot);

    const r = rig(ctx, { fov: 26, ...START });
    const aim = new THREE.Vector3(...START.target);

    anim.onUpdate((tLocal, p) => {
      setExposure(ctx, 1.20);
      // S07 starts near the middle of the shot: the camera slides to the
      // capacitor bank. A small drift keeps the macro from looking frozen.
      const toCaps = smoothstep(0.46, 0.64, p);
      const drift = Math.sin(TAU * p) * 0.006;
      const az = lerp(START.az, END.az, toCaps) + drift;
      const el = lerp(START.el, END.el, toCaps);
      const v = lerp(START.height / START.fill, END.height / END.fill, toCaps);
      const fill = START.height / v;
      aim.set(
        lerp(START.target[0], END.target[0], toCaps),
        lerp(START.target[1], END.target[1], toCaps),
        lerp(START.target[2], END.target[2], toCaps),
      );
      r.set(az, el, fill, aim, 70, 0);

      // S06: AC path wakes up. Two whole cycles for a calm pulse.
      const acOn = smoothstep(0.02, 0.16, p);
      const acPulse = 0.65 + 0.35 * Math.sin(TAU * 2 * p - Math.PI / 2);
      glowIntensity(traceAc, 0.2 + 2.1 * acOn);
      for (const d of diodes) {
        glow(d, 0xff3a18, 0.2 + 2.2 * acOn * acPulse);
      }

      // S07: DC bus and capacitors. The cans breathe in unison.
      const dcOn = smoothstep(0.48, 0.62, p);
      const capPulse = 0.55 + 0.45 * Math.sin(TAU * 3 * p);
      glowIntensity(traceDc, 0.2 + 2.0 * dcOn);
      glow(capBank, 0x2f8cff, 0.15 + 2.0 * dcOn * capPulse);
      glow(capTops, 0x9fd8ff, 0.1 + 0.9 * dcOn);
      glow(reactor, 0xff7a1a, 0.2 + 1.3 * acOn);
      glow(ic, 0x3cff9a, 0.2 + 1.0 * dcOn);

      // AC carrier: terminal → rectifier. DC carrier: rectifier → capacitor.
      // The path is short because this is a macro, not a diagram of the
      // whole cabinet.
      const acU = (p * 2.4) % 1;
      const acT = Math.min(1, acU * 1.8);
      acDot.position.set(
        lerp(0.847, 0.902, acT),
        0.875,
        lerp(-4.18, -4.29, acT),
      );
      acDotMat.opacity = acOn * (1 - smoothstep(0.48, 0.58, p)) * 0.95;
      acDot.visible = acDotMat.opacity > 0.01;

      const dcU = (p * 2.0 + 0.25) % 1;
      dcDot.position.set(
        lerp(0.902, 1.092, dcU),
        0.885,
        lerp(-4.29, -4.086, dcU),
      );
      dcDotMat.opacity = dcOn * 0.95;
      dcDot.visible = dcDotMat.opacity > 0.01;
    });

    return { cam: r.cam, bloom: 0.58, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
