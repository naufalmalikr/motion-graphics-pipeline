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
| 2026-12-14 | M | Narration/storyboard re-checked after S04/S15 edits; `check_narration --strict` PASS with 1 pace warning; storyboard 13 OK. |

## Gate 1 — after stage 2 (audio + alignment)

Listen to the narration before the expensive render. AI can only check the
numbers and the text of `words.json`; pace, spelling, and pauses must be judged
by a human ear.

- [ ] Listen to the narration on a phone, not a laptop speaker.
- [ ] Pace feels natural for a short explainer (normal ≤60 s; slower allowed with approval).
- [ ] Technical terms are pronounced per `01-research/spelling.json`.
- [ ] Pauses between sentences are not too long or cut off.
- [ ] The word count of `04-audio/words.json` matches `narration.txt`.
- [ ] `words.json` is approved before stage 3.

Tools: human ear, phone audio player, `04-audio/words.json`.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-14 | M | Take 4 approved in chat: `04-audio/narration-clean.wav` 70.858 s (1.05x), 155 words, 15 sentences; S04/BLDC/S15/IPM confirmed; `words.json` approved for stage 3. |

## Gate 2 — after stage 3 (author 3D + WebGL stills)

Check the composition before the expensive plate render. AI cannot judge
visual feel; still frames must be seen by a human. Blender only authors the
GLB; the stills come from the real renderer (Chrome + Three.js).

- [ ] Open `06-output/qa/preview/contact-sheet.jpg` and 3–5 stills in
      `06-output/qa/preview/`.
- [ ] Composition and camera are right; no important part is cropped.
- [ ] Labels and text are not in the top 10% / bottom 20%. If there is an
      exception approved by the human, record its value here and do not claim
      the full safe area.
- [ ] Colours and lighting do not make the overlay text hard to read on the
      silver plate (`#e9ebee`).
- [ ] `check_parts.py` passes (every required part exists in the GLB).
- [ ] `qa_three.py` passes with no critical still (no near-black frame).
- [ ] Seam: frame 1 vs guard N+1 are equal and the velocity is continuous.
      Read a sample range with `check_loop.py`.
