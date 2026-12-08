# Checkpoints — {production title}

This file is used by `run.py --pause`. After stage N finishes, `run.py` prints
the matching Gate checklist, waits for the human decision, then writes
`06-output/.checkpoint-N.json`.

**AI cannot hear audio and cannot watch video.**
Gate 1 and Gate 4 must be checked by the human. Never claim a gate passed
without a human who really listened/watched.

The AI main agent is the orchestrator: it dispatches bounded work to subagents,
re-runs the deciding check itself, and runs long stages (render plate,
HyperFrames) in the background. See `AGENTS.md` §1.1–1.3. A backgrounded
`run.py` cannot answer a checkpoint prompt: use `--yes` or `--pause none`, then
let the human decide at the gate.

| Pause | Gate | When |
|---|---|---|
| — | Gate 0 | Before stage 2 (narration/facts/storyboard contract) |
| `--pause 2` | Gate 1 | After audio + alignment |
| `--pause 3` | Gate 2 | After the 3D model |
| `--pause 6` | Gate 3 | After the overlay build |
| `--pause 8` | Gate 4 | After finalization |

`--pause all` stops after all stages 2–8. Stages 4, 5, and 7 have no Gate in
this file; `run.py` uses its built-in summary_line checklist. Gate 0 is not
triggered by `run.py`; check it manually before running stage 2.

## Gate 0 — before stage 2 (production contract)

This gate is not triggered by `run.py --pause`; check it manually before
running stage 2. If anything changes after Gate 0, repeat this check.

- [ ] Narration 150–158 words, approved by the human: sentence 1 is a
      daily-life fact the audience already knows; sentence 2 is the one core
      question; the last sentence is a hanging fragment that sentence 1
      completes on loop.
- [ ] Every number in the narration is in `01-research/facts.md` with the
      RESMI / MEDIA / DIMODELKAN label.
- [ ] The on-screen label plan is written and every label has an anchor word.
- [ ] `01-research/storyboard.md` is filled in: one row per beat (SID, object,
      action, role), the first beat is Hook (it visualizes the known fact and
      the question), the last beat is Loop/Closing, the hook object appears
      again in the last beat, and the last beat mentions the camera/pose
      returning to the first frame (the scene renders N+1; frame N+1 = frame 1).
- [ ] Every beat is detailed enough to picture: which objects appear, how they
      move, what the illustration looks like, which part moves, **where** the
      camera is and where it moves to, and which objects are in the
      **surroundings**. If one beat can still be read as several different
      shots, that beat is not finished.
- [ ] `01-research/caption.txt` follows the pattern fact → question →
      explanation → coda → hashtags, with no follow/like call to action.
- [ ] No forbidden brand word in the narration, caption, labels, cover.
- [ ] The open-source 3D model is recorded in `01-research/models.json`
      (license, author, source, changes) or the scene really only uses
      primitive set pieces.
- [ ] `01-research/spelling.json` contains the terms the TTS often
      mispronounces.
- [ ] `check_narration.py --strict` has been run and its FAIL/WARN read.

Tools (from the repo root):
`.venv/bin/python scripts/check_narration.py --production production/<slug> --strict`,
`.venv/bin/python scripts/check_storyboard.py --production production/<slug> --strict`,
`.venv/bin/python scripts/model_kit.py -p production/<slug> validate`,
`.venv/bin/python scripts/check_brand.py -p production/<slug>`,
`wc -w`, human eyes. FAIL = do not continue to TTS; WARN is not automatically safe.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-05 | — (human approved) | Gate 0 approved via session answer **"Setujui, lanjut TTS"** after the revised 157-word narration. AI evidence: `check_narration.py --strict` 12 ok / 0 warn / 0 fail; `check_storyboard.py --strict` 13 ok / 0 warn / 0 fail; `check_brand.py` clean; `model_kit.py validate` 4 CC0 models. Initials are the human's to add. |

## Gate 1 — after stage 2 (audio + alignment)

Listen to the narration before the expensive render. AI can only check the
numbers and the text of `words.json`; pace, spelling, and pauses must be judged
by a human ear.

- [x] Listen to the narration on a phone, not a laptop speaker.
- [x] Pace feels natural for a ~60-second film.
- [x] Technical terms are pronounced per `01-research/spelling.json` (`{}`; the human accepted the pronunciation without spelling substitutions).
- [x] Pauses between sentences are not too long or cut off.
- [x] The word count of `04-audio/words.json` matches `narration.txt`.
- [x] `words.json` is approved before stage 3.

