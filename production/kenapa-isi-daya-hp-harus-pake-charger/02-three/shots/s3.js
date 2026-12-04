/**
 * Shot s3 — S04–S05: AC at the wall, then lamp vs battery.
 *
 * S04: frontal close-up of the wall socket, an orange sine wave leaving it;
 * the beads reverse direction twice per cycle. S05: the camera pulls back to
 * a two-shot — the lamp with its AC wave on the right, the opened phone
 * battery with its flat DC wave on the left. Same blue/orange language as the
 * rest of the film.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HIDDEN_SET, PHONE_OPEN, PHONE_SHELL_HIDE, TAU, bead,
  batteryWell, clonePart, hide, lerp, liftBattery, part, placeWave,
  prepShot, setEmissive,
  show, smoothstep,
} from "./common.js";

const BEAT_S05 = 0.46;

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.3, rim: 1.8, fill: 0.65, env: 0.38, hemi: 0.42,
      shadowSize: 0.8,
    });

    const root = prepShot(ctx, "s3", HIDDEN_SET);
    show(root, PHONE_OPEN);
    hide(root, [...PHONE_SHELL_HIDE, "Battery_Top"]);
    liftBattery(root, "s3");
    batteryWell(THREE, root);

    // --- socket AC wave -------------------------------------------------
    // The authored wave is already a vertical ribbon (length X, amplitude Y),
    // which is what a frontal socket close-up and the low two-shot need.
    const acSocket = clonePart(THREE, root, "s3", "AC_Wave");
    placeWave(acSocket, { x: -0.280, y: 1.290, z: -0.335,
                          sx: 0.32, sz: 1.0 });
    setEmissive(acSocket, 0xff7a16, 2.0);

    // --- comparison waves ------------------------------------------------
    const acLamp = clonePart(THREE, root, "s3", "AC_Wave");
    placeWave(acLamp, { x: 0.420, y: 1.180, z: -0.040,
                        sx: 0.40, sz: 0.8 });
    acLamp.scale.y = 0.70;   // crests clear the shade top at 1.164
    setEmissive(acLamp, 0xff7a16, 2.0);

    const dcPhone = clonePart(THREE, root, "s3", "DC_Wave");
    placeWave(dcPhone, { x: -0.020, y: 0.8225, z: 0.120,
                         sx: 0.48, sz: 1.6 });
    dcPhone.scale.y = 0.40;  // flat DC, not a second sine
    setEmissive(dcPhone, 0x1a6bff, 2.0);

    // --- beads ------------------------------------------------------------
    const acSocketBeads = [];
    const acLampBeads = [];
    const dcBeads = [];
    for (let i = 0; i < 6; i++) {
      const b = bead(THREE, 0xffb43a, 0.0026);
      scene.add(b);
      acSocketBeads.push(b);
    }
    for (let i = 0; i < 6; i++) {
      const b = bead(THREE, 0xffb43a, 0.0024);
      scene.add(b);
      acLampBeads.push(b);
    }
    for (let i = 0; i < 7; i++) {
      const b = bead(THREE, 0xffc83a, 0.0026);
      scene.add(b);
      dcBeads.push(b);
    }

    part(root, "s3", "Battery_Cell").material.color.setHex(0x17365c);
    const fill = part(root, "s3", "Battery_Fill");
    fill.material.emissiveIntensity = 0.60;
    const FILL_Z = fill.scale.z;
    fill.scale.z = FILL_Z * 0.30;

    // The imported bulb glass ships with emissiveIntensity 82; that clips the
    // whole shade. Two is a lit bulb, not a flare.
    const bulbGlass = part(root, "s3", "Lamp_Bulb");
    bulbGlass.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) if (m && m.emissive) m.emissiveIntensity = 0.6;
    });
    const bulb = part(root, "s3", "Lamp_Glow");
    bulb.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) if (m && m.emissive) m.emissiveIntensity = 0.10;
    });

    // The lamp is on. The socket close-up is too tight to see it; the
    // two-shot needs its warm pool.
    const lamp = new THREE.PointLight(0xffb060, 0.05, 1.4, 2);
    lamp.position.set(0.42, 1.10, -0.06);
    scene.add(lamp);

    // Three close-ups, two hard cuts. The two-shot at 0.62 m made the phone a
    // 45-pixel slab at QA size; each subject now gets its own frame and the
    // cuts land on the narration: "Lampu" (14.0 s) and "baterai" (16.5 s).
    const SOCKET = {
      az: 0.04, el: 0.04, fill: 0.78,
      target: [-0.280, 1.240, -0.345], offY: 20,
    };
    const LAMP = {
      az: 0.12, el: 0.12, fill: (0.16 * (1080 / 1920)) / 0.245,
      target: [0.420, 1.014, -0.060], offY: 40,
    };
    const PHONE = {
      az: 0.10, el: 0.62, fill: (0.16 * (1080 / 1920)) / 0.11,
      target: [-0.020, 0.810, 0.115], offY: 40,
    };
    const CUT_LAMP = 0.461;   // S05 "Lampu" 14.0 s of 7.68 s
    const CUT_PHONE = 0.773;  // "baterai" 16.4 s of 7.68 s

    const r = rig(ctx, {
      fov: 26, height: 0.16, fill: SOCKET.fill,
      az: SOCKET.az, el: SOCKET.el, target: SOCKET.target,
      offsetY: SOCKET.offY,
    });
    const aim = new THREE.Vector3(...SOCKET.target);

    anim.onUpdate((tLocal, p) => {
      const pose = p < CUT_LAMP ? SOCKET : (p < CUT_PHONE ? LAMP : PHONE);
      r.set(pose.az, pose.el, pose.fill,
        aim.set(...pose.target), pose.offY, 0);

      const socketVis = p < CUT_LAMP;
      const lampVis = p >= CUT_LAMP && p < CUT_PHONE;
      const phoneVis = p >= CUT_PHONE;

      acSocket.visible = socketVis;
      for (let i = 0; i < acSocketBeads.length; i++) {
        const t = 0.5 + 0.5 * Math.sin(TAU * 1.2 * tLocal + i * 0.55);
        acSocketBeads[i].position.set(
          -0.280 + (t - 0.5) * 0.0586,
          1.290 + 0.028 * Math.sin(2 * Math.PI * 2 * t),
          -0.335,
        );
        acSocketBeads[i].visible = socketVis;
        acSocketBeads[i].userData.mat.emissiveIntensity = 1.6;
      }

      acLamp.visible = lampVis;
      for (let i = 0; i < acLampBeads.length; i++) {
        const t = 0.5 + 0.5 * Math.sin(TAU * 1.3 * tLocal + i * 0.6);
        acLampBeads[i].position.set(
          0.420 + (t - 0.5) * 0.0732,
          1.180 + 0.0140 * Math.sin(2 * Math.PI * 2 * t),
          -0.040,
        );
        acLampBeads[i].visible = lampVis;
        acLampBeads[i].userData.mat.emissiveIntensity = 1.7;
      }

      dcPhone.visible = phoneVis;
      for (let i = 0; i < dcBeads.length; i++) {
        const u = (i / dcBeads.length + tLocal * 0.28) % 1;
        dcBeads[i].position.set(
          -0.057 + 0.074 * u,
          0.8235 + 0.0030 * Math.sin(2 * Math.PI * u),
          0.120,
        );
        dcBeads[i].visible = phoneVis;
        dcBeads[i].userData.mat.emissiveIntensity = 1.7;
      }

      fill.scale.z = FILL_Z * 0.34;
    });

    return {
      cam: r.cam, bloom: 0.3, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
