# Performance — {video title}

Updated: YYYY-MM-DD

Fill in this file **after the film is published**, using real numbers from the
platform dashboard. This is a record, not a target. Do not promise views in the
narration, caption, or report.

Compare a film only at the **same age**: 24 hours with 24 hours, 7 days with
7 days, 30 days with 30 days. A 7-day number placed next to another film's
30-day number means nothing.

| Platform | Published | Views 24h | Views 7d | Views 30d | Avg watch | Retention | Saves | Shares | Comments | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |  |  |
|  |  |  |  |  |  |  |  |  |  |  |

<!--
How to fill in:
- One row = one platform for this production. Example: TikTok, Instagram
  Reels, YouTube Shorts.
- Published: upload date, format YYYY-MM-DD (2026-11-27). Used to compute the
  age of the data.
- Views 24h / 7d / 30d: the snapshot number at that age. "1.2k", "12,3k",
  "1,5jt" are allowed; "-" if there is none yet. Do not put a 30-day number in
  a 7-day column.
- Avg watch: "42 s" or "70%". Pick one unit and use it consistently across the
  whole table.
- Retention: average watch time as a percentage of film duration ("85%").
- Saves / Shares / Comments: raw numbers ("210", "1,2k", "-").
- Notes: one short sentence, e.g. "strong hook" or "caption spelling
  mistake".
- "Updated" above is the date the numbers were taken. If filled in, the script
  computes data age from this date; if empty, today is used.
- Delete the still-empty example rows after the table is filled in. Rows
  without numbers (empty or all "-") are ignored by the script.
-->

## How to read it

- **Retention** = average watch time divided by film duration. Retention above
  **100%** means some viewers replayed it (loop). That is not an error and not
  a reason to change the formula.
- **Avg watch** is written in **seconds** (`42 s`) or **percent** (`70%`),
  pick one for the whole table and do not mix. If it is written in seconds,
  the script can convert it to percent once the film duration is known from
  `job.env` or `words.json`; if the duration is unknown, the value stays in
  seconds and is not used to compare percentages.
- **Views** is a snapshot number. A column that is not filled in gets `-`; do
  not copy a 30-day number into a 7-day column just to make the table look
  full.
- **Data age** is computed from `Published` to `Updated` (or today). The
  script separates the 24-hour, 7-day, and 30-day rankings so the comparison
  is fair.
- The numbers here are used to choose the next topic, not to promise the
  performance of a new film.
