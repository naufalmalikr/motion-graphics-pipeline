/**
 * Shot registry for this production.
 *
 * `index.html` (the shared thin loader) reads `timeline.json`, then looks each
 * shot id up here. The keys must match `timeline.json`'s `shots[].shot` exactly
 * — a missing key is a hard init error naming the shot, not a silent black
 * frame.
 *
 * Every shot module exports `default { build(THREE, ctx) }` and returns
 * `{ cam, bloom?, bloomRadius?, bloomThreshold? }`.
 *
 * The six shots follow the 15-beat storyboard: hook (outdoor), cause (wall +
 * both air paths), mechanism cutaway, evaporator → compressor → discharge,
 * condenser → expansion valve, effect → loop back to the opening pose.
 */
import s1 from "./shots/s1.js";
import s2 from "./shots/s2.js";
import s3 from "./shots/s3.js";
import s4 from "./shots/s4.js";
import s5 from "./shots/s5.js";
import s6 from "./shots/s6.js";

export const shots = { s1, s2, s3, s4, s5, s6 };

/** Optional metadata; the loader ignores it. Handy for humans and QA. */
export const meta = {
  description: "window AC: hot back, cold front, refrigerant loop",
};
