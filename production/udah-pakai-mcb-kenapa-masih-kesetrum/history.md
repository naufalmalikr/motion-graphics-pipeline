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
| 1 | 2026-12-07 | 64.90 s | 157 | finalize |  | film-final.mp4, udah-pakai-mcb-kenapa-masih-kesetrum-v1.mp4, udah-pakai-mcb-kenapa-masih-kesetrum-v1-phone.mp4, cover.jpg, caption.txt | I=-16.1 LUFS, TP=-1.5 dBTP; music: no; phone 720x1280 |
| 2 | 2026-12-07 | 64.90 s | 157 | finalize |  | film-final.mp4, udah-pakai-mcb-kenapa-masih-kesetrum-v2.mp4, udah-pakai-mcb-kenapa-masih-kesetrum-v2-phone.mp4, cover.jpg, caption.txt | I=-16.1 LUFS, TP=-1.5 dBTP; music: no; phone 720x1280 |
| 3 | 2026-12-08 | 64.90 s | 157 | v3: TV/laptop screen fixes, S08 10 A, S15 closed body, SFX gains |  | film-final.mp4, udah-pakai-mcb-kenapa-masih-kesetrum-v3.mp4, udah-pakai-mcb-kenapa-masih-kesetrum-v3-phone.mp4, cover.jpg, caption.txt | I=-16.1 LUFS, TP=-1.5 dBTP; music: no; phone 720x1280 |
