#!/usr/bin/env python3
"""jobcfg.py — one source of numbers for one production.

Sources, strongest first:

1. environment (`FPS=24 python ...`) — wins over the file;
2. `production/<slug>/job.env` (`KEY=VALUE` format, `#` comments);
3. safe defaults in `DEFAULTS` below.

`DUR` is computed from `words.json`:

    DUR           = OFFSET + words.dur + TAIL
    FRAMES        = round(DUR * FPS)   # frames that make it into the video
    RENDER_FRAMES = FRAMES + 1         # guard frame; N+1 = frame 1

The scene always renders `RENDER_FRAMES`; the encode only takes `FRAMES`.
The guard frame does not enter the video: it only proves that the step from
N to 1 is a normal step, not a jump.

`words.json` is shaped `{dur, offset, tail, sentences, words}`; `words.dur`
is used directly. When `words.json` does not exist yet, `DUR = TARGET_DUR`
and `words` is `null` (not an error).

`AUDIO_PREP` is the audio prep switch in `scripts/04_tts_align.py` and is
stored as a string, not INT/FLOAT: `1` (default) trims pauses to 0.12/0.30 s
+ atempo max 1.10x + loudnorm prep; `0` trims pauses to 0.15/0.4 without
atempo/loudnorm. `run.py` passes this value through to the stage scripts via
the environment unchanged.

Plate renderer numbers (Three.js / Chrome WebGL2, plan §4.2):

- `PLATE_WIDTH` × `PLATE_HEIGHT` = the exact PNG size the renderer writes
  (default 1080×1920, i.e. the final vertical format).
- `SUPERSAMPLE` (SS, ≥ 1) multiplies the pixels Chrome draws without enlarging
  the PNG: SS=2 raises edge quality, the output file stays `PLATE_WIDTH` ×
  `PLATE_HEIGHT`. SS=1 is the default.
- `ANTIALIAS` (0 or 1) toggles MSAA on the composer target.

`AUTHOR` points at the per-production Blender authoring file
(`02-blender/author.py`): Blender builds the shapes, exports one GLB, and
stops. It is no longer a scene/render script.

Usage:

    python scripts/jobcfg.py --production production/<slug>        # JSON
    python scripts/jobcfg.py --production production/<slug> --shell  # KEY='...'
    python scripts/jobcfg.py --production production/<slug> --key DUR
    python scripts/jobcfg.py --production production/<slug> --next-version

`--shell` always quotes values with single quotes, so it is safe to use with
`eval "$(... --shell)"` / `source`.

Output versions (P2-1):

- `VERSION` is optional in `job.env` (or the environment). When set, the
  version is pinned to that number — finalizing again overwrites the output
  for the same version.
- When it is absent, `next_version()` reads `production/<slug>/history.md`
  and uses the last version + 1 (starting at 1).
- `history.md` is a Markdown table; `write_history_row()` adds one row or
  updates the row with the same version (no duplicate).
"""

import argparse
import contextlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prodpaths import production_root  # noqa: E402

# This order is also the --shell output order.
DEFAULTS = {
    "NAME": "production-title",
    "AUTHOR": "02-blender/author.py",
    "OVERLAY": "05-overlay/build.py",
    "FPS": "30",
    "OFFSET": "0.0",
    "TAIL": "0.4",
    "TARGET_DUR": "60",
    # String, not INT/FLOAT: the value is passed as-is to 04_tts_align.py.
    "AUDIO_PREP": "1",
    "CAPTION_STYLE": "karaoke",
    "CAPTION_MAX_WORDS": "6",
    "CAPTION_MAX_CHARS": "34",
    "CAPTION_BOTTOM": "300",
    # 1 = check for the forbidden brand word before render/finalization.
    "BRAND_GUARD": "1",
    # 1 = create the default music.json (label tick + punchline thump) when
    # that file does not exist yet.
    "SFX_DEFAULT": "1",
    # Plate renderer (Three.js): exact PNG size, supersampling, MSAA.
    "PLATE_WIDTH": "1080",
    "PLATE_HEIGHT": "1920",
    "SUPERSAMPLE": "1",
    "ANTIALIAS": "1",
}

JOB_KEYS = list(DEFAULTS)

