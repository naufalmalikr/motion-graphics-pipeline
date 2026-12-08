/**
 * Shared shot helpers for "Udah pakai MCB, kenapa masih kesetrum?".
 *
 * One GLB holds two overlapping sets (`House_Root`, `Product_Root`). A shot
 * shows exactly the set it needs; s7 swaps them at the whip-pan. Every shot
 * gets a private clone and private materials so a write in one shot cannot
 * leak into another.
 *
 * GLB coordinates: Y up, +Z front. The house back wall is at z = -0.84; the
 * camera sits on +Z and looks toward -Z.
 */
import { BLOOM_THRESHOLD, COL_BG } from "@mgp/stage.js";
import {
  clamp01, glowSprite, glowTexture, lerp, smoothstep, TAU,
} from "@mgp/util.js";

export { BLOOM_THRESHOLD, COL_BG, clamp01, glowSprite, glowTexture, lerp, smoothstep, TAU };

export const HOUSE = "house";
export const PRODUCT = "product";

/**
 * The seam pose: s1 frame 1 and s7's last frame must both use this.
 *
 * The hook now opens on the living room (the overloaded TV / AC / rice
 * cooker), not on the bedroom. The camera then pans one way: living room ->
 * bedroom -> panel. s7 returns along the same line, panel -> living room.
 */
export const HOOK = {
  // Three-quarter from the living-room side: the sofa faces the TV across
  // the coffee table, and the AC / rice cooker stay in frame. A head-on
  // pose hid the table behind the sofa back.
  az: -0.20, el: 0.44, height: 3.20, fill: 1.0,
  target: [-0.98, 0.95, -0.30], offsetY: 0,
};

// Panel ammeter calibration for the repainted 0-25 A dial. The physical
// scale is the original 0-50 arc relabelled: old 10 -> new 5, old 20 -> new
// 10, ... old 50 -> new 25. Shared by s2 (S04/S05) and s3 (S08) so the
// needle cannot sit at a different load in each shot.
export const METER_TICKS = [
  [0, 1.10], [5, 0.668], [10, 0.346], [15, 0.024], [20, -0.298],
  [25, -0.62],
];

export function meterAngle(amps) {
  const a = Math.max(0, Math.min(25, amps));
  for (let i = 1; i < METER_TICKS.length; i++) {
    const [a1, r1] = METER_TICKS[i];
    if (a <= a1) {
      const [a0, r0] = METER_TICKS[i - 1];
      return lerp(r0, r1, (a - a0) / (a1 - a0));
    }
  }
  return METER_TICKS[METER_TICKS.length - 1][1];
}

/** Build a shot-private copy of the GLB. */
export function prepShot(ctx, shotId) {
  const root0 = ctx.assets && ctx.assets.root;
  if (!root0) {
    throw new Error(`shot ${shotId} needs the GLB, but ctx.assets.root is null`);
  }
  const root = root0.clone(true);
  root.traverse((o) => {
    if (!o.isMesh) return;
    o.castShadow = true;
    o.receiveShadow = true;
    const src = Array.isArray(o.material) ? o.material : [o.material];
    const mats = src.map((m) => m.clone());
    o.material = Array.isArray(o.material) ? mats : mats[0];
  });
  ctx.scene.add(root);
  return root;
}

/** Show one authored set and hide the other. */
export function useSet(root, which) {
  const house = root.getObjectByName("House_Root");
  const product = root.getObjectByName("Product_Root");
  if (!house || !product) {
    throw new Error("GLB is missing House_Root / Product_Root");
  }
  house.visible = which !== PRODUCT;
  product.visible = which !== HOUSE;
  return { house, product };
}

/** Named part of a shot's private GLB copy; throws loudly when absent. */
export function part(root, shotId, name) {
  const o = root.getObjectByName(name);
  if (!o) {
    throw new Error(
      `shot ${shotId}: part "${name}" is missing from the GLB (see parts.json)`,
    );
  }
  return o;
}

/**
 * Draw a small opaque part in the transparent pass, over a diagram overlay.
 * The RCBO lever is on the front face; the toroid is an x-ray diagram behind it.
 */
export function frontMost(obj, order = 20) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    o.renderOrder = order;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      m.transparent = true;
      m.opacity = 1;
      m.depthTest = false;
      m.depthWrite = true;
    }
  });
}

/** Soften imported zinc screws; at macro range they clip to white orbs. */
export function tameZinc(obj) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (!m || !m.name || !String(m.name).startsWith("zinc")) continue;
      m.metalness = Math.min(m.metalness ?? 1, 0.45);
      m.roughness = Math.max(m.roughness ?? 0.3, 0.58);
    }
  });
}

/** Give a part its own material instances so a shot can tint it alone. */
export function cloneMaterials(obj) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    o.material = Array.isArray(o.material)
      ? o.material.map((m) => m.clone())
      : o.material.clone();
  });
}

export function hide(root, names) {
  for (const name of names) part(root, "hide", name).visible = false;
}

