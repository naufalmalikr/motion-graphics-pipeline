#!/usr/bin/env python3
"""check_labels.py — lint overlay labels from `01-research/labels.json` (P1-5).

Overlay labels (chip, headline) now come from data, not from a hardcoded list
in `05-overlay/build.py`. This script ensures that data still matches the
narration, audio, and facts before the overlay is rendered.

What is checked:

1. `labels.json` exists and can be read (schema `{"labels": [...]}`).
2. Every `anchor`/`anchor_end` is found in `words.json`/`script.json`
   (via `scripts/cues.py`, the same rules as the overlay build).
3. Labels start within ±0.3 s of the anchor word/sentence (`offset`).
4. Label duration > 0.3 s; if `anchor_end` + `duration` is given, the label
   does not pass the next cue; labels also do not pass the film duration.
5. No two labels in the same area overlap more than 0.05 s. `area` is
   optional and defaults to `style`; chip and headline in different areas may
   show at the same time, but two different styles in the same `area` may not.
6. Every digit in the label text is in `01-research/facts.md`; no number is
   exempted.
7. Chip labels show the whole word: `text` is the only rendered word, a
   deprecated `letter` field (invented abbreviations such as EV/KO/KN/KE)
   fails, `name` must equal `text`, and `size` must be an integer >= 12 px
   when set.

Examples:

    python scripts/check_labels.py --production production/<slug>
    python scripts/check_labels.py --production production/<slug> --strict
    python scripts/check_labels.py --production production/<slug> --json

Exit 1 if there is a FAIL. `--strict` also fails on WARN (e.g. `labels.json`
missing or `facts.md` not present). Without `--strict`, warnings are only
recorded.

Schema of one label:

    {"text": "SUBPIKSEL", "anchor": "S12 tiga subpiksel",
     "offset": 0.0, "duration": 1.5, "style": "headline", "area": "headline"}

A chip label shows the whole word — no `letter` abbreviation:

    {"text": "KATUP EKSPANSI", "anchor": "S12 Katup ekspansi",
     "duration": 2.2, "style": "chip", "area": "chip",
     "color": "#5aa8e0", "ink": "#10202e"}

`anchor` may be a sentence SID (`S12`), a `SID word/phrase` (`S12 tiga
subpiksel`), a phrase spanning SIDs, or `END` (end of film). `anchor_end` is
optional; when given, the label ends at that cue (unless `duration` is also
given). `area` is optional; it defaults to `style`. See
`template/01-research/labels.json.example`.

Integration: `run.py` runs `check_labels.py --production <dir> --strict` right
before stage 6 (build overlay), after `words.json` is ready. Failure = do not
build the overlay. This script can also be run manually from the repo root
with `--production`, or from the production folder without arguments.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:  # imported as `scripts.check_labels` (unit tests)
    from scripts import prodpaths
except ImportError:  # run directly: python scripts/check_labels.py
    import prodpaths

sys.path.insert(0, str(Path(__file__).resolve().parent))

import overlay_engine as oe  # noqa: E402
from cues import Cues  # noqa: E402
from jobcfg import load as load_jobcfg  # noqa: E402

OFFSET_TOLERANCE = 0.3
DURATION_MIN = 0.3
OVERLAP_TOLERANCE = 0.05
LIMIT_TOLERANCE = 0.05

# A chip shows the whole word. The old "letter" field was an invented
# abbreviation (EV, KO, KN, KE); it is no longer rendered, so keeping it in
# labels.json is either dead data or a silent mistake.
DEPRECATED_CHIP_KEYS = ("letter",)

# Every digit in a label is a claim that must exist in facts.md.
DIGIT_RE = re.compile(r"\d+(?:[.,]\d+)*")


def _check(check_id: str, name: str, status: str, detail: str) -> dict:
    return {"id": check_id, "name": name, "status": status, "detail": detail}


def _cut(items: list[str], limit: int = 6) -> str:
    if len(items) <= limit:
        return ", ".join(items)
    return ", ".join(items[:limit]) + f", ... (+{len(items) - limit})"


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def number_label(text: str) -> list[str]:
    """Digit numbers in the label text; all must exist in facts.md."""
    return DIGIT_RE.findall(str(text))


def number_in_facts(token: str, facts: str) -> bool:
    """Match a label number against facts.md (thousands/dots are normalized)."""
    if not facts:
        return False
    candidates = {token, token.replace(".", "").replace(",", "")}
    for variant in candidates:
        pattern = rf"(?<![\d.,]){re.escape(variant)}(?![\d.,])"
        if re.search(pattern, facts):
            return True
    return False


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


def _load_words(production: Path) -> tuple[Cues, float]:
    words_path = production / "04-audio" / "words.json"
    if not words_path.is_file():
        raise SystemExit(
            f"ERROR: {words_path} does not exist. Run stage 2 (TTS + alignment) "
            "first; without words.json the label anchors cannot be checked."
        )
    script_path = production / "04-audio" / "script.json"
    C = Cues(
        words_path=words_path,
        script_path=script_path if script_path.is_file() else None,
    )
    try:
        total = float(load_jobcfg(production)["DUR"])
    except (SystemExit, KeyError, ValueError):
        total = float(getattr(C, "dur", 0.0) or 0.0)
    return C, total


def lint_labels(production: Path, strict: bool = False) -> dict:
    """Check one production's labels.json. Does not print; used by unit tests."""
    production = Path(production)
    labels_path = production / "01-research" / "labels.json"
    facts_path = production / "01-research" / "facts.md"
    facts = facts_path.read_text(encoding="utf-8-sig") if facts_path.is_file() else ""

    checks: list[dict] = []
    label_list: list[dict] = []
    path_used: Path | None = labels_path if labels_path.is_file() else None

    if not labels_path.is_file():
        checks.append(_check(
            "labels_json", "labels.json",
            "fail" if strict else "warn",
            f"{labels_path} does not exist yet; a production must have "
            "labels.json. The overlay build will fail until that file is made.",
        ))
    else:
        try:
            data = json.loads(labels_path.read_text(encoding="utf-8-sig"))
            label_list = data.get("labels") if isinstance(data, dict) else data
            if not isinstance(label_list, list):
                raise ValueError("the 'labels' key must be a list")
            checks.append(_check(
                "labels_json", "labels.json", "ok",
                f"{len(label_list)} labels from {labels_path}",
            ))
            if not label_list:
                checks.append(_check(
                    "labels_kosong", "Empty labels", "warn",
                    "labels.json contains no labels; the overlay will not "
                    "show any labels.",
                ))
        except (ValueError, json.JSONDecodeError) as exc:
            checks.append(_check(
                "labels_json", "labels.json", "fail",
                f"{labels_path} cannot be read: {exc}",
            ))
            label_list = []

    C = None
    total = 0.0
    if label_list:
        C, total = _load_words(production)
        checks.append(_check(
            "durasi_film", "Film duration", "ok",
            f"DUR {_fmt(total)} s (job.env/words.json)",
        ))

    valid: list[dict] = []
    for i, lab in enumerate(label_list):
        if not isinstance(lab, dict):
            checks.append(_check(
                f"label_{i}", f"Label #{i + 1}", "fail",
                "a label entry must be a JSON object",
            ))
            continue

        text = str(lab.get("text", "")).strip()
        name = f"Label #{i + 1} {text!r}" if text else f"Label #{i + 1}"
        anchor = str(lab.get("anchor", "")).strip()
        anchor_end = lab.get("anchor_end")
        anchor_end = str(anchor_end).strip() if anchor_end is not None else ""
        style = str(lab.get("style", "headline")).strip().lower()
        # Label visual area; defaults to style when area is not set.
        area = str(lab.get("area") or style).strip() or style

        if not text:
            checks.append(_check(f"label_{i}_teks", name, "fail",
                                 "empty 'text' field"))
            continue
        if style not in oe.LABEL_STYLES:
            checks.append(_check(
                f"label_{i}_style", name, "fail",
                f"style {style!r} is not supported "
                f"(choose {', '.join(oe.LABEL_STYLES)})",
            ))
            continue

        # --- chip shows the whole word ---
        # The engine renders `text` (and prefers `name` over it), so an
        # invented abbreviation in `letter` is dead data and a silent mistake.
        if style == "chip":
            for key in DEPRECATED_CHIP_KEYS:
                if key in lab:
                    checks.append(_check(
                        f"label_{i}_{key}", name, "fail",
                        f"chip labels must not use {key!r} "
                        f"({lab.get(key)!r}); write the whole word in 'text' "
                        "so the chip renders no invented abbreviation",
                    ))
            name_field = lab.get("name")
            if name_field is not None and str(name_field).strip() and \
                    str(name_field).strip() != text:
                checks.append(_check(
                    f"label_{i}_name", name, "fail",
                    f"'name' {str(name_field)!r} differs from 'text' {text!r}; "
                    "a chip must show exactly the word in 'text'",
                ))
            size_field = lab.get("size")
            if size_field is not None:
                try:
                    ok_size = int(size_field) >= 12
                except (TypeError, ValueError):
                    ok_size = False
                if not ok_size:
                    checks.append(_check(
                        f"label_{i}_size", name, "fail",
                        f"chip 'size' must be an integer >= 12 px, got "
                        f"{size_field!r}",
                    ))

        # --- anchor ---
        try:
            anchor_time = oe.anchor_time(C, anchor, total)
        except (KeyError, SystemExit, ValueError) as exc:
            checks.append(_check(
                f"label_{i}_anchor", name, "fail",
                f"anchor {anchor!r} not found in words.json/script.json: "
                f"{exc}",
            ))
            continue
        checks.append(_check(
            f"label_{i}_anchor", name, "ok",
            f"anchor {anchor!r} = {_fmt(anchor_time)} s",
        ))

        try:
            offset = float(lab.get("offset", 0.0) or 0.0)
        except (TypeError, ValueError):
            checks.append(_check(f"label_{i}_offset", name, "fail",
                                 "offset is not a number"))
            continue
        if abs(offset) > OFFSET_TOLERANCE + 1e-9:
            checks.append(_check(
                f"label_{i}_offset", name, "fail",
                f"offset {offset:+.2f} s is outside ±{OFFSET_TOLERANCE} s "
                "from the anchor word",
            ))
        else:
            checks.append(_check(
                f"label_{i}_offset", name, "ok",
                f"starts {_fmt(anchor_time + offset)} s "
                f"(offset {offset:+.2f}, tolerance ±{OFFSET_TOLERANCE})",
            ))

        # --- end / duration ---
        start = anchor_time + offset
        duration_field = lab.get("duration")
        try:
            duration_field = (None if duration_field in (None, "")
                            else float(duration_field))
        except (TypeError, ValueError):
            checks.append(_check(f"label_{i}_durasi", name, "fail",
                                 "duration is not a number"))
            continue

        end_cue = None
        if anchor_end:
            try:
                end_cue = oe.anchor_time(C, anchor_end, total)
            except (KeyError, SystemExit, ValueError) as exc:
                checks.append(_check(
                    f"label_{i}_anchor_end", name, "fail",
                    f"anchor_end {anchor_end!r} not found: {exc}",
                ))
                continue

        if end_cue is not None and duration_field is not None:
            end = start + duration_field
            limit = end_cue + LIMIT_TOLERANCE
            if end > limit:
                checks.append(_check(
                    f"label_{i}_durasi", name, "fail",
                    f"ends {_fmt(end)} s, past the next cue "
                    f"{anchor_end!r} at {_fmt(end_cue)} s",
                ))
                continue
        elif end_cue is not None:
            end = end_cue + offset
        elif duration_field is not None:
            end = start + duration_field
        else:
            checks.append(_check(
                f"label_{i}_durasi", name, "fail",
                "no 'anchor_end' or 'duration'; label end is unclear",
            ))
            continue

        duration = end - start
        if duration <= DURATION_MIN:
            checks.append(_check(
                f"label_{i}_durasi", name, "fail",
                f"duration {_fmt(duration)} s <= {DURATION_MIN} s",
            ))
            continue
        if end > total + LIMIT_TOLERANCE:
            checks.append(_check(
                f"label_{i}_durasi", name, "fail",
                f"ends {_fmt(end)} s, past the film duration "
                f"{_fmt(total)} s",
            ))
            continue
        checks.append(_check(
            f"label_{i}_durasi", name, "ok",
            f"{_fmt(start)}–{_fmt(end)} s ({_fmt(duration)} s)",
        ))

        # --- numbers vs facts.md ---
        number = number_label(text)
        if number:
            unique = list(dict.fromkeys(number))
            hilang = [a for a in unique if not number_in_facts(a, facts)]
            if not facts:
                checks.append(_check(
                    f"label_{i}_angka", name,
                    "fail" if strict else "warn",
                    "facts.md missing; label numbers cannot be checked: "
                    + _cut(unique),
                ))
            elif hilang:
                checks.append(_check(
                    f"label_{i}_angka", name, "fail",
                    "numbers not in facts.md: " + _cut(hilang),
                ))
            else:
                checks.append(_check(
                    f"label_{i}_angka", name, "ok",
                    "numbers found in facts.md: " + _cut(unique),
                ))

        valid.append({
            "teks": text, "style": style, "area": area,
            "start": start, "end": end, "anchor": anchor,
        })

    # --- overlap only within the same area ---
    # Default area = style, so label data is still checked per style. Two
    # different styles deliberately placed in the same area still fail.
    tumpang: list[str] = []
    for a in range(len(valid)):
        for b in range(a + 1, len(valid)):
            left, right = valid[a], valid[b]
            if left["area"] != right["area"]:
                continue
            width = min(left["end"], right["end"]) - max(left["start"],
                                                         right["start"])
            if width > OVERLAP_TOLERANCE:
                tumpang.append(
                    f"{left['teks']!r} vs {right['teks']!r} "
                    f"({_fmt(width)} s, area {left['area']})"
                )
    if len(valid) >= 2:
        if tumpang:
            checks.append(_check(
                "overlap", "Label overlap", "fail",
                "labels overlap in the same area: "
                + _cut(tumpang, 4),
            ))
        else:
            checks.append(_check(
                "overlap", "Label overlap", "ok",
                f"no overlap >{OVERLAP_TOLERANCE:g} s in the same "
                "area",
            ))

    summary = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
    for c in checks:
        summary[c["status"]] = summary.get(c["status"], 0) + 1

    failed = summary["fail"] > 0 or (strict and summary["warn"] > 0)
    report = {
        "production": str(production),
        "labels_path": str(path_used) if path_used else None,
        "facts_path": str(facts_path) if facts_path.is_file() else None,
        "strict": strict,
        "label_count": len(label_list),
        "label_valid": len(valid),
        "checks": checks,
        "summary": summary,
        "verdict": "FAIL" if failed else "PASS",
        "exit_code": 1 if failed else 0,
    }
    return report