# DEPRECATED, temporary: `scripts/scene_kit.py` (the retired Blender renderer,
# deleted in plan Phase 5) still reads `cfg["SPP"]`. SPP is no longer a
# job.env key — Chrome/Three.js uses SUPERSAMPLE/ANTIALIAS instead — and it is
# deliberately NOT in DEFAULTS/JOB_KEYS, so it is never exported to the stage
# scripts or parsed from job.env. This one value only keeps the deprecated
# module importable until Phase 5 removes it.
LEGACY_SCENE_KIT_SAMPLES = 16

# Values that must become numbers (not strings) in JSON.
INT_KEYS = {
    "FPS", "CAPTION_MAX_WORDS", "CAPTION_MAX_CHARS",
    "CAPTION_BOTTOM", "PLATE_WIDTH", "PLATE_HEIGHT",
    "SUPERSAMPLE", "ANTIALIAS",
}
FLOAT_KEYS = {"OFFSET", "TAIL", "TARGET_DUR"}

# history.md columns (P2-1). This order is also the markdown table cell order.
HISTORY_COLUMNS = (
    "version", "date", "duration", "words",
    "changes", "score", "output", "notes",
)

# Used only when template/history.md.example does not exist.
HISTORY_HEADER = """# Production version history

One row = one finalization. Written by `scripts/06_finalize.sh`; do not
delete old rows. The version is pinned through `VERSION` in `job.env`, or
raised automatically from the last version.

| Version | Date | Duration | Words | Changes | Judge score | Output | Notes |
|---:|---|---:|---:|---|---|---|---|
"""


def read_env_file(path: Path) -> dict[str, str]:
    """Read `KEY=VALUE`; `#` comments, empty lines, and quotes are ignored."""
    result: dict[str, str] = {}
    if not path.exists():
        return result

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        result[key] = value

    return result


def read_configuration(production: Path | None = None) -> dict[str, str]:
    """Merge defaults → job.env → environment (environment wins)."""
    root = Path(production).resolve() if production else production_root()

    value = dict(DEFAULTS)
    value.update(read_env_file(root / "job.env"))
    for key in JOB_KEYS:
        env = os.environ.get(key, "").strip()
        if env:
            value[key] = env
    return value


def _to_int(key: str, raw: str) -> int:
    try:
        return int(float(raw))
    except ValueError:
        sys.exit(f"ERROR: {key}={raw!r} is not an integer.")


def _to_float(key: str, raw: str) -> float:
    try:
        return float(raw)
    except ValueError:
        sys.exit(f"ERROR: {key}={raw!r} is not a number.")


def _validate_plate(cfg: dict) -> None:
    """Reject plate numbers that cannot produce a sane frame.

    Chrome screenshots `PLATE_WIDTH/SS` × `PLATE_HEIGHT/SS` CSS pixels at
    `deviceScaleFactor = SS`, so SS=0 would divide by zero and a fractional
    AA switch is meaningless. Fail with the offending key and value instead of
    silently clamping (a render is 60–90 minutes; a typo must not survive it).
    """
    for key in ("PLATE_WIDTH", "PLATE_HEIGHT"):
        if cfg[key] <= 0:
            raise ValueError(
                f"ERROR: {key}={cfg[key]} must be positive "
                "(the plate is the exact PNG size in pixels)."
            )
    if cfg["SUPERSAMPLE"] < 1:
        raise ValueError(
            f"ERROR: SUPERSAMPLE={cfg['SUPERSAMPLE']} must be >= 1 "
            "(SS=1 renders 1× the PNG size; SS=2 raises edge quality)."
        )
    if cfg["ANTIALIAS"] not in (0, 1):
        raise ValueError(
            f"ERROR: ANTIALIAS={cfg['ANTIALIAS']} must be 0 or 1 "
            "(MSAA on the composer target)."
        )


@contextlib.contextmanager
def _production_active(production: Path):
    """Temporarily force production_root() so importing align_captions is safe.

    `align_captions` calls `production_root()` when it is imported; if the cwd
    is not a production folder and the environment is empty (e.g. run.py from
    the repo root), that import would stop. This function patches it
    temporarily, so a test folder without 01-research/05-overlay can still
    read words.json. The old value is restored afterwards.
    """
    import prodpaths

    old_env = os.environ.get("MGP_PRODUCTION")
    old_fn = prodpaths.production_root
    os.environ["MGP_PRODUCTION"] = str(production)
    prodpaths.production_root = lambda: Path(production)
    try:
        yield
    finally:
        prodpaths.production_root = old_fn
        if old_env is None:
            os.environ.pop("MGP_PRODUCTION", None)
        else:
            os.environ["MGP_PRODUCTION"] = old_env


