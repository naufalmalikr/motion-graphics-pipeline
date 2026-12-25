/**
 * Shot registry for this production.
 *
 * `index.html` reads `timeline.json`, then looks each shot id up here. The key
 * must match `timeline.json`'s `shots[].shot` exactly.
 */
import s1 from "./shots/s1.js";
import s2 from "./shots/s2.js";
import s3 from "./shots/s3.js";
import s4 from "./shots/s4.js";
import s5 from "./shots/s5.js";
import s6 from "./shots/s6.js";
import s7 from "./shots/s7.js";
import s8 from "./shots/s8.js";

export const shots = { s1, s2, s3, s4, s5, s6, s7, s8 };

export const meta = {
  description:
    "cutaway bedroom, indoor/outdoor split, component bench, outdoor loop",
};
