/**
 * Shot s6 — the verdict: the MCB protects the circuit; the residual devices
 * protect the person.
 *
 * S14 0.00–1.00  one continuous track along the DIN rail:
 *   0.00  MCB hero
 *   0.35  GFCI centred on its word
 *   0.55  ELCB centred on its word
 *   0.76  RCBO centred on its word; the real Mint hand rises beside it
 *
 * A frontal wide of all four devices cannot read in 9:16: the row is 1.1 m
 * wide while the frame is only 1.9 m tall, so each breaker would be ~9% of the
 * frame. The track keeps the same cast and the same order, but each device is
 * ~30% of the frame height when it is named.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, PRODUCT, TOGGLE_UP,
  hide, lerp, part, prepShot, setToggle, smoothstep,
  tameZinc, useSet,
} from "./common.js";

const Y_TARGET = 0.22;
const Z_TARGET = 0.03;
const FRAME_H = 0.29;

/** Piecewise track: hold on each device, ease across the gaps. */
function track(p) {
  if (p < 0.28) {
    return { x: -0.46, y: 0.18, h: 0.30, az: -0.50 };
  }
  if (p < 0.35) {
    const t = smoothstep(0.28, 0.35, p);
    return {
      x: lerp(-0.46, -0.083, t), y: lerp(0.18, Y_TARGET, t),
      h: lerp(0.30, FRAME_H, t), az: lerp(-0.50, -0.10, t),
    };
  }
  if (p < 0.50) return { x: -0.083, y: Y_TARGET, h: FRAME_H, az: -0.10 };
  if (p < 0.57) {
    const t = smoothstep(0.50, 0.57, p);
    return { x: lerp(-0.083, -0.045, t), y: Y_TARGET, h: FRAME_H, az: -0.10 };
  }
  if (p < 0.68) return { x: -0.045, y: Y_TARGET, h: FRAME_H, az: -0.10 };
  if (p < 0.76) {
    const t = smoothstep(0.68, 0.76, p);
    return { x: lerp(-0.045, -0.007, t), y: Y_TARGET, h: FRAME_H, az: -0.10 };
  }
  return { x: -0.007, y: Y_TARGET, h: FRAME_H, az: -0.10 };
}

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;
    ctx.stage.apply(scene, {
      key: 1.55, rim: 2.4, fill: 0.60, env: 0.30, hemi: 0.38,
      shadowSize: 0.65,
    });

    const root = prepShot(ctx, "s6");
    useSet(root, PRODUCT);
    hide(root, [
      "Ammeter_Stand", "Ammeter_Body", "Ammeter_Needle",
      "Ammeter_Gasket",
      "RCBO_Window_Left", "RCBO_Window_Right", "RCBO_Window_Top",
      "RCBO_Window_Bottom",
      "RCBO_PCB", "RCBO_Chip_0", "RCBO_Chip_1", "RCBO_Cap_0",
      "RCBO_Cap_1", "RCBO_Relay", "RCBO_LED", "RCBO_Toroid",
      "RCBO_Toroid_Coil", "RCBO_Line_Conductor", "RCBO_Neutral_Conductor",
      "RCBO_Solenoid_Coil", "RCBO_Solenoid_Plunger",
      "RCBO_Earth_Terminal", "RCBO_Earth_Screw",
      "RCBO_Trip_Flag",
    ]);

    tameZinc(part(root, "s6", "MCB_Body"));
    tameZinc(part(root, "s6", "GFCI_Body"));
    tameZinc(part(root, "s6", "ELCB_Body"));
    tameZinc(part(root, "s6", "RCBO_Body"));
    setToggle(part(root, "s6", "MCB_Toggle"), TOGGLE_UP);
    setToggle(part(root, "s6", "GFCI_Toggle"), TOGGLE_UP);
    setToggle(part(root, "s6", "ELCB_Toggle"), TOGGLE_UP);
    setToggle(part(root, "s6", "RCBO_Toggle"), TOGGLE_UP);

    // The real Mint hand, authored upright with the palm toward the camera.
    // It rises beside the RCBO in the last beat; no drawn icon, no cross.
    const hand = part(root, "s6", "Hand_Product");
    const cuff = part(root, "s6", "Hand_Product_Cuff");
    const handBase = new THREE.Vector3(-0.045, 0.260, 0.072);
    hand.position.copy(handBase);
    hand.scale.setScalar(0.72);
    cuff.position.copy(handBase);
    cuff.scale.setScalar(0.72);
    // The hand floats above the row on a flat product set with no back wall,
    // so a real cast shadow has nothing to land on. A graphic drop shadow —
    // a second copy of the hand silhouette, offset down-left and held behind
    // it — keeps the gesture from reading as a pasted-on cut-out.
    const shadowMat = new THREE.MeshBasicMaterial({
      color: 0x11151c, transparent: true, opacity: 0, depthWrite: false,
    });
    const shadow = hand.clone(true);
    shadow.traverse((o) => {
      if (!o.isMesh) return;
      o.material = shadowMat;
      o.castShadow = false;
      o.receiveShadow = false;
    });
    shadow.position.copy(handBase).add(new THREE.Vector3(-0.011, -0.014, -0.050));
    shadow.scale.setScalar(0.72);
    shadow.visible = false;
    scene.add(shadow);

    const handMats = [];
    for (const obj of [hand, cuff]) {
      obj.traverse((o) => {
        if (!o.isMesh) return;
        o.castShadow = true;
        o.receiveShadow = false;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          m.transparent = true;
          m.opacity = 0;
          m.depthWrite = false;
          handMats.push(m);
        }
      });
      obj.visible = false;
    }

    const r = rig(ctx, {
      fov: 26, height: 1.0, fill: 1.0 / FRAME_H,
      az: -0.50, el: 0.06, target: [-0.46, 0.18, Z_TARGET], offsetY: 0,
    });
    const aim = new THREE.Vector3(-0.46, 0.18, Z_TARGET);

    anim.onUpdate((tLocal, p) => {
      const pose = track(p);
      aim.set(pose.x, pose.y, Z_TARGET);
      r.set(pose.az, 0.06, 1.0 / pose.h, aim, 0, 0);

      // The hand arrives with "melindungi nyawa".
      const icons = smoothstep(0.82, 0.90, p);
      hand.visible = icons > 0.01;
      cuff.visible = icons > 0.01;
      const rise = -0.006 * (1 - icons);
      hand.position.set(handBase.x, handBase.y + rise, handBase.z);
      cuff.position.set(handBase.x, handBase.y + rise, handBase.z);
      shadow.position.set(handBase.x - 0.011, handBase.y + rise - 0.014,
                          handBase.z - 0.050);
      shadowMat.opacity = 0.20 * icons;
      shadow.visible = icons > 0.01;
      for (const m of handMats) {
        m.transparent = icons < 0.99;
        m.opacity = icons;
        m.depthWrite = icons > 0.99;
      }
    });

    return {
      cam: r.cam, bloom: 0.30, bloomRadius: 0.44,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