- [ ] Camera travel, camera jumps, flash peaks, and any HUD/child object are
      checked by the human here — no automated tool covers them any more.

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
| 2026-12-17 | M | Gate 2 approved in chat on v25 / r7 evidence (PUBLISH 88, 0 critical / 0 advisories); optional polish notes at 17.5 s (S05 framing) and 48.2 s (faint pale-blue dot) not applied; storyboard/Gate 2 checklist accepted as-is. Pre-gate judge rounds 1–7: FIX 55 → FIX 72 → PUBLISH 78 → PUBLISH 82 → PUBLISH 85 → PUBLISH 86 → PUBLISH 88 (rounds 6 and 7 at explicit human approval; r7 on v25: keyakinan_lanjut 88, content avg 8.0, technical avg 8.0; optional polish notes at 17.5 s and 48.2 s; Gate 3/4 checks remain). Manual corrections applied and re-authored (Blender 5.3.1): pipe trunking hidden, external thermistor hidden with S12 signal from indoor panel box, wall cut edge 0.10 m, manual outdoor wall plate/drip tray/bracket gear removed, outdoor unit moved flush to exterior wall on its own model bracket, BLDC compressor inside ghosted cabinet. r6 suggestions actioned (v21): `Outdoor_Pipe_A/B/Insulation` hidden in s8; S05/S3 tightened on the inverter board (board 35.4% frame height vs 12.7%, safe areas kept); per-shot exposure multipliers (hook 0.49, s2 1.00, s3 1.75, s4 1.20, s5 1.85, s6 0.55→0.95, s7/s8 wide 1.12→hook 0.49) give 0 colour advisories without loosening thresholds; S04 kept per Gate 1 and recorded as deviation; hook playback human, label preview Gate 3, formal loop check after stage 4. Manual fix after human review of f0277 (S03 9.2 s): model pipe stubs `Outdoor_Pipe_A/B/Insulation` and `Wall_Pipe_Hole` were still visible and floating below-left of the outdoor unit; now hidden in s2 via `OUTDOOR_HIDE_EXACT` (`qa-three-v22.log`, still `verify-f0277-s03-corner.png`). Second manual fix after human review of f1968 (S15 65.6 s): `Indoor_LED` (green) and `Indoor_Display` (cyan) floated in front of the indoor unit's sloped top; moved down onto the flat front face (author.py, re-exported `scene.glb`/`parts.json`, `author-v23.log`), now flush; `qa_three --strict` v23 PASS, 0 advisories (`qa-three-v23.log`), `check_parts` v23 PASS, still `verify-f1968-s15-wall.png`; seam stills rechecked (mean 0.1009/255, max 10, 1 px >8 at 270×480). Human review v24/v25: the "hanging copper pipe" in f0277/f1968 was the authored `Unit_Outdoor_Seam` bar floating off the cabinet corner; removed from the model and s2/s7/s8 (s2 now pulses the red outdoor LED only). `Indoor_LED` removed and `Indoor_Display` glow dropped (dark panel only) across s1/s6/s7/s8; storyboard S01–S02/S03/S12–S13/S15 updated. `Unit_Outdoor_LED` moved flush onto the front face (it floated 3.4 cm off in the S15 side view). Re-authored Blender 5.3.1 (`author-v24.log`, `author-v25.log`; GLB 169 mesh objects, 90 required). `qa_three --strict` v24 PASS 0 adv; v25 first run hit a transient black guard frame (f2139 near_black), rerun `qa-three-v25b.log` PASS 0 advisories (median RGB [140.4, 140.1, 141.7]); `check_parts` v25 PASS, `check_storyboard --strict` 13 ok, `check_labels --strict` 27 ok, `check_brand` clean; seam stills v25 mean 0.1008/255 max 8, 0 px >8, 18 px >4. `check_parts` v21 1038 pass / 0 warn / 0 fail; `qa_three --strict` v20/v21 PASS (17/17 stills, 0 critical, dark ratio max 0.001, 0 colour advisories, median RGB [136.5, 141.2, 141.3]); `check_labels --strict` 27 ok / 0 warn / 0 fail; `check_storyboard --strict` 13 ok; `check_narration --strict` 11 ok / 2 warn (duration estimate and syllable density, unchanged); `check_brand` clean. Seam stills v21: frame 1 vs last video mean 0.1009/255 (max 8, 0 px >8, 18 px >4), frame 1 vs guard 0.1009 (max 8, 0 px >8, 18 px >4); one-frame steps max 1–4. Formal `check_loop.py --strict` runs after stage 4 renders plate frames. |


Post-Gate 2 / stage 4 verification (2026-12-17): full plate render finished `stage4-plate-20261217.log` (2139 frames: 2138 video + guard, 1080×1920, 30 fps, manifest `partial=false`, 573.5 s). `qa_frames.py` first scan found 1 critical frame `f_0104.png` near-black (mean 0.0, dark_ratio 1.00; same transient black-frame flake seen on v25 guard f2139); `f_0104` was re-rendered with `02_render_plate.sh --range 104-104` (old frame archived to `03-plate.old/20261217T062516Z/`; new mean 139.671, manifest same scene, `partial=false`). Re-scan `qa-frames-stage4-after-repair.log`: 2139 frames, 0 suspects / 0 critical / 0 advisory (`06-output/qa/scan.json`). Formal `check_loop.py --strict` (`check-loop-strict-stage4-after-repair.log`): frame 1 vs guard 2139 max 0, mean 0.0, p99.9 0.0; steps 1→2 0.0, N→1 0.103, N−1→N 0.0; verdict PASS, 0 warning (`06-output/qa/seam.json`).

Check the overlay before the final render. Label timing must follow the anchor
word, not a hardcoded second.

- [ ] `check_labels.py --strict` has passed (run.py runs it before the overlay build).
- [ ] Open the overlay/preview in HyperFrames.
- [ ] A label appears exactly when its anchor word is spoken, not earlier.
- [ ] Caption is at most 6 words / 34 characters per block.
- [ ] No caption or label overlaps another.
- [ ] 3-second test render: caption and labels move along.
- [ ] Listen to the default SFX in `05-overlay/music.json`: the label tick
      does not collide with the narration, the punchline thump is not too loud.
