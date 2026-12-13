# Narration Style Profile

Status: Accepted
Analyzed: 28 Nov 2026
Source: the 10 most popular Shorts from one reference explainer channel
(639 Shorts, sorted by view count).
Method: `yt-dlp` metadata + `id-orig` auto-caption (VTT). No reference
sentence is copied into this document.
Limit: AI does not watch and does not listen. All findings below come only
from auto-caption text and metadata; visuals, audio, and feel are **NOT** covered.
Auto-caption is a machine transcript, it can mishear and mispunctuate.

---

## 1. Permission and limits

- Third-party reference. Only **grammar/format** is taken: hook order,
  sentence length, opening type, closing type, pace, number density.
- Do not copy sentences, titles, facts, numbers, brand names, or jokes.
- Popularity is not proof of truth. Some topics on this list are sensational
  and need extra fact-checking. New production facts still require a primary
  source and the labels **RESMI / MEDIA / DIMODELKAN**.
- No reference footage/audio is downloaded into the repo.

---

## 2. Ten most popular videos (as of 28 Nov 2026)

| # | Views | Duration | Words | WPM | Sentences | Avg words/sentence | Sentences ≤8 words | Question marks | Numbers |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 22,372,348 | 65 s | 170 | 157 | 10 | 16.7 | 20% | 1 | 4 |
| 2 | 19,963,694 | 72 s | 158 | 132 | 1* | —* | —* | 0 | 3 |
| 3 | 13,010,171 | 76 s | 197 | 156 | 14 | 14.1 | 36% | 2 | 3 |
| 4 | 11,755,391 | 69 s | 201 | 175 | 11 | 18.1 | 9% | 0 | 2 |
| 5 | 10,988,886 | 67 s | 157 | 141 | 9 | 17.3 | 0% | 0 | 5 |
| 6 | 9,771,888 | 61 s | 160 | 157 | 12 | 13.2 | 42% | 1 | 5 |
| 7 | 9,636,302 | 88 s | 213 | 145 | 19 | 11.2 | 53% | 2 | 1 |
| 8 | 9,333,365 | 66 s | 186 | 169 | 10 | 18.5 | 10% | 1 | 1 |
| 9 | 8,657,916 | 59 s | 156 | 159 | 9 | 17.3 | 11% | 1 | 0 |
| 10 | 8,136,483 | 72 s | 180 | 150 | 18 | 10.0 | 39% | 2 | 0 |

\* The auto-caption for video #2 has almost no punctuation, so the sentence count is not
valid. This video is excluded from the average sentence length.

**Average of the 9 valid videos:** 14.4 words/sentence (median 13, max 39);
29% of sentences ≤8 words; 9% of sentences >25 words.

**Average of all 10 videos:** 69.5 seconds; 177.8 words; **153.5 WPM** (range
132–175). Total 1,778 words, 10 question marks, 24 numbers.

---

## 3. Observable grammar

### 3.1 Hook (first 3 seconds)

On average **6.7 words** are spoken before the 3rd second. No greeting, logo,
or "hai guys". Six of ten open with a question; the rest are an experienced
moment, a "bayangkan" scenario, or a surprising claim.

The three most common patterns:

1. **Curiosity question** — "kok bisa", "kenapa", "gimana caranya".
   The question is about a concrete object, not an abstract topic.
2. **Direct experience** — an opening that calls up the viewer's memory
   ("pernah lihat/pegang/dengar ..."). Fits the 3-second hook of the pipeline.
3. **Scenario/claim** — "bayangkan jika ..." or one strange fact in the first
   sentence, then the question follows.

What it does not do: explain the topic, name the channel, ask for a follow, or
open with a statistical number.

The reference set often opens with a question; the pipeline now puts a
familiar daily-life fact in sentence 1 and the one core question in sentence 2.
The last sentence is a hanging fragment that sentence 1 completes when the film loops.
This is a deliberate change from the reference pattern, not a description of it.

### 3.2 Body: one mechanism, a chain of cause

- One object, one question. No "5 facts" list.
- The mechanism is explained as a sequence: initial condition → the part that
  works → effect. Dominant connectives: **karena, ketika/saat, sehingga, tapi**.
- Real part names are often named (metal type, coating, fiber, temperature), not
  just "special material" or "advanced technology".
