/**
 * Shot registry for "Udah pakai MCB, kenapa masih kesetrum?".
 *
 * The key must match `timeline.json`'s `shots[].shot` exactly. A missing key is
 * a hard init error naming the shot, not a silent black frame.
 */
import s1 from "./shots/s1.js";
import s2 from "./shots/s2.js";
import s3 from "./shots/s3.js";
import s4 from "./shots/s4.js";
import s5 from "./shots/s5.js";
import s6 from "./shots/s6.js";
import s7 from "./shots/s7.js";

export const shots = { s1, s2, s3, s4, s5, s6, s7 };

/** Optional metadata; the loader ignores it. */
export const meta = {
  description: "MCB vs residual current: house cutaway + product macro set",
};
