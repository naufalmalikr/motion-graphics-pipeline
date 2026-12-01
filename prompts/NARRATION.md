# Narration Prompt

Prompt for producing 60-second explainer narration.

| Film | Target words | Hard fail |
|---|---|---|
| **60 seconds** | **150–158 words** | **>165 words** |

## Quick check before TTS

Run from the repo root:

```bash
python scripts/check_narration.py --production production/<slug>
python scripts/check_narration.py --production production/<slug> --strict
```

`--strict` fails CTA, an opening that is not a hook, and numbers with units that
are not in `facts.md`. The structure check (`sentence 1 = known fact,
sentence 2 = hook question, last sentence hangs`) is a **warning**, not a fail;
the human judges whether the fact is really familiar and whether the loop lands
at Gate 4. The duration figures in the script are **estimates** from
words/pace, not render output.

---

## Research + narration prompt (one shot)

Target: **60-second film, 150–158 words**. Target pace ~154 WPM (edge-tts
`--rate +15%`).

```
You write narration for short educational videos in Bahasa Indonesia. Style: dense,
concrete, no filler. Audience: laypeople who are curious "how can that be?".

TOPIC: {topic}

TASK:

1. RESEARCH. Find technical facts about this topic. For each number, determine
   its source and give it a label:
   - RESMI: manuals, datasheets, standards (SNI, IEC), manufacturer brochures
   - MEDIA: articles, reviews, videos (less credible)
   - DIMODELKAN: your own calculation (must NOT be written as fact on screen)

2. CHOOSE ONE QUESTION. Not "everything about X". One question that can be
   answered completely in 60 seconds.

3. WRITE 150-158 WORDS OF NARRATION for a 60-second film. Structure:
   - KNOWN FACT (sentence 1, first 8 words at most): a daily-life fact the
     audience already knows. State it casually, no question, no number. This
     sentence is the loop target: the last sentence must point back to it.
   - HOOK QUESTION (sentence 2): the one core question, immediately after the
     fact. It may compare the object to something familiar. Exactly one
     question mark in the whole narration.
   - MATERIAL + ANSWER (6-10 sentences): answer the question. Start with the
     mismatch, then the mechanism and real part names. One technical term per
     sentence, explained in that same sentence. Numbers only if they explain scale.
   - EFFECT (1 sentence): the end result.
   - CODA (1 sentence, optional): a related everyday case that leads naturally
     to the loop.
   - HANGING LOOP (last sentence): deliberately incomplete, e.g. End with "..."
     or a dash, not a full stop. The first sentence completes it when the film loops.

STYLE:
- One object, one mechanism. Do not make a list of facts.
- Casual, conversational Bahasa Indonesia: gak, kayak, bikin, cuma, pas,
  biar, ngatur, nurunin, nyimpen. It should sound like a smart friend, not a
  textbook.
- Short-long rhythm: every 2-3 explanatory sentences, insert one short sentence
  (<=8 words). Explanatory sentences are usually 10-15 words, 18 words max.
- Cause-effect connectives: karena, pas, bikin, jadi, tapi.
- Real part names matter more than numbers. At most 1-2 numbers per narration,
  and only if the number is surprising or explains scale.
- Confident, not stiff. No "sangat", "banget", "sekali".

HARD RULES:
- No "hai guys", "jadi gini", "oke", "nah". Get to the point.
- No word "bedah" or its derivatives (dibedah, membedah, bedahwarna),
  no brand names. Use neutral words: dibongkar, dibuka, dijelaskan.
- Every technical term is explained in the same sentence.
- No follow/like request inside the narration.
- Active verbs. The last sentence is the one exception: it is a fragment that
  hangs on purpose.

REPLY with the format:

## FACTS
| Fact | Number | Label | Source |
|---|---|---|---|
| ... | ... | RESMI/MEDIA/DIMODELKAN | ... |

## NARRATION
<narration, 150-158 words for 60 seconds, one sentence per line with S01|,
S02|, ... in Bahasa Indonesia; the last line ends with "...">

## TTS SPELLING
```json
{
  "word in narration": "pronunciation"
}
```

## NOTES
- word count: <n> (target 150-158 for 60 seconds)
- estimated duration: <n> seconds
- technical terms explained: <list>
```

The three source labels RESMI/MEDIA/DIMODELKAN are data values and stay in
Bahasa Indonesia because `check_narration.py`, `facts.md`, and the judge rubric
parse them. The narration itself is written in Bahasa Indonesia (the films are
in Bahasa Indonesia); the surrounding instructions and section labels are in
English.

---

## Narration validation prompt (after getting a draft)

```
You are a strict editor. This is the narration for a 60-second video:

{narration}

Check it, and reply with the list of violations ONLY (if none, write "clean"):

1. Is sentence 1 a daily-life fact the audience already knows (not a question)?
2. Is sentence 2 the one core question (ends with "?")?
3. Is there exactly one question in the whole narration?
4. Does the last sentence hang (ends with "..." or a dash) and is it completed
   by sentence 1 when the film loops?
5. Are there filler words? (jadi gini, nah, oke, guys, sangat, banget, sekali)
6. Is there a technical term that is NOT explained in the same sentence?
7. Is there a sentence > 18 words (except the hanging last fragment)?
8. Is there a number without a unit?
9. Is there a claim without a checkable source?
10. How many words? (150-158 for 60 seconds; hard fail >165)

Reply format:
- [number] problematic sentence → suggested fix
```

---

## Topic selection prompt (if there is no idea yet)

```
You are an educational content producer. Propose 5 "how it works" video topics
for an Indonesian audience.

CRITERIA for each topic:
- An object found in almost every Indonesian home
- Priced below Rp500 thousand (viewers feel this is about them)
- Has an interesting internal mechanism when taken apart
- Can be answered in 60 seconds
- Has one surprising number that can be checked

For each topic, give:
- Title (question form, max 8 words)
- Core question (one sentence)
- 3 key facts + source label
- 3D model difficulty (1-5, 1 = a simple open-source model already exists)
- Viral potential score (1-10) + short reason

Sort from easiest to make but with the biggest potential.

Reply as a markdown table.
```

Pick one with **low 3D difficulty but a high viral score**. Do not start with a
complicated film.

### If there is already published-performance data

If `production/*/performance.md` exists, run this first:

```bash
python scripts/performance.py
```

Use the **retention** and **average watch** ranking as input: compare films at
the same age since publication, not absolute numbers. Topics whose pattern
resembles high-retention films may be prioritized; topics that resemble
low-retention films should not be repeated without a new reason. This data is
input, not a guarantee — do not promise views in the narration or caption.

---

## Notes

- **60-second film:** narration **150-158 words**; **hard fail >165 words**.
  The working estimate uses a pace of **2.57 words/second** (154 WPM) + a 0.4 s
  tail, and still has to be re-measured from the actual audio/render.
- 154 WPM was measured from edge-tts `id-ID-ArdiNeural --rate +15%`: 150 words
  became 58.34 seconds. If the audio is still too long, check the word count and
  `spelling.json` first; do not immediately raise the tempo. If it is too short,
  lower `--rate` to +10% after a human check.
- Keep every narration ever written. After 20 films, you can see which patterns
  perform well.
