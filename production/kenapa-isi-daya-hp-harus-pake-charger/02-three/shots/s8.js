/**
 * Shot s8 — S14 → S15: the power bank, then back to the hook.
 *
 * S14 opens the power bank: two cells, a blue DC wave and gold beads running to
 * the phone. The camera starts on the open bank and pulls back far enough to
 * hold the phone and the bank in one frame. S15 drops the bank (closed again,
 * cable gone) and pushes all the way back to s1's HOOK pose, where the red
 * empty battery is waiting. The last frame must equal frame 1:
 *
 *   - the camera lands on HOOK (imported from s1) at p≈0.92 and holds;
 *   - stage values and the lamp light are s1's exact values;
 *   - the icon/screen pulse uses s1's two-whole-cycle formula, so p=1 is the
 *     same phase and slope as p=0;
 *   - every diagram/cutaway part is hidden again before the hold.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, CLOSED_PB, HIDDEN_SET, PB_OPEN, TAU, bead, clonePart,
  fadeObj, hide, lerp, part, placeWave, powerBankWell, prepShot, setEmissive,
  show, smoothstep, tintPhoneScreen,
} from "./common.js";
import { HOOK } from "./s1.js";

const BEAT_S15 = 0.542;
const SWITCH_BACK = 0.86;

// One rig height for the whole shot: HOOK's. The power-bank poses are fills of
// the same 24 cm height, so the final frame's camera distance is identical.
const H = HOOK.height;

const PB_CLOSE = {
  az: -0.55, el: 0.85, fill: (H * (1080 / 1920)) / 0.145,
  target: [0.205, 0.807, 0.160], offY: 10,
};
const PB_WIDE = {
  az: 0.18, el: 0.60, fill: (H * (1080 / 1920)) / 0.380,
  target: [0.115, 0.818, 0.120], offY: 40,
};

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    // Exact s1 values: the loop seam is a pixel comparison at the end.
    ctx.stage.apply(scene, {
      key: 1.5, rim: 2.0, fill: 0.50, env: 0.28, hemi: 0.32,
      shadowSize: 0.95,
    });

    const root = prepShot(ctx, "s8", HIDDEN_SET);
    tintPhoneScreen(root, "s8", 0x8a0d08, 0.5);
    const icon = part(root, "s8", "LowBatt_Icon");
    const screen = part(root, "s8", "HP_Screen");

    const lamp = new THREE.PointLight(0xffb060, 0.85, 1.6, 2);
    lamp.position.set(0.42, 1.10, -0.06);
    scene.add(lamp);

    // ---- power-bank cutaway ---------------------------------------------
    hide(root, CLOSED_PB);
    show(root, PB_OPEN);
    hide(root, ["PB_Open_Wall_L", "PB_Open_Wall_R", "PB_Open_Wall_F",
                "PB_Open_Wall_B", "PB_Open_Lid"]);
    const pbWell = powerBankWell(THREE, root);
    setEmissive(part(root, "s8", "PB_Port"), 0x1a6bff, 0.6);
    // The silver pouch tops mirror the key at the steeper macro angle and
    // clip to white. Matte them for this shot only; the bank is closed at the
    // loop, so the hook frame is untouched.
    for (const n of ["PB_Cell_0", "PB_Cell_1", "PB_Cell_Top_0",
                     "PB_Cell_Top_1"]) {
      part(root, "s8", n).traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (!m || !m.color) continue;
          m.color.setHex(0x9aa0a8);
          m.metalness = 0.45;
          m.roughness = 0.55;
          m.envMapIntensity = 0.35;
        }
      });
    }

    show(root, ["PB_Cable", "PB_Cable_Plug"]);

    // The bank macro is a solo: the phone is behind the camera and only its
    // stray glow leaks into the left edge. Hide it until the pull-back.
    const phoneMeshes = [];
    root.traverse((o) => {
      if (o.isMesh && (/^HP_/.test(o.name) || o.name === "LowBatt_Icon")) {
        phoneMeshes.push(o);
      }
    });
    for (const o of phoneMeshes) o.visible = false;
    let phoneShown = false;

    // The lamp is out of frame at the bank macro but its base crops the top
    // edge. Hide the fixture; the warm point light stays.
    const lampParts = [];
    for (const n of ["Lamp_Body", "Lamp_Bulb", "Lamp_Glow", "Lamp_Switch"]) {
      const o = root.getObjectByName(n);
      if (o) lampParts.push(o);
    }
    for (const o of lampParts) o.visible = false;
    let lampShown = false;
    const dc = clonePart(THREE, root, "s8", "DC_Wave");
    placeWave(dc, { x: 0.060, y: 0.866, z: 0.190,
                    sx: 0.80, sz: 1.4 });
    setEmissive(dc, 0x1a6bff, 2.1);

    // Four blue LEDs on the open PCB, brighter while the bank is in use.
    const leds = [];
    for (let i = 0; i < 4; i++) {
      const o = part(root, "s8", `PB_LED_Open_${i}`);
      setEmissive(o, 0x1a6bff, 2.0);
      leds.push(o);
    }

    const beads = [];
    for (let i = 0; i < 8; i++) {
      const b = bead(THREE, 0xffc83a, 0.0022);
      scene.add(b);
      beads.push(b);
    }

    let restored = false;
    const closeBank = () => {
      hide(root, PB_OPEN);
      show(root, CLOSED_PB);
      hide(root, ["PB_Cable", "PB_Cable_Plug"]);
      pbWell.visible = false;
      restored = true;
    };

    const r = rig(ctx, {
      fov: 26, height: H, fill: PB_CLOSE.fill,
      az: PB_CLOSE.az, el: PB_CLOSE.el, target: PB_CLOSE.target,
      offsetY: PB_CLOSE.offY,
    });
    const aim = new THREE.Vector3(...PB_CLOSE.target);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: bank close → bank+phone wide → HOOK ------------------
      const toWide = smoothstep(0.12, 0.34, p);
      const toHook = smoothstep(BEAT_S15, 0.92, p);
      const orbit = smoothstep(0.04, 0.30, p);

      const az = lerp(
        lerp(PB_CLOSE.az + 0.05 * orbit, PB_WIDE.az, toWide),
        HOOK.az, toHook,
      );
      const el = lerp(lerp(PB_CLOSE.el, PB_WIDE.el, toWide), HOOK.el, toHook);
      const fill = lerp(lerp(PB_CLOSE.fill, PB_WIDE.fill, toWide), HOOK.fill, toHook);
      aim.set(
        lerp(lerp(PB_CLOSE.target[0], PB_WIDE.target[0], toWide), HOOK.target[0], toHook),
        lerp(lerp(PB_CLOSE.target[1], PB_WIDE.target[1], toWide), HOOK.target[1], toHook),
        lerp(lerp(PB_CLOSE.target[2], PB_WIDE.target[2], toWide), HOOK.target[2], toHook),
      );
      const offY = lerp(
        lerp(PB_CLOSE.offY, PB_WIDE.offY, toWide), HOOK.offsetY, toHook);
      r.set(az, el, fill, aim, offY, 0);

      if (!restored && p >= SWITCH_BACK) closeBank();
      if (!phoneShown && p >= 0.28) {
        for (const o of phoneMeshes) o.visible = true;
        phoneShown = true;
      }
      if (!lampShown && p >= 0.20) {
        for (const o of lampParts) o.visible = true;
        lampShown = true;
      }
      // The lamp pool is for the hook close-up; at the power-bank macro it
      // blows the cells. Ramp it back to s1's exact 0.85 before the loop.
      lamp.intensity = lerp(0.10, 0.85, smoothstep(0.60, 0.90, p));

      // ---- bank-side effects fade before the hook ----------------------
      const bankW = 1 - smoothstep(0.80, 0.88, p);
      fadeObj(dc, bankW * smoothstep(0.16, 0.30, p));
      for (const o of leds) {
        const pulse = 0.5 + 0.5 * Math.sin(TAU * 4 * p);
        o.traverse((m) => {
          if (!m.isMesh) return;
          const mats = Array.isArray(m.material) ? m.material : [m.material];
          for (const mat of mats) if (mat && mat.emissive) {
            mat.emissiveIntensity = bankW * (1.2 + 1.0 * pulse);
          }
        });
      }

      for (let i = 0; i < beads.length; i++) {
        const u = (i / beads.length + tLocal * 0.30) % 1;
        beads[i].position.set(
          0.132 - 0.152 * u,
          0.868 + 0.002 * Math.sin(TAU * 4 * u),
          0.170 + 0.030 * u + 0.012 * Math.sin(Math.PI * u),
        );
        const beadW = bankW * smoothstep(0.16, 0.30, p);
        beads[i].userData.mat.emissiveIntensity = 2.1 * beadW;
        beads[i].visible = beadW > 0.02;
      }

      // ---- hook state: same formulas as s1 at p=0 ----------------------
      const pulse = 0.5 + 0.5 * Math.sin(2 * Math.PI * 2 * p - Math.PI / 2);
      icon.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (!m.emissive) continue;
          m.emissiveIntensity = 1.4 + 1.8 * pulse;
        }
      });
      screen.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) {
          if (m && String(m.name).toLowerCase().includes("display showing")) {
            m.emissiveIntensity = 0.35 + 0.18 * pulse;
          }
        }
      });
    });

    return {
      cam: r.cam, bloom: 0.4, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
