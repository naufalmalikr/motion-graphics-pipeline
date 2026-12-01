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

- [ ] Narration 150–158 words and one core question approved by the human.
- [ ] Every number in the narration is in `01-research/facts.md` with the
      RESMI / MEDIA / DIMODELKAN label.
- [ ] The on-screen label plan is written and every label has an anchor word.
- [ ] `01-research/storyboard.md` is filled in: one row per beat (SID, object,
      action, role), the first beat is Hook, the last beat is Loop/Closing, the
      hook object appears again in the last beat, and the last beat mentions the
      camera/pose returning to the first frame (the scene renders N+1; frame
      N+1 = frame 1).
- [ ] Every beat is detailed enough to picture: which objects appear, how they
      move, what the illustration looks like, which part moves, **where** the
      camera is and where it moves to, and which objects are in the
      **surroundings**. If one beat can still be read as several different
      shots, that beat is not finished.
- [ ] `01-research/caption.txt` follows the pattern hook → explanation →
      question → hashtags, with no follow/like call to action.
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
| 2026-11-30 | MNR | Approved: core question, narration 151 words, facts/labels, 15-beat storyboard (shell-lift cutaway S07–S12), CC BY 3.0 model credit. Tools: check_narration --strict PASS, check_storyboard --strict PASS, model_kit validate PASS, check_brand PASS. |
| 2026-12-01 | MNR | **v7 narration revision (human request).** S01 `dan` → `maka`; S15 now ends `yang jika kamu` so the loop completes the sentence in S01. 154 words, 60.3 s estimate; facts, numbers, labels, storyboard, caption, and spelling unchanged from the approved set. `check_narration --strict` PASS (154 words), `check_labels --strict` PASS (24 ok), `check_storyboard --strict` PASS. |

## Gate 1 — after stage 2 (audio + alignment)

Listen to the narration before the expensive render. AI can only check the
numbers and the text of `words.json`; pace, spelling, and pauses must be judged
by a human ear.

- [ ] Listen to the narration on a phone, not a laptop speaker.
- [ ] Pace feels natural for a ~60-second film.
- [ ] Technical terms are pronounced per `01-research/spelling.json`.
- [ ] Pauses between sentences are not too long or cut off.
- [ ] The word count of `04-audio/words.json` matches `narration.txt`.
- [ ] `words.json` is approved before stage 3.

Tools: human ear, phone audio player, `04-audio/words.json`.

| Date | Initials | Notes |
|---|---|---|
| 2026-11-30 | MNR | Listened on phone. Approved words.json. Audio 60.00 s, 151/151 words, -16.6 LUFS, TP -1.5 dBFS. Take 1 of max 2. |
| 2026-12-01 | MNR | **v7 revised narration, listened on phone and approved.** Audio 60.00 s, 154/154 words, -16.4 LUFS, TP -1.5 dBFS; 154 WPM (v6: 151 WPM). S01 `maka`, S15 ends `yang jika kamu`; loop seam preview `06-output/qa/loop-seam-v7.wav`. Take 1 of the revised text. |

## Gate 2 — after stage 3 (3D model)

Check the composition before the expensive plate render. AI cannot judge
visual feel; still frames must be seen by a human.

- [ ] Open `02-blender/preview.png` and 3–5 still frames.
- [ ] Composition and camera are right; no important part is cropped.
- [ ] Labels and text are not in the top 10% / bottom 20%. If there is an
      exception approved by the human, record its value here and do not claim
      the full safe area.
- [ ] Colours and lighting do not make the text hard to read.
- [ ] `qa_scene.py --strict` passes and `preview_cues.py` has produced stills.
- [ ] `qa_scene.py` reports the `seam` endpoint OK for camera/objects and
      continuous velocity; if there is a `loop_kecepatan_*` / `loop_zoom_*`
      warning, fix the motion curve first (do not patch it with a still).

Tools (from the repo root):
`.venv/bin/python scripts/qa_scene.py --production production/<slug> --strict`,
`.venv/bin/python scripts/preview_cues.py --production production/<slug>`,
`preview_frames.py`, human eyes.

