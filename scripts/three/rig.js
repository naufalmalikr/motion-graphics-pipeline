/**
 * Camera rig with a fixed framing contract.
 *
 * Units are metres 1:1 — a 0.080 `height` really is an 80 mm object, and the
 * near/far planes match real-world camera distances. `+Z` is the front of the
 * subject; the camera orbits on the XY/YZ sphere around `target`.
 *
 * The lens shift is implemented as a pure pan (camera and look-at move by the
 * same world delta), so the subject keeps its perspective and does not skew —
 * the same look a tilt/shift lens gives in photography.
 */
import * as THREE from "three";

// Defaults only. Framing helpers read the live viewport from `ctx` when it is
// there, so 270×480 QA stills stay correct instead of using 1080×1920 maths.
export const VW = 1080;
export const VH = 1920;

const NEAR = 0.004;
const FAR = 40;

export function vm(ctx) {
  return {
    w: Number.isFinite(ctx?.W) ? ctx.W : VW,
    h: Number.isFinite(ctx?.H) ? ctx.H : VH,
  };
}

/** Distance needed to fit `height` metres into `fill` of the frame height. */
export function fitDistance(height, fill, fovDeg) {
  return height / fill / (2 * Math.tan((fovDeg * Math.PI) / 360));
}

export function rig(ctx, {
  fov = 26, height = 0.080, fill = 0.50,
  az = 0, el = 0, target = [0, 0, 0],
  offsetY = 0, offsetX = 0,
} = {}) {
  const { w: viewW, h: viewH } = vm(ctx);
  // The vertical FOV is the contract, so the perspective camera keeps the frame
  // height; aspect is only used to widen the horizontal field.
  const cam = new THREE.PerspectiveCamera(fov, viewW / viewH, NEAR, FAR);
  const t0 = new THREE.Vector3(...target);
  // Offsets are authored in reference pixels on the 1080x1920 plate. Scaling
  // them by the viewport height makes a 270x480 QA still frame exactly like the
  // final plate instead of shifting the subject by a different fraction.
  const pxScale = viewH / VH;

  const api = {
    cam,
    target: t0,
    /**
     * Re-pose the camera. All arguments are absolute, never deltas: calling
     * this twice with the same numbers must produce the same frame.
     */
    set(az2, el2, fill2 = fill, target2 = t0, offY = offsetY, offX = offsetX) {
      const d = fitDistance(height, fill2, fov);
      const t = target2.clone();
      cam.position.set(
        t.x + Math.sin(az2) * Math.cos(el2) * d,
        t.y + Math.sin(el2) * d,
        t.z + Math.cos(az2) * Math.cos(el2) * d,
      );
      cam.lookAt(t);
      cam.updateMatrixWorld(true);

      if (offX === 0 && offY === 0) return cam;

      // Convert reference pixels to a world pan on the film plane at target depth.
      const halfH = Math.tan((fov * Math.PI) / 360) * d;
      const worldPerPx = (2 * halfH) / viewH;
      const up = new THREE.Vector3(0, 1, 0);
      const forward = new THREE.Vector3().subVectors(t, cam.position).normalize();
      const right = new THREE.Vector3().crossVectors(forward, up).normalize();
      const pan = new THREE.Vector3()
        .addScaledVector(up, -offY * pxScale * worldPerPx)
        .addScaledVector(right, -offX * pxScale * worldPerPx);
      cam.position.add(pan);
      cam.lookAt(t.clone().add(pan));
      return cam;
    },
  };
  api.set(az, el, fill, t0, offsetY, offsetX);
  return api;
}

/** Project a world point to CSS pixels. Matches the render viewport. */
export function project(cam, p, ctx) {
  const { w, h } = vm(ctx);
  const v = new THREE.Vector3(p.x, p.y, p.z).project(cam);
  return { x: (v.x * 0.5 + 0.5) * w, y: (-v.y * 0.5 + 0.5) * h, z: v.z };
}