**Gate 1 verdict (2026-12-05): PASS by the human.** Approved take:
`04-audio/narration-clean.wav`, **64.601 s**, `DUR` **64.901 s**, 157 words.
The human heard the slowed no-spelling bram take and approved the pace; the
65 s exception is recorded above.

Tools: human ear, phone audio player, `04-audio/words.json`.

**Duration deviation (human-approved 2026-12-05):** the material is dense; the
human accepted a final up to **65 s**. `TARGET_DUR` is **64.6**, so `DUR` is
**64.901 s**. `qa_final.py` will report a **WARN** for 62–65 s (not PASS); do
not change the threshold.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-05 | — (AI evidence) | Human approved switching narrator to **edge-tts id-ID-ArdiNeural** after the OpenRouter `bram` take failed at 65.88 s (hard limit 65 s). Take 2: `narration-clean.wav` **59.451 s**, `words.json` **157 words / 16 SIDs**, loudness **−16.2 LUFS**, true peak **−1.5 dBFS**. `check_labels.py --strict` 25 ok / 0 warn / 0 fail; `three_timeline.py --check` PASS (7 shots, 59.751 s). Alignment warnings: 13 Whisper text mismatches (`ELCB`→`LCB`, `Miniature`→`Miniatur`, `korsleting`→"core sliding", `sensasi`→"sensitasi"); the human must listen. Gate 1 human checkbox still open. |
| 2026-12-05 | — (human approved) | Human requested a new **OpenRouter `bram`** take with tightened `spelling.json`: `emcebe`, `geefcei`, `eelcebe`, `ercebeo`, `mili-ampere` (take 3 overall; approved). Result: `narration-clean.wav` **60.817 s**, `DUR` **61.118 s**, loudness **−16.7 LUFS**, true peak **−1.5 dBFS**; `words.json` **157 words / 16 SIDs**; generation `gen-tts-1796485959-SjdNmbLGN0nEWSpBkdAW`. `check_labels.py --strict` 25 ok / 0 warn / 0 fail; `three_timeline.py --check` PASS (7 shots, 61.118 s). Backups: edge take preserved as `narration.backup-1.wav` / `narration-clean.backup-1.wav` (59.451 s clean). Alignment warnings: 33 gaps >0.12 s (max 0.62 s before `GFCI`) and 19 Whisper mismatches; human listening at Gate 1 still open. |
| 2026-12-05 | — (human approved) | Human requested removing **all** spelling (`spelling.json` = `{}`, take 4 overall; approved). Result: `narration-clean.wav` **61.486 s**, `DUR` **61.786 s**, loudness **−16.4 LUFS**, true peak **−1.5 dBFS**; `words.json` **157 words / 16 SIDs**; generation `gen-tts-1796486168-lP6XBDOfDRQJwZ0zYVfL`. `check_labels.py --strict` 25 ok / 0 warn / 0 fail; `three_timeline.py --check` PASS (7 shots, 61.786 s). Backups: edge `backup-1` (59.451 s clean), bram one-word `backup-2` (60.817 s clean). Alignment warnings: 32 gaps >0.12 s (max 0.48 s) and 10 Whisper mismatches; human listening at Gate 1 still open. |
| 2026-12-05 | — (human approved) | Human accepted the no-spelling TTS pronunciation and asked for a slower pace, allowing the final to run up to **65 s**. No new TTS: clean rebuilt from the same `narration.wav` with `TARGET_DUR=64.6`, atempo **1.047×**. Result: `narration-clean.wav` **64.601 s**, `DUR` **64.901 s**, loudness **−16.3 LUFS**, true peak **−1.5 dBFS**; `words.json` **157 words / 16 SIDs**; frames 1947 + guard 1948. `check_labels.py --strict` 25 ok / 0 warn / 0 fail; `three_timeline.py --check` PASS (7 shots, 64.901 s). Backups: edge 59.451 s (`backup-1`), bram one-word 60.817 s (`backup-2`), bram no-spelling fast 61.486 s (`backup-3`). Alignment warnings: 32 gaps >0.12 s (max 0.58 s) and 13 Whisper mismatches; Gate 1 pace check still open. |
| 2026-12-05 | — (human) | **Gate 1 PASS.** The human listened to `06-output/qa/gate1-narration.mp3` (slowed no-spelling bram, 64.601 s), accepted the pronunciation, pace, and pauses, and approved `words.json`. Stage 3 may start. |

## Gate 2 — after stage 3 (author 3D + WebGL stills)

