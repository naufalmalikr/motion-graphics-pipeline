/**
 * Shot s3 — mechanism: the body is part of the circuit, but the current is
 * far below the MCB's threshold.
 *
 * S06 0.00–0.32  close on the hand on the pendant cap; the hand itself
 *                flashes yellow and the SFX replaces the old blue path. No
 *                full-screen tint (photosensitivity safety).
 * S07 0.35–0.65  the hand shakes; the lamp stays steady; no floor close-up.
 * S08 0.65–0.97  the camera tilts up to the panel: KAMAR is still up and the
 *                meter only trembles.
 *
 * The old blue `Leak_Seg_*` path, the puddle glow and the floor pose are gone.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HOUSE, TAU, TOGGLE_UP,
  addGlow, lerp, meterAngle, part, prepShot, setEmissive,
  setEmissiveColor, setToggle, smoothstep, useSet, zapPulse,
} from "./common.js";

const CONTACT = {
  az: -0.20, el: 0.04, height: 0.62, fill: 1.0,
  target: [1.38, 1.70, -0.48], offsetY: 0,
};
const HAND = {
  az: -0.34, el: 0.06, height: 0.92, fill: 1.0,
  target: [1.34, 1.66, -0.48], offsetY: 0,
};
const PANEL = {
  az: 0.18, el: 0.03, height: 1.12, fill: 1.0,
  target: [0.25, 1.40, -0.60], offsetY: 0,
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
      key: 1.4, rim: 1.4, fill: 0.68, env: 0.26, hemi: 0.38,
      shadowSize: 1.9,
    });

    const root = prepShot(ctx, "s3");
    useSet(root, HOUSE);
    for (const name of ["Lamp_Globe", "Lamp_Body", "Lamp_Rod",
                        "Ceiling_Rose", "Hand", "Arm_Sleeve", "Sleeve_Cuff",
                        "Sleeve_Fold"]) {
      part(root, "s3", name).traverse((o) => {
        if (o.isMesh) o.castShadow = false;
      });
    }
    const tamu = part(root, "s3", "Panel_MCB_Tamu_Toggle");
    const cover = part(root, "s3", "Panel_Cover");
    // The panel was opened in s2 at S03; keep the same 96 degree angle so
    // the S08 tilt-up shows the open cover, not a door buried in the wall.
    cover.rotation.y = -1.676;
    const kamar = part(root, "s3", "Panel_MCB_Kamar_Toggle");
    const mandi = part(root, "s3", "Panel_MCB_Mandi_Toggle");
    const hand = part(root, "s3", "Hand");
    const bulb = part(root, "s3", "Lamp_Globe");
    const meterNeedle = part(root, "s3", "Panel_Meter_Needle");
    const spark = [
      part(root, "s3", "Socket_Spark_0"),
      part(root, "s3", "Socket_Spark_1"),
      part(root, "s3", "Socket_Spark_2"),
    ];

    setToggle(tamu, -0.95);
    setEmissiveColor(tamu, 0xd01808, 0.55);
    setToggle(kamar, TOGGLE_UP);
    setToggle(mandi, TOGGLE_UP);
    for (const s of spark) s.visible = false;

    const bulbLight = new THREE.PointLight(0xffa850, 0.14, 2.4, 2);
    bulbLight.position.set(1.36, 1.65, -0.50);
    scene.add(bulbLight);

    const zapGlow = addGlow(scene, 0xffd21a, 0.24,
                            [1.36, 1.72, -0.50], 0.0);
    const baseHand = hand.quaternion.clone();
    const shakeAxis = new THREE.Vector3(0, 1, 0);

    const r = rig(ctx, {
      fov: 26, height: 1.0, fill: 1.0 / CONTACT.height,
      az: CONTACT.az, el: CONTACT.el, target: CONTACT.target, offsetY: 0,
    });
    const aim = new THREE.Vector3(...CONTACT.target);

    anim.onUpdate((tLocal, p) => {
      // Pull back just enough to show the arm, then tilt to the panel for
      // S08. No floor pose: the old camera dropped under the bed, which the
      // refactor explicitly removes.
      const toHand = smoothstep(0.10, 0.30, p);
      // Arrive on the panel at S08 (27.0 s), not halfway through it.
      const toPanel = smoothstep(0.55, 0.66, p);
      let pose = mixPose(CONTACT, HAND, toHand);
      pose = mixPose(pose, PANEL, toPanel);
      aim.set(...pose.target);
      r.set(pose.az, pose.el, 1.0 / pose.height, aim, 0, 0);

      // S06: only the hand flashes (yellow emissive). The lamp and the room
      // keep their normal exposure; no full-screen tint (photosensitivity
      // safety), no drawn current path.
      const zap = zapPulse(p, 0.032, 0.065);
      setEmissiveColor(hand, 0xffc400, 5.0 * zap);
      zapGlow.material.opacity = 0.9 * zap;
      setEmissive(bulb, 0.8);
      bulbLight.intensity = 0.12;

      // S06-S07: the muscles lock. The wrist is the pivot; the shake fades
      // before the camera reaches the panel so the seam pose is stable.
      const shake = smoothstep(0.03, 0.08, p)
        * (1 - smoothstep(0.58, 0.66, p))
        * Math.sin(TAU * 11 * p) * 0.055;
      hand.quaternion.copy(baseHand).multiply(
        new THREE.Quaternion().setFromAxisAngle(shakeAxis, shake),
      );


      // S08: the panel meter holds the same 10 A safe load as S04 and only
      // trembles; the MCB does not see this current. KAMAR stays up.
      const tremble = smoothstep(0.62, 0.78, p);
      meterNeedle.rotation.z = meterAngle(10)
        + tremble * Math.sin(TAU * 17 * p) * 0.020;
    });

    return {
      cam: r.cam, bloom: 0.18, bloomRadius: 0.44,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
