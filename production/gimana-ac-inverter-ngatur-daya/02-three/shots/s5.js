/**
 * Shot s5 — S08–S11: the IPM and the BLDC compressor.
 *
 * S08 lifts the IPM heatsink and switches the six IGBT dies. S09–S10 hang
 * three phase waves in front of the compressor, their frequency sweeping as
 * the narration defines frequency. S11 orbits onto the compressor cutaway,
 * where the rotor and magnets turn inside the stator.
 *
 * The rotor group is assembled at runtime around the shaft axis; the GLB
 * keeps every rotor part as its own node with a pivot inside its bbox.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, lerp, smoothstep } from "@mgp/util.js";
import {
  ROOM_HIDE_EXACT, ROOM_HIDE_PREFIXES, glow, hide, hidePrefixes, part,
  prepShot, setExposure,
} from "./s1.js";

const CAP_CUT = [
  "Capacitor_Band", "Capacitor_Bottom", "Capacitor_Can", "Capacitor_Roll",
  "Capacitor_Terminal_A", "Capacitor_Terminal_B", "Capacitor_Top",
  "Capacitor_Vent",
];
const BOARD_IPM = [
  "Heatsink_Base", "Heatsink_Fins", "IPM_Board", "IPM_Board_Terminals",
];
// The IPM is the subject in S08-S11. Hide the board clutter that would sit
// in front of it (capacitor bank, reactor, terminals, traces, ID plate).
const BOARD_CLUTTER = [
  "Capacitor_Bank", "Capacitor_Bank_Tops", "Reactor_Core", "Reactor_Coil",
  "Control_IC", "Terminal_AC", "Terminal_AC_Screws", "Terminal_U",
  "Terminal_V", "Terminal_W", "Rectifier_D1", "Rectifier_D2",
  "Rectifier_D3", "Rectifier_D4", "Trace_AC", "Trace_DC",
  "Trace_Phase_U", "Trace_Phase_V", "Trace_Phase_W", "Bench_ID_Plate",
];

const IPM = {
  az: 0.22, el: 0.55, height: 0.43, fill: 0.95,
  target: [1.24, 1.18, -4.20], offsetY: 70,
};
const COMP = {
  az: -0.45, el: 0.18, height: 0.85, fill: 0.95,
  target: [2.15, 0.32, -4.55], offsetY: 70,
};

/** One line mesh that can be reshaped into a sine wave each frame. */
function makeWave(THREE, scene, color, baseline, phase) {
  const N = 96;
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(N * 3);
  geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  const mat = new THREE.LineBasicMaterial({
    color, transparent: true, opacity: 0, depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const line = new THREE.Line(geo, mat);
  line.frustumCulled = false;
  scene.add(line);
  return { line, geo, pos, mat, baseline, phase, N };
}

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.30, rim: 1.70, fill: 0.50, env: 0.24, hemi: 0.32,
      shadowSize: 1.1,
    });

    const benchLight = new THREE.PointLight(0xcfe2ff, 2.6, 3.2, 2);
    benchLight.position.set(1.55, 2.10, -4.40);
    scene.add(benchLight);
    const floorLight = new THREE.PointLight(0x8fb6e8, 1.2, 2.4, 2);
    floorLight.position.set(2.40, 1.10, -4.80);
    scene.add(floorLight);

    const root = prepShot(ctx, "s5");
    hidePrefixes(root, "s5", ROOM_HIDE_PREFIXES);
    hide(root, "s5", [...ROOM_HIDE_EXACT, ...CAP_CUT, ...BOARD_IPM,
                      ...BOARD_CLUTTER,
                      // The service strip glares in from both frame edges at
                      // macro distance and competes with the heatsink.
                      "Service_Light_Strip"]);

    const heatsink = part(root, "s5", "IPM_Heatsink");
    const dies = [1, 2, 3, 4, 5, 6].map((i) =>
      part(root, "s5", `IPM_IGBT_${i}`));
    const bond = part(root, "s5", "IPM_Bond");
    const ipmCase = part(root, "s5", "IPM_Case");
    const stator = part(root, "s5", "Compressor_Stator");
    const coils = part(root, "s5", "Compressor_Coils");
    const shell = part(root, "s5", "Compressor_Shell");

    // Runtime rotor pivot on the shaft axis (Three Y is the shaft axis).
    const pivot = new THREE.Group();
    pivot.position.set(2.15, 0.311, -4.55);
    scene.add(pivot);
    for (const name of ["Compressor_Rotor", "Compressor_Shaft",
                        "Compressor_Magnet_N", "Compressor_Magnet_S"]) {
      pivot.attach(part(root, "s5", name));
    }

    const heatsinkY = heatsink.position.y;

    // Three phase waves in front of the compressor, between camera and body.
    const waves = [
      makeWave(THREE, scene, 0x2b7dff, 0.40, 0.0),
      makeWave(THREE, scene, 0x1ecb6b, 0.52, TAU / 3),
      makeWave(THREE, scene, 0xff8a1f, 0.64, 2 * TAU / 3),
    ];

    const r = rig(ctx, { fov: 26, ...IPM });
    const aim = new THREE.Vector3(...IPM.target);

    anim.onUpdate((tLocal, p) => {
      setExposure(ctx, 1.85);
      // Camera: hold on the IPM, then travel to the compressor while the
      // frequency waves are on screen.
      const toComp = smoothstep(0.30, 0.52, p);
      const settle = smoothstep(0.72, 0.88, p);
      const az = lerp(IPM.az, COMP.az, toComp) + settle * 0.010;
      const el = lerp(IPM.el, COMP.el, toComp);
      const v = lerp(IPM.height / IPM.fill, COMP.height / COMP.fill, toComp);
      const fill = IPM.height / v;
      aim.set(
        lerp(IPM.target[0], COMP.target[0], toComp),
        lerp(IPM.target[1], COMP.target[1], toComp),
        lerp(IPM.target[2], COMP.target[2], toComp),
      );
      r.set(az, el, fill, aim, 70, 0);

      // S08: the heatsink lifts, the six dies switch in sequence.
      const lift = smoothstep(0.03, 0.20, p);
      heatsink.position.y = heatsinkY + 0.110 * lift;
      const switching = 0.5 + 0.5 * Math.sin(TAU * 7 * p);
      dies.forEach((die, i) => {
        const seq = 0.5 + 0.5 * Math.sin(TAU * 7 * p + i * TAU / 6);
        glow(die, i % 2 ? 0xff6a1a : 0xffa21a, 0.15 + 2.2 * seq);
      });
      glow(bond, 0xffc44a, 0.35 + 1.1 * switching);
      glow(ipmCase, 0xff7a1a, 0.02 * lift);

      // S09–S10: the waves sweep once over the shot so the viewer can see
      // what "adjusted" means without a number on screen.
      const waveOn = smoothstep(0.30, 0.44, p) * (1 - smoothstep(0.94, 1.0, p));
      const freq = 2.1 + 2.7 * (0.5 - 0.5 * Math.cos(TAU * p));
      for (const w of waves) {
        for (let i = 0; i < w.N; i++) {
          const u = i / (w.N - 1);
          w.pos[3 * i] = 1.55 + 0.90 * u;
          w.pos[3 * i + 1] = w.baseline + 0.028 * Math.sin(
            TAU * freq * u + w.phase + TAU * 0.8 * tLocal);
          w.pos[3 * i + 2] = -3.95;
        }
        w.geo.attributes.position.needsUpdate = true;
        w.mat.opacity = waveOn * 0.9;
        w.line.visible = waveOn > 0.01;
      }

      // S11: the rotor turns; the stator and coils emit a faint magnetic
      // pulse in step with it.
      pivot.rotation.y = TAU * (4.5 * p + 0.5 * Math.sin(TAU * p));
      glow(stator, 0x2b7dff, 0.06 + 0.35 * (0.5 + 0.5 * Math.sin(TAU * 8 * p)));
      glow(coils, 0xff7a1a, 0.10 + 0.55 * (0.5 + 0.5 * Math.sin(TAU * 8 * p)));
      glow(shell, 0x4d7dff, 0.02);
    });

    return { cam: r.cam, bloom: 0.55, bloomRadius: 0.55, bloomThreshold: BLOOM_THRESHOLD };
  },
};
