#!/usr/bin/env python3
"""history.py — write one `production/<slug>/history.md` row (P2-1).

Called by `scripts/06_finalize.sh` once every output is done. The script can
also be used manually when a single version's record needs correcting.

What it fills in:

- version    : `--version`, or `jobcfg.next_version()` (VERSION / history);
- date       : local, `YYYY-MM-DD`;
- duration   : `--duration` (seconds, written with an Indonesian comma + " dtk");
- words      : `--words`, or the word count from `04-audio/words.json`;
- changes    : `--changes` (default "finalize");
- judge score: `--score`, or the content/technical average from the latest
               `06-output/judge/judge-v<N>.json` (empty when there is none);
- output     : `--output`, the list of files created;
- notes      : `--notes`.

A row with the same version is updated, not duplicated.

Usage (from the repo root):

    python scripts/history.py --production production/<slug> \
        --version 1 --duration 60.133 \
        --output "film-final.mp4, <slug>-v1.mp4, cover.jpg" \
        --notes "I=-16,2 LUFS, TP=-1,9 dBTP"
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobcfg  # noqa: E402


def _desimal_id(value: float, digit: int = 1) -> str:
    return f"{value:.{digit}f}".replace(".", ",")


def _mean_number(data: dict | None) -> float | None:
    """Average of the numeric values in one rubric block; None when empty."""
    if not isinstance(data, dict):
        return None
    number = []
    for value in data.values():
        if isinstance(value, bool):
            continue
        try:
            number.append(float(value))
        except (TypeError, ValueError):
            continue
    if not number:
        return None
    return sum(number) / len(number)


def _number_judge(path: Path) -> int | None:
    match = re.fullmatch(r"judge-v(\d+)\.json", path.name)
    return int(match.group(1)) if match else None


def judge_score(production: Path) -> str:
    """Summarize the latest judge-v<N>.json: `content / technical (VERDICT)`.

    Empty when there is no judge result yet. Files that are not valid JSON
    are skipped; if the newest file is broken, the previous one is used.
    """
    folder = Path(production) / "06-output" / "juri"
    if not folder.is_dir():
        return ""

    candidates = []
    for path in folder.glob("judge-v*.json"):
        number_2 = _number_judge(path)
        if number_2 is not None:
            candidates.append((number_2, path))

    for _, path in sorted(candidates, reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue

        content = _mean_number(data.get("konten"))
        technical = _mean_number(data.get("teknis"))
        if content is None and technical is None:
            continue

        left = _desimal_id(content) if content is not None else "-"
        right = _desimal_id(technical) if technical is not None else "-"
        text = f"{left} / {right}"
        verdict = str(data.get("putusan", "")).strip()
        if verdict:
            text += f" ({verdict})"
        return text
    return ""


def format_duration(raw) -> str:
    """Seconds -> `60,13 dtk`; text that already carries a unit is left alone."""
    if raw is None:
        return ""
    text = str(raw).strip()
    if not text:
        return ""
    try:
        seconds = float(text)
    except ValueError:
        return text
    return f"{_desimal_id(seconds, 2)} dtk"


def write(production: Path, version: int | None = None,
          date: str | None = None, duration: str | None = None,
          words: int | None = None, changes: str = "finalize",
          score: str | None = None, output: str = "",
          notes: str = "", template: Path | None = None) -> tuple[Path, int]:
    """Write/update one row; return (path, version)."""
    root = Path(production).resolve()
    if version is None:
        version = jobcfg.next_version(root)

    if date is None:
        date = datetime.now().astimezone().strftime("%Y-%m-%d")
    if words is None:
        words = jobcfg.word_count(root)
    if score is None:
        score = judge_score(root)

    entry = {
        "version": version,
        "date": date,
        "duration": format_duration(duration),
        "words": "" if words is None else words,
        "changes": changes or "finalize",
        "score": score,
        "output": output,
        "notes": notes,
    }
    path = jobcfg.write_history_row(
        root, entry, template=template,
    )
    return path, version


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write one history.md row for one output version.",
    )
    parser.add_argument("--production", metavar="DIR",
                        help="production folder (default: MGP_PRODUCTION/cwd)")
    parser.add_argument("--version", type=int, default=None,
                        help="version number (default: the next version)")
    parser.add_argument("--date", default=None,
                        help="local date YYYY-MM-DD (default: today)")
    parser.add_argument("--duration", default=None,
                        help="measured duration in seconds")
    parser.add_argument("--words", type=int, default=None,
                        help="word count (default: from words.json)")
    parser.add_argument("--changes", default="finalize",
                        help="summary of the changes (default: finalize)")
    parser.add_argument("--score", default=None,
                        help="judge score; default: read the latest judge-v*.json")
    parser.add_argument("--output", default="",
                        help="list of output files created")
    parser.add_argument("--notes", default="",
                        help="extra notes (e.g. loudness)")
    parser.add_argument("--template", default=None,
                        help="history.md.example for a new production")
    args = parser.parse_args()

    if args.version is not None and args.version < 1:
        sys.exit(f"ERROR: --version must be >= 1, not {args.version}.")

    root = Path(args.production).resolve() if args.production \
        else jobcfg.production_root()

    try:
        path, version_2 = write(
            root,
            version=args.version,
            date=args.date,
            duration=args.duration,
            words=args.words,
            changes=args.changes,
            score=args.score,
            output=args.output,
            notes=args.notes,
            template=Path(args.template) if args.template else None,
        )
    except ValueError as e:
        sys.exit(f"ERROR: {e}")

    print(f"→ history v{version_2}: {path}")


if __name__ == "__main__":
    main()
