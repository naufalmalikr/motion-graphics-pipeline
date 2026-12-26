/**
 * Shot s1 — one continuous drone loop over Margo City (S01–S16).
 *
 * The camera path is a closed periodic cubic Hermite spline in position and
 * target over the whole film (`ctx.total`). Hermite tangents are wrapped, so
 * value and velocity are both continuous at the loop seam; frame N+1 (t=0)
 * is identical to frame 1 and the N -> 1 step is a normal motion step.
 *
 * Exposure is keyframed separately (0.47–1.34) so each beat holds the same
 * mid-tone: the white crown close-ups dim to ~0.47–0.58, the dark parking
 * deck lifts to ~1.15–1.34, and the wide city shots stay near 0.78–0.85.
 * That also keeps every Gate 2 still inside the qa_three colour-outlier band.
 *
 * Eight parked-car-free clusters on Jl. Margonda Raya get a small periodic
 * creep along the road tangent (zero offset at t=0 and t=total, same slope at
 * the seam), so the street stays alive without breaking the loop.
 *
 * NOTE: the key times below are copies of 02-three/timeline.json's SID starts
 * and total. After a narration edit, rerun `three_timeline.py` and re-check
 * them (qa_three stills at SID starts make a stale copy visible).
 */
import { BLOOM_THRESHOLD } from "@mgp/stage.js";
import { rig } from "@mgp/rig.js";
import { TAU } from "@mgp/util.js";

const FOV = 42;
const RIG_HEIGHT = 100;
const FILL_K = RIG_HEIGHT / (2 * Math.tan((FOV * Math.PI) / 360));

/** Beat times copied from 02-three/timeline.json (seconds). */
const BEAT = {
  S01: 0.00,
  S02: 4.82,
  S03: 10.08,
  S04: 13.76,
  S05: 17.64,
  S06: 22.86,
  S07: 26.44,
  S08: 31.84,
  S09: 38.84,
  S10: 42.06,
  S11: 48.48,
  S12: 50.84,
  S13: 55.42,
  S14: 61.68,
  S15: 68.32,
  S16: 72.54,
  TOTAL: 75.254,
};

/**
 * Closed-path keyframes: time, camera position, look-at target, exposure.
 * Beat descriptions:
 *  S01–S02 SW hero wide over Jl. Margonda Raya, push-in toward crown.
 *  S03–S04 close low-to-high orbit around the 40 m crown (sky behind).
 *  S05–S07 descend to front parking deck, skim colorful cars, rise to gate.
 *  S08–S10 glide over roof to Extension glass, orbit east to Back Lobby/SE carpark.
 *  S11–S12 climb from east, swing north-west over the roof, turn to Detos.
 *  S13 low above Margonda facing Detos, truck/pan to parking + basement access.
 *  S14–S15 fly north along Margonda past Margo Hotel/Teras, bank left to SW.
 *  S16 approach the exact hero pose; push-in continues across the loop seam.
 */
