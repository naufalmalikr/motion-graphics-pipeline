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

Before Gates 0, 2, and 3, the main agent runs the pre-gate judge loop
(`prompts/AI_JUDGE.md`): default max 5 rounds per gate, more only with explicit
human approval. When the loop stops, the human decides: approve the gate,
continue the next round based on the latest `saran`, or make a manual
correction.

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
- [ ] Inline TTS tags, if any, live in `01-research/narration.txt` (no separate
      file). Tags are lowercase English, inline only, and have a space after
      the tag; `check_narration.py --strict` reports them and fails malformed
      tags.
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
| 2026-12-25 | M | Gate 0 approved in chat after judge r3 (FIX 76, only human-decision/open items). Human accepted the 4 `check_narration --strict` warnings for this non-engineering storytelling explainer (163 words, 63.8 s estimate, no hook question, 0 question marks), accepted the Friday-prayer absence/basement anecdote as personal experience and public knowledge, approved label `200+ TENANT · 41.000 M²`, chose Fish Audio (inline `[excited]` supported), and acknowledged the original user-made model (`MARGO_MODEL.glb`, not open-source). |
| 2026-12-26 | M | Gate 0 re-approved in chat after human edited `01-research/narration.txt` ("Setujui & lanjut"). Current text: 16 lines, 165 words per `check_narration.py --strict` (2 warnings: 165 words outside target 150–158, 64.6 s estimate in warn band; 0 fail), all 4 numbers still in `facts.md`, brand clean, 1 inline TTS tag valid. Human approved the edit and the new narration for stage 3. |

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
| 2026-12-25 | M | Gate 1 approved in chat ("Gate 1 approved.") after listening to `06-output/qa/gate1/narration-gate1.mp3` on phone. Take 1 Fish Audio S3 Pro (voice Toren), 1 take used, 63.075 s, 162 aligned words = 162 narration words, −16.0 LUFS, true peak −2.2 dBFS; `words.json` approved for stage 3. |
| 2026-12-26 | M | Gate 1 re-approved in chat ("Setujui & lanjut") for the regenerated TTS after the narration edit: Fish Audio S3 Pro clone (reference `assets/sample-voice.wav`, generation `gen-tts-1798286746-ddxHwuvKnp6lEYghFjXX`), `narration-clean.wav` 74.854 s, 164 aligned words = narration, ebur128 −16.7 LUFS, true peak −1.5 dBFS (at limit). Human explicitly approved the resulting film duration 75.254 s (74.854 + TAIL 0.4, long band 75–90 s) and `words.json` for stage 3. |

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
| 2026-12-25 | M | Gate 2 approved in chat ("Gate 2 approved.") after pre-gate judge r3 (FIX 90; visual 9/10, remaining FIX only Gate 0-approved `satu_pertanyaan=6`). `qa_three.py --strict` r14 PASS 18/18 stills, 0 critical/0 advisory (mean RGB [135.9, 139.5, 132.9], saturation 0.1177); `check_parts.py` PASS (52524 pass / 0 warn / 0 fail); `three_timeline.py --check` PASS (1 shot s1, 63.475 s @30fps, S01–S16); `check_brand.py` clean. Seam preview (`06-output/qa/seam-preview.json`): guard t=0 identical to frame 1, closed Hermite spline C1 speed 15.308/15.310 m/s both sides, look 0.65°/s both sides, pixel step N→1 3.97 vs neighbours 3.54/3.45 (ratio 1.12, warn 2.5×); formal `check_loop.py --strict` owed after stage 4 plate. Human approved stage-3 composition; noted deviations: S13 cannot include Detos + crown together (9:16 ~24° FOV), S03 "CITY" cropped right, S10 signage seen from behind (untouched GLB), fast return travel ~77 m/s at 54.6 s and hotel flyby ~54–55 s. Labels/caption not rendered yet (stage 6/Gate 3); DETOS chip placement to verify at Gate 3. |
| 2026-12-26 | M | Human replaced `02-blender/MARGO_MODEL.glb` (crown revision: 48 ribs, no finial/hoops) and edited narration + regenerated TTS. `author.py` REQUIRED updated (removed `Crown_finial`); stage 3 rerun: `check_parts.py` PASS (52404 pass / 0 warn / 0 fail), `three_timeline.py` PASS (75.254 s @30fps, S01–S16), `qa_three.py --strict` PASS 18/18 stills (mean RGB [135.8, 139.6, 132.8], saturation 0.1207). Camera pose keys remapped per sentence; composition unchanged. Gate 2 approval of 25 Dec retained for composition; new crown and retimed stills visible in Gate 3 preview. |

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
| 2026-12-26 | M | Gate 3 approved in chat ("iya gate 3 maksudnya yg approved") without corrections, after pre-gate judge r3 (`06-output/judge/gate3-r3.json`: FIX 85; technical avg 8.0 >= 7.5, content avg 7.8 only due Gate 0-approved `satu_pertanyaan=6`; no open required technical fix). Evidence: `check_labels.py --strict` PASS 41 ok/0 warn/0 fail; captions 40 blocks max 6 words/34 chars, 0 cross-sentence; `hyperframes lint` 0 errors/10 advisory; `hyperframes check` 0 errors (layout 8 = caption bottom edge only per approved `CAPTION_BOTTOM=300`; contrast 4 = `#cap29` 54.4 s and `#cap37` 71.1 s bronze unspoken over light road; craft 11 advisory `line_unread`); 24 preview stills + 2 test clips 0–3 s / 54–57 s with new crown; `check_loop.py --strict` PASS; `qa_frames.py` 0 critical/0 advisory. Approved as-is: contrast warnings (caption colors locked), short chip durations (`2.200+ SLOT MOBIL` 1.01 s, `1.000+ SLOT MOTOR` 0.76 s), last line `info tentang...` 0.76 s, headline top 302 px over hill, S05 0.94 s pause in new TTS. |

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
|  |  |  |
