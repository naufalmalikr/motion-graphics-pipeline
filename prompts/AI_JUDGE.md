# AI Judge Prompt

Used at the final stage before posting. Paste it into the LLM of your choice.

Pick the version for the stage:

| Version | Used for | Output |
|---|---|---|
| **1** — transcript | quick check without vision, before an expensive render | 5-dimension score |
| **2** — visual | check frames/contact sheet after render | 5 visual dimension scores |
| **3** — A/B | compare two versions of the same film | winner + reason |
| **4** — 6+5 rubric | **default final scoring** before posting | 6 content + 5 technical + verdict |

Versions 1–3 are still used for quick stages and comparisons. For the final
publish decision, use **Version 4**; do not re-score with Version 1 except as a
comparison.

---

## Version 1 — Transcript scoring (no vision)

```
You are a short-video judge for Reels/TikTok/Shorts. You are strict but fair.
Reply ONLY with valid JSON, no extra explanation.

Here is the film data you must score:

TITLE: {title}
DURATION: {duration} seconds
NARRATION:
{narration}

WORD TIMELINE (seconds):
{words_json}

Score 1-10 for each dimension:

1. HOOK — Do the first 3 seconds make people stop scrolling?
   Benchmark: there is a concrete sound/situation, not a title or logo.
   
2. TEMPO — Is there any boring part?
   Benchmark: no pause > 0.8 seconds without an event.
   
3. KEJELASAN — Is every technical term explained?
   Benchmark: foreign terms are explained in the same sentence.
   
4. AKURASI — Do numbers have a clear source?
   Benchmark: no number without a label (RESMI/MEDIA/DIMODELKAN).
   
5. LOOP — Does the end connect to the beginning?
   Benchmark: the last sentence can be joined to the first sentence.

Reply:
{
  "hook": <1-10>,
  "tempo": <1-10>,
  "kejelasan": <1-10>,
  "akurasi": <1-10>,
  "loop": <1-10>,
  "rata_rata": <1-10>,
  "masalah_utama": ["...", "..."],
  "saran": [
    {"detik": <number>, "masalah": "...", "perbaikan": "..."}
  ],
  "putusan": "PUBLISH" | "FIX" | "REJECT"
}
```

Interpretation:
- `rata_rata >= 8` → PUBLISH
- `7 <= rata_rata < 8` → fix what is suggested, then publish
- `< 7` → REJECT, rewrite

---

## Version 2 — Visual scoring (using a vision model)

Send 4-6 frames from different seconds. Frames are captured with:

```bash
ffmpeg -i 06-output/film-final.mp4 \
  -vf "select='eq(n\,30)+eq(n\,150)+eq(n\,300)+eq(n\,450)+eq(n\,600)+eq(n\,750)'" \
  -vsync 0 frame_%02d.jpg
```

```
You are a motion graphics judge. These are 6 frames from a 1080x1920 vertical video.

Score 1-10:

1. HIERARKI — Is it clear what to look at first?
2. KETERBACAAN — Is the caption readable on a phone screen? (font >= 28pt, enough contrast)
3. KONSISTENSI — Are colour & typography consistent across frames?
4. KEPADATAN — Is it too busy or too empty?
5. DAYA TARIK — If this appeared in your feed, would you stop scrolling?

Reply with JSON:
{
  "hierarki": <1-10>,
  "keterbacaan": <1-10>,
  "konsistensi": <1-10>,
  "kepadatan": <1-10>,
  "daya_tarik": <1-10>,
  "rata_rata": <1-10>,
  "masalah": ["..."],
  "saran": ["..."]
}
```

---

## Version 3 — Comparison of two versions (A/B)

What this pipeline uses: compare two versions, not absolute scores.

```
These are two versions of the same film. Your task: pick the better one, and
explain why. Do not score absolutely — compare.

VERSION A:
- Duration: {duration_a}s
- Hook: "{hook_a}"
- Word count: {words_a}
- Caption changes every: {avg_caption_a}s

VERSION B:
- Duration: {duration_b}s
- Hook: "{hook_b}"
- Word count: {words_b}
- Caption changes every: {avg_caption_b}s

Reply with JSON:
{
  "pemenang": "A" | "B",
  "alasan": "...",
  "yang_bisa_diambil_dari_yang_kalah": ["..."],
  "kalau_digabung": "..."
}
```

---

## Version 4 — 6 content + 5 technical rubric (default final scoring)

This is the rubric for the final publish decision. Versions 1–3 are still used
for quick checks and comparisons, but the final numbers in `report.md` use this
rubric. The judge scores from the data sent, not from watching the video.

Data sent (paths relative to `production/<slug>/`):

