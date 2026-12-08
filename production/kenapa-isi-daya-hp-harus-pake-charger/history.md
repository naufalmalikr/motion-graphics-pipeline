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
| 1 | 2026-12-04 | 60.40 s | 158 | finalize |  | film-final.mp4, kenapa-isi-daya-hp-harus-pake-charger-v1.mp4, kenapa-isi-daya-hp-harus-pake-charger-v1-phone.mp4, cover.jpg, caption.txt | **VOID — Gate 1 rejected take-1 pronunciation; rebuilt after take-2 approval**; I=-16.1 LUFS, TP=-1.9 dBTP; music: no; phone 720x1280 |
| 2 | 2026-12-04 | 60.40 s | 158 | finalize |  | film-final.mp4, kenapa-isi-daya-hp-harus-pake-charger-v2.mp4, kenapa-isi-daya-hp-harus-pake-charger-v2-phone.mp4, cover.jpg, caption.txt | I=-16.2 LUFS, TP=-1.9 dBTP; 1812f; QA WARN caption-crops (false positive); music: no; phone 720x1280 |
