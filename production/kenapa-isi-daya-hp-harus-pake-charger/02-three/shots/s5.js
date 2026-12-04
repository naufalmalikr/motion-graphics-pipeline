/**
 * Shot s5 — S07 → S09: the charger as translator, then two of its stages.
 *
 * One continuous dolly, no hard cuts: the desk two-shot (charger between the
 * wall lead and the phone) pushes into the opened charger, then slides to the
 * capacitor. The charger shell is swapped for the cutaway while the camera is
 * already moving, so the swap reads as the camera entering the device.
 *
 * Beat offsets from timeline.json: S08 starts at 2.88 s, S09 at 7.46 s of the
 * 10.88 s shot (0.2647 / 0.6857). The narration is contiguous across S08–S09.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, CHARGER_OPEN, CLOSED_CHARGER, HIDDEN_SET, TAU, bead,
  clonePart, fadeObj, flatLine, hide, lerp, part, placeWave, prepShot,
  setEmissive, show, sineLine, smoothstep,
} from "./common.js";

const BEAT_S08 = 0.2647;
const BEAT_S09 = 0.6857;

// One rig height for the whole shot (10 cm): the desk pose is expressed as a
// small fill of it, and the macro poses as fills > 1. A fixed height keeps the
// perspective distance consistent through the dolly.
const H = 0.10;

const DESK = {
  az: 0.26, el: 0.34, fill: (H * (1080 / 1920)) / 0.300,
  target: [-0.120, 0.860, 0.130], offY: 40,
};
const OPEN = {
  az: 0.28, el: 1.00, fill: (H * (1080 / 1920)) / 0.062,
  target: [-0.219, 0.813, 0.151], offY: 20,
};
const CAP = {
  az: 0.45, el: 0.85, fill: (H * (1080 / 1920)) / 0.046,
  target: [-0.219, 0.815, 0.1550], offY: 0,
};

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 2.0, rim: 2.2, fill: 0.50, env: 0.32, hemi: 0.36,
      shadowSize: 0.50,
    });

    const root = prepShot(ctx, "s5", HIDDEN_SET);
    // The desk beat needs the real cable; the cutaway needs the opened charger.
    show(root, ["Active_Cable", "Cable_Plug_Charger", "Cable_Plug_Phone"]);

    // Frame the cutaway before it is shown; the placement is world-absolute.
    const lid = part(root, "s5", "Charger_Open_Lid");
    lid.position.y += 0.030;

    // ---- S07: translator on the desk ------------------------------------
    const acDesk = clonePart(THREE, root, "s5", "AC_Wave");
    placeWave(acDesk, { x: -0.232, y: 0.856, z: 0.150,
                        sx: 0.24, sz: 1.0 });
    setEmissive(acDesk, 0xff7a16, 2.0);

    const dcDesk = clonePart(THREE, root, "s5", "DC_Wave");
    placeWave(dcDesk, { x: -0.125, y: 0.856, z: 0.175,
                        sx: 0.76, sz: 1.4 });
    setEmissive(dcDesk, 0x1a6bff, 2.0);

    // ---- S08: inside, diode bridge --------------------------------------
    const acIn = clonePart(THREE, root, "s5", "AC_Wave");
    placeWave(acIn, { x: -0.231, y: 0.8085, z: 0.150, rx: -Math.PI / 2,
                      sx: 0.09, sz: 0.7 });
    acIn.scale.y = 0.30;
    setEmissive(acIn, 0xff7a16, 3.0);

    const dcOut = clonePart(THREE, root, "s5", "DC_Wave");
    placeWave(dcOut, { x: -0.208, y: 0.8085, z: 0.158, rx: -Math.PI / 2,
                       sx: 0.12, sz: 0.4 });
    dcOut.scale.y = 0.02;
    dcOut.scale.z = 2.2;
    setEmissive(dcOut, 0x1a6bff, 2.6);

    const diode = part(root, "s5", "Diode_Bridge");
    setEmissive(diode, 0xff7a16, 0.4);
    const usbOut = part(root, "s5", "USB_Out");
    usbOut.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (!m) continue;
        m.color.setHex(0x7c8794);
        m.metalness = 0.35;
        m.roughness = 0.45;
        if (m.emissive) {
          m.emissive.setHex(0x1a6bff);
          m.emissiveIntensity = 0.12;
        }
      }
    });

    // ---- S09: capacitor, rippled in / flat out --------------------------
    // A clean tube avoids the ribbon folding over itself at macro scale.
    const capIn = sineLine(THREE, {
      length: 0.030, amplitude: 0.0035, cycles: 2.5,
      radius: 0.0006, color: 0x1a6bff, intensity: 2.8,
    });
    capIn.position.set(-0.229, 0.8095, 0.155);
    root.add(capIn);

    const capOut = flatLine(THREE, {
      length: 0.024, thickness: 0.0018,
      color: 0x1a6bff, intensity: 2.8,
    });
    capOut.position.set(-0.207, 0.8095, 0.158);
    root.add(capOut);

    const capacitor = part(root, "s5", "Capacitor");
    setEmissive(capacitor, 0x1a6bff, 0.5);

    // ---- beads -----------------------------------------------------------
    const deskBeads = [];
    for (let i = 0; i < 6; i++) {
      const b = bead(THREE, 0xffc83a, 0.0022);
      scene.add(b);
      deskBeads.push(b);
    }
    const boardBeads = [];
    for (let i = 0; i < 7; i++) {
      const b = bead(THREE, 0xffc83a, 0.0010);
      scene.add(b);
      boardBeads.push(b);
    }

    // ---- visibility state ------------------------------------------------
    let opened = false;
    const openCutaway = () => {
      hide(root, CLOSED_CHARGER);
      show(root, CHARGER_OPEN);
      // The shell is removed for the diagram: a tray of walls hides the board
      // from a high camera and reads as packaging, not as a charger.
      hide(root, ["Charger_Open_Wall_L", "Charger_Open_Wall_R",
                  "Charger_Open_Wall_F", "Charger_Open_Wall_B",
                  "Charger_Open_Lid", "AC_Cord", "Cord_Gland",
                  "Active_Cable", "Cable_Plug_Charger", "Cable_Plug_Phone"]);
      opened = true;
    };

    const r = rig(ctx, {
      fov: 26, height: H, fill: DESK.fill,
      az: DESK.az, el: DESK.el, target: DESK.target, offsetY: DESK.offY,
    });
    const aim = new THREE.Vector3(...DESK.target);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: desk → cutaway → capacitor ---------------------------
      const toOpen = smoothstep(0.135, 0.255, p);
      const toCap = smoothstep(0.620, 0.700, p);
      const capDrift = smoothstep(0.72, 0.86, p);

      const az = lerp(lerp(DESK.az, OPEN.az, toOpen), CAP.az, toCap);
      const el = lerp(lerp(DESK.el, OPEN.el, toOpen), CAP.el, toCap);
      const fill = lerp(
        lerp(DESK.fill, OPEN.fill, toOpen),
        lerp(CAP.fill, CAP.fill * 1.06, capDrift), toCap,
      );
      aim.set(
        lerp(lerp(DESK.target[0], OPEN.target[0], toOpen), CAP.target[0], toCap),
        lerp(lerp(DESK.target[1], OPEN.target[1], toOpen), CAP.target[1], toCap),
        lerp(lerp(DESK.target[2], OPEN.target[2], toOpen), CAP.target[2], toCap),
      );
      r.set(az, el, fill, aim, DESK.offY, 0);

      // The shell swaps during the dolly, not on a held frame.
      if (!opened && p >= 0.165) openCutaway();

      // ---- wave / bead weights ------------------------------------------
      const deskW = 1 - smoothstep(0.13, 0.22, p);
      const openW = smoothstep(BEAT_S08 - 0.005, BEAT_S08 + 0.045, p)
        * (1 - smoothstep(0.63, 0.70, p));
      const capW = smoothstep(BEAT_S09 - 0.01, BEAT_S09 + 0.02, p);

      fadeObj(acDesk, deskW);
      fadeObj(dcDesk, deskW);
      fadeObj(acIn, openW);
      fadeObj(dcOut, openW);
      fadeObj(capIn, capW);
      fadeObj(capOut, capW);

      // ---- S07 beads: through the charger, one direction -----------------
      for (let i = 0; i < deskBeads.length; i++) {
        const u = (i / deskBeads.length + tLocal * 0.24) % 1;
        const x = -0.195 + 0.140 * u;
        deskBeads[i].position.set(
          x, 0.856 + 0.006 * Math.sin(TAU * 2 * u), 0.165);
        deskBeads[i].userData.mat.emissiveIntensity = 2.0 * deskW;
        deskBeads[i].visible = deskW > 0.02;
      }

      // ---- S08 beads: AC terminal → diode → USB out ----------------------
      for (let i = 0; i < boardBeads.length; i++) {
        const u = (i / boardBeads.length + tLocal * 0.55) % 1;
        boardBeads[i].position.set(
          -0.238 + 0.042 * u, 0.8095, 0.158);
        boardBeads[i].userData.mat.emissiveIntensity = 1.3 * openW;
        boardBeads[i].visible = openW > 0.02;
      }


      // ---- component pulses (whole cycles over the shot) -----------------
      const pulse = 0.5 + 0.5 * Math.sin(TAU * 3 * p);
      const dp = openW * (0.5 + 0.9 * pulse);
      diode.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) m.emissiveIntensity = dp;
      });
      capacitor.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) m.emissiveIntensity = 0.35 + 0.9 * capW * pulse;
      });
    });

    return {
      cam: r.cam, bloom: 0.40, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
