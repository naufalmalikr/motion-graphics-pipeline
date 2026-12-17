#!/usr/bin/env python3
"""check_narration.py — lint the narration before TTS (Gate 0).

Checks the production narration against the rules in AGENTS.md: word count,
duration estimate, syllables, CTA, opening, long sentences, numbers vs
facts.md, questions, source labels, the forbidden brand word, and the new
structure (sentence 1 = known fact, sentence 2 = hook question, last sentence
= hanging loop). The structure check is a WARN, not a FAIL: whether the fact is
really familiar and whether the loop lands is the human's job at Gate 0/Gate 4.
Inline TTS tags (`[serious]`, `[pause]`) are allowed in `narration.txt`; they
are validated and stripped before word counts and structure checks. The caption
is checked too when `BRAND_GUARD=1`.

Examples:
    python scripts/check_narration.py --production production/<slug>
    python scripts/check_narration.py --production production/<slug> --strict
    python scripts/check_narration.py --production production/<slug> --json

Exit 1 if there is a FAIL, 0 if PASS (including WARN).

The TAIL for the duration estimate is read from `production/<slug>/job.env`
via `scripts/jobcfg.py` when `--tail` is not given, so the number here matches
the one used by TTS/render. An explicit `--tail` still wins.

For numbers: number words without a unit (e.g. "Satu", "Dua") and small
digits/years without a unit are only reported as info. What can become a WARN
(and FAIL in `--strict`) is a number with a unit/quantitative context or a
digit that is not a small number/year — those are fact claims that must exist
in `facts.md`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:  # imported as `scripts.check_narration` (unit tests)
    from scripts import (
        brand_guard, duration_contract, jobcfg, narration_tags, prodpaths,
    )
except ImportError:  # run directly: python scripts/check_narration.py
    import brand_guard
    import duration_contract
    import jobcfg
    import narration_tags
    import prodpaths

# --- Rule limits (one place, easy to check) --------------------------------

TARGET_MIN_WORD = 150
TARGET_MAX_WORD = 158
WARN_MIN_WORD = 140
WARN_MAX_WORD = 165
FAIL_MAX_WORD = 165

# 2.57 words/s = 154 WPM. Measured from edge-tts id-ID-ArdiNeural --rate +15%
# on a 150-word sample narration: 58.34 s. This is the normal-pace planning
# estimate, not a promise; a natural take may be slower. See
# prompts/NARRATION_STYLE.md and scripts/duration_contract.py.
DEFAULT_PACE = 2.57  # words/second
DEFAULT_TAIL = 0.4  # seconds

# 5.8 syllables/s is the fast end of the tempo benchmark in the judge gate prompts (.opencode/agents/judge-gate*.md).
# Use a rate, not a fixed count: a 362-syllable narration is dense at 60 s but
# fine at 72 s.
SYLLABLE_RATE_WARN = 5.8
MAX_WORD_SENTENCE = 18
OPENING_WORD = 12

# --- Patterns -------------------------------------------------------------

# Line prefix: "S01|Text..." or "S01: Text..."
PREFIX_RE = re.compile(r"^\s*S\d{1,3}\s*[|:]\s*", re.IGNORECASE)

WORD_RE = re.compile(r"[\w’'-]+", re.UNICODE)
VOWEL_GROUP_RE = re.compile(r"[aiueo]+")

DIGIT_RE = re.compile(r"\d+(?:[.,]\d+)*")
NUMBER_WORD_RE = re.compile(
    r"\b(satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|"
    r"sebelas|belas|puluh|ratus|ribu|juta)\b",
    re.IGNORECASE,
)

CTA_PATTERNS = (
    (re.compile(r"\bfollow\b", re.IGNORECASE), "follow"),
    (re.compile(r"\blike\b", re.IGNORECASE), "like"),
    (re.compile(r"\bsubscribe\b", re.IGNORECASE), "subscribe"),
    (re.compile(r"\bshare\b", re.IGNORECASE), "share"),
    (re.compile(r"\bkomen\b", re.IGNORECASE), "komen"),
    (re.compile(r"\bcek\s+link\b", re.IGNORECASE), "cek link"),
    (re.compile(r"\bdi\s+bio\b", re.IGNORECASE), "di bio"),
    (re.compile(r"\bklik\s+link\b", re.IGNORECASE), "klik link"),
)

OPENING_PATTERNS = (
    (re.compile(r"\bhai\s+guys\b", re.IGNORECASE), "hai guys"),
    (re.compile(r"\bhalo\s+guys\b", re.IGNORECASE), "halo guys"),
    (re.compile(r"\bjadi\s+gini\b", re.IGNORECASE), "jadi gini"),
    (re.compile(r"\boke\b", re.IGNORECASE), "oke"),
    (re.compile(r"\bnah\b", re.IGNORECASE), "nah"),
    (re.compile(r"\bselamat\s+datang\b", re.IGNORECASE), "selamat datang"),
)

# Abbreviations whose period is not a sentence end.
ABBREVIATIONS = ("dll", "dsb", "No", "Dr", "vs", "dkk", "hlm", "Prof", "Sdr")

# Units counted as "with a unit" in strict mode.
UNIT_SUFFIX_RE = re.compile(
    r"^\s*(%|°|derajat\b|mm\b|cm\b|kg\b|g\b|dpi\b|ppi\b|kHz\b|Hz\b|"
    r"LUFS\b|dBTP\b|dB\b|nm\b|watt\b|W\b|V\b|fps\b|detik\b|menit\b|"
    r"jam\b|rupiah\b|Rp\b)",
    re.IGNORECASE,
)
UNIT_PREFIX_RE = re.compile(r"(?:\bRp\.?|\brupiah)\s*$", re.IGNORECASE)

LABEL_RE = re.compile(r"\b(RESMI|MEDIA|DIMODELKAN)\b", re.IGNORECASE)


# --- Read and count -------------------------------------------------------


def read_narration(path: Path) -> tuple[str, bool]:
    """Read the narration from a file."""
    return parse_narration(path.read_text(encoding="utf-8-sig"))


def parse_narration(raw: str) -> tuple[str, bool]:
    """Parse the narration, stripping SIDs and inline TTS tags.

    `narration.txt` is the single source and may carry HeyGen tags such as
    `[serious]`/`[pause]`. Tags are sent only to TTS; every check and caption
    uses the clean text returned here. `analyze()` separately validates the
    raw tags so a malformed tag is still a Gate 0 failure.
    """
    baris: list[str] = []
    use_prefix = False
    for line in raw.splitlines():
        text_2 = line.strip()
        if not text_2 or text_2.startswith("#"):
            continue
        m = PREFIX_RE.match(text_2)
        if m:
            use_prefix = True
            text_2 = text_2[m.end():].strip()
        text_2 = narration_tags.strip_tags(text_2)
        if text_2:
            baris.append(text_2)
    return " ".join(baris), use_prefix


def word_list(text: str) -> list[str]:
    return [t for t in WORD_RE.findall(text) if any(c.isalnum() for c in t)]


def count_syllables(text: str) -> int:
    """Count consecutive vowel groups; digits produce no vowels."""
    return len(VOWEL_GROUP_RE.findall(text.casefold()))


def split_sentences(text: str) -> list[str]:
    """Split on .?! without breaking abbreviations and decimal/thousand numbers."""
    dilindungi = text
    for singkatan in ABBREVIATIONS:
        dilindungi = re.sub(
            rf"\b({re.escape(singkatan)})\.(?=\s|$)",
            r"\1<DOT>",
            dilindungi,
            flags=re.IGNORECASE,
        )
    # 1.920 and 2.05 are not sentence ends.
    dilindungi = re.sub(r"(?<=\d)\.(?=\d)", "<DOT>", dilindungi)
    cut = re.split(r"[.!?]+", dilindungi)
    result = []
    for part in cut:
        part = part.replace("<DOT>", ".").strip()
        if part:
            result.append(part)
    return result


def extract_numbers(text: str) -> list[dict]:
    """Collect digit numbers and number words with their position and unit."""
    result: list[dict] = []
    for m in DIGIT_RE.finditer(text):
        token = m.group(0)
        result.append(
            {
                "text": token,
                "kind": "digit",
                "start": m.start(),
                "end": m.end(),
                "unit": _unit_around(text, m.start(), m.end()),
            }
        )
    for m in NUMBER_WORD_RE.finditer(text):
        result.append(
            {
                "text": m.group(0),
                "kind": "word",
                "start": m.start(),
                "end": m.end(),
                "unit": _unit_around(text, m.start(), m.end()),
            }
        )
    result.sort(key=lambda n: n["start"])
    return result


def _unit_around(text: str, start: int, finished: int) -> str | None:
    following = text[finished: finished + 24]
    m = UNIT_SUFFIX_RE.match(following)
    if m:
        return m.group(1)
    before = text[max(0, start - 16):start]
    if UNIT_PREFIX_RE.search(before):
        return "Rp"
    return None


def _value_number(token: str) -> float | None:
    if not token or not token[0].isdigit():
        return None
    clean = token.replace(".", "").replace(",", ".")
    try:
        return float(clean)
    except ValueError:
        return None


def _number_small_or_year(token: str) -> bool:
    value = _value_number(token)
    if value is None:
        return False
    if value.is_integer():
        whole = int(value)
        if 0 <= whole <= 10:
            return True
        if 1900 <= whole <= 2100:
            return True
    return False


def _number_in_facts(token: str, facts: str, kind: str) -> bool:
    if not facts:
        return False
    if kind == "digit":
        candidates = {token, token.replace(".", "").replace(",", "")}
        for variant in candidates:
            pattern = rf"(?<![\d.,]){re.escape(variant)}(?![\d.,])"
            if re.search(pattern, facts):
                return True
        return False
    pattern = rf"(?<!\w){re.escape(token.casefold())}(?!\w)"
    return re.search(pattern, facts.casefold()) is not None


def _number_important(n: dict) -> bool:
    """True if the missing number deserves a warning/fail.

    Number words without a unit ("Satu piksel") are often not fact claims, and
    so are small digits/years without a unit. What matters: a number with a
    unit/quantitative context ("500 watt", "60 detik") or a digit that is not a
    small number/year.
    """
    if n["unit"]:
        return True
    return n["kind"] == "digit" and not _number_small_or_year(n["text"])


def find_cta(text: str) -> list[str]:
    found: list[str] = []
    for pattern, name in CTA_PATTERNS:
        if pattern.search(text):
            found.append(name)
    return found


def find_opening(text: str) -> list[str]:
    start = " ".join(word_list(text)[:OPENING_WORD])
    start = re.sub(r"[^\w\s]", " ", start)
    found = []
    for pattern, name in OPENING_PATTERNS:
        if pattern.search(start):
            found.append(name)
    return found


# --- Checks ---------------------------------------------------------------


def _check(check_id: str, name: str, status: str, detail: str) -> dict:
    return {"id": check_id, "name": name, "status": status, "detail": detail}


def _summary(checks: list[dict]) -> dict:
    summary = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
    for c in checks:
        summary[c["status"]] = summary.get(c["status"], 0) + 1
    return summary


def _cut_list(items: list[str], limit: int = 8) -> str:
    if len(items) <= limit:
        return ", ".join(items)
    return ", ".join(items[:limit]) + f", ... (+{len(items) - limit})"


def _fmt_number(value: float, digit: int = 1) -> str:
    return f"{value:.{digit}f}"


def lint_text(
    text: str,
    facts: str = "",
    mode: str = "normal",
    pace: float = DEFAULT_PACE,
    tail: float = DEFAULT_TAIL,
    use_prefix: bool = False,
) -> dict:
    """Check the narration text. Does not read files; also used by unit tests."""
    if mode not in ("normal", "strict"):
        raise ValueError(f"unknown mode: {mode}")
    if pace <= 0:
        raise ValueError("pace must be > 0")

    word = word_list(text)
    word_count = len(word)
    syllable_word = count_syllables(text)
    sentence = split_sentences(text)
    duration = word_count / pace + tail
    question = text.count("?")

    checks: list[dict] = []

    # 1. Word count
    if word_count > FAIL_MAX_WORD:
        status = "fail"
        detail = (
            f"{word_count} words; hard fail >{FAIL_MAX_WORD} "
            f"(target {TARGET_MIN_WORD}-{TARGET_MAX_WORD})"
        )
    elif word_count < WARN_MIN_WORD or word_count > WARN_MAX_WORD:
        status = "warn"
        detail = (
            f"{word_count} words; outside tolerance "
            f"{WARN_MIN_WORD}-{WARN_MAX_WORD} "
            f"(target {TARGET_MIN_WORD}-{TARGET_MAX_WORD})"
        )
    elif TARGET_MIN_WORD <= word_count <= TARGET_MAX_WORD:
        status = "ok"
        detail = f"{word_count} words (target {TARGET_MIN_WORD}-{TARGET_MAX_WORD})"
    else:
        status = "warn"
        detail = (
            f"{word_count} words; outside target "
            f"{TARGET_MIN_WORD}-{TARGET_MAX_WORD}, still below hard fail "
            f"{FAIL_MAX_WORD}"
        )
    checks.append(_check("word_count", "Word count", status, detail))

    # 2. Duration estimate
    duration_band = duration_contract.band(duration)
    if duration_band == "fail":
        status = "fail"
        detail = (
            f"{_fmt_number(duration)} s (estimate); "
            f"{duration_contract.detail(duration)}"
        )
    elif duration_band in ("warn", "long"):
        status = "warn"
        detail = (
            f"{_fmt_number(duration)} s (estimate); "
            f"{duration_contract.detail(duration)}"
        )
    else:
        status = "ok"
        detail = (
            f"{_fmt_number(duration)} s (estimate, not a render result); "
            f"{_fmt_number(pace, 2)} words/s + tail {_fmt_number(tail)} s"
        )
    checks.append(_check("estimasi_durasi", "Duration estimate", status, detail))

    # 3. Syllables
    syllable_rate = syllable_word / duration if duration > 0 else 0.0
    if syllable_rate > SYLLABLE_RATE_WARN:
        checks.append(
            _check(
                "syllables",
                "Syllables",
                "warn",
                f"{syllable_word} syllables = {syllable_rate:.1f}/s at this "
                f"planning pace; above {SYLLABLE_RATE_WARN:.1f}/s "
                "(dense delivery)",
            )
        )
    else:
        checks.append(
            _check(
                "syllables",
                "Syllables",
                "ok",
                f"{syllable_word} syllables = {syllable_rate:.1f}/s",
            )
        )

    # 4. CTA
    cta = find_cta(text)
    if cta:
        if mode == "strict":
            status = "fail"
            detail = f"CTA found: {_cut_list(cta)}"
        else:
            status = "warn"
            detail = f"CTA found: {_cut_list(cta)}"
    else:
        status = "ok"
        detail = "no CTA (follow/like/subscribe/share/komen/link)"
    checks.append(_check("cta", "CTA", status, detail))

    # 4b. The forbidden brand word is always a FAIL.
    brand = brand_guard.find(text)
    if brand:
        checks.append(
            _check(
                "brand", "Forbidden brand word", "fail",
                f"forbidden word: {_cut_list(brand)}. "
                "Replace it with a neutral word (e.g. dibongkar, dibuka).",
            )
        )
    else:
        checks.append(
            _check("brand", "Forbidden brand word", "ok",
                   "no 'bedah' word")
        )

    # 5. Opening is not a hook
    opening = find_opening(text)
    if opening:
        if mode == "strict":
            status = "fail"
            detail = f"opening is not a hook: {_cut_list(opening)}"
        else:
            status = "warn"
            detail = f"opening is not a hook: {_cut_list(opening)}"
    else:
        status = "ok"
        detail = f"first {OPENING_WORD} words go straight in, no greeting/filler"
    checks.append(_check("pembuka", "Opening is not a hook", status, detail))

    # 5b. Narration structure (new contract): sentence 1 is a known daily
    # fact, sentence 2 is the one hook question, and the last sentence is a
    # hanging fragment completed by sentence 1 on loop. This is a warning, not
    # a fail: the first sentence's "known fact" quality is a human judgement.
    if use_prefix and len(sentence) >= 3:
        # `split_sentences` strips the terminal punctuation; keep it here so
        # the hook question can be checked.
        raw_sentences = [
            part.strip()
            for part in re.split(r"(?<=[.!?])\s+", text.strip())
            if part.strip()
        ]
        question_marks = text.count("?")
        first_is_question = raw_sentences[0].endswith("?")
        second_is_question = raw_sentences[1].endswith("?")
        last_hangs = text.rstrip().endswith(("...", "…", "—", "–"))
        problems = []
        if first_is_question:
            problems.append("sentence 1 is a question; start with a known fact")
        if not second_is_question:
            problems.append(
                "sentence 2 is not a question; put the hook question there"
            )
        if question_marks != 1:
            problems.append(
                f"{question_marks} question marks; use exactly one (sentence 2)"
            )
        if not last_hangs:
            problems.append(
                "last sentence does not hang; end it with '...' or a dash"
            )
        if problems:
            checks.append(_check(
                "struktur_narasi",
                "Narration structure",
                "warn",
                "; ".join(problems)
                + " (sentence 1 = known fact, sentence 2 = hook question, "
                  "last = hanging loop)",
            ))
        else:
            checks.append(_check(
                "struktur_narasi",
                "Narration structure",
                "ok",
                "sentence 1 fact, sentence 2 hook question, last sentence hangs",
            ))
    else:
        checks.append(_check(
            "struktur_narasi",
            "Narration structure",
            "info",
            "skipped (needs S01| prefixes and at least 3 sentences)",
        ))

    # 6. Long sentences
    length = []
    for kal in sentence:
        n = len(word_list(kal))
        if n > MAX_WORD_SENTENCE:
            cut = kal if len(kal) <= 70 else kal[:67] + "..."
            length.append(f"'{cut}' ({n} words)")
    if length:
        checks.append(
            _check(
                "kalimat_panjang",
                "Long sentences",
                "warn",
                f"{len(length)} sentences >{MAX_WORD_SENTENCE} words: "
                f"{_cut_list(length, 3)}",
            )
        )
    else:
        checks.append(
            _check(
                "kalimat_panjang",
                "Long sentences",
                "ok",
                f"no sentences >{MAX_WORD_SENTENCE} words",
            )
        )

    # 7. Numbers vs facts.md
    numbers = extract_numbers(text)
    missing: list[dict] = []
    visible: set[tuple[str, str]] = set()
    for n in numbers:
        key = (n["text"].casefold(), n["kind"])
        if key in visible:
            continue
        visible.add(key)
        if not _number_in_facts(n["text"], facts, n["kind"]):
            missing.append(n)
    missing_important = [n for n in missing if _number_important(n)]
    missing_with_unit = [
        n
        for n in missing
        if n["unit"] and not _number_small_or_year(n["text"])
    ]
    text_missing = [n["text"] for n in missing]
    text_important = [n["text"] for n in missing_important]
    text_with_unit = [n["text"] for n in missing_with_unit]
    text_ignored = [n["text"] for n in missing if not _number_important(n)]

    if not facts:
        if mode == "strict" and missing_important:
            checks.append(
                _check(
                    "number",
                    "Numbers & facts",
                    "fail",
                    "facts.md not found; numbers that need a source "
                    "cannot be verified: " + _cut_list(text_important),
                )
            )
        else:
            checks.append(
                _check(
                    "number",
                    "Numbers & facts",
                    "warn",
                    "facts.md not found; numbers cannot be checked",
                )
            )
    elif not numbers:
        checks.append(
            _check("number", "Numbers & facts", "ok", "no numbers in the narration")
        )
    elif not missing:
        checks.append(
            _check(
                "number",
                "Numbers & facts",
                "ok",
                f"{len(visible)} unique numbers, all found in facts.md",
            )
        )
    elif mode == "strict" and missing_important:
        checks.append(
            _check(
                "number",
                "Numbers & facts",
                "fail",
                "numbers with a unit/quantitative context missing from facts.md: "
                + _cut_list(text_important),
            )
        )
    elif not missing_important:
        checks.append(
            _check(
                "number",
                "Numbers & facts",
                "info",
                "numbers without a unit/quantitative context are not checked: "
                + _cut_list(text_ignored),
            )
        )
    else:
        detail = (
            "numbers not found in facts.md: "
            + _cut_list(text_important)
        )
        if text_ignored:
            detail += (
                f" ({len(text_ignored)} number words/small numbers without "
                "a unit ignored)"
            )
        checks.append(_check("number", "Numbers & facts", "warn", detail))

    # 8. Questions
    if question == 0:
        checks.append(
            _check("questions", "Questions", "warn", "no '?' mark")
        )
    else:
        checks.append(
            _check(
                "questions",
                "Questions",
                "ok",
                f"{question} questions; at least one is met",
            )
        )

    # 9. Loop — deliberately not automatic
    checks.append(
        _check(
            "loop",
            "Loop",
            "info",
            "loop is checked by a human at Gate 4 (not scored automatically)",
        )
    )

    # 10. Source labels in facts.md
    line_label = 0
    line_table_label = 0
    for line in facts.splitlines():
        if LABEL_RE.search(line):
            line_label += 1
            if line.strip().startswith("|"):
                line_table_label += 1
    ada_number_facts = bool(DIGIT_RE.search(facts))
    if not facts:
        checks.append(
            _check("label_sumber", "Source labels", "warn", "facts.md missing")
        )
    elif ada_number_facts and line_label == 0:
        checks.append(
            _check(
                "label_sumber",
                "Source labels",
                "warn",
                "facts.md contains numbers but no "
                "RESMI/MEDIA/DIMODELKAN label",
            )
        )
    elif line_label:
        checks.append(
            _check(
                "label_sumber",
                "Source labels",
                "ok",
                f"{line_label} labelled lines "
                f"({line_table_label} in a table) in facts.md",
            )
        )
    else:
        checks.append(
            _check(
                "label_sumber",
                "Source labels",
                "ok",
                "facts.md has no numbers that need a label",
            )
        )

    summary = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
    for c in checks:
        summary[c["status"]] = summary.get(c["status"], 0) + 1

    return {
        "mode": mode,
        "line_prefix": use_prefix,
        "metrics": {
            "word": word_count,
            "syllables": syllable_word,
            "estimated_seconds": round(duration, 2),
            "words_per_second": pace,
            "tail_seconds": tail,
            "sentences": len(sentence),
            "questions": question,
            "numbers_checked": len(visible),
            "numbers_missing": len(missing),
            "important_numbers_missing": len(text_important),
            "numbers_ignored": len(text_ignored),
            "unit_numbers_missing": len(text_with_unit),
            "longest_sentence_words": max((len(word_list(k)) for k in sentence), default=0),
        },
        "numbers_missing": text_missing,
        "important_numbers_missing": text_important,
        "numbers_ignored": text_ignored,
        "unit_numbers_missing": text_with_unit,
        "line_labels": line_label,
        "checks": checks,
        "summary": summary,
        "verdict": "FAIL" if summary["fail"] else "PASS",
        "exit_code": 1 if summary["fail"] else 0,
    }


# --- Production -----------------------------------------------------------


def resolve_production(explicit: str | None) -> Path:
    """Find the production folder via prodpaths, falling back to --production."""
    eksplisit: Path | None = None
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_absolute() and not p.is_dir():
            p = prodpaths.REPO_ROOT / p
        eksplisit = p.resolve()
    try:
        return prodpaths.production_root()
    except SystemExit:
        if eksplisit is not None and eksplisit.is_dir():
            return eksplisit
        if eksplisit is not None:
            raise SystemExit(
                f"ERROR: production folder not found: {eksplisit}\n"
                "Check --production production/<slug>."
            )
        raise


def tail_from_jobcfg(production: Path) -> float:
    """TAIL from job.env via jobcfg; fall back to DEFAULT_TAIL on failure.

    Used only when `--tail` is not given. The environment still wins over the
    file because jobcfg reads the environment first.
    """
    try:
        return float(jobcfg.load(production)["TAIL"])
    except (Exception, SystemExit) as exc:
        message = str(exc).strip() or exc.__class__.__name__
        print(
            f"⚠️  jobcfg failed to read TAIL ({message}); using default "
            f"{_fmt_number(DEFAULT_TAIL)} s.",
            file=sys.stderr,
        )
        return DEFAULT_TAIL


def analyze(
    production: Path,
    mode: str = "normal",
    pace: float = DEFAULT_PACE,
    tail: float = DEFAULT_TAIL,
) -> dict:
    narration_path = production / "01-research" / "narration.txt"
    if not narration_path.is_file():
        raise SystemExit(
            f"ERROR: narration not found: {narration_path}\n"
            "Stage 1 is manual: create 01-research/narration.txt (and facts.md) "
            "first, or check --production production/<slug>."
        )
    facts_path = production / "01-research" / "facts.md"
    facts = ""
    if facts_path.is_file():
        facts = facts_path.read_text(encoding="utf-8-sig")
    raw_narration = narration_path.read_text(encoding="utf-8-sig")
    text, use_prefix = parse_narration(raw_narration)
    report = lint_text(
        text,
        facts=facts,
        mode=mode,
        pace=pace,
        tail=tail,
        use_prefix=use_prefix,
    )
    report["production"] = str(production)
    report["narration_path"] = str(narration_path)
    report["fakta_path"] = str(facts_path) if facts_path.is_file() else None

    # Inline TTS tags are allowed in narration.txt, but malformed tags are a
    # hard failure: they would be sent to HeyGen and could corrupt the take.
    tag_errors = narration_tags.validate_tags(raw_narration)
    tags = narration_tags.extract_tags(raw_narration)
    report["metrics"]["inline_tags"] = len(tags)
    report["checks"].append(
        _check(
            "tts_tags",
            "Inline TTS tags",
            "fail" if tag_errors else "ok",
            _cut_list(tag_errors) if tag_errors else (
                f"{len(tags)} inline TTS tags valid" if tags
                else "no inline TTS tags"
            ),
        )
    )

    # The posting caption is checked too when BRAND_GUARD=1.
    try:
        brand_guard_active = jobcfg.load(production).get("BRAND_GUARD", "1")
    except (Exception, SystemExit):
        brand_guard_active = "1"
    caption_path = production / "01-research" / "caption.txt"
    if brand_guard_active == "1" and caption_path.is_file():
        caption = caption_path.read_text(encoding="utf-8-sig")
        brand = brand_guard.find(caption)
        report["checks"].append(
            _check(
                "brand_caption",
                "Brand word in caption",
                "fail" if brand else "ok",
                ("forbidden word: " + _cut_list(brand))
                if brand else "no 'bedah' word",
            )
        )
        report["caption_path"] = str(caption_path)

    # The extra checks above are appended after lint_text(); refresh the
    # verdict so a bad tag or caption cannot leave a stale PASS behind.
    report["summary"] = _summary(report["checks"])
    report["verdict"] = "FAIL" if report["summary"]["fail"] else "PASS"
    report["exit_code"] = 1 if report["summary"]["fail"] else 0
    return report


def print_human_report(report: dict) -> None:
    print(f"Production : {report['production']}")
    print(f"Narration  : {report['narration_path']}")
    facts_path = report.get("fakta_path")
    print(f"Facts      : {facts_path if facts_path else '(not found)'}")
    mode = report["mode"]
    print(f"Mode       : {mode}")
    if report.get("line_prefix"):
        print("Format     : S01|... line prefix detected (ignored when counting words)")
    inline_tags = report["metrics"].get("inline_tags", 0)
    if inline_tags:
        print(f"TTS tags   : {inline_tags} inline tags (not counted as words)")
    m = report["metrics"]
    print(
        "Measure    : "
        f"{m['word']} words | {m['syllables']} syllables | "
        f"{_fmt_number(m['estimated_seconds'])} s (estimate) | "
        f"{m['numbers_checked']} numbers | {m['questions']} questions"
    )
    print()
    for c in report["checks"]:
        print(f"[{c['status']}]".ljust(7) + f"{c['name']:<22} {c['detail']}")
    print()
    r = report["summary"]
    print(
        f"Summary: {r['ok']} ok, {r['warn']} warn, "
        f"{r['fail']} fail, {r['info']} info"
    )
    if report["verdict"] == "FAIL":
        print(
            f"VERDICT: FAIL — {r['fail']} failures. "
            "Fix the narration; do not continue to TTS."
        )
    elif r["warn"]:
        print(f"VERDICT: PASS — {r['warn']} warnings (may continue, note them in the report)")
    else:
        print("VERDICT: PASS — no warnings")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint the narration before TTS (Gate 0)."
    )
    parser.add_argument(
        "--production",
        help="Production folder, e.g. production/<slug> (default: find automatically)",
    )
    grup = parser.add_mutually_exclusive_group()
    grup.add_argument(
        "--strict",
        action="store_true",
        help="CTA/opening/numbers with a unit but no source = FAIL",
    )
    parser.add_argument("--json", action="store_true", help="JSON output")
    parser.add_argument(
        "--pace",
        type=float,
        default=DEFAULT_PACE,
        help=f"Speaking pace in words/second (default {DEFAULT_PACE})",
    )
    parser.add_argument(
        "--tail",
        type=float,
        default=None,
        help=(
            "Audio tail in seconds (default: TAIL from job.env via jobcfg.py; "
            f"fallback {DEFAULT_TAIL})"
        ),
    )
    args = parser.parse_args(argv)
    if args.pace <= 0:
        parser.error("--pace must be > 0")
    if args.tail is not None and args.tail < 0:
        parser.error("--tail must not be negative")

    mode = "strict" if args.strict else "normal"
    production = resolve_production(args.production)
    tail = args.tail
    if tail is None:
        tail = tail_from_jobcfg(production)
    report = analyze(production, mode=mode, pace=args.pace, tail=tail)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human_report(report)
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