Check the composition before the expensive plate render. AI cannot judge
visual feel; still frames must be seen by a human. Blender only authors the
GLB; the stills come from the real renderer (Chrome + Three.js).

- [x] Open `06-output/qa/preview/contact-sheet.jpg` and 3–5 stills in
      `06-output/qa/preview/`. — human reviewed revision 4 via
      `gate2-review.html` (25 stills 540×960 + 24-tile contact sheet).
- [x] Composition and camera are right; no important part is cropped.
      (approved 2026-12-07; S08 wide keeps the bed at the right edge as
      position context, GFCI touches the left edge by design.)
- [x] Labels and text are not in the top 10% / bottom 20%. If there is an
      exception approved by the human, record its value here and do not claim
      the full safe area. (CAPTION_BOTTOM=300 exception, approved 2026-11-27.)
- [x] Colours and lighting do not make the overlay text hard to read on the
      silver plate (`#e9ebee`). (human approved 2026-12-07; nothing bright or
      busy sits under the caption/label zones in the reviewed beats.)
- [x] `check_parts.py` passes (every required part exists in the GLB).
      — 834 pass / 0 warn / 0 fail, 137/137 mesh objects.
- [x] `qa_three.py` passes with no critical still (no near-black frame).
      — 18/18 stills, 0 critical, tool PASS; `--strict` exits 1 on the 7
      colour advisories only.
- [x] Seam: frame 1 vs guard N+1 are equal and the velocity is continuous.
      Read a sample range with `check_loop.py`. — byte-identical 540×960
      sha256 `1099f8b8458ac7cc4981c8011ad45c7ce89a11afefb9c237aa6539a0f937d4df`;
      velocity still to be read on the rendered plate with `check_loop.py`
      after stage 4.
- [x] Camera travel, camera jumps, flash peaks, and any HUD/child object are
      checked by the human here — no automated tool covers them any more.
      (human approved 2026-12-07.)

Tools (from the repo root):
`.venv/bin/python scripts/check_parts.py --production production/<slug>`,
`.venv/bin/python scripts/qa_three.py --production production/<slug> --strict`,
`.venv/bin/python scripts/check_loop.py --production production/<slug> --range A-B`,
human eyes.

