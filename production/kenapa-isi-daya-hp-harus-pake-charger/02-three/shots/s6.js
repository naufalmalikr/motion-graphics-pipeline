/**
 * Shot s6 — S10 → S11: the switching stage, then the phone's own regulator.
 *
 * S10 is a macro over the transformer: the AC is chopped into fast pulses
 * (`PWM_Wave`), the transformer hums, and a flat DC line leaves through the
 * USB-C output. S11 travels to the opened phone and lands overhead: the 5 V
 * enters the port, the charge IC drops it again, and the cell starts to fill.
 *
 * Beat offset: S11 starts at 4.86 s of 8.68 s (0.560). The camera move begins
 * just before the sentence and lands on the phone as the line starts.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, CHARGER_OPEN, CLOSED_CHARGER, HIDDEN_SET, PHONE_OPEN,
  PHONE_SHELL_HIDE, TAU, bead, batteryWell, clonePart, fadeObj, hide, lerp,
  liftBattery, part, placeWave, prepShot, pulseTrain, setEmissive, show,
  smoothstep,
} from "./common.js";

const BEAT_S11 = 0.560;
const H = 0.10;

const COIL = {
  az: 0.30, el: 1.02, fill: (H * (1080 / 1920)) / 0.064,
  target: [-0.216, 0.811, 0.150], offY: 0,
};
const PHONE = {
  az: 0.08, el: 0.92, fill: (H * (1080 / 1920)) / 0.115,
  target: [-0.020, 0.812, 0.125], offY: 40,
};

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.9, rim: 2.2, fill: 0.52, env: 0.33, hemi: 0.36,
      shadowSize: 0.40,
    });

    const root = prepShot(ctx, "s6", HIDDEN_SET);
    show(root, CHARGER_OPEN);
    hide(root, [...CLOSED_CHARGER, "Charger_Open_Wall_L",
                "Charger_Open_Wall_R", "Charger_Open_Wall_F",
                "Charger_Open_Wall_B", "Charger_Open_Lid",
                "AC_Cord", "Cord_Gland"]);

    // ---- transformer / output -------------------------------------------
    const transformer = part(root, "s6", "Transformer");
    // The ferrite core must stay charcoal; the warm story is told by the
    // copper windings and the pulses, not by an orange body.
    const ferrite = new THREE.MeshStandardMaterial({
      color: 0x1b1b1f, metalness: 0.05, roughness: 0.72,
    });
    transformer.traverse((o) => {
      if (o.isMesh) o.material = ferrite;
    });
    const switchIC = part(root, "s6", "Switch_IC");
    const usb = part(root, "s6", "USB_Out");
    setEmissive(switchIC, 0xffa02a, 0.3);
    setEmissive(part(root, "s6", "Diode_Bridge"), 0xff7a16, 0.4);
    usb.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (!m) continue;
        m.color.setHex(0x59626e);
        m.metalness = 0.10;
        m.roughness = 0.75;
        if (m.emissive) {
          m.emissive.setHex(0x1a6bff);
          m.emissiveIntensity = 0.05;
        }
      }
    });

    const acIn = clonePart(THREE, root, "s6", "AC_Wave");
    placeWave(acIn, { x: -0.228, y: 0.8085, z: 0.150, rx: -Math.PI / 2,
                      sx: 0.08, sz: 0.9 });
    acIn.scale.y = 0.30;
    setEmissive(acIn, 0xff7a16, 2.0);

    // A five-cycle square wave reads as "chopped" at this size; the authored
    // 12-cycle ribbon turned into a curtain over the whole board.
    const pwm = pulseTrain(THREE, {
      x: -0.212, y: 0.8080, z: 0.155,
      length: 0.020, height: 0.005, cycles: 5,
    });
    pwm.rotation.x = -Math.PI / 2;
    root.add(pwm);

    const dcOut = clonePart(THREE, root, "s6", "DC_Wave");
    placeWave(dcOut, { x: -0.201, y: 0.8085, z: 0.158, rx: -Math.PI / 2,
                       sx: 0.07, sz: 0.10 });
    dcOut.scale.y = 0.02;
    dcOut.scale.z = 2.2;
    setEmissive(dcOut, 0x1a6bff, 2.8);

    // ---- phone side (shown after the move starts) -----------------------
    // The 5 V path runs from the port up the phone's short axis, so the
    // beads have a wire of their own instead of a floating column.
    const portGroup = new THREE.Group();
    portGroup.position.set(-0.020, 0.8225, 0.150);
    portGroup.rotation.y = -Math.PI / 2;
    root.add(portGroup);
    const dcPort = clonePart(THREE, root, "s6", "DC_Wave", portGroup);
    dcPort.rotation.x = -Math.PI / 2;
    dcPort.scale.set(0.50, 0.50, 2.0);
    setEmissive(dcPort, 0x1a6bff, 2.8);

    const dcCell = clonePart(THREE, root, "s6", "DC_Wave");
    placeWave(dcCell, { x: -0.020, y: 0.8225, z: 0.105, sx: 0.38, sz: 0.42 });
    dcCell.scale.y = 0.15;
    setEmissive(dcCell, 0x1a6bff, 2.0);

    // The 5 V path must read at the bottom strip: green board, blue IC.
    const chargeBoard = part(root, "s6", "Charge_Board");
    chargeBoard.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (!m) continue;
        m.color.setHex(0x030705);
        m.metalness = 0.2;
        m.roughness = 0.70;
        if (m.emissive) {
          m.emissive.setHex(0x000000);
          m.emissiveIntensity = 0;
        }
      }
    });
    setEmissive(part(root, "s6", "Charge_IC"), 0x1a6bff, 2.0);
    part(root, "s6", "Battery_Cell").material.color.setHex(0x17365c);
    const batteryFill = part(root, "s6", "Battery_Fill");
    batteryFill.material.emissiveIntensity = 0.60;
    const FILL_Z = batteryFill.scale.z;
    batteryFill.scale.z = FILL_Z * 0.35;

    // ---- beads -----------------------------------------------------------
    const boardBeads = [];
    for (let i = 0; i < 8; i++) {
      const b = bead(THREE, 0xffc83a, 0.0010);
      scene.add(b);
      boardBeads.push(b);
    }
    const phoneBeads = [];
    for (let i = 0; i < 4; i++) {
      const b = bead(THREE, 0xffc83a, 0.0016);
      scene.add(b);
      phoneBeads.push(b);
    }

    // ---- phone cutaway swap ---------------------------------------------
    let phoneOpen = false;
    const openPhone = () => {
      show(root, PHONE_OPEN);
      hide(root, [...PHONE_SHELL_HIDE, "Battery_Top"]);
      liftBattery(root, "s6");
      batteryWell(THREE, root);
      phoneOpen = true;
    };

    const r = rig(ctx, {
      fov: 26, height: H, fill: COIL.fill,
      az: COIL.az, el: COIL.el, target: COIL.target, offsetY: COIL.offY,
    });
    const aim = new THREE.Vector3(...COIL.target);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: coil macro → phone overhead --------------------------
      const toPhone = smoothstep(0.480, 0.550, p);
      const orbit = smoothstep(0.10, 0.55, p);

      const az = lerp(COIL.az + 0.06 * orbit, PHONE.az, toPhone);
      const el = lerp(COIL.el, PHONE.el, toPhone);
      const fill = lerp(COIL.fill, PHONE.fill, toPhone);
      aim.set(
        lerp(COIL.target[0], PHONE.target[0], toPhone),
        lerp(COIL.target[1], PHONE.target[1], toPhone),
        lerp(COIL.target[2], PHONE.target[2], toPhone),
      );
      r.set(az, el, fill, aim, 40, 0);

      if (!phoneOpen && p >= 0.490) openPhone();

      // ---- weights ------------------------------------------------------
      const coilW = 1 - smoothstep(0.48, 0.55, p);
      const phoneW = smoothstep(0.490, 0.530, p);

      fadeObj(acIn, coilW);
      fadeObj(pwm, coilW);
      fadeObj(dcOut, coilW);
      fadeObj(dcPort, phoneW);
      fadeObj(dcCell, phoneW);

      // ---- S10: AC → chopped → flat 5 V ---------------------------------
      for (let i = 0; i < boardBeads.length; i++) {
        const u = (i / boardBeads.length + tLocal * 0.6) % 1;
        boardBeads[i].position.set(
          -0.236 + 0.042 * u, 0.8095 + 0.001 * Math.sin(TAU * 9 * u), 0.158);
        boardBeads[i].userData.mat.emissiveIntensity = 1.3 * coilW;
        boardBeads[i].visible = coilW > 0.02;
      }

      // The transformer hums: a tiny wobble, a whole number of cycles.
      transformer.rotation.z = coilW * 0.010 * Math.sin(TAU * 6 * p);
      const hum = 0.5 + 0.5 * Math.sin(TAU * 6 * p);
      transformer.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) m.emissiveIntensity = coilW * (0.01 + 0.03 * hum);
      });
      switchIC.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) m.emissiveIntensity = coilW * (0.2 + 0.8 * hum);
      });
      usb.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) m.emissiveIntensity = coilW * 1.2;
      });

      // ---- S11: port → charge IC → cell ---------------------------------
      for (let i = 0; i < phoneBeads.length; i++) {
        const u = (i / phoneBeads.length + tLocal * 0.35) % 1;
        phoneBeads[i].position.set(
          -0.020, 0.8235 + 0.0015 * Math.sin(TAU * 5 * u),
          0.195 - 0.090 * u);
        phoneBeads[i].userData.mat.emissiveIntensity = 1.8 * phoneW;
        phoneBeads[i].visible = phoneW > 0.02;
      }
      batteryFill.scale.z = FILL_Z * (0.35 + 0.05 * smoothstep(0.57, 0.95, p));
    });

    return {
      cam: r.cam, bloom: 0.40, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
