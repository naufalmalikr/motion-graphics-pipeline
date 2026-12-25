# Production Record — {film title}

> Fill this file in after the film is finished. `report.md` remains the
> narrative and decision document; this record is a summary of measured data
> that can be compared between films. If it is missing from an existing
> production, copy `template/production-record.md.example` to
> `production/<slug>/production-record.md`.
>
> Rule: **do not invent numbers**. If something has not been measured, write
> `not measured`. If a stage was not run, write `not run`,
> not `0`. Name the source of every number (file/JSON/log).

## 1. Identity

| Field | Contents |
|---|---|
| Slug / folder | `production/{slug}/` |
| Title | {film title} |
| Recorded version | v{N} |
| Status | draft / finished / published |
| Finalization date | {YYYY-MM-DD} |
| Final duration (`ffprobe`) | {seconds} s |
| Resolution / fps | 1080×1920 / 30 fps |
| Narrator / voice | {voice name} / {TTS engine} |
| Blender | {version, e.g. 5.3.1} |
| HyperFrames | {version, e.g. 0.9.100} |
| FFmpeg | {version} |
| Render hardware | {GPU/CPU, VRAM, RAM} |
| Gate 4 approval | {date, human initials} |

## 2. Narration and pace

| Item | Value | Source |
|---|---:|---|
| Word count | {n} | `01-research/narration.txt` / `words.json` |
| Syllable count | {n} | `check_narration.py --json` |
| Sentence count | {n} | `words.json` → `sentences` |
| Audio duration (`words.dur`) | {seconds} s | `04-audio/words.json` |
| Film duration (`ffprobe`) | {seconds} s | `ffprobe` / `qa-final.json` |
| Words per second | {words} /s | words ÷ film duration |
| Syllables per second | {syllables} /s | syllables ÷ film duration |
| Narration target | 150–158 words | `AGENTS.md` |
| Duration target | 58–60 s normal; 60–75 s warn; 75–90 s long (explicit approval); >90 s fail | `AGENTS.md` |

Note: `check_narration.py` gives an **estimate** of duration from a pace of 2.57 words/s + tail; the final number still comes from `ffprobe`. The judge rubric uses the 4.5–5.8 syllables/s benchmark, but that is not a hard fail.

## 3. Machine time vs human time

Machine source: `06-output/timing.json` (`stages[].seconds`). Human source:
`06-output/.checkpoint-N.json` (`wait_seconds`) and the Gate notes. Do not mix
the two into one number.

| Stage | Machine (s) | Human (s) | Notes |
|---|---:|---:|---|
| 1. Research & narration | not run by `run.py` | {s/min} | manual/LLM + topic approval |
| 2. Voice + alignment | {s} | {s} | Gate 1 |
| 3. 3D model | {s} | {s} | Gate 2 |
| 4. Render plate | {s} | {s} | {n} frames |
| 5. Encode plate | {s} | {s} | — |
| 6. Build overlay | {s} | {s} | Gate 3 |
| 7. Render HyperFrames | {s} | {s} | — |
| 8. Finalization | {s} | {s} | Gate 4 |
| **Total** | `total_machine_seconds` | `total_human_seconds` | from `timing.json` |

If `timing.json` contains only some stages (for example because the last run was
`--only 3`), write `not measured` for the other stages — do not fill in 0.

## 4. Measured QA

