#!/usr/bin/env python3
"""sfx_default.py — default SFX cues for a new production (no music).

The default policy is deliberately conservative and tied to the visuals:

- one soft tick when each overlay label appears (`01-research/labels.json`);
- one low thump at the start of the last sentence (punchline).

No automatic whoosh/pop: without seeing the visual cut, transition sounds
land in the wrong place easily. Other assets in `05-overlay/assets/sfx/` stay
available for manual cues in `music.json`.

This script only writes `05-overlay/music.json` when that file does not exist
yet. A file a human has already edited is never overwritten without
`--force`. If `words.json` or the asset is missing, the script exits 0 with a
warning: finalization can still run as narration only, rather than fail over
SFX.

CLI:

    python scripts/sfx_default.py --production production/<slug>
    python scripts/sfx_default.py --production production/<slug> --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cues as cue_mod  # noqa: E402
import music  # noqa: E402
from prodpaths import production_root  # noqa: E402

TICK_FILE = "assets/sfx/tick-label.wav"
THUMP_FILE = "assets/sfx/thump-punch.wav"
TICK_GAIN_DB = -16.0
THUMP_GAIN_DB = -14.0
THUMP_OFFSET = 0.02
MAX_TICK = 12
DISTANCE_THUMP = 0.30
_SID_RE = re.compile(r"^(S\d+)(?:\s+(.+))?$", re.IGNORECASE)


def _load_labels(root: Path) -> list[dict]:
    path = root / "01-research" / "labels.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        print(f"⚠️  sfx default: cannot read {path} ({e}); "
              "label tick skipped.", file=sys.stderr)
        return []
    labels = data.get("labels") if isinstance(data, dict) else data
    if not isinstance(labels, list):
        print(f"⚠️  sfx default: {path}: 'labels' is not a list; "
              "label tick skipped.", file=sys.stderr)
        return []
    return [x for x in labels if isinstance(x, dict)]


def _label_cue(lab: dict, C: cue_mod.Cues) -> dict | None:
    """One tick cue from one label; None when the anchor cannot be used."""
    text = str(lab.get("text", "")).strip()
    anchor = str(lab.get("anchor", "")).strip()
    if not anchor or anchor.upper() in ("END", "TOTAL", "$END"):
        return None
    try:
        offset = float(lab.get("offset", 0.0))
    except (TypeError, ValueError):
        print(f"⚠️  sfx default: label {text!r}: offset is not a number; skipped.",
              file=sys.stderr)
        return None

    m = _SID_RE.match(anchor)
    if m:
        sid = m.group(1).upper()
        word = (m.group(2) or "").strip() or None
        try:
            time = C.T(sid, word) if word else C.sentence(sid)
        except (KeyError, SystemExit, ValueError) as e:
            print(f"⚠️  sfx default: label {text!r}: anchor {anchor!r} "
                  f"not found ({e}); skipped.", file=sys.stderr)
            return None
        time_abs = float(time) + offset
        if time_abs < 0:
            time_abs = 0.0
            offset = 0.0
        cue = {"file": TICK_FILE}
        if word:
            cue["anchor"] = f"{sid} {word}"
        else:
            cue["anchor"] = sid
        cue["offset"] = round(offset, 3)
        cue["_time"] = time_abs
    else:
        # Cross-SID phrase / free text: resolve to absolute seconds.
        try:
            time = C.phrase(anchor)
        except (KeyError, SystemExit, ValueError) as e:
            print(f"⚠️  sfx default: label {text!r}: phrase {anchor!r} "
                  f"not found ({e}); skipped.", file=sys.stderr)
            return None
        time_abs = max(0.0, float(time) + offset)
        cue = {
            "file": TICK_FILE,
            "at": round(time_abs, 3),
            "gain_db": TICK_GAIN_DB,
            "_time": time_abs,
        }

    return cue


def build_cues(root: Path) -> list[dict] | None:
    """List of cues ready to write, or None when nothing can be built."""
    overlay = root / "05-overlay"
    for rel in (TICK_FILE, THUMP_FILE):
        if not (overlay / rel).is_file():
            print(f"⚠️  sfx default: {overlay / rel} does not exist; "
                  "default SFX skipped. Copy the kit from "
                  "template/05-overlay/assets/sfx/ or set SFX_DEFAULT=0.",
                  file=sys.stderr)
            return None

    words = root / "04-audio" / "words.json"
    if not words.is_file():
        print("⚠️  sfx default: 04-audio/words.json does not exist yet; "
              "default SFX skipped.", file=sys.stderr)
        return None
    script = root / "04-audio" / "script.json"
    try:
        C = cue_mod.Cues(
            words_path=words,
            script_path=script if script.is_file() else None,
        )
    except (KeyError, SystemExit, ValueError, OSError) as e:
        print(f"⚠️  sfx default: words.json is not ready ({e}); "
              "default SFX skipped.", file=sys.stderr)
        return None

    labels = _load_labels(root)
    tick: list[dict] = []
    used: set[int] = set()
    for lab in labels:
        cue = _label_cue(lab, C)
        if cue is None:
            continue
        key = round(cue["_time"] * 1000)
        if key in used:
            continue
        used.add(key)
        tick.append(cue)

    if len(tick) > MAX_TICK:
        print(f"⚠️  sfx default: {len(tick)} labels; only the first "
              f"{MAX_TICK} ticks are used.", file=sys.stderr)
        tick = tick[:MAX_TICK]

    # Punchline: the start of the last sentence.
    thump = None
    if C.sentences:
        sid_end = max(C.sentences,
                        key=lambda s: float(C.sentences[s]["start"]))
        thump = {
            "file": THUMP_FILE,
            "anchor": sid_end,
            "offset": THUMP_OFFSET,
            "gain_db": THUMP_GAIN_DB,
            "_time": float(C.sentence(sid_end)) + THUMP_OFFSET,
        }
        # Do not stack a tick and the thump at the same point.
        limit = thump["_time"]
        tick = [c for c in tick
                if abs(float(c.get("_time", -99)) - limit) > DISTANCE_THUMP]

    for c in tick:
        c.pop("_time", None)
        c.pop("_teks", None)
        c.setdefault("gain_db", TICK_GAIN_DB)
    if thump is not None:
        thump.pop("_time", None)

    result = tick + ([thump] if thump else [])
    if not result:
        print("⚠️  sfx default: no labels/sentences to give SFX; "
              "skipped.", file=sys.stderr)
        return None

    # Validate the schema + resolve anchors before writing anything.
    data = {"sfx": result}
    try:
        norm = music.validate(data, root)
        music.resolve_sfx(norm, C, duration=C.dur)
    except (music.MusikError, KeyError, SystemExit) as e:
        print(f"⚠️  sfx default: invalid cue ({e}); not written.",
              file=sys.stderr)
        return None
    return result


def write(root: Path, cue: list[dict], *, force: bool = False,
          dry_run: bool = False) -> bool:
    path = root / "05-overlay" / "music.json"
    if path.exists() and not force:
        print(f"i️  SFX default: {path} already exists; not changed.")
        return False
    text = json.dumps({"sfx": cue}, indent=2, ensure_ascii=False) + "\n"
    if dry_run:
        print(text, end="")
        return True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"→ SFX default: {len(cue)} cues written to {path} "
          "(label tick + punchline thump).")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Create a default music.json: label tick + punchline thump.")
    parser.add_argument("--production", metavar="DIR",
                        help="Production folder (default: current folder)")
    parser.add_argument("--force", action="store_true",
                        help="overwrite an existing music.json")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the JSON, do not write a file")
    args = parser.parse_args(argv)

    root = Path(args.production).resolve() if args.production \
        else production_root()
    cue = build_cues(root)
    if cue is None:
        return 0
    write(root, cue, force=args.force, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
