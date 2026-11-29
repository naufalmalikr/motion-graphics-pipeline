# Intentional Indonesian — data contracts and content language

This repo's code, scripts, templates, and agent docs are in English. Three
things stay Indonesian on purpose. Do not "fix" them: they are data, not prose.

## 1. Narrated content (the film itself)

The films are produced in **Bahasa Indonesia**. That means:

- `production/<slug>/01-research/narration.txt` — the narration script.
- `production/<slug>/01-research/caption.txt` — the posting caption.
- `production/<slug>/01-research/facts.md` — facts written for an Indonesian
  production, when the production is Indonesian.
- `prompts/NASKAH.md`, `prompts/GAYA_NASKAH.md` — narration contract and style
  guide. The surrounding explanation is English; the quoted example sentences
  and the style rules about Indonesian phrasing stay Indonesian, because they
  describe the target language.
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
`01-research/storyboard.md`. The required column names are fixed:

```
SID | Objek | Aksi | Peran
```

Optional columns that also count as shot description:

```
Kamera | Latar | Ilustrasi | Gerak
```

`COLUMN_REQUIRED` in `check_storyboard.py` matches these literal (lower-cased)
names. The template `storyboard.md.example` must keep them too, or every new
production fails Gate 0. The *cell contents* are written in Indonesian for
Indonesian productions; the headers stay as above.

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

`prompts/AI_JURI.md` defines the verdict values:

```
TAYANG | PERBAIKI | TOLAK
```

`scripts/history.py` prints whatever string is stored in the judge JSON. The
values are part of the judge output contract. Keep them; translate the prose
around them.

## Rule of thumb

If a string is **input to the film**, **matched by a checker**, **compared in
code**, or **printed from stored data**, leave it. If a string is **read by a
human operator** (docstring, comment, error message, help text, report
heading), it is English.
