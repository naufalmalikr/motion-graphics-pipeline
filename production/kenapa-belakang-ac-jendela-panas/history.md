# Production version history

One row = one finalization. Written automatically by
`scripts/06_finalize.sh` via `scripts/history.py`; do not delete old rows.
The version is pinned through `VERSION` in `job.env` (finalizing again
updates the same row), or raised automatically from the last version + 1.

- **Duration** and **Words** are measured, not estimated.
- **Judge score** is filled from the latest `06-output/judge/judge-v<N>.json`
  (content / technical average + verdict); empty if not scored yet.
- **Output** is the file in `06-output/` produced by that version.
- `RIWAYAT_CATATAN` fills the **Changes** column at finalization
  (default: `finalize`).

| Version | Date | Duration | Words | Changes | Judge score | Output | Notes |
|---:|---|---:|---:|---|---|---|---|
| 1 | 2026-11-30 | 60.40 s | 151 | finalize |  | film-final.mp4, kenapa-belakang-ac-jendela-panas-v1.mp4, kenapa-belakang-ac-jendela-panas-v1-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; music: no; phone 720x1280 |
| 2 | 2026-11-30 | 60.40 s | 151 | fix S02-S04 side orbit (138->120 deg); re-render f133-462 |  | film-final.mp4, kenapa-belakang-ac-jendela-panas-v2.mp4, kenapa-belakang-ac-jendela-panas-v2-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; music: no; phone 720x1280 |
| 3 | 2026-12-01 | 60.40 s | 151 | silver plate #e9ebee; sentence-safe 40-block caption; bronze spoken word + 6 px outline; card without kicker; full-word chips |  | film-final.mp4, kenapa-belakang-ac-jendela-panas-v3.mp4, kenapa-belakang-ac-jendela-panas-v3-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; music: no; phone 720x1280 |
| 4 | 2026-12-01 | 60.40 s | 151 | swap karaoke caption: bronze unspoken, gold spoken (pipeline contract) |  | film-final.mp4, kenapa-belakang-ac-jendela-panas-v4.mp4, kenapa-belakang-ac-jendela-panas-v4-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; music: no; phone 720x1280 |
| 5 | 2026-12-01 | 60.40 s | 151 | refactor refrigerant loop: one connected circuit with headers, smooth spline tubing, obsidian flow arrows, per-part held camera, lifting lid removed, 12-frame empty gap at 47.0 s fixed |  | film-final.mp4, kenapa-belakang-ac-jendela-panas-v5.mp4, kenapa-belakang-ac-jendela-panas-v5-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; music: no; phone 720x1280 |
| 6 | 2026-12-01 | 60.40 s | 151 | move the S05 explanatory card off the cutaway: it ended 0.35 s after the camera cut and covered the discharge pipe (same plate as v5) |  | film-final.mp4, kenapa-belakang-ac-jendela-panas-v6.mp4, kenapa-belakang-ac-jendela-panas-v6-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; music: no; phone 720x1280 |
| 7 | 2026-12-01 | 60.40 s | 154 | narration revision: S01 `dan`→`maka`; S15 ends `yang jika kamu` to hand off to S01 on loop; same cutaway, full plate re-render with new timing |  | film-final.mp4, kenapa-belakang-ac-jendela-panas-v7.mp4, kenapa-belakang-ac-jendela-panas-v7-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; music: no; phone 720x1280 |
