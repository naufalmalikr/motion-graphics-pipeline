#!/usr/bin/env python3
"""three_timeline.py — words.json + beats.json → 02-three/timeline.json.

The Three.js shots are a pure function of absolute time, but the duration is a
derivative of the narration, never a hardcoded number (the POC wrote
`SHOTS = [{dur: 4.2}, ...]`, and every script edit broke it). This script is
the single bridge between narration timing and the visual beat plan:

    words.json ─┐
                ├─→ timeline.json (shots with start/dur + local SID offsets)
    beats.json ─┘

`scripts/cues.py` remains the single source of sentence timing; this script
does not re-implement alignment. `DUR` comes from `jobcfg`
(`OFFSET + words.dur + TAIL`), not from `words.dur` alone, so the tail frame
and offset stay consistent with the plate.

beats.json:

    {"schema": 1,
     "beats": [{"shot": "s1", "sids": ["S01", "S02"]},
               {"shot": "s2", "sids": ["S03"]}]}

Rules (all violations are collected, not just the first):

- every SID in words.json is covered exactly once, in order;
- beats are contiguous (a last SID is followed by the next beat's first);
- shot ids match `^s[0-9]+$` and are unique;
- the timeline total matches `DUR` within one frame.

Usage:

    python scripts/three_timeline.py --production production/<slug>
    python scripts/three_timeline.py --production ... --out /tmp/timeline.json
    python scripts/three_timeline.py --production ... --check
    python scripts/three_timeline.py --production ... --json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

try:  # imported as `scripts.three_timeline` (unit tests)
    from scripts import cues as cues_module
    from scripts import jobcfg, prodpaths
except ImportError:  # run directly: python scripts/three_timeline.py
    import cues as cues_module
    import jobcfg
    import prodpaths

SHOT_PATTERN = re.compile(r"^s[0-9]+$")


# ============================================================
# Reading
# ============================================================
def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _sid_order(cue) -> list[str]:
    """SIDs in narration order, de-duplicated (first appearance wins).

    Derived from the same `Cues` object that supplies the times, so order and
    timing can never come from two different reads of words.json.
    """
    result: list[str] = []
    for word in cue.words:
        sid = str(word.get("sid", "")).strip().upper()
        if not sid:
            raise ValueError("every word needs a 'sid'; rerun stage 2.")
        if not result or result[-1] != sid:
            result.append(sid)
    return result


def _load_cue(words_path: Path):
    """One `cues.Cues` for this production; the shared timing source."""
    try:
        return cues_module.Cues(words_path=words_path)
    except (OSError, ValueError, KeyError) as err:
        raise ValueError(f"{words_path}: {err}") from err


def _sentence_times(cue) -> dict[str, tuple[float, float]]:
    """SID → (start, end) from `cues.Cues`."""
    return {sid: (cue.sentence(sid), cue.sentence(sid, end=True))
            for sid in cue.sentences}


# ============================================================
# Pure build
# ============================================================
def build_timeline(words_path: Path, beats_path: Path, cfg: dict) -> dict:
    """Build the timeline dict or raise ValueError listing every violation."""
    words_path, beats_path = Path(words_path), Path(beats_path)
    dur = float(cfg["DUR"])
    fps = int(cfg["FPS"])
    frame = 1.0 / fps if fps else 1.0

    errors: list[str] = []
    cue = _load_cue(words_path)
    try:
        order = _sid_order(cue)
        times = _sentence_times(cue)
    except (KeyError, ValueError) as err:
        raise ValueError(f"{words_path}: {err}") from err

    try:
        data = json.loads(beats_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        raise ValueError(f"{beats_path}: {err}") from err
    if not isinstance(data, dict) or data.get("schema") != 1:
        raise ValueError(f"{beats_path}: schema must be 1")
    beats = data.get("beats")
    if not isinstance(beats, list) or not beats:
        raise ValueError(f"{beats_path}: 'beats' must be a non-empty list")

    # --- shot ids + per-beat SIDs -------------------------------
    seen_shots: list[str] = []
    flat: list[str] = []
    beat_ranges: list[tuple[str, list[str]]] = []

    for index, beat in enumerate(beats, start=1):
        if not isinstance(beat, dict):
            errors.append(f"beat {index}: must be an object")
            continue
        shot = str(beat.get("shot", ""))
        if not SHOT_PATTERN.match(shot):
            errors.append(
                f"beat {index}: shot {shot!r} must match ^s[0-9]+$ (e.g. s1)"
            )
        if shot in seen_shots:
            errors.append(f"beat {index}: shot {shot!r} is duplicated")
        seen_shots.append(shot)

        sids = beat.get("sids")
        if not isinstance(sids, list) or not sids:
            errors.append(f"beat {index} ({shot or '?'}): 'sids' must be a "
                          "non-empty list")
            continue
        clean = [str(s).strip().upper() for s in sids]
        beat_ranges.append((shot, clean))
        flat.extend(clean)

    # --- coverage vs words.json ---------------------------------
    known = set(order)
    for sid in flat:
        if sid not in known:
            errors.append(
                f"SID {sid} is not in words.json (beats.json names it in "
                f"shot {_shot_of(beat_ranges, sid)})"
            )

    duplicated = sorted({s for s in flat if flat.count(s) > 1})
    for sid in duplicated:
        errors.append(f"SID {sid} appears more than once in beats.json")

    uncovered = [s for s in order if s not in set(flat)]
    for sid in uncovered:
        errors.append(f"SID {sid} from words.json is not covered by any beat")

    # --- order + contiguity -------------------------------------
    # Compare the flattened beat SIDs against the narration order, but only
    # over SIDs that actually exist so we do not report noise twice.
    expected = [s for s in order if s in set(flat)]
    got = [s for s in flat if s in known]
    if got != expected and not uncovered and not duplicated:
        for index, (want, have) in enumerate(zip(expected, got)):
            if want != have:
                errors.append(
                    f"SID order: expected {want} at position {index + 1}, "
                    f"beats.json has {have}"
                )
                break

    for prev, nxt in zip(beat_ranges, beat_ranges[1:]):
        (shot_a, sids_a), (shot_b, sids_b) = prev, nxt
        last, first = sids_a[-1], sids_b[0]
        if last not in known or first not in known:
            continue
        li, fi = order.index(last), order.index(first)
        if fi == li + 1:
            continue
        between = order[li + 1:fi]
        if between:
            errors.append(
                f"beat {shot_a} → {shot_b} is not contiguous: {last} is "
                f"followed by {', '.join(between)}, not {first}"
            )
        else:
            errors.append(
                f"beat {shot_a} → {shot_b} is not contiguous: {last} comes "
                f"after {first} in the narration"
            )

    # --- timing --------------------------------------------------
    # Structural errors are reported first, all together. Timing is a separate
    # family: a backwards beat would otherwise also produce a nonsense
    # negative duration and drown the real defect.
    if errors:
        raise ValueError("\n".join(errors))

    shots: list[dict] = []
    for index, (shot, sids) in enumerate(beat_ranges):
        usable = [s for s in sids if s in times]
        if not usable:
            continue
        start = float(times[usable[0]][0])
        if index + 1 < len(beat_ranges):
            next_sids = [s for s in beat_ranges[index + 1][1] if s in times]
            end = float(times[next_sids[0]][0]) if next_sids else dur
        else:
            end = dur
        if end <= start:
            errors.append(
                f"shot {shot} starts at {start:.3f}s but ends at {end:.3f}s "
                f"(DUR {dur:.3f}s); a shot must have a positive duration"
            )
        span = float(times[usable[-1]][1]) - start
        if end - start + frame < span:
            errors.append(
                f"shot {shot} lasts {end - start:.3f}s but the narration it "
                f"covers lasts {span:.3f}s; DUR {dur:.3f}s is too small for "
                "beats.json (check OFFSET/TAIL and words.json)"
            )
        entry = {
            "shot": shot,
            "start": round(start, 3),
            "dur": round(max(0.0, end - start), 3),
            "sids": [
                {
                    "sid": sid,
                    "start": round(float(times[sid][0]), 3),
                    "end": round(float(times[sid][1]), 3),
                    "offset": round(float(times[sid][0]) - start, 3),
                }
                for sid in usable
            ],
        }
        shots.append(entry)

    # `total` must equal the last shot's start+dur exactly (within 1e-6), so
    # derive it from the rounded values that are written, not from raw times.
    total = (round(float(shots[-1]["start"]) + float(shots[-1]["dur"]), 3)
             if shots else 0.0)
    span = round(sum(float(s["dur"]) for s in shots), 6)
    if abs(span - dur) > frame:
        errors.append(
            f"shot durations sum to {span:.3f}s but DUR is {dur:.3f}s "
            f"(difference {abs(span - dur):.3f}s > one frame {frame:.6f}s); "
            "the shots must cover the film from 0.0 to DUR "
            "(check the first SID start, OFFSET/TAIL, and words.json)"
        )

    if errors:
        raise ValueError("\n".join(errors))

    return {
        "schema": 1,
        "total": round(total, 3),
        "fps": fps,
        "words_sha256": _sha256(words_path),
        "beats_sha256": _sha256(beats_path),
        "shots": shots,
    }


def _shot_of(beat_ranges: list[tuple[str, list[str]]], sid: str) -> str:
    for shot, sids in beat_ranges:
        if sid in sids:
            return shot
    return "?"


# ============================================================
# CLI
# ============================================================
def parse_args(argv=None):
    p = argparse.ArgumentParser(
        description="Build timeline.json from words.json + beats.json.",
    )
    p.add_argument("--production", metavar="DIR",
                   help="production folder (default MGP_PRODUCTION / cwd)")
    p.add_argument("--out", metavar="PATH",
                   help="output path (default 02-three/timeline.json)")
    p.add_argument("--check", action="store_true",
                   help="validate without writing (exit 1 on any error)")
    p.add_argument("--json", action="store_true", help="print JSON to stdout")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    root = (Path(args.production).resolve() if args.production
            else prodpaths.production_root())
    words_path = root / "04-audio" / "words.json"
    beats_path = root / "02-three" / "beats.json"
    out = Path(args.out) if args.out else root / "02-three" / "timeline.json"

    try:
        cfg = jobcfg.load(root)
    except Exception as err:  # noqa: BLE001 - jobcfg exits on bad numbers
        print(f"ERROR: jobcfg failed: {err}", file=sys.stderr)
        return 2

    try:
        timeline = build_timeline(words_path, beats_path, cfg)
    except ValueError as err:
        if args.json:
            print(json.dumps({"ok": False, "errors": str(err).splitlines()},
                             ensure_ascii=False, indent=2))
        else:
            print(f"=== timeline: {root.name} ===")
            for line in str(err).splitlines():
                print(f"FAIL {line}")
        return 1

    if not args.check:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(timeline, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.json:
        payload = {"ok": True, "written": None if args.check else str(out),
                   "timeline": timeline}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(f"=== timeline: {root.name} ===")
        for shot in timeline["shots"]:
            print(f"PASS {shot['shot']:<4} start {shot['start']:7.3f}  "
                  f"dur {shot['dur']:7.3f}  sids "
                  f"{', '.join(s['sid'] for s in shot['sids'])}")
        print(f"total {timeline['total']:.3f}s @ {timeline['fps']}fps, "
              f"{len(timeline['shots'])} shot(s)")
        print(f"verdict: PASS")
        print(f"output: {'(check only, not written)' if args.check else out}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