| Placeholder | Source | Required |
|---|---|---|
| `{title}` | film title | yes |
| `{duration}` | final duration from `ffprobe` | yes |
| `{narration}` | `01-research/narration.txt` (inline TTS tags removed) | yes |
| `{words_json}` | `04-audio/words.json` | yes |
| `{labels_json}` | `01-research/labels.json` (labels + seconds) | optional |
| `{facts_md}` | `01-research/facts.md` | yes, for accuracy |
| `{contact_sheet}` | `06-output/qa/contact-sheet.jpg` + `caption-crops.jpg` | optional |

If there is no contact sheet, visual details must not be invented: write the
limitation in `masalah` (issues) and use a conservative score.

```
You are a short-video judge for Reels/TikTok/Shorts. You are strict but fair.
Reply ONLY with valid JSON, no extra explanation and no markdown.
Write the contents of "masalah" and "saran" in Bahasa Indonesia.

You cannot hear audio and cannot watch video. Score only from
the data given. If data for a dimension is missing, write
the limitation in "masalah" and do not invent a score. For a dimension with
no evidence at all, fill in 5 as a "not scored" marker (not a scoring value),
state it in "masalah", and do not treat that dimension as passing.
A "visual" score may only come from the contact sheet/crops.

FILM DATA

TITLE: {title}
DURATION: {duration} seconds
NARRATION:
{narration}

WORD TIMELINE (seconds, from words.json):
{words_json}

LABELS + TIMING (optional, from labels.json; write "-" if absent):
{labels_json}

FACTS (from facts.md, the basis for the accuracy check):
{facts_md}

CONTACT SHEET / CROPS (optional; path or attachment; write "-" if absent):
{contact_sheet}

CONTENT RUBRIC — score 1-10 for each dimension

1. hook — the first 3 seconds have a situation + sound, not a title/logo.
   Definition: the viewer immediately knows what this is about, and there is an event/sound.
   Benchmark: a concrete situation appears before second 3; no title/logo frame.

2. satu_pertanyaan — one question is answered completely; no side stories.
   Definition: the whole film serves one question, with no new dangling topic.
   Benchmark: for each segment you can point to which part of the main question is
   answered.

3. narator — one voice, one recording; no per-sentence splicing.
   Definition: the narration was recorded once with one voice and flows naturally.
   Benchmark: no voice changes, broken intonation, or patched pauses
   between sentences.

4. kepadatan — real numbers, real part names, terms explained in the same
   sentence.
   Definition: every second carries specific information, not generic sentences.
   Benchmark: no "banyak/beberapa/sesuatu" when a number or real name is
   available; technical terms are explained when they appear.

5. gambar_mengikuti_kata — labels appear when the word is spoken; narration does not
   wait for the image.
   Definition: the visual is a direct translation of the word being spoken.
   Benchmark: labels appear within ±0.3 seconds of the anchor word; narration does not stop
   waiting for an animation.

6. keterkaitan — a cheap object found in an ordinary home; the viewer feels this is about
   them.
   Definition: the example uses a daily object they can hold, not a
   laboratory.
   Benchmark: the object exists in an ordinary home/office and there is a sentence that connects it
   to the viewer's experience.

TECHNICAL RUBRIC — score 1-10 for each dimension

1. tempo — no boring part.
   Benchmark: no pause >0.8 seconds without an event; pace 4.5-5.8 syllables
   per second (~125-160 WPM). Slower is acceptable when technical terms are
   explained; do not reward speed alone.
2. kejelasan — every technical term is explained and the caption is readable.
   Benchmark: foreign terms are explained in the same sentence; caption >=28pt and
   sentences <=18 words.
3. akurasi — numbers have a clear source.
   Benchmark: every number is in facts.md and labeled RESMI/MEDIA/DIMODELKAN.
4. loop — the end connects to the beginning.
   Benchmark: the last sentence can be joined to the first sentence; the last frame
   connects to the first frame.
5. visual — hierarchy, readability, consistency, density, appeal.
   Benchmark: one clear focus per frame, caption readable on a phone screen,
   consistent colour/typography, not busy or empty, and makes people
   stop scrolling. Score only from the contact sheet/crops.

VERDICT THRESHOLDS
Content average = average of the 6 content dimensions.
Technical average = average of the 5 technical dimensions.

- PUBLISH: content average >= 8 AND all content dimensions >= 6 AND technical
  average >= 7.5.
- FIX: content average 7 to < 8 OR any content dimension 5 to
  < 6 OR content meets the PUBLISH conditions but the technical average < 7.5.
- REJECT: content average < 7 OR any content dimension < 5.
- Tie-break: if two rules collide, take the stricter one in the order
  REJECT > FIX > PUBLISH. Example: content average 8.1 with one dimension
  5.5 -> FIX, not PUBLISH; content average 7.2 with one dimension 4.9
  -> REJECT, not FIX. An exact average of 8 is PUBLISH only if all
  content dimensions >= 6 and the technical average >= 7.5; otherwise, FIX.
  An exact dimension of 6 still passes the PUBLISH condition.

EVIDENCE RULES

- Score only from the data above. Do not invent numbers, names, times, or
  frame details.
- "narator" cannot be scored from text; without evidence of one voice/one recording,
  fill in a neutral 5 and write it in "masalah".
- "hook" can only have its situation checked from the narration; do not claim a sound
  if there is no sound evidence.
- Without a contact sheet, do not give a high "visual" score; write the limitation.
- Without labels/timeline, do not score word-label sync; write the limitation.
- Every suggestion must point to a second and a fix that can be performed.

Reply with JSON in exactly this shape:
{
  "konten": {
    "hook": 0,
    "satu_pertanyaan": 0,
    "narator": 0,
    "kepadatan": 0,
    "gambar_mengikuti_kata": 0,
    "keterkaitan": 0
  },
  "teknis": {
    "tempo": 0,
    "kejelasan": 0,
    "akurasi": 0,
    "loop": 0,
    "visual": 0
  },
  "masalah": ["..."],
  "saran": [{"detik": 0, "masalah": "...", "perbaikan": "..."}],
  "putusan": "PUBLISH"
}
```