def _duration_words(words_path: Path) -> tuple[float | None, dict | None]:
    """Read words.json through align_captions; return (dur, info)."""
    if not words_path.exists():
        return None, None

    with _production_active(words_path.parent.parent):
        from align_captions import load_words

    word, meta = load_words(words_path)
    if "dur" not in meta:
        raise ValueError(f"{words_path}: 'dur' is required in words.json")

    dur = float(meta["dur"])
    info = {
        "count": len(word),
        "dur": round(dur, 3),
    }
    return dur, info


def load(production: Path | None = None) -> dict:
    """Every job.env value plus DUR, FRAMES, and the words.json info."""
    root = Path(production).resolve() if production else production_root()
    dasar = read_configuration(root)

    cfg: dict = {}
    for key in JOB_KEYS:
        raw = dasar[key]
        if key in INT_KEYS:
            cfg[key] = _to_int(key, raw)
        elif key in FLOAT_KEYS:
            cfg[key] = _to_float(key, raw)
        else:
            cfg[key] = raw
    _validate_plate(cfg)

    words_dur, words_info = _duration_words(root / "04-audio" / "words.json")
    if words_dur is None:
        dur = float(cfg["TARGET_DUR"])
    else:
        dur = cfg["OFFSET"] + words_dur + cfg["TAIL"]

    cfg["DUR"] = round(dur, 3)
    cfg["FRAMES"] = int(round(dur * cfg["FPS"]))
    cfg["RENDER_FRAMES"] = cfg["FRAMES"] + 1
    cfg["words"] = words_info
    # Compatibility only for the retired Blender kit (see LEGACY_* above).
    cfg.setdefault("SPP", LEGACY_SCENE_KIT_SAMPLES)
    return cfg


# ---------------------------------------------------------------
# Output versions + history.md (P2-1)
# ---------------------------------------------------------------
def _root(production: Path | None = None) -> Path:
    return Path(production).resolve() if production else production_root()


def parse_history_row(line: str) -> dict | None:
    """Turn one history.md table row into a dict, or None.

    The header, separator rows (`|---|`), and rows whose version column is not
    a positive integer are ignored. Cells hold free text; a `|` inside the text
    is not supported (the writer always cleans it).
    """
    text = line.strip()
    if not text.startswith("|"):
        return None

    cell = [s.strip() for s in text.strip("|").split("|")]
    if len(cell) < len(HISTORY_COLUMNS):
        return None
    if not cell[0].isdigit():
        return None

    version_2 = int(cell[0])
    if version_2 < 1:
        return None
    data = dict(zip(HISTORY_COLUMNS, cell[:len(HISTORY_COLUMNS)]))
    data["version"] = version_2
    return data


def read_history(production: Path | None = None) -> list[dict]:
    """Read every history.md data row (file order is preserved)."""
    path = _root(production) / "history.md"
    if not path.exists():
        return []

    result = []
    for line in path.read_text(encoding="utf-8").splitlines():
        data = parse_history_row(line)
        if data is not None:
            result.append(data)
    return result


def last_version(production: Path | None = None) -> int:
    """Highest version in history.md; 0 when the history is missing/empty."""
    return max((line["version"] for line in read_history(production)),
               default=0)


def _parse_version(raw: str, source: str) -> int:
    text = raw.strip()
    if not text.isdigit() or int(text) < 1:
        raise ValueError(
            f"{source}={raw!r} is not an integer version >= 1."
        )
    return int(text)


def next_version(production: Path | None = None) -> int:
    """The version for the next finalization.

    Source order:
    1. the `VERSION` environment variable (e.g. `VERSION=3 bash ../../scripts/...`);
    2. `VERSION` in `job.env`;
    3. the last version in `history.md` + 1 (starting at 1).

    Sources 1 and 2 pin the version: finalizing again updates that version
    instead of raising it. Without VERSION, every finalization goes up one
    version.
    """
    root = _root(production)

    env = os.environ.get("VERSION", "").strip()
    if env:
        return _parse_version(env, "environment VERSION")

    file_env = read_env_file(root / "job.env").get("VERSION", "").strip()
    if file_env:
        return _parse_version(file_env, "job.env VERSION")

    return last_version(root) + 1


