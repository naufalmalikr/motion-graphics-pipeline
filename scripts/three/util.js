/**
 * Shared helpers for Three.js shots.
 *
 * Everything here is deterministic: no Math.random(), no Date, no rAF-driven
 * state. A frame must be reproducible from `t` alone so frame 1400 can be
 * rendered without frames 1–1399.
 */
import * as THREE from "three";

export const TAU = Math.PI * 2;

export function easeInOutCubic(x) {
  return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
}

export function easeOutCubic(x) {
  return 1 - Math.pow(1 - x, 3);
}

export function clamp01(x) {
  return Math.min(1, Math.max(0, x));
}

export function clamp(x, a, b) {
  return Math.min(b, Math.max(a, x));
}

export function smoothstep(a, b, x) {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}

/**
 * Deterministic integer hash -> [0, 1).
 *
 * Used instead of Math.random() for noise and particles. The same input always
 * produces the same output, so a still rendered today matches a still rendered
 * after a reload.
 */
export function hash1(n) {
  let x = n | 0;
  x = Math.imul(x ^ (x >>> 16), 0x7feb352d);
  x = Math.imul(x ^ (x >>> 15), 0x846ca68b);
  x ^= x >>> 16;
  return (x >>> 0) / 4294967296;
}

/** Deterministic hash of a string -> [0, 1). Useful for per-object jitter. */
export function hashString(str) {
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0) / 4294967296;
}

/** Small deterministic LCG; returns a function with the same sequence per seed. */
export function rng(seed = 1) {
  let s = seed | 0 || 1;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) | 0;
    return ((s >>> 0) % 4294967296) / 4294967296;
  };
}

/** Canvas texture helper (albedo/emissive maps drawn in 2D). */
export function canvasTexture(w, h, draw) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const ctx = c.getContext("2d");
  draw(ctx, w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}

/** Soft radial glow texture; cached because every sprite shares it. */
let glowTex = null;
export function glowTexture() {
  if (glowTex) return glowTex;
  glowTex = canvasTexture(256, 256, (ctx, w, h) => {
    const g = ctx.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    g.addColorStop(0, "rgba(255,255,255,1)");
    g.addColorStop(0.25, "rgba(255,255,255,0.55)");
    g.addColorStop(0.6, "rgba(255,255,255,0.12)");
    g.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);
  });
  return glowTex;
}

export function glowSprite(color, size, opacity = 1) {
  const m = new THREE.SpriteMaterial({
    map: glowTexture(),
    color,
    transparent: true,
    blending: THREE.AdditiveBlending,
    depthWrite: false,
    opacity,
  });
  const s = new THREE.Sprite(m);
  s.scale.setScalar(size);
  return s;
}

/** Make an object (and its children) independently fadeable. */
export function fadeable(obj) {
  const mats = [];
  obj.traverse((o) => {
    if (!o.isMesh) return;
    const src = Array.isArray(o.material) ? o.material : [o.material];
    const cloned = src.map((m) => {
      const c = m.clone();
      c.transparent = true;
      c.depthWrite = false;
      mats.push(c);
      return c;
    });
    o.material = Array.isArray(o.material) ? cloned : cloned[0];
  });
  return {
    obj,
    set opacity(v) {
      for (const m of mats) m.opacity = v;
      obj.visible = v > 0.002;
    },
  };
}

/** Thin tube along a polyline. */
export function tube(points, radius, material, tubular = 96) {
  const curve = new THREE.CatmullRomCurve3(points);
  const g = new THREE.TubeGeometry(curve, tubular, radius, 10, false);
  const m = new THREE.Mesh(g, material);
  m.castShadow = true;
  m.receiveShadow = true;
  return m;
}

/**
 * Jagged path between two points (lightning, crack, cable sag).
 * Deterministic LCG seeded from `seed`, so the same arc is drawn every time.
 */
export function arcPoints(a, b, segments = 14, jitter = 0.004, seed = 1) {
  const pts = [];
  let s = seed | 0 || 1;
  const rand = () => {
    s = (Math.imul(s, 16807) + 11) % 2147483647;
    return s / 2147483647;
  };
  const dir = new THREE.Vector3().subVectors(b, a);
  const len = dir.length();
  const n1 = new THREE.Vector3(1, 0, 0).cross(dir).normalize();
  const n2 = new THREE.Vector3().crossVectors(dir, n1).normalize();
  for (let i = 0; i <= segments; i++) {
    const t = i / segments;
    const p = new THREE.Vector3().lerpVectors(a, b, t);
    const amp = Math.sin(t * Math.PI) * jitter * len;
    p.addScaledVector(n1, (rand() - 0.5) * amp);
    p.addScaledVector(n2, (rand() - 0.5) * amp);
    pts.push(p);
  }
  return pts;
}

/** Find a mesh by its stable glTF node name (allows Blender's `_1` suffix). */
export function part(root, name) {
  let found = null;
  root.traverse((o) => {
    if (found) return;
    if (o.name === name || o.name.startsWith(name + "_")) found = o;
  });
  return found;
}

/** Deterministic wobble: one call per frame, no accumulated state. */
export function wobble(t, cycles, amp, phase = 0) {
  return Math.sin(TAU * cycles * t + phase) * amp;
}
