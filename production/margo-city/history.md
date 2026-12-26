# Production version history

One row = one finalization. Written automatically by
`scripts/06_finalize.sh` via `scripts/history.py`; do not delete old rows.
The version is pinned through `VERSION` in `job.env` (finalizing again
updates the same row), or raised automatically from the last version + 1.

- **Duration** and **Words** are measured, not estimated.
- **Output** is the file in `06-output/` produced by that version.
- `RIWAYAT_CATATAN` fills the **Changes** column at finalization
  (default: `finalize`).

| Version | Date | Duration | Words | Changes | Output | Notes |
|---:|---|---:|---:|---|---|---|
| 1 | 2026-12-26 | 75.30 s | 164 | finalize | film-final.mp4, margo-city-v1.mp4, margo-city-v1-phone.mp4, cover.jpg, caption.txt | I=-16.3 LUFS, TP=-1.8 dBTP; music: no; phone 720x1280 |
