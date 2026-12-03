#!/usr/bin/env python3
"""check_brand.py — ensure the forbidden brand word does not appear in production content.

What is scanned (when present):

- `01-research/narration.txt`, `caption.txt`, `facts.md`, `storyboard.md`,
  `labels.json`, `spelling.json`, and `models.json` (model titles can end up as
  caption text);
- `02-blender/author.py` and `02-three/*.js` (3D text and scene labels);
- `05-overlay/build.py` and `05-overlay/index.html` (overlay labels);
- `07_cover.sh` (cover text);
- `job.env`;
- `--caption PATH` (final caption in `06-output/`).

What is **not** scanned: `report.md`, `history.md`, and `performance.md`.
Those are historical records; editing them would falsify the production
history.

Exit 0 when clean, 1 when a forbidden word is found.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand_guard  # noqa: E402
from prodpaths import production_root  # noqa: E402

# Paths relative to the production folder.
FILE_ACTIVE = (
    "01-research/narration.txt",
    "01-research/caption.txt",
    "01-research/facts.md",
    "01-research/storyboard.md",
    "01-research/labels.json",
    "01-research/spelling.json",
    "01-research/models.json",
    # author.py is the live authoring file. scene.py was the retired Blender
    # scene and no longer exists in any production; it is kept here only so a
    # stale file in an old tree is still scanned if one is ever restored.
    "02-blender/author.py",
    "02-blender/scene.py",
    "02-three/scene.js",
    "02-three/shots",
    "05-overlay/build.py",
    "05-overlay/index.html",
    "07_cover.sh",
    "job.env",
)


def _root(production: str | None) -> Path:
    if production:
        p = Path(production).expanduser()
        if not p.is_absolute() and not p.is_dir():
            p = Path(__file__).resolve().parents[1] / p
        return p.resolve()
    return production_root()


def check(production: str | Path, caption: str | Path | None = None) -> list[dict]:
    """Return the list of findings: path, line, word, line content."""
    root = Path(production).resolve()
    target: list[Path] = []
    for rel in FILE_ACTIVE:
        path = root / rel
        # A directory entry means "every file inside it" (e.g. 02-three/shots).
        if path.is_dir():
            target.extend(sorted(p for p in path.rglob("*") if p.is_file()))
        else:
            target.append(path)
    if caption:
        target.append(Path(caption).expanduser().resolve())

    finding: list[dict] = []
    for path in target:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as err:
            print(f"⚠️  Cannot read {path}: {err}", file=sys.stderr)
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            word = brand_guard.find(line)
            if not word:
                continue
            finding.append({
                "path": str(path),
                "line": number,
                "words": word,
                "text": line.strip()[:160],
            })
    return finding


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check for the forbidden brand word in production content."
    )
    parser.add_argument(
        "-p", "--production", metavar="DIR",
        help="Production folder (default: MGP_PRODUCTION / active folder)",
    )
    parser.add_argument(
        "--caption", metavar="PATH",
        help="Extra final caption to scan (e.g. 06-output/caption.txt)",
    )
    parser.add_argument("--json", action="store_true", help="JSON output")
    args = parser.parse_args(argv)

    root = _root(args.production)
    finding = check(root, args.caption)

    if args.json:
        print(json.dumps({"production": str(root), "findings": finding},
                         ensure_ascii=False, indent=2))
    elif finding:
        print(f"❌ Forbidden brand word found in {root}:")
        for item in finding:
            print(f"  {item['path']}:{item['line']}: {item['text']}")
        print("\nReplace it with a neutral word. Do not use brand names in content.")
    else:
        print(f"✅ Clean: no forbidden brand word in {root}")

    return 1 if finding else 0


if __name__ == "__main__":
    raise SystemExit(main())
