# Language contract — content and tooling

This repo's code, scripts, templates, and agent docs are in English. The film
content is in Bahasa Indonesia. This file lists strings whose language is fixed
on purpose. Do not translate them by accident.

## 1. Narrated content (the film itself)

The films are produced in **Bahasa Indonesia**. That means:

- `production/<slug>/01-research/narration.txt` — the narration script.
- `production/<slug>/01-research/caption.txt` — the posting caption.
- `production/<slug>/01-research/facts.md` — facts written for an Indonesian
  production, when the production is Indonesian.
- `prompts/NARRATION.md`, `prompts/NARRATION_STYLE.md` — narration prompt and
  style profile. The surrounding explanation is English; the quoted example
  sentences and the style rules about Indonesian phrasing stay Indonesian,
  because they describe the target language.
- Placeholder narration sentences in `template/01-research/*.example` and in
  test fixtures used as TTS/alignment input.

These are inputs to TTS and to the on-screen caption. Translating them would
change the product.

## 2. On-screen source labels (checked by tooling)

`scripts/check_narration.py` and `scripts/check_labels.py` verify that every
on-screen number carries a source label. The accepted label values are fixed:

```
RESMI | MEDIA | DIMODELKAN
```

They are matched by `LABEL_RE` in `check_narration.py` and explained in
`facts.md`. Keep the literal tokens in code, templates, and docs.

## 3. Storyboard table column names (checked by tooling)

`scripts/check_storyboard.py` parses the beat table in
`01-research/storyboard.md`. The required column names are English:

```
SID | Object | Action | Role
```

Optional columns that also count as shot description:

```
Camera | Background | Illustration | Motion
```

`COLUMN_REQUIRED` in `check_storyboard.py` matches these literal (lower-cased)
names. The template `storyboard.md.example` must keep them too, or every new
production fails Gate 0. The *cell contents* are written in Indonesian for
Indonesian productions; the headers are English.

## 4. Music/SFX mode tokens

`scripts/music.py` returns one of:

```
none | music | sfx
```

`scripts/06_finalize.sh` compares `MUSIC_MODE` against `none`, `music`, and
`sfx`. These are internal enum values, not user-facing prose. Keep them.

## 5. Forbidden brand word

`BRAND_GUARD=1` rejects the Indonesian word **bedah** and its derivatives.
The literal word appears in:

- `scripts/brand_guard.py` → `FORBIDDEN_WORDS = ("bedah",)`
- `scripts/check_brand.py`, `scripts/check_narration.py` (via `brand_guard`)
- docs and prompts, as the quoted forbidden term.

Keep it exactly; it is the thing being detected.

## 6. Filler/CTA patterns

`check_narration.py` has `CTA_PATTERNS` (`follow`, `like`, `subscribe`, …) and
`OPENING_PATTERNS` (`hai guys`, `jadi gini`, `oke`, `nah`, …). Those pattern
strings are Indonesian/English phrases being matched in an Indonesian
narration. Keep the patterns and their literal alternatives.

## 7. Judge verdict values

`.opencode/agents/judge-gate0.md`, `judge-gate2.md`, and `judge-gate3.md`
(protocol in `prompts/AI_JUDGE.md`) define the verdict values:

```
PUBLISH | FIX | REJECT
```

The values are part of the judge output contract. Keep them exactly. The other
judge JSON keys and rubric dimension names (e.g. `konten`, `teknis`, `putusan`,
`masalah`) are still Indonesian data; see `.opencode/agents/judge-gate*.md` and
`prompts/AI_JUDGE.md`.

## Rule of thumb

If a string is **input to the film**, **matched by a checker**, **compared in
code**, or **printed from stored data**, leave it. If a string is **read by a
human operator** (docstring, comment, error message, help text, report
heading), it is English.

## 8. Checker report keys

`check_narration.py`, `check_storyboard.py`, and `check_labels.py` emit a report
dict (via `--json` and consumed by their own `print_human_report`). Those keys
are English now: `metrics`, `summary`, `beat_count`, `label_count`,
`storyboard_path`, `narration_path`, `facts_path`, and the `metrics` sub-keys
(`word`, `syllables`, `estimated_seconds`, `tail_seconds`, `numbers_checked`,
`numbers_missing`, `important_numbers_missing`, `unit_numbers_missing`,
`numbers_ignored`, `longest_sentence_words`, `inline_tags`).

`tests/test_report_keys.py` runs the three real CLIs against the selftest
fixtures and fails if a read points at a key nothing writes. Keep that test:
the failure mode is a `KeyError` inside the human report, which only appears
when an operator runs the gate.

## 9. Words/alignment report keys

`04_tts_align.py` emits `narration_count`, `heard_count`, `monotonic`,
`going_backwards`, `short_duration`, `large_gap`, `not_allowed`. These are
contract keys asserted by `tests/test_words_schema.py`; do not rename them
without updating that test.

## 10. Storyboard headings accepted by `run.py`

`read_gate_checklist()` matches a `CHECKPOINTS.md` heading either by Gate
number (`GATE_FOR_STAGE`) or by the text `after stage N`. The template writes
`## Gate N — after stage 2`, and the older Indonesian `setelah tahap N` form is
no longer accepted. A heading that says `before stage N` deliberately does not
match, so the Gate 0 section is never mistaken for the Gate 1 checklist.