Before stage 5 (encode), `run.py` runs `qa_frames.py` then
`check_loop.py`. Check `06-output/qa/scan.json` and `06-output/qa/seam.json`;
critical suspects or a guard N+1 that differs from frame 1 must be resolved
before encoding:
`.venv/bin/python scripts/qa_frames.py --production production/<slug>`,
`.venv/bin/python scripts/check_loop.py --production production/<slug>`.

| Date | Initials | Notes |
|---|---|---|
| 2026-11-30 | MNR | Reviewed preview.png + 10 stills. qa_scene --strict PASS; seam endpoints 109/109, camera velocity 5/5. Approved deviations: cutaway = open tray + lifted lid (boolean on imported mesh inverted), parts in a left-to-right row for 9:16 legibility, fan static, wall extended off-frame, S13 without box props. |

**Post-Gate-2 correction (2026-11-30).** During the still review before Gate 4
it turned out the S02–S04 side orbit passed through the edge-on angle: the unit
collapsed into a ~0.35 m sliver for 10.88 s (18 % of the film). `qa_scene` could
not catch it — it measures camera jumps and the seam, not whether the subject
fills the frame. The orbit was moved to 138°→120° with ortho scale 1.42→1.85
and frames 133–462 were re-rendered (`rerender_plate.sh`). Control frames
132 and 463 are MAD 0.000 (identical), so the rest of the plate is still valid.
This is a composition fix to an already-approved scene; the human still has to
approve the new stills at Gate 4.

**Post-Gate-2 palette re-render (2026-12-01, v3).** The camera, timing, and
animation are unchanged; only the studio palette changed to silver `#e9ebee`
(world strength 1.647 at exposure −0.72, emissive wall 1.566). `qa_scene`
PASS (0 warnings, seam 5/5 cameras + 104/104 objects) and the plate was
re-rendered in full. The human still has to review the silver stills at Gate 4.

**Post-Gate-2 cutaway refactor (2026-12-01, v5) — awaiting human review.**
The human reported the refrigerant loop looked messy from ~21 s. Four defects
were confirmed on the v4 frames: every pipe leg ended in mid-air instead of on
a component; one blue arc had no destination at all; a 1.18 m lid slab crossed
the compressor for the first 1.6 s; and the camera panned to the next part
while the narration was still on the previous one. The scene now uses one
connected circuit (each leg starts and ends inside a real header or body),
Catmull-Rom tubing, obsidian arrowheads on straight sections, a per-part held
camera (moves only in the inter-sentence gap), and no lifting lid — the
cutaway starts on a hard camera cut.

A pre-existing bug was also fixed: frames 1412–1423 (47.0–47.4 s) rendered an
empty silver stage, because the cutaway set was hidden at the last spoken word
of S12 while the room camera cut in 0.36 s later. `qa_frames.py` cannot catch
this — it only flags near-black frames, and these are bright (mean 235, std 2).

Machine checks: `qa_scene.py` PASS (0 jumps, 0 flashes, seam 104/104 objects
+ 5/5 cameras); seam frame 1 vs guard max 0 / mean 0.0; `check_loop --strict`
PASS (steps 1→2 0.0358, N→1 0.0362); `qa_frames.py` 0 near-black, 0
neighbour outliers; an extra flat-frame scan found 0 of 1813 frames below 15 %
of median std (v4 had 11). Plate re-rendered in full (1645.57 s, 1813 frames,
manifest `partial=false`). **No human has reviewed the new cutaway stills
yet.**

**Gate 2 v7 (2026-12-01, MNR) — approved for full plate render.** The
narration revision moved every sentence boundary, so the scene was rebuilt
with the new `words.json` timing (S07 20.14 s, S12 42.18 s, S13 46.00 s,
S15 54.68 s); the geometry is the v5/v6 cutaway. `qa_scene.py` PASS (104
objects, 0 jumps, 0 flashes, seam 104/104 objects + 5/5 cameras). The human
reviewed `preview.png` and five full-res stills: hook f1, cutaway f604, valve
f1265, finale f1640, loop f1812; approved. The S12 storyboard row was synced
from "pipa kapiler berbelit" to the single valve body used since v5.

