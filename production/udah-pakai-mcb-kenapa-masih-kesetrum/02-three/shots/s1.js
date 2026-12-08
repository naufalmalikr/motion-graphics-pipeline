/**
 * Shot s1 — hook: one continuous direction, living room -> bedroom -> panel.
 *
 * S01 0.00–3.40  living room, all electronics on; at "sekaligus" the load
 *                trips the TAMU breaker and the room goes dark
 * S02 3.68–6.60  the camera arrives in the bedroom; the hand touches the
 *                pendant cap. Only the hand flashes yellow; the SFX replaces the old
 *                close-up of the lamp and the old back-and-forth camera.
 * S03 6.94       the camera is already pushing into the closed panel, so the
 *                cut to s2 opens the door without another move.
 *
 * The old version made seven camera moves in eight seconds (bedroom ->
 * living -> panel -> lamp -> bedroom -> panel -> MCB). This version makes
 * three: a slow pan right, a hold, and one push-in.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HOUSE, HOOK, TAU, TOGGLE_DOWN, TOGGLE_UP,
  addGlow, lerp, part, prepShot, setEmissive,
  setEmissiveColor, setScreen, setToggle, smoothstep, useSet, zapPulse,
} from "./common.js";

const BEDROOM = {
  // Keep the closed panel on the left and the hand on the cap on the right;
  // 2.75 m of frame height leaves a margin around the fingers. The old 2.55
  // framing cut the hand at the right edge.
  az: 0.04, el: 0.12, height: 2.75, fill: 1.0,
  target: [0.85, 1.40, -0.55], offsetY: 0,
};
const PANEL = {
  az: 0.15, el: 0.03, height: 0.95, fill: 1.0,
  target: [0.27, 1.38, -0.72], offsetY: 0,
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
    offsetY: lerp(a.offsetY, b.offsetY, t),
  };
}

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;
    ctx.stage.apply(scene, {
      key: 1.30, rim: 1.40, fill: 0.72, env: 0.28, hemi: 0.46,
      shadowSize: 1.9,
    });

    const root = prepShot(ctx, "s1");
    useSet(root, HOUSE);
    for (const name of ["Lamp_Globe", "Lamp_Body", "Lamp_Rod",
                        "Ceiling_Rose", "Arm_Sleeve", "Sleeve_Cuff", "Sleeve_Fold"]) {
      part(root, "s1", name).traverse((o) => {
        if (o.isMesh) o.castShadow = false;
      });
    }

    const cover = part(root, "s1", "Panel_Cover");
    cover.rotation.y = 0.0;
    const tamu = part(root, "s1", "Panel_MCB_Tamu_Toggle");
    const kamar = part(root, "s1", "Panel_MCB_Kamar_Toggle");
    const mandi = part(root, "s1", "Panel_MCB_Mandi_Toggle");
    const hand = part(root, "s1", "Hand");
    const bulb = part(root, "s1", "Lamp_Globe");
    const tv = part(root, "s1", "TV_Screen");
    const laptop = part(root, "s1", "Laptop_LED");
    const laptopScreen = part(root, "s1", "Laptop_Screen");
    // Emissive panels are their own light: they must not receive the frame
    // or soundbar shadows, which read as dark blobs on the blue.
    for (const panel of [tv, laptopScreen]) {
      panel.traverse((o) => {
        if (!o.isMesh) return;
        o.castShadow = false;
        o.receiveShadow = false;
      });
    }
    const phone = part(root, "s1", "Phone_Screen");
    const acLed = part(root, "s1", "AC_LED");
    const riceLed = part(root, "s1", "Rice_Cooker_LED");
    const router = [
      part(root, "s1", "Router_LED_0"),
      part(root, "s1", "Router_LED_1"),
      part(root, "s1", "Router_LED_2"),
    ];
    const spark = [
      part(root, "s1", "Socket_Spark_0"),
      part(root, "s1", "Socket_Spark_1"),
      part(root, "s1", "Socket_Spark_2"),
    ];

    setToggle(tamu, TOGGLE_UP);
    setToggle(kamar, TOGGLE_UP);
    setToggle(mandi, TOGGLE_UP);
    for (const s of spark) s.visible = false;

    // Practicals: the bedroom bulb, the cool TV pool, and the shock light.
    const bulbLight = new THREE.PointLight(0xffb060, 0.14, 2.4, 2);
    bulbLight.position.set(1.36, 1.65, -0.50);
    scene.add(bulbLight);
    const tvLight = new THREE.PointLight(0x2b6cff, 0.35, 2.2, 2);
    tvLight.position.set(-0.95, 1.20, -0.42);
    scene.add(tvLight);

    const zapGlow = addGlow(scene, 0xffd21a, 0.22,
                            [1.36, 1.72, -0.50], 0.0);
    const baseHand = hand.quaternion.clone();
    const shakeAxis = new THREE.Vector3(0, 1, 0);

    const r = rig(ctx, {
      fov: 26, height: 1.0, fill: 1.0 / HOOK.height,
      az: HOOK.az, el: HOOK.el, target: HOOK.target, offsetY: HOOK.offsetY,
    });
    const aim = new THREE.Vector3(...HOOK.target);

    anim.onUpdate((tLocal, p) => {
      // One direction: living room -> bedroom -> closed panel. The pan starts
      // as the last word of S01 ("sekaligus") lands, and the push-in arrives
      // exactly on the S03 cut.
      const toBedroom = smoothstep(0.44, 0.64, p);
      const toPanel = smoothstep(0.86, 0.99, p);
      let pose = mixPose(HOOK, BEDROOM, toBedroom);
      pose = mixPose(pose, PANEL, toPanel);
      aim.set(...pose.target);
      r.set(pose.az, pose.el, 1.0 / pose.height, aim, pose.offsetY, 0);

      // S01: the living-room load. All devices are on in the first frame;
      // the overload trips TAMU at "sekaligus" and the screen/AC/rice-cooker
      // lights die together. A short white-blue surge sells the trip.
      const trip = smoothstep(0.40, 0.44, p);
      const surge = smoothstep(0.36, 0.40, p) * (1 - trip);
      const live = 1 - trip;
      setScreen(tv, 0.8 * live + 3.0 * surge);
      setScreen(laptop, 1.0 * live);
      setScreen(laptopScreen, 1.0 * live);
      setScreen(phone, 1.0 * live);
      setScreen(acLed, 1.8 * live);
      setScreen(riceLed, 1.8 * live);
      for (const led of router) setScreen(led, 1.6 * live);
      tvLight.intensity = 0.35 * live;
      setToggle(tamu, lerp(TOGGLE_UP, TOGGLE_DOWN, trip));

      // S02: only the hand flashes. The lamp and the room keep their normal
      // exposure; no full-screen tint (photosensitivity safety).
      const zap = zapPulse(p, 0.71, 0.78);
      setEmissiveColor(hand, 0xffc400, 5.0 * zap);
      zapGlow.material.opacity = 0.9 * zap;
      setEmissive(bulb, 0.8);
      bulbLight.intensity = 0.12;

      const shake = smoothstep(0.70, 0.74, p)
        * (1 - smoothstep(0.94, 0.98, p))
        * Math.sin(TAU * 13 * p) * 0.055;
      hand.quaternion.copy(baseHand).multiply(
        new THREE.Quaternion().setFromAxisAngle(shakeAxis, shake),
      );
    });

    return {
      cam: r.cam, bloom: 0.22, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
