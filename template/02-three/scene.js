/**
 * Shot registry for this production.
 *
 * `index.html` (the shared thin loader) reads `timeline.json`, then looks each
 * shot id up here. The key must match `timeline.json`'s `shots[].shot` exactly —
 * a missing key is a hard init error naming the shot, not a silent black frame.
 *
 * Every shot module exports `default { build(THREE, ctx) }` and returns
 * `{ cam, bloom?, bloomRadius?, bloomThreshold? }`.
 */
import s1 from "./shots/s01.js";

export const shots = { s1 };

/** Optional metadata; the loader ignores it. Handy for humans and QA. */
export const meta = {
  description: "one cube on the silver plate",
};