- [ ] `hyperframes lint` reports no error.

Tools (from the repo root):
`.venv/bin/python scripts/check_labels.py --production production/<slug> --strict`,
`hyperframes preview`, `hyperframes lint`, 3-second test render.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-17 | M | Gate 3 approved in chat ("Approved.") on r2 evidence (judge-gate3 PUBLISH 90); human watched preview/3-second test clips and accepted SFX cues. Pre-gate `judge-gate3`: r1 PUBLISH 86 → r2 PUBLISH **90** (content avg 8.6, technical avg 8.6; `narator` not scored; loop run at explicit human request to reach ≥90, stopped after r2). Fixes between r1/r2: `AC BIASA` headline `top` 200→236 px (8 px safe-zone margin in r1); `MODUL INVERTER` chip `size` 32 px (auto 26 px below 28 px reading floor); labels texts/anchors/timings unchanged; stage 6 rebuilt (`stage6-overlay-build-20261217c.log`), `check_labels --strict` 27 ok / 0 warn / 0 fail (`check-labels-gate3-r2-20261217.log`), lint 0 errors / 8 advisory warnings (`hyperframes-lint-gate3-20261217c.log`); preview stills 21 frames incl. 8 pre-anchor frames (`06-output/qa/gate3-preview/`, contact-sheet-1/2/3; snapshot `gate3-snapshot-20261217c.log`). Production overlay `05-overlay/build.py` replaces the template example: progress bar + 8 labels from `labels.json` (anchor timing) + karaoke caption, no cards/numbers/logo; `check_labels.py --strict` PASS 27 ok / 0 warn / 0 fail (`check-labels-stage6-20261217.log`); build PASS, brand clean (`stage6-overlay-build-20261217.log`); `hyperframes lint` 0 errors / 8 advisory warnings (`hyperframes-lint-gate3-20261217.log`). Preview stills 13 frames at `06-output/qa/gate3-preview/` (hook 0.8/1.6/2.6 s; label frames 12.35/17.87/24.45/26.57/29.63/38.07/45.03/48.65/49.2 s; near-end 71.0 s). 3-second test renders (90 frames each, 1080×1920, 30 fps): `06-output/qa/gate3-test-start.mp4` (0–3 s) and `06-output/qa/gate3-test-termistor.mp4` (47.9–50.9 s). Default SFX cues in `music.json`: 8 label ticks + 1 punchline thump. Human still must watch preview/test and listen to SFX; label TERMISTOR at 48.20 s does not cover the green signal rings in the 48.65/49.2 s stills. |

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
| pending | — | Awaiting human Gate 4. Stage 7 HyperFrames render (101.4 s) and stage 8 finalize (38.72 s) done; v1 outputs ready: `film-final.mp4` / hardlink `gimana-ac-inverter-ngatur-daya-v1.mp4` (37,202,834 bytes, 1080×1920, 30 fps, 2139 frames, 71.30 s, h264/AAC 48 kHz mono), phone 720×1280, `cover.jpg` 1080×1920, `caption.txt` (with 3D credits + hashtags), `history.md` v1. Loudness −16.2 LUFS / TP −1.9 dBTP PASS (`qa/loudness.txt`). `qa_final.py --sync --colour` (`logs/qa-final-20261217.log`, `qa/qa-final.json`): **WARN** 0 fail / 5 warn — format duration 71.3 s in 60–75 s warn band (accepted; human pace check), caption_crops 4 suspects false-positive from warm bedroom scene pixels (visual check: captions centered inside band, no caption at 71.05 s; thresholds not changed); sync PASS (median 0.0, p95 0.06, max 0.15 s), colour PASS (mean 1.24 / max 1.75), loudness PASS, contact sheet OK. AI cannot hear/watch: human must watch `film-final.mp4` twice, listen to SFX, check cover/caption and loop before Gate 4; no auto-post. Report finalized in `report.md`. |
