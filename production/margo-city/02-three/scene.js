/**
 * Shot registry for this production.
 *
 * One continuous drone orbit over the whole film: the camera path is a closed
 * periodic spline over `ctx.total`, so there is no cut and the loop seam is
 * smooth in value and velocity.
 */
import s1 from "./shots/s1.js";

export const shots = { s1 };

export const meta = {
  description: "one continuous drone loop over Margo City (8 story beats)",
};
