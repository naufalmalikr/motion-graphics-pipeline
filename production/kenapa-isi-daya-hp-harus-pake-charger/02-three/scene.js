/**
 * Shot registry for "Kenapa isi daya HP harus pake charger?".
 *
 * Eight shots follow the 15 narration sentences: hook (low battery), the cell
 * storing DC, the wall AC, the hypothetical direct connection, the charger as
 * translator, the switching stage and the phone regulator, the taper and the
 * full charge, then the power bank and the loop back to the hook.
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

/** Optional metadata; the loader ignores it. */
export const meta = {
  description: "why a phone needs a charger: AC vs DC, the charger stages, CC/CV",
};
