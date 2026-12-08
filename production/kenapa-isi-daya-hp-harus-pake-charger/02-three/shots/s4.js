/**
 * Shot s4 — S06: what a direct AC connection would do to the cell.
 *
 * The phone is opened to the frame: battery cell, charge board, USB-C port.
 * The red "direct" cable runs from the wall socket (off frame) into the port,
 * an orange AC wave rides over it, and five heat squiggles rise off the cell
 * while the cell itself pulses red. The camera pushes in slowly; nothing else
 * moves, so the beat reads as one idea: AC has no business at the cell.
 *
 * `Direct_Cable` is authored as a separate part from the real charger cable so
 * this hypothetical can be shown without ever leaving it in another shot.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HIDDEN_SET, PHONE_OPEN, PHONE_SHELL_HIDE, TAU, bead,
  batteryWell, clonePart, fadeObj, hide, lerp, liftBattery, part, placeWave,
  prepShot, setEmissive, show, smoothstep,
} from "./common.js";

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 1.5, rim: 2.0, fill: 0.45, env: 0.30, hemi: 0.34,
      shadowSize: 0.40,
    });

    const root = prepShot(ctx, "s4", HIDDEN_SET);
    show(root, [...PHONE_OPEN, "Direct_Cable", "Direct_Plug"]);
    hide(root, [...PHONE_SHELL_HIDE, "Battery_Top", "Battery_Fill"]);
    liftBattery(root, "s4");
    batteryWell(THREE, root);

    // The cell is the subject: give it the only red light in the shot.
    const cell = part(root, "s4", "Battery_Cell");
    const cellTop = part(root, "s4", "Battery_Top");
    cell.material.color.setHex(0x17365c);
    setEmissive(cell, 0xff2408, 0.4);
    setEmissive(cellTop, 0xff3a10, 0.25);

    // The direct cable is wrong on purpose: a live red lead, not a charger.
    setEmissive(part(root, "s4", "Direct_Cable"), 0xff2a10, 0.35);
    setEmissive(part(root, "s4", "Direct_Plug"), 0xff2a10, 0.5);

    // Orange AC standing over the phone's long axis.
    const ac = clonePart(THREE, root, "s4", "AC_Wave");
    placeWave(ac, { x: -0.030, y: 0.885, z: 0.140,
                    sx: 0.40, sz: 1.4 });
    setEmissive(ac, 0xff7a16, 2.2);

    // Heat: five vertical squiggles, re-aimed at the cell top. The authored
    // pivot is mid-height, so setting y to 0.835 spans 0.807 → 0.862 at scale 1.
    const heat = [];
    for (let i = 0; i < 5; i++) {
      const obj = part(root, "s4", `Heat_${i}`);
      obj.position.set(-0.045 + i * 0.0125, 0.835, 0.105);
      obj.rotation.y = 0.35;
      obj.visible = true;
      setEmissive(obj, 0xff2a08, 2.4);
      heat.push(obj);
    }

    // Orange beads reverse direction every cycle: AC, not a flow.
    const beads = [];
    for (let i = 0; i < 7; i++) {
      const b = bead(THREE, 0xffa02a, 0.0026);
      scene.add(b);
      beads.push(b);
    }

    const r = rig(ctx, {
      fov: 26, height: 0.15, fill: 0.62,
      az: 0.30, el: 0.58, target: [-0.020, 0.828, 0.120], offsetY: 30,
    });
    const aim = new THREE.Vector3(-0.020, 0.827, 0.120);

    anim.onUpdate((tLocal, p) => {
      // ---- camera: slow push into the cell ------------------------------
      const push = smoothstep(0.04, 0.95, p);
      r.set(
        0.30, lerp(0.58, 0.64, push), lerp(0.62, 0.70, push),
        aim.set(-0.020, lerp(0.827, 0.818, push), 0.120),
        30, 0,
      );

      // ---- heat: rise, breathe, never repeat a non-integer cycle --------
      const on = smoothstep(0.10, 0.30, p);
      for (let i = 0; i < heat.length; i++) {
        const ph = TAU * 2 * p + i * 0.9;
        heat[i].position.y = 0.835 + 0.012 * (0.5 + 0.5 * Math.sin(ph));
        heat[i].scale.set(1, 0.65 + 0.35 * (0.5 + 0.5 * Math.cos(ph)), 1);
        fadeObj(heat[i], on * (0.55 + 0.35 * (0.5 + 0.5 * Math.sin(ph))));
      }

      // ---- cell: two whole red pulses over the beat ---------------------
      const pulse = 0.5 + 0.5 * Math.sin(TAU * 2 * p - Math.PI / 2);
      cell.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) m.emissiveIntensity = 0.30 + 0.55 * pulse;
      });
      cellTop.traverse((o) => {
        if (!o.isMesh) return;
        const mats = Array.isArray(o.material) ? o.material : [o.material];
        for (const m of mats) if (m && m.emissive) m.emissiveIntensity = 0.20 + 0.35 * pulse;
      });

      // ---- AC beads: seen from the wave's own phase, both directions ----
      for (let i = 0; i < beads.length; i++) {
        const t = 0.5 + 0.5 * Math.sin(TAU * 1.5 * tLocal + i * 0.55);
        beads[i].position.set(
          -0.066 + 0.073 * t,
          0.885 + 0.039 * Math.sin(TAU * 2 * t),
          0.140,
        );
        beads[i].userData.mat.emissiveIntensity = 1.6 + 0.8 * pulse;
      }
    });

    return {
      cam: r.cam, bloom: 0.42, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