def word_count(production: Path | None = None) -> int | None:
    """The number of words in words.json, or None when the file is missing."""
    info = load(production).get("words")
    return int(info["count"]) if info else None


def _clean_cell(value) -> str:
    """One table cell: no newline and no `|` that would break the column."""
    text = str(value).replace("\r", " ").replace("\n", " ")
    return text.replace("|", "/").strip()


def format_history_row(entry: dict) -> str:
    """Format one version dict as a Markdown table row."""
    version = int(entry["version"])
    if version < 1:
        raise ValueError(f"history version must be >= 1, got {version}.")
    value = dict(entry, version=str(version))
    cell = [_clean_cell(value.get(key, "")) for key in HISTORY_COLUMNS]
    return "| " + " | ".join(cell) + " |"


def write_history_row(production: Path | None = None, entry: dict | None = None,
                        template: Path | None = None) -> Path:
    """Add/update one row in production/<slug>/history.md.

    - File missing: copied from `template` (default
      `template/history.md.example`), or the built-in header.
    - The same version already exists: that row is replaced in place
      (idempotent).
    - A new version: appended at the end; old rows are untouched.
    """
    if entry is None:
        raise ValueError("empty history entry.")

    root = _root(production)
    path = root / "history.md"
    line_new = format_history_row(entry)

    if path.exists():
        text = path.read_text(encoding="utf-8")
    else:
        candidates = template or (Path(__file__).resolve().parent.parent
                                / "template" / "history.md.example")
        if candidates and Path(candidates).is_file():
            text = Path(candidates).read_text(encoding="utf-8")
        else:
            text = HISTORY_HEADER

    line = text.splitlines()
    if not line:
        line = HISTORY_HEADER.splitlines()

    version = int(entry["version"])
    position = None
    for i, old in enumerate(line):
        data = parse_history_row(old)
        if data is not None and data["version"] == version:
            position = i
            break

    if position is None:
        # Drop trailing empty lines so the table stays tight.
        while line and not line[-1].strip():
            line.pop()
        line.append(line_new)
    else:
        line[position] = line_new

    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text("\n".join(line) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def _text_value(value) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    return str(value)


def shell_quote(value) -> str:
    """Quote one value so it is safe inside bash `eval`/`source`."""
    text = _text_value(value)
    return "'" + text.replace("'", "'\\''") + "'"


def shell_lines(cfg: dict) -> list[str]:
    key = JOB_KEYS + ["DUR", "FRAMES", "RENDER_FRAMES"]
    return [f"{k}={shell_quote(cfg[k])}" for k in key]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Read job.env + words.json as one source of numbers.",
    )
    parser.add_argument(
        "--production", metavar="DIR",
        help="Production folder (default: MGP_PRODUCTION or the active folder)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--shell", action="store_true",
        help="print KEY='VALUE' one per line (safe for eval/source)",
    )
    mode.add_argument(
        "--key", metavar="NAME",
        help="print a single value (e.g. --key DUR; VERSION = next version)",
    )
    mode.add_argument(
        "--next-version", action="store_true",
        help="print the version number for the next finalization (VERSION/history)",
    )
    args = parser.parse_args()

    root = Path(args.production).resolve() if args.production else None

    if args.next_version:
        try:
            print(next_version(root))
        except ValueError as e:
            sys.exit(f"ERROR: {e}")
        return

    cfg = load(root)

    if args.key:
        key = args.key.strip().upper()
        if key == "VERSION":
            try:
                print(next_version(root))
            except ValueError as e:
                sys.exit(f"ERROR: {e}")
            return
        if key not in cfg:
            sys.exit(
                f"ERROR: unknown key {args.key!r}. "
                f"Choices: {', '.join(JOB_KEYS + ['DUR', 'FRAMES', 'RENDER_FRAMES', 'VERSION'])}"
            )
        print(_text_value(cfg[key]))
        return

    if args.shell:
        print("\n".join(shell_lines(cfg)))
        return

    print(json.dumps(cfg, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
