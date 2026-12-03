/**
 * Studio stage: plate background, three-point lighting, environment, composer.
 *
 * The plate background is bright silver (#e9ebee), not a dark studio. Everything
 * here is tuned for a light-grey/white subject on that plate: the object must
 * read darker than the seam so edges and shadows separate it, and nothing but
 * real speculars may bloom.
 */
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { FXAAShader } from "three/addons/shaders/FXAAShader.js";

/** The plate colour. Any change here changes the caption contrast contract. */
export const COL_BG = 0xe9ebee;

/**
 * Renderer exposure. Exported so the loader and the pre-compensation below can
 * never drift apart: the plate colour is solved for this exact exposure.
 *
 * 1.4 puts the silver plate at ~0.53 linear, i.e. below 1.0, so a lit white
 * object still reads *darker* than the plate and keeps its silhouette. At 1.0
 * the plate would need a linear value of ~1.37 and white objects would clip
 * into it.
 */
export const TONE_EXPOSURE = 1.4;

/**
 * ACES Film — the exact curve three's ACESFilmicToneMapping applies.
 *
 * It is duplicated here because the composer tone-maps *every* pixel, background
 * included. A display-space plate colour must therefore be pre-compensated: we
 * solve for the linear value that ACES maps back to #e9ebee. Without that the
 * plate renders ~14 bytes too dark and stops matching the caption contract.
 */
const ACES_IN = [
  [0.59719, 0.35458, 0.04823],
  [0.076, 0.90834, 0.01566],
  [0.0284, 0.13383, 0.83777],
];
const ACES_OUT = [
  [1.60475, -0.53108, -0.07367],
  [-0.10208, 1.10813, -0.00605],
  [-0.00327, -0.07276, 1.07602],
];

function mat3(m, v) {
  return [
    m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
    m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
    m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
  ];
}

function acesToneMap(rgb, exposure = TONE_EXPOSURE) {
  const v = rgb.map((x) => (x * exposure) / 0.6);
  const rrt = mat3(ACES_IN, v).map((x) => {
    const a = x * (x + 0.0245786) - 0.000090537;
    const b = x * (0.983729 * x + 0.432951) + 0.238081;
    return a / b;
  });
  return mat3(ACES_OUT, rrt).map((x) => Math.min(1, Math.max(0, x)));
}

function srgbToLinear(c) {
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}

/** Linear-light values that ACES maps to the given sRGB hex. */
function inverseAces(hex) {
  const target = [(hex >> 16) & 255, (hex >> 8) & 255, hex & 255]
    .map((b) => srgbToLinear(b / 255));
  // Fixed-point iteration. The curve is monotone over our range and converges
  // in a few dozen steps; 500 is a cheap safety cap done once per page load.
  let x = target.slice();
  for (let i = 0; i < 500; i++) {
    const f = acesToneMap(x);
    let delta = 0;
    for (let k = 0; k < 3; k++) {
      const d = (target[k] - f[k]) * 0.5;
      x[k] += d;
      delta += Math.abs(d);
    }
    if (delta < 1e-12) break;
  }
  return x;
}

const BG_LINEAR = inverseAces(COL_BG);

/** Per-renderer PMREM cache; see createStage(). */
const ENV_CACHE = new WeakMap();

/** Linear luminance of the plate; bloom must start above it. */
const BG_LUMINANCE = 0.2126 * BG_LINEAR[0] + 0.7152 * BG_LINEAR[1] + 0.0722 * BG_LINEAR[2];

/** Bloom threshold that is guaranteed to ignore the plate itself. */
export const BLOOM_THRESHOLD = Math.max(0.9, BG_LUMINANCE + 0.2);

/**
 * Linear colour that renders as `hex` after ACES + sRGB. Used for anything that
 * must match the plate contract, notably `scene.background`.
 */
export function plateColor(hex = COL_BG) {
  const lin = inverseAces(hex);
  return new THREE.Color().setRGB(lin[0], lin[1], lin[2], THREE.LinearSRGBColorSpace);
}

/**
 * Build the shared studio environment once per page. The returned `apply(scene)`
 * is called by every shot so lighting stays consistent across the film.
 *
 * The floor is a ShadowMaterial plane: fully transparent except where shadowed,
 * so it catches contact shadow without tinting the silver background.
 */
