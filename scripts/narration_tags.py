#!/usr/bin/env python3
"""narration_tags.py — the one place that understands inline TTS tags.

`01-research/narration.txt` is the single narration source. It may carry
HeyGen-style tags such as ``[serious]`` and ``[pause]`` on the same ``S01|``
lines as the spoken text. Only the TTS request should see those tags; word
counts, captions, alignment, labels, and script.json must use the clean text.

Rules enforced here (and at Gate 0 / stage 2):

- tags are English words/phrases in square brackets, lowercase;
- there are no closing tags (``[/serious]`` is invalid);
- a tag is separated from the surrounding words by whitespace;
- comments (lines starting with ``#``) are never scanned for tags.

The module has no third-party dependencies and is importable both as
``scripts.narration_tags`` and directly from ``scripts/``.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# A tag is any bracketed span. Validation below rejects malformed content.
TAG_RE = re.compile(r"\[[^\[\]]*\]")
PREFIX_RE = re.compile(r"^\s*S\d{1,3}\s*[|:]\s*", re.IGNORECASE)
# HeyGen publishes tags such as "deadpan, dry humor" and "slightly sad".
TAG_BODY_RE = re.compile(r"[a-z][a-z ,'\-]*")
CLOSING_RE = re.compile(r"^/\s*[A-Za-z]")
OPEN_BRACKET_RE = re.compile(r"[\[\]]")


def narration_lines(text: str, *, strip_prefix: bool = True) -> list[str]:
    """Non-comment narration lines, optionally without the ``S01|`` prefix."""
    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if strip_prefix:
            line = PREFIX_RE.sub("", line, count=1).strip()
        if line:
            lines.append(line)
    return lines


def strip_tags(text: str) -> str:
    """Remove inline TTS tags and collapse the whitespace they leave."""
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", text)).strip()


def plain_lines(text: str) -> list[str]:
    """Spoken narration lines without SIDs, comments, or inline TTS tags."""
    lines = []
    for line in narration_lines(text):
        cleaned = strip_tags(line)
        if cleaned:
            lines.append(cleaned)
    return lines


def plain_narration(text: str) -> str:
    """The spoken narration without SIDs, comments, or inline TTS tags."""
    return " ".join(plain_lines(text))


def extract_tags(text: str) -> list[str]:
    """All valid-looking tag bodies in narration order (comments excluded)."""
    tags: list[str] = []
    for line in narration_lines(text, strip_prefix=False):
        tags.extend(m.group(0)[1:-1] for m in TAG_RE.finditer(line))
    return tags


def validate_tags(text: str) -> list[str]:
    """Return human-readable tag errors; an empty list means valid.

    Only narration lines are checked, so a comment may show an example tag.
    """
    errors: list[str] = []
    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line = PREFIX_RE.sub("", line, count=1).strip()

        for match in TAG_RE.finditer(line):
            body = match.group(0)[1:-1]
            if not body.strip():
                errors.append(f"line {line_number}: empty tag `[]`")
                continue
            if CLOSING_RE.match(body):
                errors.append(
                    f"line {line_number}: closing tag `{match.group(0)}` is "
                    "not allowed; use the next span tag to change delivery"
                )
                continue
            if body != body.strip():
                errors.append(
                    f"line {line_number}: remove the spaces inside "
                    f"`{match.group(0)}`"
                )
                continue
            if not TAG_BODY_RE.fullmatch(body):
                errors.append(
                    f"line {line_number}: `{match.group(0)}` must be a "
                    "lowercase English tag such as `[serious]` or `[pause]`"
                )
                continue
            if match.end() < len(line) and not line[match.end()].isspace():
                errors.append(
                    f"line {line_number}: put a space after "
                    f"`{match.group(0)}` (for example `[{body}] AC ...`)"
                )
            if match.start() > 0 and line[match.start() - 1].isalnum():
                errors.append(
                    f"line {line_number}: put a space before "
                    f"`{match.group(0)}`"
                )

        if OPEN_BRACKET_RE.search(TAG_RE.sub("", line)):
            errors.append(
                f"line {line_number}: unmatched `[` or `]`; tags need both "
                "brackets"
            )
    return errors


def _main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read inline TTS tags from narration.txt.",
    )
    parser.add_argument(
        "--file",
        type=Path,
        required=True,
        help="narration.txt to read",
    )
    parser.add_argument(
        "--plain",
        action="store_true",
        help="print clean narration (default: print tag errors, if any)",
    )
    args = parser.parse_args(argv)

    text = args.file.read_text(encoding="utf-8-sig")
    if args.plain:
        print("\n".join(plain_lines(text)))
        return 0

    errors = validate_tags(text)
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(_main())