def print_human_report(report: dict) -> None:
    print(f"Production : {report['production']}")
    print(f"Labels     : {report['labels_path'] or '(not found)'}")
    print(f"Facts      : {report['facts_path'] or '(not found)'}")
    print(f"Mode       : {'strict' if report['strict'] else 'normal'}")
    print(f"Measure    : {report['label_count']} labels, "
          f"{report['label_valid']} valid")
    print()
    for c in report["checks"]:
        print(f"[{c['status']}]".ljust(7) + f"{c['name']:<34} {c['detail']}")
    print()
    r = report["summary"]
    print(f"Summary: {r['ok']} ok, {r['warn']} warn, "
          f"{r['fail']} fail, {r['info']} info")
    if report["verdict"] == "FAIL":
        print(f"VERDICT: FAIL — fix labels.json/anchors before building the "
              f"overlay (strict={report['strict']}).")
    elif r["warn"]:
        print(f"VERDICT: PASS — {r['warn']} warnings "
              "(note them; use --strict to fail).")
    else:
        print("VERDICT: PASS — no warnings")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint overlay labels from 01-research/labels.json (P1-5).",
    )
    parser.add_argument(
        "--production",
        help="Production folder, e.g. production/<slug> (default: find automatically)",
    )
    parser.add_argument(
        "--strict", action="store_true",
        help="WARN also fails (e.g. labels.json or facts.md missing)",
    )
    parser.add_argument("--json", action="store_true", help="JSON output")
    args = parser.parse_args(argv)

    production = resolve_production(args.production)
    report = lint_labels(production, strict=args.strict)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human_report(report)
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