const KEYS = [
  { t: BEAT.S01, pos: [-239, 121, 159], target: [-24, 10, 8], exposure: 0.85 },
  { t: BEAT.S02, pos: [-160, 82, 136], target: [-20, 11, 10], exposure: 0.85 },
  { t: 8.41, pos: [-108, 52, 100], target: [-10, 18, 13], exposure: 0.78 },
  { t: BEAT.S03, pos: [-86, 38, 74], target: [-2, 27, 18], exposure: 0.51 },
  { t: BEAT.S04, pos: [-14, 47, 113], target: [-6, 32, 15], exposure: 0.47 },
  { t: 16.33, pos: [44, 55, 80], target: [-6, 27, 15], exposure: 0.55 },
  { t: 17.19, pos: [62, 58, 66], target: [-6, 28, 15], exposure: 0.62 },
  { t: 19.87, pos: [0, 44, 98], target: [-45, 18, 28], exposure: 0.85 },
  { t: BEAT.S06, pos: [-66, 29, 113], target: [-85, 4, 62], exposure: 1.34 },
  { t: 25.42, pos: [-86, 29, 88], target: [-80, 4, 42], exposure: 1.34 },
  { t: BEAT.S07, pos: [-88, 32, 80], target: [-72, 6, 28], exposure: 1.15 },
  { t: 28.97, pos: [-115, 42, 58], target: [-50, 10, 18], exposure: 0.98 },
  { t: 31.20, pos: [-172, 48, 42], target: [-40, 10, 12], exposure: 0.85 },
  { t: 33.21, pos: [-100, 45, 62], target: [10, 18, 28], exposure: 0.85 },
  { t: 35.06, pos: [-20, 50, 95], target: [45, 20, 32], exposure: 0.85 },
  { t: 36.80, pos: [65, 60, 112], target: [72, 15, 30], exposure: 0.85 },
  { t: BEAT.S09, pos: [160, 46, 108], target: [50, 18, 44], exposure: 0.66 },
  { t: BEAT.S10, pos: [168, 50, 138], target: [30, 16, 66], exposure: 0.78 },
  { t: 44.96, pos: [140, 66, 120], target: [38, 16, 62], exposure: 0.80 },
  { t: BEAT.S11, pos: [108, 82, 68], target: [-15, 13, -5], exposure: 0.61 },
  { t: BEAT.S12, pos: [65, 88, 55], target: [-45, 12, -15], exposure: 0.80 },
  { t: 54.49, pos: [-106, 50, 36], target: [-270, 0, -57], exposure: 0.85 },
  { t: BEAT.S13, pos: [-120, 46, 30], target: [-255, -10, -58], exposure: 0.85 },
  { t: 57.73, pos: [-132, 44, 24], target: [-238, -2, -58], exposure: 0.85 },
  { t: 61.12, pos: [-196, 52, 64], target: [-118, 12, -122], exposure: 0.94 },
  { t: BEAT.S14, pos: [-210, 58, 75], target: [-102, 16, -124], exposure: 0.99 },
  { t: 63.83, pos: [-190, 66, -15], target: [-86, 22, -145], exposure: 1.04 },
  { t: 65.61, pos: [-248, 82, -82], target: [-145, 26, -112], exposure: 0.98 },
  { t: 67.13, pos: [-280, 94, -40], target: [-105, 22, -45], exposure: 0.92 },
  { t: 68.65, pos: [-281, 104, 35], target: [-65, 10, 0], exposure: 0.81 },
  { t: 69.91, pos: [-274, 112, 95], target: [-45, 10, 8], exposure: 0.85 },
  { t: 71.18, pos: [-264, 120, 143], target: [-32, 10, 8], exposure: 0.85 },
  { t: 72.06, pos: [-254, 129, 170], target: [-26, 10, 9], exposure: 0.85 },
];

const CAR_PREFIX = "Car_";
/** Jl. Margonda Raya centerline fit from the model's median strip (metres). */
const ROAD_BASE_X = -208;
const ROAD_SLOPE = -0.24;
const roadX = (z) => ROAD_BASE_X + ROAD_SLOPE * z;