export function show(root, names) {
  for (const name of names) part(root, "show", name).visible = true;
}

/** Fade a mesh's own materials; drops it out of the draw list at zero. */
export function fadeObj(obj, opacity) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      const opaque = opacity > 0.99;
      m.transparent = !opaque;
      m.opacity = opacity;
      m.depthWrite = opaque;
    }
  });
  obj.visible = opacity > 0.002;
}

export function setEmissive(obj, value) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (m && m.emissive) m.emissiveIntensity = value;
    }
  });
}

export function setEmissiveColor(obj, hex, value) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (m && m.emissive) {
        m.emissive.setHex(hex);
        m.emissiveIntensity = value;
      }
    }
  });
}

/** Reveal a numbered path (`prefix_00` …) in order, one segment at a time. */
export function revealPath(root, shotId, prefix, count, progress,
                            { tint = null, max = 1 } = {}) {
  for (let i = 0; i < count; i++) {
    const o = part(root, shotId, `${prefix}_${String(i).padStart(2, "0")}`);
    const local = clamp01(progress * count - i);
    o.visible = local > 0.002;
    if (!o.visible) continue;
    o.traverse((m) => {
      if (!m.isMesh) return;
      const mats = Array.isArray(m.material) ? m.material : [m.material];
      for (const mat of mats) {
        mat.transparent = true;
        mat.opacity = local * max;
        mat.depthWrite = false;
        if (tint && mat.emissive) {
          mat.emissive.setHex(tint);
          mat.emissiveIntensity = 2.2;
        }
      }
    });
  }
}

/**
 * Add a soft travelling current band to a real conductor's PBR material.
 *
 * The band is added to totalEmissiveRadiance, so the cable keeps its copper
 * base colour and lighting. `dir` is +1 for current up, -1 for current down.
 * Returns the cloned materials so the shot can animate their uniforms.
 */
export function applyFlow(THREE, obj, {
  dir = 1, strength = 1.0, stripe = false,
} = {}) {
  const out = [];
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    const clones = mats.map((source) => {
      const m = source.clone();
      m.emissive = new THREE.Color(0x000000);
      m.emissiveIntensity = 0;
      m.onBeforeCompile = (shader) => {
        shader.uniforms.uFlowTime = { value: 0 };
        shader.uniforms.uFlowStrength = { value: strength };
        shader.uniforms.uFlowDir = { value: dir };
        shader.uniforms.uFlowStripe = { value: stripe ? 1 : 0 };
        shader.vertexShader = shader.vertexShader
          .replace(
            "#include <common>",
            "#include <common>\nvarying vec3 vFlowWorld;",
          )
          .replace(
            "#include <begin_vertex>",
            "#include <begin_vertex>\n"
            + "vFlowWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;",
          );
        shader.fragmentShader = shader.fragmentShader
          .replace(
            "#include <common>",
            "#include <common>\n"
            + "varying vec3 vFlowWorld;\n"
            + "uniform float uFlowTime;\n"
            + "uniform float uFlowStrength;\n"
            + "uniform float uFlowDir;\n"
            + "uniform float uFlowStripe;",
          )
          .replace(
            "#include <color_fragment>",
            `#include <color_fragment>
             if (uFlowStripe > 0.5) {
               float s = step(0.5, fract(vFlowWorld.x * 26.0));
               diffuseColor.rgb = mix(vec3(0.04, 0.22, 0.03),
                                      vec3(0.85, 0.72, 0.05), s);
             }`,
          )
          .replace(
            "#include <emissivemap_fragment>",
            `#include <emissivemap_fragment>
             float phase = vFlowWorld.y * 26.0 * uFlowDir
               - uFlowTime * 5.0;
             float f = fract(phase);
             float band = smoothstep(0.0, 0.06, f)
               * (1.0 - smoothstep(0.06, 0.36, f));
             totalEmissiveRadiance += vec3(1.0, 0.46, 0.12)
               * (0.35 + band * band * 2.4) * uFlowStrength;`,
          );
        m.userData.flowShader = shader;
      };
      m.needsUpdate = true;
      out.push(m);
      return m;
    });
    o.material = Array.isArray(o.material) ? clones : clones[0];
  });
  return out;
}

/**
 * Cut a rectangular window through the front cover of an imported housing.
 * Fragments inside the world-space box are discarded; the rest of the shell
 * stays solid, so the device reads as a cutaway, not as loose parts.
 * Returns setCut(open): 0 = closed, 1 = window open.
 */
