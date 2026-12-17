#!/usr/bin/env python3
"""history.py — write one `production/<slug>/history.md` row (P2-1).

Called by `scripts/06_finalize.sh` once every output is done. The script can
also be used manually when a single version's record needs correcting.

What it fills in:

- version    : `--version`, or `jobcfg.next_version()` (VERSION / history);
- date       : local, `YYYY-MM-DD`;
- duration   : `--duration` (seconds, written as `60.13 s`);
- words      : `--words`, or the word count from `04-audio/words.json`;
- changes    : `--changes` (default "finalize");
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
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobcfg  # noqa: E402


def _decimal(value: float, digit: int = 1) -> str:
    return f"{value:.{digit}f}"


def format_duration(raw) -> str:
    """Seconds -> `60.13 s`; text that already carries a unit is left alone."""
    if raw is None:
        return ""
    text = str(raw).strip()
    if not text:
        return ""
    try:
        seconds = float(text)
    except ValueError:
        return text
    return f"{_decimal(seconds, 2)} s"


def write(production: Path, version: int | None = None,
          date: str | None = None, duration: str | None = None,
          words: int | None = None, changes: str = "finalize",
          output: str = "",
          notes: str = "", template: Path | None = None) -> tuple[Path, int]:
    """Write/update one row; return (path, version)."""
    root = Path(production).resolve()
    if version is None:
        version = jobcfg.next_version(root)

    if date is None:
        date = datetime.now().astimezone().strftime("%Y-%m-%d")
    if words is None:
        words = jobcfg.word_count(root)

    entry = {
        "version": version,
        "date": date,
        "duration": format_duration(duration),
        "words": "" if words is None else words,
        "changes": changes or "finalize",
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
            output=args.output,
            notes=args.notes,
            template=Path(args.template) if args.template else None,
        )
    except ValueError as e:
        sys.exit(f"ERROR: {e}")

    print(f"→ history v{version_2}: {path}")


if __name__ == "__main__":
    main()