Before stage 5 (encode), `run.py` runs `qa_frames.py` then
`check_loop.py`. Check `06-output/qa/scan.json` and `06-output/qa/seam.json`;
critical suspects or a guard N+1 that differs from frame 1 must be resolved
before encoding:
`.venv/bin/python scripts/qa_frames.py --production production/<slug>`,
`.venv/bin/python scripts/check_loop.py --production production/<slug>`.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-07 | — (human) | **Gate 2 PASS.** The human reviewed revision 4 (`gate2-review.html`, 25 stills 540×960 + 24-tile contact sheet) and approved composition, camera, ammeter readability at 12.5/15.8/16.2 s, the 96° panel cover at 27.0/59.97 s with the 9 cm panel shift, the higher lamp, the closed hook/guard, and the 7 advisories as known/deliberate. Stage 4 (WebGL plate render) authorised. Velocity seam still to be read with `check_loop.py` on the rendered plate. |
| 2026-12-07 | — (AI evidence; human pending) | Gate 3 package **revisi 1**, **not approved**. Stage 4 plate: **1948 frame** (1947 video + guard), 1080×1920, 30 fps, `partial=false`, GTX 1050 Ti, **946 s** (timing **948.1 s**). `qa_frames.py` **0 critical, 0 advisory**; `check_loop.py --strict` **PASS** — frame 1 vs guard max **0**, mean 0.0; steps 1→2 **0.0**, N→1 **0.0**, N−1→N **0.002**. Stage 5: `plate.mp4` h264 1080×1920 30 fps, **1947 packets**, **64.900 s**, 12.6 MB, 49.4 s. Stage 6: build pertama ternyata **template contoh** (headline “EXAMPLE METAL.”, kartu, chip GOLD/BRONZE/SILVER/STEEL, tanpa chip label) — `05-overlay/build.py` diganti build produksi (progress bar + 7 chip dari `labels.json` + caption karaoke, tanpa kartu/headline); `grep -c example index.html` = **0**. `check_labels.py --strict` **25 ok / 0 warn / 0 fail**. Caption **37 blok**, maks **6 kata / 33 karakter**, 0 over-limit, 0 menyeberang kalimat. `hyperframes lint` **0 error / 8 warning** (7 `nested_structure_needs_subcomposition` + 1 `timeline_track_too_dense`; produksi sebelumnya 0/9) — bukan error, tidak diklaim bersih. 7 chip: MCB 8.22–15.14, KORSLETING 15.52–20.08, GFCI 32.94–36.14, ELCB 34.06–36.14, RCBO 35.16–36.66, ARUS BOCOR 37.26–39.86, 30 mA 46.50–48.20; SFX 7 tick + thump 59.98. Snapshot **15 still 1080×1920** (`06-output/qa/gate3-preview/`) + 2 klip uji (`gate3-test-labels.mp4` **31.9–35.8, 3.9 s**, diganti dari 32.5 karena start di tengah caption membuat frame pertama semua emas — artefak backfill `--start` HyperFrames, bukan overlay; `gate3-test-mcb.mp4` 8.0–11.3, 3.3 s). Bukti: `06-output/qa/preview/gate3-review.html`. Gate 3 human checkboxes masih terbuka; stage 7 belum dimulai. |
| 2026-12-07 | — (AI evidence; human pending) | Gate 2 package **revisi 4**, **not approved**. Dua temuan manusia: (1) **ammeter 12.5–15.8 s buram** — sumber meter punya kaca putih alpha 0,20 di depan dial; kaca dibuang, jarum material hitam, kamera S04/S05 dirapatkan 0,20→0,17 m tinggi frame; angka 0–50 dan jarum kini hitam. (2) **tutup box 27.0 s tidak terlihat / box menempel dinding samping** — panel lama: kabinet `x 0.010–0.380`, partisi `x 0.030`, engsel `x 0.011` (2 cm di dalam partisi). Panel digeser **+9 cm** ke arah kasur: kabinet `x 0.100–0.470`, engsel `0.101`, gap **7 cm** ke partisi, **1 cm** ke kasur; tutup dibuka **96°** (ujung clear ±2,2 cm), s2/s3/s7 konsisten; S08 wide **1,12 m** target `x 0.25`, S16 target `x 0.21`. `check_parts.py` **834 pass / 0 warn / 0 fail** (137 mesh objects, 137 required). `qa_three.py` 270×480: **18/18 stills, 0 critical**, PASS; **7 advisory** — 1 `flat_colour` di 20.07 s (globe putih) + 6 `colour_outlier` di 20.07, 23.8, 36.13, 39.7, 42.47, 45.37 s (frame 20.07 kena dua-duanya; state gelap/cutaway/globe); 15.13 s `flat_colour` hilang; `--strict` exit 1 pada advisory ini, bukan still kritis. **Seam:** 540×960 byte-identik sha256 `1099f8b8458ac7cc4981c8011ad45c7ce89a11afefb9c237aa6539a0f937d4df`; 270×480 `780ea0eaa2f830c7f9ee871133a80aae7c70eb5db06bf6df8f6b267a3a1e828a`. `check_labels.py --strict` 25/0/0; `check_storyboard.py --strict` 13/0/0 (storyboard diperbarui: panel +9 cm, tutup 96°, meter 10/40/50 A, S08 wide); `three_timeline.py --check` PASS (7 shots, 64.901 s); `check_brand.py` clean; `model_kit.py validate` 9 model CC0. Gate 2 package: 25 still 540×960 (`gate2-*.png`, termasuk 0.0/2.7/12.5/15.8/16.2/27/59.97/60.25/60.45/64.9), `contact-sheet-key-beats.jpg` 24 tile, `gate2-review.html` dengan dua temuan + bukti. Durasi tetap 64.901 s (WARN di Gate 4, threshold tidak diubah). Human composition/camera/seam checkboxes still open; stage 4 not started. |
| 2026-12-07 | — (AI evidence; human pending) | Gate 2 package **revisi 3**, **not approved**. Tiga temuan manusia diperbaiki: (1) **kotak hitam di tutup** saat 0–6.94 s adalah bezel ammeter panel yang menembus pintu; `Panel_Meter_Body` dimundurkan **28 mm** (`z -0.7914…-0.7047`, pintu belakang `-0.692`, clearance 12,7 mm), kotak hitam hilang di hook/2.7/6.94/guard. (2) **Ammeter** dikalibrasi per tick dial 0–50 A: **10 A** di tick 10 selama S03–S04 (C16 16 A masih aman), lalu **40 A** di 15.8 s dan **50 A** di 16.2 s saat korsleting; sebelumnya jarum sudah ~20 A saat beban normal. (3) **Tutup panel** dibatasi **74,5°** (sebelumnya 112°) supaya tidak berayun menembus dinding partisi; S16 mulai **wide** dengan tutup terlihat di kiri frame dan menutup **59,8–60,8 s** (±1,0 s), bukan 0,4 s, sehingga tidak ada pop. `check_parts.py` **834 pass / 0 warn / 0 fail** (137 mesh objects, 137 required). `qa_three.py` 270×480: **18/18 stills, 0 critical**, tool verdict PASS; **7 advisory** — 2 `flat_colour` di 15.13 s (meter close-up) dan 20.07 s (globe putih), 5 `colour_outlier` di 23.8, 36.13, 39.7, 42.47, 45.37 s (state gelap/cutaway yang disengaja); `--strict` exit 1 pada advisory ini, bukan pada still kritis. **Seam:** frame 1 vs guard N+1 byte-identik 540×960, sha256 `355d8ce737e2718d0cacd97aae835b4e2bb04f6ce631d387f7d2fd77c3ca968c`; 270×480 identik (`9f02ac7c…`). `check_labels.py --strict` 25 ok / 0 warn / 0 fail; `check_storyboard.py --strict` 13 ok / 0 warn / 0 fail (storyboard diperbarui: tutup 74,5°, meter 10 A/50 A, S16 wide); `three_timeline.py --check` PASS (7 shots, 64.901 s); `check_brand.py` clean; `model_kit.py validate` 9 model CC0. Gate 2 package: 24 still 540×960 (`gate2-*.png`, termasuk 0.0/2.7/12.5/15.8/59.97/60.25/60.45/64.9), `contact-sheet-key-beats.jpg` 24 tile, `gate2-review.html` dengan tiga temuan + bukti. Durasi tetap 64.901 s (WARN di Gate 4, threshold tidak diubah). Human composition/camera/seam checkboxes still open; stage 4 not started. |
| 2026-12-07 | — (AI evidence; human pending) | Gate 2 package **revisi 2**, **not approved**. Empat revisi manusia: (1) **tutup panel asli** dipakai sebagai `Panel_Cover`; tertutup di hook/guard, membuka di awal S03 (6.94 s), menutup lagi di S16 (59.97 s) dan terlihat di 60.25 s; (2) **gland kabel dihapus** (1 atas + 4 bawah) — tidak ada lubang hitam/kabel permukaan; (3) shot **8.5–19.4 s memakai MCB di dalam box panel yang sama** (bukan MCB produk), kamera mulai dari tutup, push ke baris MCB, turun ke ammeter panel, naik ke toggle KAMAR untuk trip; (4) **lampu dinaikkan 35 cm** (globe bawah 1.20→1.55 m), kabel/canopy/collar hitam dipotong, kap logam + batang putih tipis; tangan tetap di kap. `check_parts.py` **834 pass / 0 warn / 0 fail** (137 mesh objects, 137 required, termasuk `Panel_Cover`). `qa_three.py` 270×480: **18/18 stills, 0 critical**, tool verdict PASS; **7 advisory** — 2 `flat_colour` di 15.13 s (meter close-up) dan 20.07 s (globe putih), 5 `colour_outlier` di 23.8, 36.13, 39.7, 42.47, 45.37 s (state gelap/cutaway yang disengaja); `--strict` exit 1 pada advisory ini, bukan pada still kritis. **Seam:** frame 1 vs guard N+1 byte-identik 540×960, sha256 `e70b0f761902e6228f65c93ae297657d6d954b277d7e934d1d3e8a94f76b74ca`; 270×480 identik (`6af95237…`). `check_labels.py --strict` 25 ok / 0 warn / 0 fail; `check_storyboard.py --strict` 13 ok / 0 warn / 0 fail (storyboard diperbarui: tutup panel, lampu tinggi, MCB di box); `three_timeline.py --check` PASS (7 shots, 64.901 s); `check_brand.py` clean; `model_kit.py validate` 9 model CC0. Gate 2 package: 24 still 540×960 (`gate2-*.png`), `contact-sheet-key-beats.jpg` 24 tile, `gate2-review.html` dengan empat revisi. Durasi tetap 64.901 s (WARN di Gate 4, threshold tidak diubah). Human composition/camera/seam checkboxes still open; stage 4 not started. |
| 2026-12-07 | — (AI evidence; human pending) | Gate 2 package final, **not approved**. Real CC0 assets: MCB 2P, RCD 2P 40 A 30 mA, RCBO, 6-way panel, 0–50 A meter, single bed, human hand — **9 models** validated; **no surface cables anywhere** (house wiring is in the wall); GFCI = real MCB body + test button, ELCB = real RCD, RCBO = real RCBO. `check_parts.py` **828 pass / 0 warn / 0 fail** (136 mesh objects, 136 required). `qa_three.py` 540×960: **18/18 stills, 0 critical**, tool verdict PASS; **4 advisory colour outliers** at 23.8, 39.7, 42.47, 45.37 s (deliberate dark/cutaway states, not black frames) — `--strict` exits 1 on those advisories, not on a critical still. **Seam:** frame 1 vs guard N+1 byte-identical at 540×960, sha256 `d9a45caae2dfcc6322038abe85572dde1a519349a11e7a8b9728954f2af8c547`; preview 270×480 also identical (`3be367f9…`). Fixed s7 missing `castShadow=false` on lamp/sleeve that caused a visible shadow pop at the seam. `check_labels.py --strict` 25 ok / 0 warn / 0 fail; `check_storyboard.py --strict` 13 ok / 0 warn / 0 fail; `three_timeline.py --check` PASS (7 shots, 64.901 s); `check_brand.py` clean. **Still review:** 32/34.5 GFCI label dark and centered, ELCB ratings clean; 45.4 gold line vs flat blue neutral through toroid (no earth path); 47 red toroid reads as a ring; 49.7 one red lever, yellow flag, no white flare; 55 real Mint hand + cuff with a graphic drop shadow, no cross, ELCB and RCBO faces readable; left GFCI intentionally cropped. Known limits at 540: toroid rear arc hidden by the real shell, 3–4 winding turns, graphic drop shadow (no back wall). Human composition/camera/seam checkboxes still open; stage 4 not started. |
| 2026-12-06 | — (AI evidence; human pending) | Gate 2 package revised, **not approved**. Real CC0 assets: MCB 2P, RCBO, 6-way panel, 0–50 A meter, single bed, human hand; 8 models validated. `check_parts.py` **1074 pass / 0 warn / 0 fail** (177 mesh objects, 177 required). `qa_three.py` 540×960: **18/18 stills**, **0 critical**, 5 advisory colour outliers (23.8, 36.13, 39.7, 42.47, 45.37 s) — intentional dark/open states, not black. **Seam:** frame 1 vs guard N+1 byte-identical, sha256 `18ea9ba58b23c538e4bebcb8de4e9d534af4fe6967b03fdd48e2dabedbf56e22`; velocity is zero on both sides (static hook hold); full `check_loop.py` runs after stage 4. **Still review:** ammeter needle pivots at the lower bearing; MCB trip at 19.4 s shows toggles down and needle near 50 A; panel cable enters the rightmost gland; RCBO cutaway has a flush window frame, solid shell, dark ferrite toroid, copper winding, two conductors, dark plunger, solenoid, red trip flag and dropping lever; toroid/winding turns red at 30 mA. Known limits at 540: the housing right wall hides the toroid rear arc; only 3–4 winding turns resolve; minor cut-edge slivers may show; 45.4 s bar has ~23 px right margin; 55 s ELCB has ~9 px left margin. Evidence: `06-output/qa/preview/contact-sheet.jpg`, `contact-sheet-key-beats.jpg`, `gate2-*.png` (16), `gate2-review.html`. `check_labels.py --strict` 25 ok / 0 warn / 0 fail; `check_storyboard.py --strict` 13 ok / 0 warn / 0 fail; `three_timeline.py --check` PASS (7 shots, 64.901 s); `check_brand.py` clean. **Camera deviations to approve:** (1) s1 starts at the bedroom hook, pans to the living-room trip, returns to the hook; (2) s4 holds a wide ~1.4 s then dollies GFCI → ELCB → RCBO (a single wide makes each device ~9% frame height in 9:16; close-ups are 23–29%); (3) s6 tracks MCB → GFCI → ELCB → RCBO instead of a frontal wide of all four. Human composition/camera checkboxes still open; stage 4 not started. |
| 2026-12-07 | — (AI evidence; human pending) | **Gate 2 refactor v2, not approved by a second human pass.** Real CC0 living room: sofa, coffee table, laptop, TV, TV cabinet, AC, rice cooker (7 Mint models; total **16 CC0**), TV rotated so the screen faces the room, ammeter dial repainted **0–25 A** (step 5, red 20 A), S15 static RCBO close-up (frame height 0.15 m), S16 cover closes 59.96–61.22 s then pans to the living room at 62.35–63.75 s, hand-only yellow flash (no full-screen flash). `check_parts.py` **696 pass / 0 warn / 0 fail** (114 mesh objects). `qa_three.py`: 18/18 stills, 0 critical, **5 advisory** (1 flat + 4 colour outliers, deliberate); `--strict` exits 1 on the advisories only. Seam 540×960 byte-identical, sha256 (rendered plate guard f1948 = f0001, max 0). `check_storyboard.py --strict` 13/0/0; `three_timeline.py --check` PASS (7 shots, 64.901 s); `check_brand.py` clean. The human has not separately re-approved this refactor at Gate 2; the v2 Gate 4 review carries the composition/camera/seam decision. |