## Gate 3 — after stage 6 (overlay build)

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
| 2026-11-30 | MNR | check_labels --strict PASS (7 labels, no overlap); hyperframes lint 0 error; 34 caption blocks, max 6 words / 34 chars; custom cover 07_cover.sh. |

**v3 rebuild (2026-12-01), machine checks only.**
`check_labels.py --strict` PASS (24 ok, 0 fail; 4 chips write the full word,
no `letter`); 40 caption blocks, 0 sentence crossings, 0 dangling ends;
`hyperframes lint` 0 error / 7 structural warnings; overlay built over the new
silver plate. The human watched v3 and asked for the caption direction to be
swapped.

**v4 overlay (2026-12-01), machine checks only — awaiting human review.**
Only the overlay changed: bronze `#a97142` unspoken, gold `#e8b923` spoken.
`check_labels.py --strict` unchanged PASS; 40 blocks; `hyperframes lint`
0 error / 7 structural warnings; stage 7 render 59.37 s. Stills at 0.70 / 1.90
/ 30.5 s show the gold share rising inside a block and dropping at the next
block start. No human has watched v4 yet.

**v6 overlay (2026-12-01), machine checks only — awaiting human review.**
Same 40 caption blocks, 7 labels, and caption colours as v4. One timing
change: the S05 card now ends at `s07 - 0.10` instead of `s07 + 0.35`, so it
clears the frame before the cutaway cut instead of sitting on the discharge
pipe for 0.35 s. `check_labels.py --strict` PASS (24 ok, 0 fail);
`hyperframes lint` 0 error / 7 structural warnings; stage 6 build 0.82 s,
stage 7 render 59.36 s.

**v7 overlay (2026-12-01), machine checks only — awaiting human review.**
40 caption blocks, 154/154 words, same 7 labels and caption colours. The
narration revision moved the captions (last block 57.89–60.06 s).
`check_labels.py --strict` PASS (24 ok, 0 fail); `hyperframes lint` 0 error /
7 structural warnings; stage 6 build 0.75 s, stage 7 render 62.90 s.
`qa_final --sync --colour`: format/loudness/sync/colour PASS; one
`caption_crops` WARN at 59.97 s (last block mid-fade, gone 60.06 s —
documented false positive).

## Gate 4 — after stage 8 (finalization)

Watch the final film twice. Once for hook/tempo, once for loop, numbers,
caption, and cover.

- [x] Watch `06-output/film-final.mp4` twice, all the way through.
- [x] The 3-second hook lands; it is not a title or a greeting.
- [x] Loop: the last sentence connects to the first sentence.
- [x] SFX do not mask consonants and nothing is out of place.
- [x] Loudness −16 LUFS ±1 and true peak ≤ −1.5 dBTP.
- [x] Every on-screen number is in `01-research/facts.md` with a source label.
- [x] Cover and posting caption have been checked at small size.
- [x] `qa_final.py --sync --colour` has been run and its result read.

Tools (from the repo root):
`.venv/bin/python scripts/qa_final.py --production production/<slug> --sync --colour`,
`ebur128`, human ears and eyes.

Without `--colour` or `--sync`, `qa_final.py` prints **PASS (partial)** —
final colour vs plate and/or word sync have not been checked. Do not write a
full PASS or assume the colour was checked.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-01 | MNR | **Gate 4 approved.** Watched `film-final.mp4` twice. v7: narration 154 words (S01 `maka`, S15 `yang jika kamu` → S01 on loop); same v5/v6 cutaway on a new full plate. Machine: format 60.40 s / 1812 f, −16.2 LUFS / −1.9 dBTP, sync p95 0.04 s, colour mean 13.74 / max 71.48, seam frame 1 vs guard max 0, `qa_frames` 0 near-black / 0 outlier / 0 flat, `check_labels` 24 ok. One `caption_crops` WARN at 59.97 s (last block mid-fade, gone 60.06 s) explained and accepted; threshold unchanged. |