- Sentence rhythm varies: there is a short 4–8 word sentence as a punch, then a
  16–24 word sentence that strings cause and effect together. Not every sentence
  is long, not every sentence is short.
- Personal pronouns are rare: "kita" 4 times and "kamu/kalian" 5 times in 1,778
  words. The narration feels impersonal and factual, not a teacher lecturing.

### 3.3 Closing

A strong closing is usually a **reframe**, not a summary:

- "jadi bukan X-nya, tapi cara Y..."
- "dan itulah alasan kenapa..."
- "jadi saat kamu lihat X, ingat Y..."

Some videos end with a specification detail or material name; this feels like a
dangling ending and is not a pattern to imitate. This reference also does
**not** build a literal loop back to the first sentence.
**The pipeline still uses a loop**; the loop must be built on top of the reframe,
not replace the payoff.

### 3.4 Numbers

Only **24 numbers in 1,778 words** (≈1.3 per 100 words); two videos have no
numbers at all. The numbers that appear are usually material specifications
(temperature, percent, year), not opening statistics. This differs from the
"use numbers" push in `NARRATION.md`: in the reference, **part names and mechanism**
matter more than number density.

### 3.5 Title and tone

- Title 4–8 words: concrete object + a word that creates curiosity. Not a long
  question.
- Tone: curious, confident, slightly dramatic. No "sangat", "banget",
  "sekali"; drama comes from facts and contrast, not intensifier words.
- Consistent hashtags; not part of the narration.

---

## 4. What is taken and what is not

| Taken | Not taken |
|---|---|
| Fact + question hook (known fact first, question second) | Reference sentences, titles, and jokes |
| One object, one mechanism, a chain of cause | Sensational/medical claims without a source |
| Real part names | Reference numbers and facts without re-checking |
| Short–long–short rhythm | 65–88 s duration without a comprehension check |
| Hanging closing completed by the first sentence | Endings that dangle on a specification |
| Pace 145–160 WPM (slower when terms need it) | Pace 175 WPM (too fast for technical terms) |
| Object title + curiosity | Clickbait that promises something false |

---

## 5. Adaptation to the current duration contract

- 150–158 words. Duration: **58–60 s normal; 60–75 s warn; 75–90 s long with
  explicit human approval; >90 s fail**. The word count does not rise with the
  longer bands; they are for a slower pace and more pauses.
- The normal pace is **2.57 words/second** (154 WPM, the fast end of the
  reference range). A natural pace around **127 WPM** is allowed in the warn
  band when it helps technical terms land; the human judges it at Gate 1.
- Structure: sentence 1 = known daily fact; sentence 2 = the one core
  question; middle = cause + mechanism + answer; last = a hanging fragment
  completed by sentence 1 on loop.
- Measured with edge-tts `id-ID-ArdiNeural --rate +15%`: the 150-word sample
  narration becomes **58.34 seconds**. 158 words is about 61.4 seconds.
- Measured with OpenRouter/HeyGen `bram` on 2026-12-14: a 154-word narration
  at natural speed was **72.39 s** (127.6 WPM) after pause prep. The human
  judged it more comfortable than the same take at 1.10x (65.8 s) and 1.21x
  (61.4 s). Do not force `atempo` inside the 60–75 s band.
- `NARRATION.md`, `check_narration.py`, `AGENTS.md`, `04_tts_align.py`, and
  `qa_final.py` share the bands through `scripts/duration_contract.py`.
- Risk: a slower pace lowers retention; a faster pace hurts comprehension.
  Gate 1 (phone) and Gate 4 (watch twice) are the human checks.

Evaluation plan: after 2–3 productions, compare retention and average watch
between films in the normal band and films in the warn band. If the slower
films keep retention and land technical terms better, keep the slower pace;
if they lose retention, shorten the script before raising the tempo.

---

## 6. Insert prompt for `NARRATION.md`

The block already added to `NARRATION.md` (the STYLE section), without changing the
facts/CTA/brand rules:

