# Production Report — "{video title}"

Status: **draft / finished**
Version: v{N}
Format: vertical 1080×1920, 30 fps, **{duration} s**, AAC 48 kHz mono,
**{−16 LUFS}**, Bahasa Indonesia.

Every number in this report must come from a named file/log. Do not write an
estimate as a result. If it has not been measured, write **not measured**.
If a stage was not run, write **not run**, not 0.

## Deliverables

| File | Content |
|---|---|
| `06-output/film-final.mp4` | final video, 1080×1920, with narration |
| `06-output/<slug>-v{N}.mp4` | hardlink master, no re-encode |
| `06-output/<slug>-v{N}-phone.mp4` | 720×1280 for uploading from a phone |
| `06-output/<slug>-v{N}-nomusic.mp4` | narration + SFX without the music bed (only if there is music) |
| `06-output/cover.jpg` | vertical cover 1080×1920 |
| `06-output/caption.txt` | caption + hashtags ready to post |
| `01-research/facts.md` | facts + source labels |
| `01-research/narration.txt` | narration, {word count} words |
| `04-audio/words.json` | per-word timestamps |

## Result and format

| Item | Value | Source |
|---|---|---|
| Final duration | {seconds} s | `ffprobe` / `qa-final.json` |
| Frames | {n} | `qa-final.json` |
| Video | {codec} {width}×{height} {fps} {pix_fmt} {colour tags} | `qa-final.json` |
| Audio | {codec} {sample rate} {channels} | `qa-final.json` |
| File size | {bytes} | `qa-final.json` / `ls -l` |
| Loudness | {I} LUFS; TP {TP} dBTP | `qa/loudness.txt` |
| QA status | PASS / WARN / FAIL | `qa-final.json` |

## Narration ({word count} words, {syllables} syllables, {duration} s)

Pace: **{words}/s** and **{syllables}/s** (words ÷ film duration).
Source: `01-research/narration.txt`, `04-audio/words.json`, `ffprobe`, and
`check_narration.py --json`. `check_narration.py` only gives a duration
estimate; the final number comes from `ffprobe`.

> {paste the narration here}

## Structure & timing

| Second | Chapter | Main visual |
|---|---|---|
| 0.0– | Hook |  |
|  |  |  |

Source of the visual order: `01-research/storyboard.md` (beat per SID). If the
timing in this table differs from `storyboard.md`, write the difference in
**Deviations** — do not quietly change the storyboard table after Gate 0 is
approved.

## Facts & sources (summary)

| Claim in the film | Number | Label | Source |
|---|---|---|---|
|  |  | RESMI / MEDIA / DIMODELKAN |  |

A **DIMODELKAN** number may only appear as a computed result whose formula is
visible on screen, not as a manufacturer specification. Every on-screen number
must be in `01-research/facts.md`.

## 3D assets

| Model | Author | License | Source | Changes |
|---|---|---|---|---|
|  |  | CC0 / CC BY / Public Domain |  |  |

Source: `01-research/models.json` and `06-output/model-credits.txt`. The credit
block must be in the final caption; CC BY must name the author, license,
source, and changes.

## Audio assets

| File | Source | License | Used in |
|---|---|---|---|
|  |  | Mixkit SFX Free License / CC0 |  |

The default kit and full provenance are in
`template/05-overlay/assets/sfx/README.md` + `manifest.json`. Record only the
files actually used; do not copy the kit into a public repo.

## Measured QA

