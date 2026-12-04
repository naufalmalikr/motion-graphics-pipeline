/**
 * Shot s2 — S03: the battery stores electricity one way (DC).
 *
 * The phone's back glass and display are removed, leaving the aluminium frame
 * and the authored battery/charge board inside. A flat blue DC wave floats
 * over the cell; gold beads travel from the USB-C port towards the battery in
 * one direction only. The fill plane rises slowly: the phone is still low.
 */
import { rig } from "@mgp/rig.js";
import {
  BLOOM_THRESHOLD, HIDDEN_SET, PHONE_OPEN, PHONE_SHELL_HIDE, bead,
  batteryWell, clonePart, hide, lerp, liftBattery, part, placeWave,
  prepShot, setEmissive,
  show, smoothstep,
} from "./common.js";

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 2.0, rim: 2.2, fill: 0.55, env: 0.35, hemi: 0.38,
      shadowSize: 0.28,
    });

    const root = prepShot(ctx, "s2", HIDDEN_SET);
    show(root, PHONE_OPEN);
    hide(root, [...PHONE_SHELL_HIDE, "Battery_Top"]);
    liftBattery(root, "s2");
    batteryWell(THREE, root);

    // A straight blue ribbon across the cell, not a second sine. It lies in
    // the phone's short axis so the overhead camera sees a flat line; the
    // authored ripple is flattened to 0.8 mm.
    const dc = clonePart(THREE, root, "s2", "DC_Wave");
    placeWave(dc, { x: -0.020, y: 0.8225, z: 0.105, sx: 0.40, sz: 1.0 });
    dc.scale.y = 0.08;
    setEmissive(dc, 0x1a6bff, 2.1);

    // Gold beads travel one way along the ribbon; small enough to stay data,
    // not decoration.
    const beads = [];
    for (let i = 0; i < 5; i++) {
      const b = bead(THREE, 0xffc83a, 0.0014);
      scene.add(b);
      beads.push(b);
    }

    part(root, "s2", "Battery_Cell").material.color.setHex(0x17365c);
    const fill = part(root, "s2", "Battery_Fill");
    fill.material.emissiveIntensity = 0.55;
    // Box nodes carry their size in scale (the GLB bakes dimensions), so the
    // fill fraction multiplies the authored z scale instead of replacing it.
    const FILL_Z = fill.scale.z;
    fill.scale.z = FILL_Z * 0.40;

    const r = rig(ctx, {
      fov: 26, height: 0.18, fill: 0.90,
      az: 0.12, el: 0.80, target: [-0.020, 0.809, 0.115],
      offsetY: 40,
    });
    const aim = new THREE.Vector3(-0.020, 0.809, 0.115);

    anim.onUpdate((tLocal, p) => {
      const push = smoothstep(0.0, 0.9, p);
      r.set(0.12, lerp(0.80, 0.86, push), lerp(0.90, 0.94, push), aim, 40, 0);

      // The cell is low; the fill creeps up only a little during the beat.
      fill.scale.z = FILL_Z * lerp(0.40, 0.50, p);

      for (let i = 0; i < beads.length; i++) {
        const u = (i / beads.length + tLocal * 0.30) % 1;
        beads[i].position.set(
          -0.058 + 0.076 * u,
          0.8240,
          0.105,
        );
        beads[i].userData.mat.emissiveIntensity = 1.0 + 0.3 * Math.sin(
          2 * Math.PI * 2 * p + i * 0.8);
      }
    });

    return {
      cam: r.cam, bloom: 0.3, bloomRadius: 0.45,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
