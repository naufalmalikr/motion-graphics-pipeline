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
| 2026-12-04 | — (AI evidence) | `check_narration.py --strict` PASS with 1 warning inherited from the approved narration; `check_storyboard.py --strict` 13 ok / 0 warn / 0 fail; `three_timeline.py` PASS (6 shots, 60.402 s, 1813 frames); `check_brand.py` clean; `model_kit.py validate` 1 model, CC BY 3.0. Human approval of the narration/facts is **inherited** from the approved AC production (Gate 1); this re-render made no narration change. The Gate 1 human checkbox is still open. |

## Gate 1 — INHERITED from the previous AC production

**This production does NOT run stage 2.** It reuses the approved narration and
audio byte-for-byte from `production/kenapa-belakang-ac-jendela-panas`, which
passed Gate 1 on 2026-12-01. There is no new TTS take (rule: one narrator, max
2 takes).

Verified by hash, not by ear:

| File | sha256 | Compared to the approved production |
|---|---|---|
| `04-audio/narration-clean.wav` | `388cd262…a734` | identical |
| `04-audio/words.json` | `bed129f8…dabe9f` | identical (154 words, 60.002 s) |
| `01-research/narration.txt` | — | identical |

- [x] Audio and alignment are the approved take, reused unchanged.
- [x] `words.json` = 154 words / 60.002 s, the same file that was approved.
- [ ] Human confirms the reuse is acceptable for this re-render (the film is
      the same narration; only the renderer changes).

Tools: `sha256sum`, `diff`, `04-audio/words.json`.

| Date | Initials | Notes |
|---|---|---|
| 2026-12-04 | — | Gate 1 inherited from `kenapa-belakang-ac-jendela-panas` (approved 2026-12-01); no new take |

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
      checked by the human here — no automated tool covers them any more
      (they are "diperiksa manusia").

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
| 2026-12-04 | — (AI evidence) | `check_parts.py` 182 pass / 0 warn / 0 fail. `qa_three.py` 17 stills, 0 critical, 5 colour advisories (the darkest hook frames). `check_loop.py` frame 1 vs guard 1813 **max 0**; full plate 1813 frames. `qa_frames.py` 0 critical. Contact sheet: `06-output/qa/preview/contact-sheet.jpg`. **Human still needs to open it.** |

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
| 2026-12-04 | — (AI evidence) | `check_labels.py --strict` 24 ok / 0 warn / 0 fail. `hyperframes lint` 0 errors, 7 warnings — byte-for-byte the same 7 the approved Blender film has (the overlay build.py is unchanged). 3-second test render: **human step, not done by AI.** |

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

| Date | Initials | Notes |
|---|---|---|
| 2026-12-04 | — (AI evidence) | `qa_final.py --sync --colour`: format h264 1080×1920 30/1 yuv420p bt709 ok; loudness **−16.2 LUFS**, TP **−1.9 dBTP** ok; sync 152 words, median 0.0 s, p95 0.04 s, max 0.46 s (limit is p95) ok; colour mean 10.68 / max 48.22 ok. Verdict **PASS**. The earlier `caption_crops` "silence" WARN was a detector bug (probe computed from the last word midpoint, landing inside the final fade); fixed, probe now 60.26 s where the caption is gone, and the control still fails when a caption really is visible. See the human sign-off row below. |
| 2026-12-04 | (human, via session) | Gate 4 **approved**: the human answered "Yes — Gate 4 passes" when asked whether the film had been watched, and authorised deleting the retired Blender production. Recorded by the AI from the session; initials are the human's to add. |
