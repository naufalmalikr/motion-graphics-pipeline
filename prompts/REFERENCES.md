# Reference Analysis Prompt

Prompt for breaking a reference video down into **numbers and format grammar**,
then deciding what is worth copying structurally. Not for copying the content.

The reference can be your own video (e.g. an existing film clip) or a third-party
video. For third parties, read the license rules below first.

---

## Hard rules

1. **Only grammar/format is taken.** Examples: hook order, number of beats,
   duration per chapter, pace, caption pattern, colour palette, transition type,
   cut rhythm, how the loop is built. Not sentences, titles, footage, music,
   characters, or facts.
2. **Do not copy any text.** Do not copy narration sentences, captions,
   headlines, numbers, brand names, or jokes from the reference into the
   narration. Rewrite from scratch with your own topic.
3. **Do not use reference footage/audio.** No re-downloading, cutting, pasting,
   or reuploading. Reference files do not enter the repo.
4. **Facts are re-checked.** A fact visible in the reference is not a source.
   Every number that will be used must be traced to a primary source and given
   the repo label: **RESMI / MEDIA / DIMODELKAN**. If it cannot be checked, do not
   use it in the narration.
5. **AI cannot hear and cannot watch.** What may be claimed:
   numbers from tools and the contents of still frames. What may not: "the pace
   feels good", "the music builds tension", "the transitions are smooth". That is
   the human's job.
6. **Distinguish evidence.** Every line in the document gets a status:
   `MEASURED` (there is a number + tool), `OBSERVED` (readable in the contact
   sheet/still), `GUESSED` (hypothesis, not yet checked), `NOT YET` (not
   checked).
7. **Do not invent numbers.** If a tool was not run, write
   "not measured". If there is no OCR, write "OCR not available".
8. **A reference is not a production target.** An 8-second video is not a
   60-second film. Note the duration/context differences before concluding
   anything about structure.

---

## Tools

All numbers come from `scripts/ref_teardown.py`. Output is written to a working
folder outside the repo (e.g. `/tmp/opencode/ref-<slug>/`); do not commit videos,
frames, or OCR results.

```bash
# 1. Technical summary + frame duplication
.venv/bin/python scripts/ref_teardown.py probe REF.mp4 --json > OUT/probe.json

# 2. Time-labelled contact sheet (read stills, do not watch)
.venv/bin/python scripts/ref_teardown.py sheets REF.mp4 OUT/sheets --fps 1

# 3. Caption band + optional OCR (if pytesseract/tesseract is available)
.venv/bin/python scripts/ref_teardown.py captions REF.mp4 OUT/captions \
    --top 1300 --height 500 --fps 2

# 4. Pace from ocr.json, or from transcript + duration
.venv/bin/python scripts/ref_teardown.py pace OUT/captions/ocr.json
.venv/bin/python scripts/ref_teardown.py pace transcript.txt --video REF.mp4

# 5. Motion: 60 evenly spaced frames, diff, freeze
.venv/bin/python scripts/ref_teardown.py motion REF.mp4 --json > OUT/motion.json

# 6. Audio: loudness, true peak, silence, RMS, energy segments
.venv/bin/python scripts/ref_teardown.py audio REF.mp4 --json > OUT/audio.json

# 7. Everything at once (captions optional)
.venv/bin/python scripts/ref_teardown.py all REF.mp4 OUT \
    --captions --top 1300 --height 500
```

If OCR is not installed, the caption crops are still saved. Do not fail; use a
manual or machine transcript (whisper) and mark that the transcript has not been
verified by a human ear.

---

## Prompt

```
You are a vertical short-video format analyst. Your task is to break down the
REFERENCE and produce a measured analysis document for a NEW production. You do
not judge feel, do not hear audio, and do not watch video.

INPUT
- Video: {video_path}
- Tool results: {results_folder}
  probe.json, motion.json, audio.json, sheets/sheet-*.jpg,
  captions/caption-*.png, captions/ocr.json (if present)
- Transcript (if present): {transcript_path}
- Target duration of the new production: {target_duration}
- Production constraints: {constraints}

RULES
1. Take grammar/format only: hook, beat order, pace, caption pattern, colour,
   composition, transition type, loop. Do NOT copy sentences, footage, music,
   facts, numbers, brand names, or characters.
2. A fact visible in the reference is NOT a source. Mark it as "needs checking";
   final facts must have a primary source and the label RESMI/MEDIA/DIMODELKAN.
3. Every number must come from a tool. Include the tool name and value. Without a
   tool, write "not measured". Do not guess numbers.
4. Mark the status of each finding: MEASURED / OBSERVED / GUESSED / NOT YET.
5. State the limits: a short video is not a full film; OCR can be wrong; a
   contact sheet is only a sample; the audio was not heard; motion is not feel.
6. Separate "what is taken" and "what is not taken". For each thing taken,
   write the concrete adaptation in this pipeline (without changing the
   architecture).
7. Do not conclude quality ("good", "pleasant", "effective"). Write evidence.

STEPS
1. Read probe.json. Record duration, resolution, fps, frames, codec, bitrate,
   audio, duplication/effective fps.
2. Read the sheets in order. Record visual changes per second: subject, shot
   size, new text, colour, cut. Do not invent what is not visible.
3. Read the caption crops. Record band position, height, letter style, colour,
   highlight pattern, change speed. If there is an ocr.json, use its text with a
   note that OCR can be wrong.
4. Read motion.json. Record median/p95/max, large-motion times, freezes.
   Use it to confirm cuts/zooms, not to judge feel.
5. Read audio.json. Record LUFS, true peak, silence, RMS, onsets, segments.
   Note if the true peak exceeds the repo limit (<= -1.5 dBTP).
6. Read pace (ocr.json or transcript). Record words/second, words/sentence,
   pauses. With a transcript only, state the audio pauses as a proxy.
7. Build the beat structure from evidence: time, duration, function, evidence, status.
8. Write the grammar taken and rejected, then the adaptation plan.

REPLY with the template below. Do not add a "feel rating" section.
```