## Gate 3 — after stage 6 (overlay build)

Check the overlay before the final render. Label timing must follow the anchor
word, not a hardcoded second.

- [x] `check_labels.py --strict` has passed (run.py runs it before the overlay build).
- [x] Open the overlay/preview in HyperFrames.
- [x] A label appears exactly when its anchor word is spoken, not earlier.
- [x] Caption is at most 6 words / 34 characters per block.
- [x] No caption or label overlaps another.
- [x] 3-second test render: caption and labels move along.
- [x] Listen to the default SFX in `05-overlay/music.json`: the label tick
      does not collide with the narration, the punchline thump is not too loud.
- [x] `hyperframes lint` reports no error.

Tools (from the repo root):
`.venv/bin/python scripts/check_labels.py --production production/<slug> --strict`,
`hyperframes preview`, `hyperframes lint`, 3-second test render.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-07 | — (human) | **Gate 3 PASS.** Human reviewed `06-output/qa/preview/gate3-review.html` (15 stills 1080×1920 + 2 test clips 31.9–35.8 s / 8.0–11.3 s, 7 chip table, measured checks) and approved: chip timing follows the anchor word, no overlap with tools/meter/caption, caption 6 words / 34 chars unchanged, SFX tick/thump placement, and `hyperframes lint` 0 errors. Stage 7 (HyperFrames render) authorised. Stage 7 and Gate 4 remain. |

