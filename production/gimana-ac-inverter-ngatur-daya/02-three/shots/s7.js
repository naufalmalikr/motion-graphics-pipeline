/**
 * Shot s7 — S14: the wide section holds.
 *
 * The camera stays on the open right side, both units in frame. The outdoor
 * cabinet's compressor is shown as a small x-ray cutaway at the unit's right
 * edge: its rotor slows and the orange power ring dims as the room reaches
 * target, so the film ends on modulation, not on switching off.
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU, clamp01, lerp, smoothstep } from "@mgp/util.js";
import {
  SERVICE_PREFIXES, WIDE, hide, hidePrefixes, part, prepShot,
  setExposure,
} from "./s1.js";
import { EXTERIOR_PANEL_PROPS } from "./s6.js";

/** Piecewise rotor angle: fast before a, ramps to slow by b, then slow. */
function angleTurns(p, a, b, fast, slow) {
  const ramp = (u) => {
    const x = clamp01(u);
    return x * x * x - 0.5 * x * x * x * x;
  };
  if (p <= a) return fast * p;
  if (p < b) return fast * a + (fast - slow) * (b - a) * ramp((p - a) / (b - a));
  return fast * a + (fast - slow) * (b - a) * 0.5 + slow * (p - b);
}

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;

    ctx.stage.apply(scene, {
      key: 0.45, rim: 1.20, fill: 0.35, env: 0.24, hemi: 0.27,
      shadowSize: 2.0,
    });

    const lamp = new THREE.PointLight(0xffb060, 1.0, 3.2, 2);
    lamp.position.set(-0.30, 0.92, -1.48);
    scene.add(lamp);
    const outdoor = new THREE.PointLight(0x9fc4ff, 0.8, 3.4, 2);
    outdoor.position.set(2.20, 2.40, -2.75);
    scene.add(outdoor);
    // Keep the cool x-ray light low and short-range: at the old position it
    // sat inside the shared wall and clipped the indoor unit's side through
    // the (shadowless) wall.
    const xray = new THREE.PointLight(0xbfd6ff, 1.2, 0.85, 2);
    xray.position.set(1.15, 1.35, -2.60);
    scene.add(xray);

    const root = prepShot(ctx, "s7");
    // Hide the room and the bench but keep the compressor parts; they are
    // moved next to the outdoor unit as an x-ray illustration.
    hidePrefixes(root, "s7", [...SERVICE_PREFIXES.filter((p) => p !== "Compressor_"), "Thermistor_", "Wall_Pipe_Hole"]);
    hide(root, "s7", [...EXTERIOR_PANEL_PROPS, "Indoor_Pipe_Cover"]);

    // The outdoor unit is ghosted; hide its solid fittings (LED, copper
    // pair) so they do not float free of the transparent shell. They return
    // as the cabinet solidifies at the end of the shot.
    const accessories = [];
    for (const name of ["Unit_Outdoor_LED",
                        "Outdoor_Pipe_A", "Outdoor_Pipe_B",
                        "Outdoor_Pipe_Insulation"]) {
      accessories.push(part(root, "s7", name));
    }

    // Move every compressor part from the service floor inside the ghosted
    // outdoor unit. The offsets are world deltas; the GLB root is identity,
    // so mesh positions are world positions here.
    const dx = 0.95 - 2.15;
    const dy = 1.35;
    const dz = -2.186 - (-4.55);
    const compNames = [];
    root.traverse((o) => {
      if (o.isMesh && o.name.startsWith("Compressor_")) compNames.push(o.name);
    });
    for (const name of compNames) {
      const o = part(root, "s7", name);
      o.position.x += dx;
      o.position.y += dy;
      o.position.z += dz;
      // The service-room plinth is wider than the cabinet; the support
      // plate below replaces it inside the x-ray.
      if (name === "Compressor_Base") o.visible = false;
      // Matte the shell so the cool x-ray light does not bloom a white
      // hotspot at the compressor base.
      o.traverse((c) => {
        if (!c.isMesh) return;
        for (const m of (Array.isArray(c.material) ? c.material : [c.material])) {
          if (m && m.name === "comp_shell") {
            m.metalness = 0.55;
            m.roughness = 0.55;
          }
        }
      });
    }
    // The compressor base stays visible: it is the plinth that grounds the
    // x-ray cylinder inside the ghost cabinet.

    // The outdoor cabinet becomes a ghost so the compressor inside it is
    // visible. The compressor itself stays a solid cutaway with its rotor.
    const cabinet = part(root, "s7", "Unit_Outdoor");
    const cabinetMats = [];
    cabinet.traverse((o) => {
      if (!o.isMesh) return;
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (!m) continue;
        m.transparent = true;
        m.opacity = 0.16;
        m.depthWrite = false;
        cabinetMats.push(m);
      }
    });

    const pivot = new THREE.Group();
    pivot.position.set(0.95, 0.311 + dy, -2.186);
    scene.add(pivot);
    for (const name of ["Compressor_Rotor", "Compressor_Shaft",
                        "Compressor_Magnet_N", "Compressor_Magnet_S"]) {
      pivot.attach(part(root, "s7", name));
    }

    // A dark support plate inside the ghost cabinet grounds the compressor.
    const supportMat = new THREE.MeshStandardMaterial({
      color: 0x3a4048, metalness: 0.45, roughness: 0.50,
    });
    const support = new THREE.Mesh(
      new THREE.BoxGeometry(0.44, 0.055, 0.32), supportMat);
    support.position.set(0.95, 1.3775, -2.186);
    scene.add(support);

    const ringMat = new THREE.MeshStandardMaterial({
      color: 0xff7a1a, emissive: 0xff5a0a, emissiveIntensity: 1.0,
      roughness: 0.35, transparent: true, opacity: 0.75,
    });
    const ring = new THREE.Mesh(
      new THREE.TorusGeometry(0.175, 0.008, 8, 48), ringMat);
    ring.rotation.x = Math.PI / 2;
    ring.position.set(0.95, 1.43, -2.186);
    scene.add(ring);

    const r = rig(ctx, { fov: 26, ...WIDE });
    const aim = new THREE.Vector3(...WIDE.target);

    anim.onUpdate((tLocal, p) => {
      setExposure(ctx, 1.12);
      // The drift is zero at both edges, so s6 ends on WIDE and s8 can start
      // from it without a jump.
      const drift = Math.sin(TAU * p) * 0.010;
      r.set(WIDE.az + drift, WIDE.el, WIDE.fill, aim, WIDE.offsetY, 0);

      // Close the x-ray before the cut to s8: the cabinet returns to solid,
      // so the last frame here matches s8's opaque outdoor unit.
      const solid = smoothstep(0.86, 0.98, p);
      const showSolids = solid > 0.45;
      for (const o of accessories) o.visible = showSolids;
      for (const m of cabinetMats) {
        m.opacity = lerp(0.16, 1.0, solid);
        m.transparent = solid < 0.995;
        m.depthWrite = solid > 0.995;
      }

      const slow = smoothstep(0.22, 0.78, p);
      pivot.rotation.y = TAU * angleTurns(p, 0.24, 0.76, 6.0, 2.4);

      // Power ring dims with the same ramp; never fully out. Kept below
      // bloom blow-out so the ring reads orange, not clipped white.
      ringMat.emissiveIntensity = 0.28 + 0.72 * (1 - slow);
      ringMat.opacity = 0.48 + 0.27 * (1 - slow);

    });

    return { cam: r.cam, bloom: 0.20, bloomRadius: 0.5, bloomThreshold: BLOOM_THRESHOLD };
  },
};