export function cutWindow(THREE, obj, { x0, x1, y0, y1, z }) {
  const mats = [];
  const state = { open: 0 };
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const src = Array.isArray(o.material) ? o.material : [o.material];
    const clones = src.map((source) => {
      const m = source.clone();
      m.onBeforeCompile = (shader) => {
        shader.uniforms.uCutOpen = { value: state.open };
        shader.uniforms.uCutX0 = { value: x0 };
        shader.uniforms.uCutX1 = { value: x1 };
        shader.uniforms.uCutY0 = { value: y0 };
        shader.uniforms.uCutY1 = { value: y1 };
        shader.uniforms.uCutZ = { value: z };
        shader.vertexShader = shader.vertexShader
          .replace(
            "#include <common>",
            "#include <common>\nvarying vec3 vCutWorld;",
          )
          .replace(
            "#include <begin_vertex>",
            "#include <begin_vertex>\n"
            + "vCutWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;",
          );
        shader.fragmentShader = shader.fragmentShader
          .replace(
            "#include <common>",
            "#include <common>\n"
            + "varying vec3 vCutWorld;\n"
            + "uniform float uCutOpen;\n"
            + "uniform float uCutX0;\n"
            + "uniform float uCutX1;\n"
            + "uniform float uCutY0;\n"
            + "uniform float uCutY1;\n"
            + "uniform float uCutZ;",
          )
          .replace(
            "#include <clipping_planes_fragment>",
            `#include <clipping_planes_fragment>
             if (uCutOpen > 0.001
                 && vCutWorld.x > uCutX0 && vCutWorld.x < uCutX1
                 && vCutWorld.y > uCutY0 && vCutWorld.y < uCutY1
                 && vCutWorld.z > uCutZ) discard;`,
          );
        m.userData.cutShader = shader;
      };
      m.needsUpdate = true;
      mats.push(m);
      return m;
    });
    o.material = Array.isArray(o.material) ? clones : clones[0];
  });
  return (open) => {
    state.open = open;
    for (const m of mats) {
      const sh = m.userData.cutShader;
      if (sh) sh.uniforms.uCutOpen.value = open;
    }
  };
}

/** Set the time and strength of materials returned by applyFlow(). */
export function setFlow(materials, time, strength) {
  for (const m of materials) {
    const sh = m.userData.flowShader;
    if (!sh) continue;
    sh.uniforms.uFlowTime.value = time;
    sh.uniforms.uFlowStrength.value = strength;
  }
}

/** Toggle angle around its authored hinge. Negative X tips the lever down. */
export function setToggle(obj, angle) {
  obj.rotation.x = angle;
}

export const TOGGLE_UP = -0.10;
export const TOGGLE_DOWN = -0.62;

/** Per-shot materials for the practical screens/lamp. */
export function setScreen(obj, value) {
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      if (m && m.emissive) m.emissiveIntensity = value;
    }
  });
}

/** Glow sprite at a world point; used at the leak tip and the socket. */
export function addGlow(scene, color, size, position, opacity = 1) {
  const s = glowSprite(color, size, opacity);
  s.position.set(...position);
  scene.add(s);
  return s;
}

/** One fast shock envelope in 0..1; 0 before `t0` and after `t1`. */
export function zapPulse(p, t0, t1) {
  if (p <= t0 || p >= t1) return 0;
  const u = (p - t0) / (t1 - t0);
  const env = Math.sin(Math.PI * u) ** 2;
  return env * (0.55 + 0.45 * Math.sin(TAU * 3.5 * u));
}

/** Arrow along +Y, origin at its tail. */
export function makeArrow(THREE, color, length, radius, headScale = 2.2) {
  const mat = new THREE.MeshStandardMaterial({
    color: 0x0b0b0d, emissive: color, emissiveIntensity: 2.4,
    roughness: 0.4, metalness: 0.0,
  });
  const group = new THREE.Group();
  const head = length * 0.24;
  const shaft = length - head;
  const body = new THREE.Mesh(
    new THREE.CylinderGeometry(radius, radius, shaft, 10), mat,
  );
  // Geometry is centred on the group origin, so scaling the group grows the
  // arrow symmetrically from its midpoint instead of from one end.
  body.position.y = -length / 2 + shaft / 2;
  body.castShadow = false;
  body.receiveShadow = false;
  group.add(body);
  const tip = new THREE.Mesh(
    new THREE.ConeGeometry(radius * headScale, head, 14), mat,
  );
  tip.position.y = length / 2 - head / 2;
  group.add(tip);
  return group;
}

/** Point a +Y arrow along a world direction. */
export function aimArrow(THREE, arrow, from, to) {
  const a = new THREE.Vector3(...from);
  const b = new THREE.Vector3(...to);
  const dir = new THREE.Vector3().subVectors(b, a).normalize();
  arrow.position.copy(a).add(b).multiplyScalar(0.5);
  arrow.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir);
  return arrow;
}

/**
 * Deterministic flicker that is exactly zero at p=0 and p=1.
 *
 * `env` is the visible envelope, `sin` gives the rapid beat. The result is a
 * value in 0..1, used as a multiplier on the lamp's brightness.
 */
export function flicker(p, speed = 9, phase = 0) {
  const env = Math.sin(Math.PI * clamp01(p)) ** 2;
  return 0.5 + 0.5 * Math.sin(TAU * speed * p + phase) * env;
}