---

## Output template

```markdown
# Reference Analysis — <slug>

Status: DRAFT | FINAL
Video: <path/name but do not commit the file>
Reference duration: <x.xx> s | Production target: <y> s
Analyzed: <date> | Tool: ref_teardown.py

## 1. Identity & permission

- Source: <own / third party + link>
- License/permission: <clear; for third parties: analysis only, no reupload>
- Reference file stored in: <folder outside the repo, not committed>

## 2. Measured numbers

| Item | Value | Tool | Status |
|---|---|---|---|
| Duration | ... s | ffprobe (probe) | MEASURED |
| Resolution / ratio | ... | ffprobe (probe) | MEASURED |
| fps / frames | ... | ffprobe (probe) | MEASURED |
| Codec / bitrate | ... | ffprobe (probe) | MEASURED |
| Audio | ... | ffprobe (probe) | MEASURED |
| Frame duplication | ... | probe (160x284, hash) | MEASURED |
| Loudness | ... LUFS | ffmpeg ebur128 | MEASURED |
| True peak | ... dBTP | ffmpeg ebur128 | MEASURED |
| Silence | ... segments / ... s | silencedetect | MEASURED |
| Motion median / p95 | ... / ... | motion 60 frames | MEASURED |
| Freeze > 3 frames | ... | motion | MEASURED |
| Caption strip | ... files @ ... fps | captions | MEASURED |
| Words / second | ... | pace | MEASURED/ESTIMATED |

## 3. Beat structure

| Time | Duration | Function | Evidence | Status |
|---|---|---|---|---|
| 0.00–... | ... | hook | sheet + motion | OBSERVED |
| ... | ... | ... | ... | ... |

## 4. Visual language (from stills)

- Ratio & composition: <...>
- Palette: <...>
- Typography/headline: <...>
- Labels/chapters: <...>
- Transitions/cuts: <...>
- Caption: <band position, shape, colour, highlight>
- Note: all from stills, not from watching motion.

## 5. Caption & text

- Crop band: top ... px, height ... px (....%–....% of frame height)
- Style: <...>
- Change speed: <...>
- OCR: <available/not; language; word count; misread notes>
- Position vs repo rules: <does it fall in the top 10%/bottom 20%? do not claim it is safe>

## 6. Pace & audio

- Words/second: ... (... words/minute)
- Words per sentence: average ..., max ...
- Pauses: <method> ... segments, total ... s
- Onsets/energy segments: <...>
- Note: machine numbers; the felt pace has not been judged.

## 7. Grammar taken

| Element | In the reference | Adaptation in the production | Status |
|---|---|---|---|
| Hook | ... | ... | ... |
| Beat | ... | ... | ... |
| Caption | ... | ... | ... |
| Colour | ... | ... | ... |
| Loop | ... | ... | ... |

## 8. What is not taken

- Sentences/facts/numbers: <...>
- Footage/music/characters: <...>
- Positions/sizes that violate repo rules: <...>
- Duration/format that does not fit: <...>

## 9. Limits & not yet verified

- [ ] A human has watched the full video (for pace/feel/loop).
- [ ] A human has listened to the narration (spelling/pauses).
- [ ] OCR/transcript has been corrected.
- [ ] Facts have been checked against primary sources.
- Tool notes: <...>

## 10. Adaptation plan

1. <one concrete, measurable change>
2. <...>
3. <...>
```

---

## Checklist before the document is used

- [ ] No reference sentences/footage/facts were copied.
- [ ] Every number has a tool and a unit.
- [ ] Every finding has the status MEASURED / OBSERVED / GUESSED / NOT YET.
- [ ] Limits are written down, not hidden.
- [ ] True peak and loudness are compared with the repo limits.
- [ ] Candidate narration facts have been re-checked against primary sources.
- [ ] A human has watched/listened before the production decision.