The JSON keys `konten`, `teknis`, `masalah`, `saran`, `putusan`, `detik`,
`perbaikan`, and the rubric dimension names are data consumed by
`scripts/history.py` and by the report template; keep them exactly as written.

Interpretation and tie-break:

- Averages are computed from the 6 content and 5 technical dimensions; show one decimal.
- `PUBLISH` needs three conditions at once: content ≥8, all content dimensions ≥6,
  technical ≥7.5. If content passes but technical <7.5 → `FIX`.
- `FIX` also applies to a content dimension of 5 to <6. An exact dimension of 6
  still passes.
- If two rules collide, take the stricter one: `REJECT` > `FIX` >
  `PUBLISH`. Example: average 8.1 with one dimension 5.5 → `FIX`.
- Number boundaries: an exact average of 8 is `PUBLISH` only if all content dimensions ≥6
  and technical ≥7.5; otherwise, `FIX`. An exact dimension of 6 passes the
  `PUBLISH` condition; an exact dimension of 5 goes to `FIX` (not `REJECT`).
- `putusan` may only be one of `PUBLISH`, `FIX`, `REJECT`.

Storing the result:

- Save the LLM answer in `production/<slug>/06-output/judge/judge-v<N>.json`.
  `N` is the scoring sequence for that film (`judge-v1.json`, `judge-v2.json`, ...),
  not the rubric version number. Do not overwrite a previous round's result.
- Summarize the 6+5 in `report.md` under Quality gate. Example table:

```markdown
| Content | Score | Technical | Score |
|---|---|---|---|
| hook | 8 | tempo | 8 |
| satu_pertanyaan | 8 | kejelasan | 8 |
| narator | 7 | akurasi | 9 |
| kepadatan | 8 | loop | 8 |
| gambar_mengikuti_kata | 8 | visual | 7 |
| keterkaitan | 9 | | |
| **Content average** | **8.0** | **Technical average** | **8.0** |

Verdict: **PUBLISH**.
```

Example copy command (manual, not automatic):

```bash
# from the repo root; save the LLM answer to /tmp/opencode/judge.json first
PROD=production/<slug>
N=1
mkdir -p "$PROD/06-output/judge"
cp /tmp/opencode/judge.json "$PROD/06-output/judge/judge-v$N.json"
python3 -m json.tool "$PROD/06-output/judge/judge-v$N.json" > /dev/null \
  && echo "JSON valid: $PROD/06-output/judge/judge-v$N.json"
```

---

## Usage notes

- Do not send the whole video to the LLM. A transcript + frames is cheap enough
  and the result is more objective.
- Keep every scoring result in `06-output/judge/`. After 10 films, you
  have data to see which dimensions correlate most with performance.
- **The AI judge is not the truth.** It is fast, not right. You decide.

---

## Evidence checklist before scoring

Run this before sending data to the Version 4 judge. If one point is missing,
write it in `masalah`; do not let the judge invent it.

- [ ] **The first 3 seconds** state a daily-life fact the audience knows, then ask the one core question; not a title/logo.
- [ ] **One question** is answered completely; no dangling side stories.
- [ ] **Technical terms** are explained in the same sentence where they appear.
- [ ] **All numbers** are in `facts.md` with the label RESMI/MEDIA/DIMODELKAN.
- [ ] **The caption does not cover the object** and stays in the safe area (check `caption-crops.jpg`).
- [ ] **The loop connects**: the last sentence hangs and is completed by the first sentence.
- [ ] **Loudness** −16 LUFS ±1 and true peak ≤ −1.5 dBTP (from `qa-final.json`).
