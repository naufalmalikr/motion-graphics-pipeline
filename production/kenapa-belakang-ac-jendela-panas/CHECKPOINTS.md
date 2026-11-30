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

## Gate 4 — after stage 8 (finalization)

Watch the final film twice. Once for hook/tempo, once for loop, numbers,
caption, and cover.

- [ ] Watch `06-output/film-final.mp4` twice, all the way through.
- [ ] The 3-second hook lands; it is not a title or a greeting.
- [ ] Loop: the last sentence connects to the first sentence.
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
|  |  | **Waiting for the human:** watch `06-output/film-final.mp4` twice. Machine checks: `qa_final.py --sync --colour` PASS (format, loudness −16.2 LUFS / TP −1.9 dBTP, caption crops 5/5, sync p95 0.02 s, colour mean 13.59), `qa_frames` 0 suspect, `check_loop --strict` PASS, `check_labels --strict` PASS. v2 only differs from v1 in the S02–S04 side orbit. |