| Check | Value | Status | Source |
|---|---|---|---|
| Format | {codec, resolution, fps, pix_fmt, colour tags, audio} | PASS/PASS (partial)/WARN/FAIL | `06-output/qa/qa-final.json` |
| Duration / frames | {seconds} s / {n} frames | PASS/WARN/FAIL | `qa-final.json` |
| Loudness | {I} LUFS (target −16 ±1) | PASS/WARN/FAIL | `qa-final.json`, `qa/loudness.txt` |
| True peak | {TP} dBTP (max −1.5) | PASS/WARN/FAIL | `qa-final.json`, `qa/loudness.txt` |
| Word sync (`--sync`) | median {x}, p95 {y}, max {z} s | PASS/WARN/skipped | `qa-final.json` |
| Frame scan | {n} frames, {n} suspect | info (not a gate) | `06-output/qa/scan.json` |
| Scene QA | {objects/camera/keyframe}; {jumps/HUD/flash} | PASS/FAIL | `06-output/qa/qa-scene.json` |
| Caption crops | band {…}; {n} suspect | PASS/WARN | `qa-final.json` |
| Final vs plate colour (`--colour`) | {mean diff}/{max} | PASS/WARN/skipped/**not measured** | `qa-final.json` |
| `-nomusic` loudness | {I} LUFS / {TP} dBTP | PASS/WARN/not created | `qa/loudness-nomusic.txt` |

Do not write `PASS` for `sync` or `colour` if the `--sync` / `--colour` flags
were not run. `qa_final.py` skips both by default and writes
**PASS (partial)** if any check was `skipped`.

## 5. Judge score (6 + 5 rubric)

Source: the latest `06-output/judge/judge-v<N>.json`. The rubric is in
`prompts/AI_JUDGE.md` Version 4.

| Content | Score | Technical | Score |
|---|---:|---|---:|
| hook | {1–10} | tempo | {1–10} |
| satu_pertanyaan | {1–10} | kejelasan | {1–10} |
| narator | {1–10} | akurasi | {1–10} |
| kepadatan | {1–10} | loop | {1–10} |
| gambar_mengikuti_kata | {1–10} | visual | {1–10} |
| keterkaitan | {1–10} | | |
| **Content average** | **{x.x}** | **Technical average** | **{x.x}** |

Verdict: **PUBLISH / FIX / REJECT**. Note: `narator` cannot be scored from
text; without evidence of one voice/one recording, the judge fills in a neutral 5
and writes it in `masalah`. The 5-dimension rubric scores must not be converted
into 6+5; write the rubric used.

## 6. Deviations from the plan

| Plan | What happened | Reason | Approved |
|---|---|---|---|
| Natural pace in the 60–75 s band | Take 4: 74.39 s natural, 70.86 s at atempo 1.05x | Human asked to try 1.05x; pitch-preserving ffmpeg; `words.json` re-aligned | 2026-12-14 / requested in chat |
| {e.g. 60 s duration} | {e.g. 60.13 s} | {…} | {date/initials} |
| {e.g. caption bottom 384 px} | {e.g. 300 px} | {still in the UI area; compromise} | {date/initials} |
| {e.g. colour QA} | {not measured} | {plate/overlay not ready} | {…} |

Deviations that change facts, numbers, a duration in the 75–90 s long band
without approval, or >90 s, or the caption style must be stopped and raised
with the human before a re-render.

## 7. What AI cannot check

- [ ] The human has listened to the full narration (pace, spelling, pauses).
- [ ] The human has watched the film twice (hook, tempo, loop).
- [ ] The human has judged composition and label timing from playback, not just
      stills.
- [ ] The human has checked the on-screen numbers against `facts.md`.
- [ ] The human has approved the cover and the posting caption at small size.
- [ ] The human has approved posting.

Date / initials: {…}

AI can only check files, numbers, stills/contact sheets, and logs. A contact
sheet is not playback; the AI judge is not the truth.

## 8. Lessons

Write what must change in the next pipeline, not praise.

1. Jangan tambahkan entri `spelling.json` untuk istilah yang sudah diucapkan benar; jeda S04 diperbaiki dengan koma setelah “biasa”, bukan override `AC → a-ce`.
2. {e.g. rendering the hook range adds time; budget a 150-frame re-render}
3. {e.g. the 300 px caption safe-area is still in the UI area; record it as an exception}
4. {…}

Every finished film: update `docs/RUNBOOK.md` if a new pitfall is proven, and
`docs/reference-analysis.md` if there is a new reference pattern.

## 9. Artifacts

| File | Contents |
|---|---|
| `06-output/film-final.mp4` | master with audio |
| `06-output/<slug>-v{N}.mp4` | master hardlink |
| `06-output/<slug>-v{N}-phone.mp4` | 720×1280 for uploading from a phone |
| `06-output/<slug>-v{N}-nomusic.mp4` | narration + SFX without the music bed (only if there is music) |
| `06-output/cover.jpg` | 1080×1920 cover |
| `06-output/caption.txt` | posting caption |
| `06-output/timing.json` | machine/human time |
| `06-output/qa/qa-final.json` | format/loudness/sync/caption/colour |
| `06-output/qa/qa-scene.json` | camera/HUD/flash |
| `06-output/qa/scan.json` | plate frame scan |
| `06-output/judge/judge-v{N}.json` | judge score (if any) |