| Check | Value | Status | Source |
|---|---|---|---|
| Format | {codec, resolution, fps, pix_fmt, colour, audio} | PASS/WARN/FAIL | `06-output/qa/qa-final.json` |
| Loudness | {I} LUFS (target −16 ±1) | PASS/WARN/FAIL | `qa-final.json`, `qa/loudness.txt` |
| True peak | {TP} dBTP (max −1.5) | PASS/WARN/FAIL | `qa-final.json`, `qa/loudness.txt` |
| Word sync (`--sync`) | median {x}, p95 {y}, max {z} s | PASS/WARN/skipped | `qa-final.json` |
| Frame scan | {n} frames, {n} suspects | info (not a gate) | `06-output/qa/scan.json` |
| Scene QA | {objects/camera/keyframes}; {jumps/HUD/flash} | PASS/FAIL | `06-output/qa/qa-scene.json` |
| Caption crops | band {…}; {n} suspects | PASS/WARN | `qa-final.json` |
| Final colour vs plate (`--colour`) | {mean diff}/{max} | PASS/WARN/skipped/**not measured** | `qa-final.json` |
| `-nomusic` loudness | {I} LUFS / {TP} dBTP | PASS/WARN/not created | `qa/loudness-nomusic.txt` |

`qa_final.py` does **not** run `--sync` and `--colour` by default.
PASS without `--sync` means word sync has not been checked. Do not write PASS
for colour if `--colour` was not run.

## Machine time vs human time

Number source: `06-output/timing.json`, written by `run.py` after every stage.
Copy from that file; do not invent or estimate.

| Stage | Machine (s) | Human (s) | Notes |
|---|---:|---:|---|
| 1. Research & narration | not run by `run.py` |  | manual/LLM + topic approval |
| 2. Audio + alignment |  |  | Gate 1 |
| 3. 3D model |  |  | Gate 2 |
| 4. Render plate |  |  |  |
| 5. Encode plate |  |  |  |
| 6. Overlay build |  |  | Gate 3 |
| 7. Final render |  |  |  |
| 8. Finalization |  |  | Gate 4 |
| **Total** | `total_machine_seconds` | `total_human_seconds` |  |

Human time is the waiting time at a checkpoint (`wait_seconds` in
`06-output/.checkpoint-N.json`): listening, watching, and checking. Machine
time and human time are summed separately; do not compare them as if they were
one unit of work. If a stage was not run, write "not run", not 0. If
`timing.json` only contains some stages, write "not measured" for the others.

## Quality gate

### Human gate

- [ ] Watched all the way through, twice
- [ ] Every on-screen number matches `facts.md`
- [ ] Loudness −16 LUFS ±1 and true peak ≤ −1.5 dBTP
- [ ] Caption has been edited (hook + explanation + question + hashtags)
- [ ] Cover has been checked at small size
- [ ] The human has heard the narration and watched playback, not only stills

### Pre-gate judge

Rubric: `judge-gate0`, `judge-gate2`, `judge-gate3` subagents
(`.opencode/agents/judge-gate*.md`, protocol `prompts/AI_JUDGE.md`); latest
local (gitignored) results in `06-output/judge/gate<G>-r<N>.json`.

| Gate | Rounds | `keyakinan_lanjut` | Open findings | Human decision |
|---|---:|---:|---|---|
| Gate 0 (before stage 2) | {n} | {0–100}% | {...} | {approve / next round / manual correction} |
| Gate 2 (after stage 3) | {n} | {0–100}% | {...} | {approve / next round / manual correction} |
| Gate 3 (after stage 6) | {n} | {0–100}% | {...} | {approve / next round / manual correction} |

Default cap is 5 rounds per gate; rounds >5 only with explicit human approval.
When the loop stops, the human decides: approve the gate, continue the next
round based on the latest `saran`, or make a manual correction.
Gate 1 and Gate 4 have no pre-gate judge: human listening/watching only.
`narator` and other dimensions without evidence at a gate are marked neutral 5
in `masalah` and excluded from the average; they are not passing scores.

## Deviations from the plan

| Plan | What happened | Why | Approved |
|---|---|---|---|
|  |  |  |  |

Deviations that change facts/numbers, a duration in the 75–90 s long band
without approval, or >90 s, the caption style, or the render architecture must
be stopped and raised with the human.

## What AI cannot check

- [ ] Pace, spelling, and pauses — heard by the human.
- [ ] Hook, tempo, composition, label timing, and loop — watched by the human.
- [ ] On-screen numbers — checked by the human against `facts.md`.
- [ ] Cover and posting caption — checked by the human at small size.

AI can only check files, numbers, stills/contact sheets, and logs. A contact
sheet is not playback; an AI judge is not the truth.

## Lessons

Write what must change in the next pipeline run, not praise.

1. {…}
2. {…}

Every finished film: update `docs/RUNBOOK.md` if a new pitfall is proven.
