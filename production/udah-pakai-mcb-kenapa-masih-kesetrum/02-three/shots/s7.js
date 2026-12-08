/**
 * Shot s7 — loop: RCBO hold -> panel close -> living room -> HOOK.
 *
 * S15 0.00–0.42  macro RCBO; the camera holds still (the old version drifted
 *                up into empty space, which the refactor removes).
 * S16 0.48–0.94  hard cut to the open panel; the real cover closes over
 *                "Jadi, pasang MCB aja belum cukup", then the camera pans
 *                left to the living room (62.35–63.75 s) and settles on the
 *                exact HOOK pose for "biar aman dari kesetrum, padahal...".
 *
 * The last frame must equal s1 frame 1: living room, all electronics on,
 * panel closed, lamp steady, hand at rest, no flash or spark.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HOUSE, HOOK, PRODUCT, TOGGLE_UP,
  lerp, part, prepShot, setEmissive, setScreen, setToggle, smoothstep, useSet,
} from "./common.js";

const RCBO = {
  // S15 is a static close-up: the RCBO fills the frame and the C16 / 30 mA
  // label reads. The old wide pose left the top half empty.
  az: -0.10, el: 0.30, height: 0.15, fill: 1.0,
  target: [-0.007, 0.20, 0.03], offsetY: 0,
};
const PANEL = {
  // Wide enough to keep the open cover in frame at the S16 cut: the hinge
  // is on the left, so the panel sits right of centre and the 96-degree
  // door is visible beside it before it closes.
  az: 0.11, el: 0.03, height: 1.02, fill: 1.0,
  target: [0.21, 1.40, -0.55], offsetY: 0,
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
      key: 1.30, rim: 1.40, fill: 0.72, env: 0.28, hemi: 0.46,
      shadowSize: 1.9,
    });

    const root = prepShot(ctx, "s7");
    // Start on the product; the house appears at the S16 cut.
    useSet(root, PRODUCT);
    // The hook frame has no cast shadow from the lamp or the sleeve. s1
    // disables these; the guard frame must match it exactly.
    for (const name of [
      "Ammeter_Stand", "Ammeter_Body", "Ammeter_Needle",
      "Ammeter_Gasket",
      "RCBO_Window_Left", "RCBO_Window_Right", "RCBO_Window_Top",
      "RCBO_Window_Bottom",
      // S15 shows the closed product RCBO. The mechanism cutaway parts are
      // for S06; the toroid/solenoid coil otherwise shows below the shell.
      "RCBO_PCB", "RCBO_Chip_0", "RCBO_Chip_1",
      "RCBO_Cap_0", "RCBO_Cap_1", "RCBO_Relay", "RCBO_LED",
      "RCBO_Toroid", "RCBO_Toroid_Coil",
      "RCBO_Line_Conductor", "RCBO_Neutral_Conductor",
      "RCBO_Solenoid_Coil", "RCBO_Solenoid_Plunger",
      "MCB_Body", "MCB_Toggle",
      "GFCI_Body", "GFCI_Toggle", "GFCI_Test", "GFCI_Label",
      "ELCB_Body", "ELCB_Toggle",
      "RCBO_Trip_Flag", "RCBO_Earth_Terminal", "RCBO_Earth_Screw",
      "Hand_Product", "Hand_Product_Cuff",
    ]) part(root, "s7", name).visible = false;
    // The hook frame has no cast shadow from the lamp or the sleeve either:
    // s1 disables these on the same meshes, so the guard must match exactly.
    for (const name of ["Lamp_Globe", "Lamp_Body", "Lamp_Rod",
                        "Ceiling_Rose", "Arm_Sleeve", "Sleeve_Cuff",
                        "Sleeve_Fold"]) {
      part(root, "s7", name).traverse((o) => {
        if (o.isMesh) o.castShadow = false;
      });
    }

    const tamu = part(root, "s7", "Panel_MCB_Tamu_Toggle");
    const kamar = part(root, "s7", "Panel_MCB_Kamar_Toggle");
    const mandi = part(root, "s7", "Panel_MCB_Mandi_Toggle");
    const cover = part(root, "s7", "Panel_Cover");
    // Matches s2/s3: 96 degrees, with the panel 7 cm clear of the partition.
    const COVER_OPEN = -1.676;
    const hand = part(root, "s7", "Hand");
    const bulb = part(root, "s7", "Lamp_Globe");
    const tv = part(root, "s7", "TV_Screen");
    const laptop = part(root, "s7", "Laptop_LED");
    const laptopScreen = part(root, "s7", "Laptop_Screen");
    for (const panel of [tv, laptopScreen]) {
      panel.traverse((o) => {
        if (!o.isMesh) return;
        o.castShadow = false;
        o.receiveShadow = false;
      });
    }
    const phone = part(root, "s7", "Phone_Screen");
    const acLed = part(root, "s7", "AC_LED");
    const riceLed = part(root, "s7", "Rice_Cooker_LED");
    const router = [
      part(root, "s7", "Router_LED_0"),
      part(root, "s7", "Router_LED_1"),
      part(root, "s7", "Router_LED_2"),
    ];
    const sparks = [
      part(root, "s7", "Socket_Spark_0"),
      part(root, "s7", "Socket_Spark_1"),
      part(root, "s7", "Socket_Spark_2"),
    ];
    for (const s of sparks) s.visible = false;

    setToggle(part(root, "s7", "RCBO_Toggle"), TOGGLE_UP);
    cover.rotation.y = COVER_OPEN;
    const baseHand = hand.quaternion.clone();
    const bulbLight = new THREE.PointLight(0xffb060, 0.12, 2.4, 2);
    bulbLight.position.set(1.36, 1.65, -0.50);
    scene.add(bulbLight);
    const tvLight = new THREE.PointLight(0x2b6cff, 0.35, 2.2, 2);
    tvLight.position.set(-0.95, 1.20, -0.42);
    scene.add(tvLight);

    const r = rig(ctx, {
      fov: 26, height: 1.0, fill: 1.0 / RCBO.height,
      az: RCBO.az, el: RCBO.el, target: RCBO.target, offsetY: 0,
    });
    const aim = new THREE.Vector3(...RCBO.target);
    anim.onUpdate((tLocal, p) => {
      // S16 starts at 59.96 s (p = 0.476 of this 9.441 s shot). Hold the
      // RCBO macro for all of S15, then cut to the open panel.
      const swapped = p >= 0.476;
      useSet(root, swapped ? HOUSE : PRODUCT);

      let pose = RCBO;
      if (swapped) {
        // Close the real cover over "Jadi, pasang MCB aja belum cukup"
        // (59.96-61.2 s), hold, then pan left to the living room during
        // "biar aman dari kesetrum, padahal..." (62.35-63.75 s).
        pose = PANEL;
        const sweep = smoothstep(0.73, 0.88, p);
        pose = mixPose(PANEL, HOOK, sweep);
      }
      aim.set(...pose.target);
      r.set(pose.az, pose.el, 1.0 / pose.height, aim, pose.offsetY, 0);

      // House reset state (also the s1 frame-1 state).
      setToggle(tamu, TOGGLE_UP);
      setToggle(kamar, TOGGLE_UP);
      setToggle(mandi, TOGGLE_UP);
      const coverClose = smoothstep(0.476, 0.61, p);
      cover.rotation.y = COVER_OPEN * (1 - coverClose);

      // The living room comes back on just before the camera arrives, so
      // the last frame matches s1 frame 1 exactly.
      const power = smoothstep(0.70, 0.78, p);
      setScreen(tv, 0.8 * power);
      setScreen(laptop, 1.0 * power);
      setScreen(laptopScreen, 1.0 * power);
      setScreen(phone, 1.0 * power);
      setScreen(acLed, 1.8 * power);
      setScreen(riceLed, 1.8 * power);
      for (const led of router) setScreen(led, 1.6 * power);
      tvLight.intensity = 0.35 * power;

      // The bedroom lamp is steady at the seam; no flicker, no shake.
      setEmissive(bulb, 0.8);
      bulbLight.intensity = 0.12;
      hand.quaternion.copy(baseHand);
    });

    return {
      cam: r.cam, bloom: 0.22, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
