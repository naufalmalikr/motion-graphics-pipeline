/**
 * Shot s4 — the three devices, then inside the RCBO.
 *
 * S09 0.00–0.43  wide: GFCI, ELCB, RCBO on the rail; names land on the chips
 * S10 0.46–0.73  push in to the RCBO; a window opens in the housing
 * S11 0.77–0.97  window detail: the toroid, the winding, and equal current
 *                pulses on the real line and neutral conductors
 *
 * The housing is not deleted. A shader window removes only the front cover
 * inside a rectangle, so the device stays a solid object with an opening.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, PRODUCT, applyFlow, cutWindow, hide, lerp,
  part, prepShot, setEmissiveColor, setFlow, smoothstep,
  tameZinc, useSet,
} from "./common.js";

const WIDE = {
  az: -0.04, el: 0.07, height: 0.36, fill: 1.0,
  target: [-0.045, 0.205, 0.02],
};
const GFCI = {
  az: -0.04, el: 0.07, height: 0.30, fill: 1.0,
  target: [-0.083, 0.205, 0.02],
};
const ELCB = {
  az: -0.04, el: 0.07, height: 0.28, fill: 1.0,
  target: [-0.045, 0.205, 0.02],
};
const RCBO_WIDE = {
  az: -0.10, el: 0.26, height: 0.32, fill: 1.0,
  target: [-0.007, 0.205, 0.02],
};
const RCBO = {
  az: -0.10, el: 0.34, height: 0.30, fill: 1.0,
  target: [-0.007, 0.20, 0.02],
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
      key: 1.45, rim: 1.7, fill: 0.58, env: 0.26, hemi: 0.36,
      shadowSize: 0.62,
    });

    const root = prepShot(ctx, "s4");
    useSet(root, PRODUCT);
    hide(root, [
      "MCB_Body", "MCB_Toggle",
      "Ammeter_Stand", "Ammeter_Body", "Ammeter_Needle",
      "Ammeter_Gasket", "Plinth",
      "RCBO_Trip_Flag", "RCBO_Earth_Terminal", "RCBO_Earth_Screw",
      "Hand_Product", "Hand_Product_Cuff",
    ]);

    // The silver plate is a mirror at this angle; darken it so the row of
    // devices is the subject and the bottom of the frame stops blooming.
    const plate = part(root, "s4", "Plate");
    plate.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        m.metalness = 0.12;
        m.roughness = 0.88;
        if (m.color) m.color.setHex(0x2b2f36);
      }
    });

    const body = part(root, "s4", "RCBO_Body");
    tameZinc(body);
    const toggle = part(root, "s4", "RCBO_Toggle");
    const coil = part(root, "s4", "RCBO_Toroid_Coil");
    const led = part(root, "s4", "RCBO_LED");
    const setCut = cutWindow(THREE, body, {
      x0: -0.021, x1: 0.007, y0: 0.168, y1: 0.242, z: 0.033,
    });

    // The closed RCBO must read as a sealed device in the row. Hide the
    // internal parts until the front window opens; otherwise the copper
    // solenoid winding pokes below the body in the wide shots.
    const internals = [
      "RCBO_Window_Left", "RCBO_Window_Right",
      "RCBO_Window_Top", "RCBO_Window_Bottom",
      "RCBO_PCB", "RCBO_Chip_0", "RCBO_Chip_1", "RCBO_Cap_0",
      "RCBO_Cap_1", "RCBO_Relay", "RCBO_LED",
      "RCBO_Toroid", "RCBO_Toroid_Coil",
      "RCBO_Line_Conductor", "RCBO_Neutral_Conductor",
      "RCBO_Solenoid_Coil", "RCBO_Solenoid_Plunger",
      "RCBO_Earth_Terminal", "RCBO_Earth_Screw",
    ].map((name) => part(root, "s4", name));
    for (const o of internals) o.visible = false;

    // The toroid stays dark ferrite and the winding stays copper. Only the
    // small LED signals that the sensing circuit is live.
    setEmissiveColor(led, 0x2a7cff, 1.8);

    // Equal current on the two real conductors. No floating arrows.
    const lineFlow = applyFlow(THREE, part(root, "s4", "RCBO_Line_Conductor"),
                               { dir: -1, strength: 1.0 });
    const neutralFlow = applyFlow(
      THREE, part(root, "s4", "RCBO_Neutral_Conductor"),
      { dir: 1, strength: 1.0 },
    );

    const r = rig(ctx, {
      fov: 26, height: 1.0, fill: 1.0 / WIDE.height,
      az: WIDE.az, el: WIDE.el, target: WIDE.target, offsetY: 0,
    });
    const aim = new THREE.Vector3(...WIDE.target);

    anim.onUpdate((tLocal, p) => {
      // Establish the row, then dolly to each device as it is named. The
      // names land at GFCI 32.94, ELCB 34.06, RCBO 35.16.
      const establish = smoothstep(0.12, 0.20, p);
      const toElcb = smoothstep(0.22, 0.28, p);
      const toRcbo = smoothstep(0.335, 0.375, p);
      const push = smoothstep(0.44, 0.64, p);
      // The window detail shot starts at 39.7 s. Arrive there before the SID
      // starts, not halfway through it.
      const detail = smoothstep(0.66, 0.74, p);
      let pose = mixPose(WIDE, GFCI, establish);
      pose = mixPose(pose, ELCB, toElcb);
      pose = mixPose(pose, RCBO_WIDE, toRcbo);
      pose = mixPose(pose, RCBO, push);
      pose = mixPose(pose, { ...RCBO, height: 0.18 }, detail);
      aim.set(...pose.target);
      r.set(pose.az, pose.el, 1.0 / pose.height, aim, 0, 0);

      // Open only the front-cover window; the shell stays solid. The
      // separate toggle belongs to the removed cover piece, so shrink it
      // away instead of leaving it floating in the opening (or leaving a
      // hole in the solid hero before the cut starts).
      const open = smoothstep(0.68, 0.74, p);
      setCut(open);
      for (const o of internals) o.visible = open > 0.01;
      toggle.visible = open < 0.98;
      toggle.scale.setScalar(Math.max(0.001, 1 - open));

      // Equal current starts once the window is open. The pulses run on the
      // copper itself; the toroid winding is the sensing indicator.
      const flowOn = smoothstep(0.72, 0.80, p);
      setFlow(lineFlow, tLocal, flowOn);
      setFlow(neutralFlow, tLocal, flowOn);
    });

    return {
      cam: r.cam, bloom: 0.26, bloomRadius: 0.44,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