export default {
  build(THREE, ctx) {
    const { scene, anim } = ctx;
    const root = ctx.assets && ctx.assets.root;
    if (!root) throw new Error("s1 needs the GLB, but ctx.assets.root is null");

    // Daylight diorama: shared environment + hemisphere from the stage, sun
    // from the west-south-west (warm), no shadow maps (8752 meshes, preview
    // lighting was tuned without them). Materials stay as authored.
    ctx.stage.apply(scene, {
      background: new THREE.Color(0xbfd6ea),
      floor: false,
      shadows: false,
      key: 0,
      rim: 0,
      fill: 0,
      env: 0.35,
      hemi: 0.55,
    });
    const sun = new THREE.DirectionalLight(0xfff2df, 1.5);
    sun.position.set(-180, 320, 160);
    scene.add(sun);
    scene.add(root);

    // --- periodic Hermite spline setup --------------------------------
    const total = Number(ctx.total);
    const n = KEYS.length;
    const dims = (k) => [...k.pos, ...k.target, k.exposure];
    const values = KEYS.map(dims);
    const times = KEYS.map((k) => k.t);
    const tangents = values.map((v, i) => {
      const prev = (i - 1 + n) % n;
      const next = (i + 1) % n;
      const tp = i === 0 ? times[prev] - total : times[prev];
      const tn = i === n - 1 ? times[next] + total : times[next];
      return v.map((_, c) => (values[next][c] - values[prev][c]) / (tn - tp));
    });

    const out = new Array(7);
    const sample = (t) => {
      let i = n - 1;
      for (let k = 0; k < n - 1; k++) {
        if (t < times[k + 1]) {
          i = k;
          break;
        }
      }
      const next = (i + 1) % n;
      const t0 = times[i];
      const t1 = i === n - 1 ? times[next] + total : times[next];
      const h = t1 - t0;
      const u = Math.min(1, Math.max(0, (t - t0) / h));
      const u2 = u * u;
      const u3 = u2 * u;
      const h00 = 2 * u3 - 3 * u2 + 1;
      const h10 = u3 - 2 * u2 + u;
      const h01 = -2 * u3 + 3 * u2;
      const h11 = u3 - u2;
      for (let c = 0; c < 7; c++) {
        out[c] =
          h00 * values[i][c] +
          h10 * h * tangents[i][c] +
          h01 * values[next][c] +
          h11 * h * tangents[next][c];
      }
      return out;
    };

    // --- moving road cars: 8 clusters, zero offset at the seam ---------
    const parts = (ctx.assets && ctx.assets.parts && ctx.assets.parts.objects) || {};
    const byName = new Map();
    root.traverse((o) => {
      if (o.isMesh) byName.set(o.name, o);
    });
    const clusters = [];
    for (const [name, meta] of Object.entries(parts)) {
      if (!name.startsWith(CAR_PREFIX)) continue;
      const [lo, hi] = meta.bbox;
      const cx = (lo[0] + hi[0]) / 2;
      const cz = (lo[2] + hi[2]) / 2;
      if (Math.abs(cz) > 335 || Math.abs(cx - roadX(cz)) > 24) continue;
      const mesh = byName.get(name);
      if (!mesh) continue;
      let cluster = clusters.find(
        (c) => Math.abs(c.cx - cx) <= 7 && Math.abs(c.cz - cz) <= 7,
      );
      if (!cluster) {
        cluster = { cx, cz, members: [] };
        clusters.push(cluster);
      }
      cluster.members.push({ mesh, baseX: mesh.position.x, baseZ: mesh.position.z });
    }
    const roadLen = Math.hypot(ROAD_SLOPE, 1);
    const dirX = ROAD_SLOPE / roadLen;
    const dirZ = 1 / roadLen;
    clusters.forEach((c, idx) => {
      const lane = c.cx - roadX(c.cz);
      c.amp = (lane >= 0 ? 1 : -1) * (3.2 + (idx % 4) * 0.6);
      c.cycles = idx % 2 === 0 ? 1 : 2;
    });

    const updateCars = (tt) => {
      for (const c of clusters) {
        const s = c.amp * Math.sin((TAU * c.cycles * tt) / total);
        const dx = dirX * s;
        const dz = dirZ * s;
        for (const m of c.members) {
          m.mesh.position.x = m.baseX + dx;
          m.mesh.position.z = m.baseZ + dz;
        }
      }
    };

    // --- camera --------------------------------------------------------
    const r = rig(ctx, {
      fov: FOV,
      height: RIG_HEIGHT,
      fill: 1,
      az: 0,
      el: 0,
      target: [0, 0, 0],
    });
    // rig.js is tuned for tabletop objects (far = 40 m); this diorama is 720 m
    // across with camera distances up to ~300 m, so lift the clip planes.
    r.cam.near = 1;
    r.cam.far = 4000;
    r.cam.updateProjectionMatrix();
    const targetV = new THREE.Vector3();

    anim.onUpdate((tLocal) => {
      const tt = ((tLocal % total) + total) % total;
      const v = sample(tt);
      const px = v[0];
      const py = v[1];
      const pz = v[2];
      const tx = v[3];
      const ty = v[4];
      const tz = v[5];
      const dx = px - tx;
      const dy = py - ty;
      const dz = pz - tz;
      const dist = Math.hypot(dx, dy, dz);
      const az = Math.atan2(dx, dz);
      const el = Math.asin(dy / dist);
      targetV.set(tx, ty, tz);
      r.set(az, el, FILL_K / dist, targetV);
      // Exposure keyed with the shot; set every frame because the renderer is shared.
      ctx.renderer.toneMappingExposure = v[6];
      updateCars(tt);
    });

    return {
      cam: r.cam,
      bloom: 0.25,
      bloomRadius: 0.4,
      bloomThreshold: BLOOM_THRESHOLD,
    };
  },
};