## Gate 4 — after stage 8 (finalization)

Watch the final film twice. Once for hook/tempo, once for loop, numbers,
caption, and cover.

- [ ] Watch `06-output/film-final.mp4` twice, all the way through.
- [ ] The fact + question hook lands; it is not a title or a greeting.
- [ ] Loop: the hanging last sentence is completed by the first sentence.
- [ ] SFX do not mask consonants and nothing is out of place.
- [ ] Loudness −16 LUFS ±1 and true peak ≤ −1.5 dBTP.
- [ ] Every on-screen number is in `01-research/facts.md` with a source label.
- [ ] Cover and posting caption have been checked at small size.
- [ ] `qa_final.py --sync --colour` has been run and its result read.

Tools (from the repo root):
`.venv/bin/python scripts/qa_final.py --production production/<slug> --sync --colour`,
`ebur128`, human ears and eyes.

Without `--colour` or `--sync`, `qa_final.py` prints **PASS (partial)** —
final colour vs plate and/or word sync have not been checked. Do not write a
full PASS or assume the colour was checked.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-07 | — (AI evidence; human pending) | **Gate 4 package, not approved.** Stage 7: HyperFrames render **1947 frames**, h264 1080×1920 30 fps, **64.900 s**, 70.95 s; `film-silent.mp4` 22.9 MB. Stage 8: `film-final.mp4` **25,556,249 B**, 1947 frames, 64.900 s, aac 48 kHz mono; `v1.mp4` hardlink; `v1-phone.mp4` 720×1280; `cover.jpg` 1080×1920; `caption.txt` with **9 model credits**; `history.md` v1 row. `ebur128`: **−16.1 LUFS**, TP **−1.5 dBTP**. `qa_final.py --sync --colour` verdict **WARN** (exit 0): format WARN (64.90 s outside 58–62 s, under 65 s — approved exception, threshold unchanged); caption_crops **2 suspects** — `hook` 0.95 s (hook block mid fade-out, ends 1.08 s; text y 1557–1620 inside band) and `silence` 64.75 s (no text, only bed/blanket texture) — both re-checked by eye as tool false positives. Sync PASS: 155 compared / 157 words, median 0.0 s, p95 0.06 s, max 0.26 s. Colour PASS: mean 0.93 / max 1.2. Frame scan: 1948 frames, 0 suspects, 0 critical. `report.md` filled with measured numbers; `-nomusic` not created (no music). Human still must watch twice, check hook/loop/SFX/numbers/cover, and decide Gate 4. |
| 2026-12-07 | — (AI evidence; human pending) | **Gate 4 package v2 (refactor), not approved.** Plate WebGL **1948 frame** (1947 video + guard), 1080×1920, 30 fps, `partial=false`, GTX 1050 Ti, **1074.15 s**; `qa_frames.py` **0 critical / 0 advisory**; `check_loop.py --strict` **PASS** — frame 1 vs guard max **0**, mean 0.0, steps 1→2 / N→1 / N−1→N **0.0**. Stage 5 `plate.mp4` **1947 packets**, **64.900 s**, 11.5 MB, 47.86 s. Stage 6 overlay 37 blok caption, `check_labels.py --strict` **25 ok / 0 warn / 0 fail**, `hyperframes lint` **0 error / 8 warning**; SFX **10 cue** (7 tick + 2 zap tangan + 1 thump). Stage 7 HyperFrames **1947 frame**, 64.900 s, 82.27 s. Stage 8 `film-final.mp4` **22,818,155 B**, 1947 frame, aac 48 kHz mono; `v2.mp4` hardlink, `v2-phone.mp4` 720×1280, `cover.jpg`, `caption.txt` **16 kredit model**, `history.md` v2. `ebur128`: **−16.1 LUFS**, TP **−1.5 dBTP**. `qa_final.py --sync --colour` **WARN** (exit 0) — hanya format/durasi 64.90 s di luar 58–62 s (masih <65 s, pengecualian disetujui; threshold tidak diubah); caption crops **0 suspect**, sync PASS median 0.0 / p95 0.06 / max 0.15, colour PASS mean 0.94 / max 1.11. `check_parts.py` **696 pass / 0 warn / 0 fail** (114 mesh objects). `qa_three.py` 18/18 stills, 0 critical, 5 advisory; `check_storyboard.py --strict` 13/0/0; `check_brand.py` clean; `model_kit.py validate` 16 model CC0. **Flash kuning hanya mesh tangan** — tidak ada flash layar penuh/strobe (permintaan manusia). Human still must watch twice, check hook/loop/SFX/numbers/cover, dan memutuskan Gate 4. |
| 2026-12-08 | — (AI evidence; human pending) | **Gate 4 package v3, not approved.** TV/laptop still approved by the human after five still revisions; full render authorised. Plate WebGL **1948 frame** (1947 video + guard), 1080×1920, 30 fps, `partial=false`, GTX 1050 Ti, **966.0 s**; `qa_frames.py` **0 critical / 0 advisory**; `check_loop.py --strict` **PASS** — frame 1 vs guard max **0**, mean 0.0, steps 1→2 / N→1 / N−1→N **0.0**; frame 1 pixel-identical to the approved still. Stage 5 `plate.mp4` **1947 packets**, **64.900 s**, 41.79 s. Stage 6 overlay 37 blok caption, `check_labels.py --strict` **25 ok / 0 warn / 0 fail**, `hyperframes lint` **0 error / 8 warning**; SFX **10 cue** (7 tick −8 dB + 2 zap −6 dB + 1 thump −8 dB); v2→v3 waveform differs only at cue windows, largest at 20.50 s. Stage 7 HyperFrames **1947 frame**, 64.900 s, 72.33 s. Stage 8 `film-final.mp4` **22,821,832 B**, 1947 frame, aac 48 kHz mono; `v3.mp4` hardlink, `v3-phone.mp4` 720×1280, `cover.jpg`, `caption.txt` **16 kredit model**, `history.md` v3. `ebur128`: **−16.1 LUFS**, TP **−1.5 dBTP**. `qa_final.py --sync --colour` **WARN** (exit 0) — hanya format/durasi 64.90 s di luar 58–62 s (masih <65 s, pengecualian disetujui; threshold tidak diubah); caption crops **0 suspect**, sync PASS median 0.0 / p95 0.06 / max 0.26 (154/157 banding), colour PASS mean 0.93 / max 1.11. `check_parts.py` **702 pass / 0 warn / 0 fail** (115 mesh objects). `qa_three.py` 18/18 stills, 0 critical, 5 advisory; `check_storyboard.py --strict` 13/0/0; `check_brand.py` clean; `model_kit.py validate` 16 model CC0. **Flash kuning hanya mesh tangan** — tidak ada flash layar penuh/strobe. Human still must watch twice, check hook/loop/SFX/numbers/cover/TV/laptop, dan memutuskan Gate 4. |
