/**
 * Shot s5 — effect: the residual current crosses the 30 mA threshold.
 *
 * S12 0.00–0.33  the two conductor pulses are equal; then the neutral pulse
 *                weakens. The conductor runs are inside the RCBO; the house
 *                PE conductor is inside the wall and is not a surface cable.
 * S13 0.37–0.96  the sensing winding turns red at "30 mA"; the solenoid
 *                plunger drives up and the RCBO lever trips at "jepret".
 *
 * The housing is a solid shell with a shader window in the front cover; the
 * current runs on the real copper conductors. No external earth cable is
 * modelled: the film only shows the device's own imbalance.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, PRODUCT, applyFlow, cutWindow, hide, lerp, part,
  prepShot, setEmissiveColor, setFlow, smoothstep, tameZinc, useSet,
} from "./common.js";

const DETAIL = {
  az: -0.10, el: 0.30, height: 0.19, fill: 1.0,
  target: [-0.007, 0.20, 0.03],
};
const IMBALANCE = {
  az: 0.0, el: 0.30, height: 0.20, fill: 1.0,
  target: [-0.007, 0.20, 0.03],
};
const SENSE = {
  az: 0.0, el: 0.32, height: 0.17, fill: 1.0,
  target: [-0.007, 0.205, 0.03],
};
const TRIP = {
  az: -0.22, el: 0.20, height: 0.19, fill: 1.0,
  target: [-0.012, 0.20, 0.03],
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
      key: 1.4, rim: 1.6, fill: 0.60, env: 0.30, hemi: 0.38,
      shadowSize: 0.55,
    });

    const root = prepShot(ctx, "s5");
    useSet(root, PRODUCT);
    hide(root, [
      "MCB_Body", "MCB_Toggle",
      "Ammeter_Stand", "Ammeter_Body", "Ammeter_Needle",
      "Ammeter_Gasket", "Plinth", "RCBO_Toggle", "RCBO_Trip_Flag",
      "GFCI_Body", "GFCI_Toggle", "GFCI_Test", "GFCI_Label",
      "ELCB_Body", "ELCB_Toggle",
      "Hand_Product", "Hand_Product_Cuff",
    ]);

    // The macro sits on the plate; keep it matte so the copper reads.
    const plate = part(root, "s5", "Plate");
    plate.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        m.metalness = 0.12;
        m.roughness = 0.88;
        if (m.color) m.color.setHex(0x2b2f36);
      }
    });

    const body = part(root, "s5", "RCBO_Body");
    tameZinc(body);
    const setCut = cutWindow(THREE, body, {
      x0: -0.021, x1: 0.007, y0: 0.168, y1: 0.242, z: 0.033,
    });

    // Visible trip handle on the shell strip left of the window.
    const leverMat = new THREE.MeshBasicMaterial({ color: 0x7a0a08 });
    const lever = new THREE.Group();
    lever.position.set(-0.021, 0.198, 0.069);
    const leverArm = new THREE.Mesh(
      new THREE.BoxGeometry(0.008, 0.024, 0.008), leverMat,
    );
    leverArm.position.y = 0.012;
    const leverTip = new THREE.Mesh(
      new THREE.BoxGeometry(0.009, 0.006, 0.008), leverMat,
    );
    leverTip.position.y = 0.027;
    lever.add(leverArm, leverTip);
    scene.add(lever);
    // Fixed hinge pin at the lever base, so the arm reads as attached.
    const hinge = new THREE.Mesh(
      new THREE.CylinderGeometry(0.004, 0.004, 0.012, 12),
      new THREE.MeshStandardMaterial({ color: 0x111114, roughness: 0.5 }),
    );
    hinge.rotation.z = Math.PI / 2;
    hinge.position.set(-0.021, 0.198, 0.069);
    scene.add(hinge);

    const coil = part(root, "s5", "RCBO_Toroid_Coil");
    const toroid = part(root, "s5", "RCBO_Toroid");
    const led = part(root, "s5", "RCBO_LED");
    // Lift the ferrite off pure black so the ring separates from the switch
    // bodies before the 30 mA red cue.
    toroid.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (m.color) m.color.setHex(0x2a2420);
        m.metalness = 0.0;
        m.roughness = 0.85;
      }
    });

    // Shot-only trip flag: a red paddle on a dark stem at the top-right of
    // the window. The authored block has no stem and reads as a loose tile.
    const flagPivot = new THREE.Group();
    flagPivot.position.set(-0.001, 0.216, 0.056);
    const flagStem = new THREE.Mesh(
      new THREE.BoxGeometry(0.0022, 0.014, 0.0022),
      new THREE.MeshStandardMaterial({ color: 0x111114, roughness: 0.5 }),
    );
    flagStem.position.y = 0.007;
    const flagPlate = new THREE.Mesh(
      new THREE.BoxGeometry(0.014, 0.006, 0.0015),
      new THREE.MeshBasicMaterial({ color: 0xe0b020 }),
    );
    flagPlate.position.set(0.0015, 0.018, 0.0);
    flagPivot.add(flagStem, flagPlate);
    scene.add(flagPivot);

    const plunger = part(root, "s5", "RCBO_Solenoid_Plunger");
    plunger.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (m.color) m.color.setHex(0x5a6068);
        m.metalness = 0.45;
        m.roughness = 0.45;
      }
    });
    const plungerBase = plunger.position.clone();

    const lineFlow = applyFlow(
      THREE, part(root, "s5", "RCBO_Line_Conductor"),
      { dir: -1, strength: 1.0 },
    );
    // Two paths, two values: the line conductor is lit copper with a
    // travelling band; the neutral is an unlit blue return path, so the pair
    // never fuses into one gold ribbon where they pass through the toroid.
    const lineCond = part(root, "s5", "RCBO_Line_Conductor");
    const neutralCond = part(root, "s5", "RCBO_Neutral_Conductor");
    lineCond.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (m.color) m.color.setHex(0xd09040);
        m.roughness = Math.max(m.roughness ?? 0.3, 0.55);
      }
    });
    neutralCond.traverse((o) => {
      if (!o.isMesh) return;
      o.material = new THREE.MeshBasicMaterial({ color: 0x2f5f9a });
    });
    setEmissiveColor(coil, 0x000000, 0.0);
    setEmissiveColor(led, 0x2a7cff, 1.8);

    const r = rig(ctx, {
      fov: 26, height: 1.0, fill: 1.0 / DETAIL.height,
      az: DETAIL.az, el: DETAIL.el, target: DETAIL.target, offsetY: 0,
    });
    const aim = new THREE.Vector3(...DETAIL.target);

    anim.onUpdate((tLocal, p) => {
      // The shader is compiled on the first frame; call the setter every
      // frame so the window is open even before onBeforeCompile fires.
      setCut(1.0);

      // S12: pull back just enough to show both conductors; S13: return to
      // the lever for the threshold and the trip.
      const pull = smoothstep(0.12, 0.30, p);
      const sense = smoothstep(0.50, 0.60, p);
      const back = smoothstep(0.62, 0.70, p);
      let pose = mixPose(DETAIL, IMBALANCE, pull);
      pose = mixPose(pose, SENSE, sense);
      pose = mixPose(pose, TRIP, back);
      aim.set(...pose.target);
      r.set(pose.az, pose.el, 1.0 / pose.height, aim, 0, 0);

      // S12: the leak starts as a difference; the neutral pulse weakens
      // while the line stays at full strength. The imbalance is visible on
      // the two real conductors.
      const leak = smoothstep(0.10, 0.30, p);
      setFlow(lineFlow, tLocal, 0.9 - 0.2 * leak);

      // S13: the 30 mA threshold. The sensing winding and LED go red, then
      // the solenoid drives the plunger and the lever drops at "jepret".
      const threshold = smoothstep(0.50, 0.56, p);
      const trip = smoothstep(0.66, 0.72, p);
      if (threshold < 0.5) {
        setEmissiveColor(coil, 0x000000, 0.0);
        setEmissiveColor(toroid, 0x000000, 0.0);
        setEmissiveColor(led, 0x2a7cff, 1.8);
      } else {
        // The whole CT goes red, not just a thin wire arc that can hide
        // behind the ferrite at this angle.
        coil.traverse((o) => {
          if (!o.isMesh) return;
          const mats = Array.isArray(o.material) ? o.material : [o.material];
          for (const m of mats) {
            if (m.color) m.color.setHex(0x2a0000);
            if (m.emissive) m.emissive.setHex(0xff0000);
            m.emissiveIntensity = 0.60;
            m.metalness = 0.10;
            m.roughness = 0.65;
            m.toneMapped = false;
          }
        });
        toroid.traverse((o) => {
          if (!o.isMesh) return;
          const mats = Array.isArray(o.material) ? o.material : [o.material];
          for (const m of mats) {
            if (m.color) m.color.setHex(0x2a0000);
            if (m.emissive) m.emissive.setHex(0xff0000);
            m.emissiveIntensity = 0.32;
            m.metalness = 0.0;
            m.roughness = 0.85;
            m.toneMapped = false;
          }
        });
        setEmissiveColor(led, 0xff0000, 2.0);
      }

      // The lever is part of the shell and stays visible; only the trip
      // flag is retracted until the trip.
      lever.rotation.x = 0.55 * trip;
      flagPivot.visible = trip > 0.15;

      // Solenoid plunger rises into the coil; the flag paddle swings out.
      plunger.position.copy(plungerBase);
      plunger.position.y += 0.008 * trip;
      flagPivot.rotation.x = -0.95 * trip;
    });

    return {
      cam: r.cam, bloom: 0.26, bloomRadius: 0.44,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