export function createStage(THREE_NS, renderer, { bg = COL_BG, floor = true } = {}) {
  // The PMREM environment is renderer-wide, not shot-wide. Caching it per
  // renderer means every shot can call createStage() (so files stay
  // self-contained) without paying for six PMREM builds.
  let shared = ENV_CACHE.get(renderer);
  if (!shared) {
    const pmrem = new THREE_NS.PMREMGenerator(renderer);
    pmrem.compileEquirectangularShader();
    const room = new RoomEnvironment();
    const envTex = pmrem.fromScene(room, 0.04).texture;
    room.dispose();
    shared = { pmrem, envTex };
    ENV_CACHE.set(renderer, shared);
  }

  const background = plateColor(bg);

  const apply = (scene, opts = {}) => {
    const {
      key = 1.6,
      rim = 2.0,
      fill = 0.5,
      env = 0.35,
      hemi = 0.35,
      shadowSize = 0.25,
      background: sceneBg = background,
      shadows = true,
    } = opts;

    scene.background = sceneBg;
    scene.environment = shared.envTex;
    scene.environmentIntensity = env;

    // Lights are guarded too: apply() may be called again from a debug/iterate
    // path, and multiplying the rig would silently change exposure.
    if (scene.userData.__mgpLights) return { ...scene.userData.__mgpLights };

    // Add the floor at most once per scene, even if apply() is called twice.
    if (floor && !scene.userData.__mgpFloor) {
      const mat = new THREE_NS.ShadowMaterial({ color: 0x14181f, opacity: 0.2 });
      mat.transparent = true;
      const mesh = new THREE_NS.Mesh(new THREE_NS.PlaneGeometry(20, 20), mat);
      mesh.rotation.x = -Math.PI / 2;
      mesh.position.y = 0;
      mesh.receiveShadow = true;
      mesh.name = "__Floor";
      mesh.userData.__mgpKeep = true;
      scene.add(mesh);
      scene.userData.__mgpFloor = mesh;
    }

    // Warm key from upper-right; the only shadow caster.
    const keyLight = new THREE_NS.DirectionalLight(0xfff2e2, key);
    keyLight.position.set(1.1, 1.7, 1.5);
    keyLight.castShadow = shadows;
    if (shadows) {
      keyLight.shadow.mapSize.set(1024, 1024);
      const d = shadowSize;
      keyLight.shadow.camera.left = -d;
      keyLight.shadow.camera.right = d;
      keyLight.shadow.camera.top = d;
      keyLight.shadow.camera.bottom = -d;
      // The light sits ~2.6 m from the target, so the shadow frustum must span
      // that distance — a far plane of 2.0 m silently clips the shadow.
      keyLight.shadow.camera.near = 0.1;
      keyLight.shadow.camera.far = 8.0;
      keyLight.shadow.bias = -0.0002;
      keyLight.shadow.normalBias = 0.0006;
      keyLight.shadow.radius = 3;
    }
    scene.add(keyLight);

    // Cool rim from behind-left keeps the silhouette off the bright plate.
    const rimLight = new THREE_NS.DirectionalLight(0xcfdcff, rim);
    rimLight.position.set(-1.5, 0.9, -1.5);
    scene.add(rimLight);

    // Low cool fill, just enough to open the shadow side.
    const fillLight = new THREE_NS.DirectionalLight(0xbcd0ff, fill);
    fillLight.position.set(-0.8, -0.6, 1.2);
    scene.add(fillLight);

    // Hemisphere keeps undersides from going black against a white plate.
    const hemiLight = new THREE_NS.HemisphereLight(0xf4f7ff, 0xd6dae1, hemi);
    scene.add(hemiLight);

    scene.userData.__mgpLights = { key: keyLight, rim: rimLight, fill: fillLight, hemi: hemiLight };
    return scene.userData.__mgpLights;
  };

  return { envTex: shared.envTex, pmrem: shared.pmrem, background, apply };
}

/**
 * Composer order: Render -> UnrealBloom -> OutputPass -> FXAA.
 * FXAA must come after OutputPass because it expects sRGB-encoded pixels.
 *
 * `samples` > 0 adds MSAA to the composer's HDR target. The renderer's own
 * `antialias` only affects the default framebuffer, which a composer never
 * draws to directly.
 */
export function makeComposer(THREE_NS, renderer, scene, cam, {
  bloom = 0.35,
  bloomRadius = 0.45,
  bloomThreshold = BLOOM_THRESHOLD,
  fxaa = true,
  samples = 0,
  w,
  h,
} = {}) {
  const size = renderer.getSize(new THREE_NS.Vector2());
  const width = w ?? size.width;
  const height = h ?? size.height;

  const target = new THREE_NS.WebGLRenderTarget(width, height, {
    type: THREE_NS.HalfFloatType,
    samples: Math.max(0, samples),
  });

  const composer = new EffectComposer(renderer, target);
  composer.setSize(width, height);

  composer.addPass(new RenderPass(scene, cam));
  composer.addPass(new UnrealBloomPass(
    new THREE_NS.Vector2(width, height),
    bloom,
    bloomRadius,
    bloomThreshold,
  ));
  composer.addPass(new OutputPass());

  if (fxaa) {
    const pass = new ShaderPass(FXAAShader);
    pass.material.uniforms.resolution.value.set(1 / width, 1 / height);
    composer.addPass(pass);
  }

  return composer;
}