```
NARRATION STYLE (grammatical reference, not text to copy; narration is written
in Bahasa Indonesia):

- 3-SECOND HOOK. The first 8 words at most must directly contain one of:
  (a) an experience the viewer has had, (b) a "kok bisa /
  kenapa / gimana caranya" question about a concrete object, (c) a "bayangkan"
  scenario. No greeting, no channel name.
- ONE OBJECT, ONE MECHANISM. Do not make a list of facts. Explain the sequence
  condition -> the part that works -> effect.
- RHYTHM. Every 2-3 explanatory sentences, insert one short sentence (<=8 words)
  as a punch. Explanatory sentences are usually 10-15 words; 18 words max,
  and at most two commas. Do not make every sentence long.
- REAL PART NAMES. Name the correct material/part (example: stainless
  316L, titanium nitride, bakelite), not "special material".
- NUMBERS. At most 1-2 numbers per narration, and only if the number is surprising
  or explains scale. Numbers are still required in facts.md. Part names and
  mechanism matter more than many numbers.
- CLOSING. Close with a "bukan X, tapi Y" reframe or "itu sebabnya...",
  then one sentence that points back to the object in the hook. Do not
  repeat the first sentence literally.
- TONE. Impersonal, confident, no "sangat/banget/sekali", no CTA.
```

---

## 7. Original narration sample (not production narration)

Sample topic: **kenapa gagang panci logam ikut panas** (why a metal pan handle
gets hot too). The facts have not been verified for production; this is only a
rhythm demonstration. No sentence is from the reference.

### Sample — 150 words (contract target)

> Pernah pegang gagang panci stainless yang ikut panas? Awalnya dingin, lalu
> ujung jari terasa perih. Panas dari api tidak melompat ke gagang. Ia
> merambat lewat logam, dari atom ke atom. Di dalam stainless, elektron bebas
> bergerak membawa energi. Saat dasar panci dipanaskan, elektron itu
> bertumbukan lebih cepat. Tumbukan demi tumbukan memindahkan energi ke
> bagian yang lebih dingin. Ujung gagang yang dekat panci memanas lebih dulu.
> Ujung yang jauh menyusul, tapi lebih lambat, karena jalurnya lebih panjang.
> Stainless bukan konduktor terbaik, tapi tetap jauh lebih baik daripada
> plastik. Gagang plastik atau bakelit memutus jalur itu. Ikatan polimernya
> tidak punya elektron bebas, jadi panas merambat jauh lebih pelan. Semakin
> panjang gagang, semakin banyak atom yang harus dilalui. Karena itu, gagang
> logam sering dibuat berongga atau dilapisi bahan lain. Jadi bukan apinya
> yang menjalar ke tanganmu, tapi rantai tumbukan di dalam logam. Dan saat
> kamu memegang gagang stainless, tanganmu sedang merasakan rantai itu.

Word count: **150** (target 150–158; the normal pace is ~154 WPM).

---

## 8. Decisions already made

1. **Pace/words:** 150–158 words; normal pace ~154 WPM (edge-tts `+15%`);
   a slower natural pace is allowed in the 60–75 s warn band.
2. **Hook:** three patterns — experience, pure question, or "bayangkan".
3. **Loop:** "bukan X, tapi Y" reframe + callback to the hook object; the loop is
   still required, but it does not have to repeat the first sentence.
4. **Numbers:** at most 1–2 numbers per narration; all numbers are still required in
   `facts.md` with a source label.
5. **Long sentences:** the `check_narration.py` limit was raised from 15 to **18
   words**; above 18 is still a WARN.

Changes already applied:

- `prompts/NARRATION.md`: target 150–158, hard fail >165, new STYLE block.
- `scripts/check_narration.py`: target/warn/fail, pace 2.57, duration bands
  from `scripts/duration_contract.py`, syllable rate 5.8/s, sentence length 18.
- `scripts/04_tts_align.py`: target 150–158, hard fail 165, edge rate +15%,
  Google `speaking_rate=1.15`, atempo only above 75 s (max 1.10x).
- `scripts/qa_final.py`: the same duration bands at Gate 4.
- `AGENTS.md`, `README.md`, `TUTORIAL.md`, `docs/RUNBOOK.md`,
  `template/README.md`, `DESIGN.md`: contract numbers aligned.
- Word-limit and duration-band tests updated.

Listened on 2026-12-14 (human decision): the natural 72.39 s take was preferred
over 1.10x (65.8 s) and 1.21x (61.4 s). The contract now allows the warn and
long bands. AI cannot hear; the human made the pace decision at Gate 1.
