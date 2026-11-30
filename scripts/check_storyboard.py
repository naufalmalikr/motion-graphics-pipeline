#!/usr/bin/env python3
"""check_storyboard.py — lint the storyboard plan `01-research/storyboard.md` (Gate 0).

The storyboard is a table of visual beats: one row = one beat, columns =
narration SID, objects shown, action, and beat role. This script ensures the
plan still matches the narration before TTS is rendered.

What is checked:

1. `storyboard.md` exists and has a table with the columns `SID`, `Object`,
   `Action`, `Role` (any order, case-insensitive).
2. Every beat row fills all four columns; SID may be a range (`S02–S05`).
3. Every SID in the table exists in `01-research/narration.txt`. Prefixed
   narration (`S01|...`) is read per line; narration without prefixes is split
   per sentence with the same rules as stage 2.
4. Every narration SID is covered by at least one beat.
5. The first beat has the Hook role; the last beat has the Loop/Closing role.
6. The object in the first beat appears again in the last beat (visual loop).
7. Beat order does not go backwards; SIDs used by more than one beat are noted.
8. Beats are roughly detailed enough: the `Action` column has at least 8 words
   and mentions the camera/angle. This threshold is low and only a marker;
   whether the shot is really imaginable is still judged by the human at
   Gate 0.

What is **not** scored: whether the details make sense, composition, motion,
and the visual feel. That stays with the human at Gate 0/Gate 2. This script
also does not read `scene.py`; the plan is a creative contract, not render
code.

Examples:

    python scripts/check_storyboard.py --production production/<slug>
    python scripts/check_storyboard.py --production production/<slug> --strict
    python scripts/check_storyboard.py --production production/<slug> --json

Exit 1 if there is a FAIL. `--strict` also fails on WARN (e.g. `storyboard.md`
missing, narration SID not covered, or the hook object not returning).

Table schema (detailed cells, not placeholders):

    | SID | Object | Action | Role |
    |---|---|---|---|
    | S01 | rice cooker | Close-up tiga perempat dari kanan, rice cooker putih di meja kayu, tombol ditekan, lampu indikator menyala, kamera menahan | Hook |
    | S02–S06 | rice cooker, panel, mangkuk | Kamera turun ke panel bawah, tutup dibuka, mangkuk dalam terangkat pelan, uap tipis naik, latar meja tetap | Mekanisme |
    | S07 | rice cooker, panel | Kamera kembali ke posisi awal, panel menutup, rice cooker utuh seperti frame pertama | Loop |
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

try:  # imported as `scripts.check_storyboard` (unit tests)
    from scripts import check_narration, prodpaths
except ImportError:  # run directly: python scripts/check_storyboard.py
    import check_narration
    import prodpaths

sys.path.insert(0, str(Path(__file__).resolve().parent))

COLUMN_REQUIRED = ("sid", "object", "action", "role")
ROLE_START = "hook"
ROLE_END = ("loop", "penutup", "closing")

# The detail threshold is deliberately low: it catches placeholder cells like
# "objek utuh", not the quality of the plan. Camera must be mentioned because
# every shot has a viewpoint; without it the human at Gate 0 cannot picture
# the frame.
MIN_WORD_ACTION = 8
WORD_CAMERA_RE = re.compile(
    r"\b(kamera|camera|shot|angle|close|medium|wide|makro|macro|overhead|pov|"
    r"dolly|orbit|pan|tilt|zoom|tracking|fokus|focus)\b",
    re.IGNORECASE,
)
# A loop scene needs more than the same object: the camera/pose must return to
# the first frame. This is a text marker; real verification is qa_scene/check_loop.
WORD_LOOP_POSE_RE = re.compile(
    r"\b(kembali|sama|frame pertama|posisi awal|pose awal|"
    r"komposisi awal|seperti semula)\b",
    re.IGNORECASE,
)

# Same as stage 2: only `S01|...` counts as a line prefix. `S01:` is not
# accepted so the SID here does not differ from the SID in words.json.
PREFIX_RE = re.compile(r"^\s*(S\d{1,3})\s*\|\s*(.*)$")
SID_RE = re.compile(r"^S(\d{1,3})$", re.IGNORECASE)
RANGE_RE = re.compile(
    r"^(S\d{1,3})\s*(?:[–—-]|\.\.)\s*(S\d{1,3})$", re.IGNORECASE
)


def _check(check_id: str, name: str, status: str, detail: str) -> dict:
    return {"id": check_id, "name": name, "status": status, "detail": detail}


def _cut(items: list[str], limit: int = 6) -> str:
    if len(items) <= limit:
        return ", ".join(items)
    return ", ".join(items[:limit]) + f", ... (+{len(items) - limit})"


def _norm_sid(token: str) -> str:
    token = token.strip()
    m = SID_RE.match(token)
    if not m:
        raise ValueError(token)
    return f"S{int(m.group(1)):02d}"


def parse_sid_cell(text: str) -> tuple[list[str], list[str]]:
    """Split an SID cell into a list of SIDs; ranges `S02–S05` are expanded."""
    result: list[str] = []
    wrong: list[str] = []
    for part in re.split(r"[,;/]", text):
        part = part.strip()
        if not part:
            continue
        m = RANGE_RE.match(part)
        if m:
            start = int(SID_RE.match(m.group(1)).group(1))
            end = int(SID_RE.match(m.group(2)).group(1))
            if end < start:
                wrong.append(f"{part} (reversed range)")
                continue
            result.extend(f"S{n:02d}" for n in range(start, end + 1))
            continue
        try:
            result.append(_norm_sid(part))
        except ValueError:
            wrong.append(part)
    return list(dict.fromkeys(result)), wrong


def split_objects(text: str) -> list[str]:
    """Split objects on commas/semicolons; whitespace is normalized."""
    result: list[str] = []
    for part in re.split(r"[,;/]", text):
        name = " ".join(part.split()).strip(" .")
        if name:
            result.append(name)
    return list(dict.fromkeys(result))


def _cell(cell: list[str], i: int) -> str:
    return cell[i].strip() if i < len(cell) else ""


def parse_table(text: str) -> tuple[list[str] | None, dict[str, int] | None,
                                    list[tuple[int, list[str]]]]:
    """Take the first table that has all required columns."""
    header: list[str] | None = None
    idx: dict[str, int] | None = None
    baris: list[tuple[int, list[str]]] = []

    for number, text_line in enumerate(text.splitlines(), start=1):
        line = text_line.strip()
        if not line.startswith("|"):
            if header is not None and baris:
                break
            continue
        cell = [s.strip() for s in line.strip("|").split("|")]
        if header is None:
            name = [s.casefold() for s in cell]
            if all(k in name for k in COLUMN_REQUIRED):
                header = name
                idx = {k: name.index(k) for k in COLUMN_REQUIRED}
            continue
        if all(re.fullmatch(r":?-{2,}:?", s) for s in cell if s):
            continue
        baris.append((number, cell))

    return header, idx, baris


def read_narration_sids(path: Path) -> tuple[list[str], str | None]:
    """Narration SIDs per the stage 2 rules; (list, error_message|None)."""
    if not path.is_file():
        return [], f"{path} does not exist"
    line_2 = [
        b.strip() for b in path.read_text(encoding="utf-8-sig").splitlines()
        if b.strip() and not b.strip().startswith("#")
    ]
    if not line_2:
        return [], f"{path} is empty"

    berprefix = [PREFIX_RE.match(b) is not None for b in line_2]
    if all(berprefix):
        sids: list[str] = []
        for b in line_2:
            m = PREFIX_RE.match(b)
            if not m.group(2).strip():
                return [], f"{path}: sentence {m.group(1)} is empty"
            sids.append(f"S{int(m.group(1)[1:]):02d}")
        if len(set(sids)) != len(sids):
            return [], f"{path}: duplicate SID ({_cut(sids)})"
        return sids, None

    if any(berprefix):
        return [], (
            f"{path} mixes lines with and without an ID; "
            "use S01|... for every line or no ID at all"
        )

    sentence = check_narration.split_sentences(" ".join(line_2))
    return [f"S{i:02d}" for i in range(1, len(sentence) + 1)], None


def _report(production: Path, storyboard_path: Path, narration_path: Path,
             strict: bool, beats: list[dict], checks: list[dict]) -> dict:
    summary = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
    for c in checks:
        summary[c["status"]] = summary.get(c["status"], 0) + 1
    failed = summary["fail"] > 0 or (strict and summary["warn"] > 0)
    return {
        "production": str(production),
        "storyboard_path": str(storyboard_path),
        "narration_path": str(narration_path),
        "strict": strict,
        "beat_count": len(beats),
        "checks": checks,
        "summary": summary,
        "verdict": "FAIL" if failed else "PASS",
        "exit_code": 1 if failed else 0,
    }


def lint_storyboard(production: Path, strict: bool = False) -> dict:
    """Check one production's storyboard.md. Does not print; used by unit tests."""
    production = Path(production)
    storyboard_path = production / "01-research" / "storyboard.md"
    narration_path = production / "01-research" / "narration.txt"
    checks: list[dict] = []
    beats: list[dict] = []

    def warn_status() -> str:
        return "fail" if strict else "warn"

    if not storyboard_path.is_file():
        # Following the check_labels pattern: missing = WARN in normal mode,
        # FAIL with --strict. Old productions can still run; new productions
        # must fill it in because `run.py --new` copies the template.
        checks.append(_check(
            "adegan_ada", "Storyboard", warn_status(),
            f"{storyboard_path} does not exist; copy from "
            "template/01-research/storyboard.md.example then fill in each beat",
        ))
        return _report(production, storyboard_path, narration_path, strict,
                        beats, checks)

    checks.append(_check("adegan_ada", "Storyboard", "ok",
                         str(storyboard_path)))
    text = storyboard_path.read_text(encoding="utf-8-sig")
    header, idx, rows = parse_table(text)

    if header is None or idx is None:
        checks.append(_check(
            "adegan_tabel", "Beat table", "fail",
            "no table with the columns SID, Object, Action, Role found",
        ))
        return _report(production, storyboard_path, narration_path, strict,
                        beats, checks)
    checks.append(_check(
        "adegan_tabel", "Beat table", "ok",
        f"{len(rows)} rows; columns: " + ", ".join(
            k.upper() if k == "sid" else k.capitalize()
            for k in COLUMN_REQUIRED
        ),
    ))

    if not rows:
        checks.append(_check(
            "adegan_baris", "Beat rows", "fail",
            "table found but it has no beat rows",
        ))
        return _report(production, storyboard_path, narration_path, strict,
                        beats, checks)

    for number, cell in rows:
        sid_text = _cell(cell, idx["sid"])
        object_text = _cell(cell, idx["object"])
        sids, wrong = parse_sid_cell(sid_text)
        action = _cell(cell, idx["action"])
        # Extra columns (e.g. Camera, Background, Illustration) count as part
        # of the shot description so the writer is not forced to cram
        # everything into a single cell.
        used_2 = set(idx.values())
        extra = [
            s for i, s in enumerate(cell) if i not in used_2 and s.strip()
        ]
        beats.append({
            "line": number,
            "sid_text": sid_text,
            "sids": sids,
            "sid_wrong": wrong,
            "object_text": object_text,
            "objects": split_objects(object_text),
            "action": action,
            "detail": " ".join([action, *extra]).strip(),
            "role": _cell(cell, idx["role"]),
        })

    less = [
        f"row {b['line']}" for b in beats
        if not (b["sid_text"] and b["object_text"] and b["action"] and b["role"])
    ]
    if less:
        checks.append(_check(
            "beat_lengkap", "Beat completeness", "fail",
            "empty SID/Object/Action/Role in " + _cut(less),
        ))
    else:
        checks.append(_check(
            "beat_lengkap", "Beat completeness", "ok",
            f"{len(beats)} beats fill SID, Object, Action, and Role",
        ))

    # Coarse detail: a marker, not a quality judge. The human at Gate 0 still
    # decides whether the shot is already imaginable from the sentence.
    summary_line = [
        f"row {b['line']} ({len(check_narration.word_list(b['detail']))} words)"
        for b in beats
        if b["detail"] and len(check_narration.word_list(b["detail"])) < MIN_WORD_ACTION
    ]
    if summary_line:
        checks.append(_check(
            "beat_detail", "Action detail", warn_status(),
            f"shot description too brief (<{MIN_WORD_ACTION} words): "
            f"{_cut(summary_line)}. Write the object, motion, moving part, "
            "illustration, camera, and surrounding objects",
        ))
    elif beats:
        checks.append(_check(
            "beat_detail", "Action detail", "ok",
            f"all shot descriptions ≥{MIN_WORD_ACTION} words",
        ))

    without_camera = [
        f"row {b['line']}" for b in beats
        if b["detail"] and not WORD_CAMERA_RE.search(b["detail"])
    ]
    if without_camera:
        checks.append(_check(
            "beat_kamera", "Camera angle", warn_status(),
            "shot description does not mention a camera/angle in "
            + _cut(without_camera)
            + "; write the camera position or its motion (e.g. close-up, "
            "overhead, orbit)",
        ))
    elif beats:
        checks.append(_check(
            "beat_kamera", "Camera angle", "ok",
            "every beat mentions a camera/angle",
        ))

    sids_narration, err = read_narration_sids(narration_path)
    if err:
        checks.append(_check("naskah_sid", "Narration SID", "fail", err))
    else:
        checks.append(_check(
            "naskah_sid", "Narration SID", "ok",
            f"{len(sids_narration)} SID "
            f"({sids_narration[0]}–{sids_narration[-1]})",
        ))

    if sids_narration:
        diketahui = set(sids_narration)
        foreign: list[str] = []
        for b in beats:
            for token in b["sid_wrong"]:
                foreign.append(f"row {b['line']}: {token!r} is not a SID")
            for sid in b["sids"]:
                if sid not in diketahui:
                    foreign.append(f"row {b['line']}: {sid} not in the narration")
        if foreign:
            checks.append(_check(
                "sid_beat", "Beat SID vs narration", "fail",
                _cut(foreign),
            ))
        else:
            checks.append(_check(
                "sid_beat", "Beat SID vs narration", "ok",
                "all beat SIDs exist in the narration",
            ))

        used = {sid for b in beats for sid in b["sids"]}
        hilang = [sid for sid in sids_narration if sid not in used]
        if hilang:
            checks.append(_check(
                "sid_tercakup", "SID coverage", warn_status(),
                "narration SIDs with no beat: " + _cut(hilang),
            ))
        else:
            checks.append(_check(
                "sid_tercakup", "SID coverage", "ok",
                "every narration SID has at least one beat",
            ))

        urut = {sid: i for i, sid in enumerate(sids_narration)}
        position = [
            (b["line"], urut[b["sids"][0]])
            for b in beats if b["sids"] and b["sids"][0] in urut
        ]
        backward: list[str] = []
        for (line_a, pos_a), (line_b, pos_b) in zip(position, position[1:]):
            if pos_b < pos_a:
                backward.append(
                    f"row {line_b} ({sids_narration[pos_b]}) after "
                    f"row {line_a} ({sids_narration[pos_a]})"
                )
        if backward:
            checks.append(_check(
                "urutan_beat", "Beat order", warn_status(),
                "SID order goes backwards: " + _cut(backward),
            ))
        else:
            checks.append(_check(
                "urutan_beat", "Beat order", "ok",
                "beat SID order does not go backwards",
            ))

        duplicate = [
            f"{sid} ({n} beat)"
            for sid, n in Counter(sid for b in beats for sid in b["sids"]).items()
            if n > 1
        ]
        if duplicate:
            checks.append(_check(
                "sid_ganda", "SID reused", "info",
                _cut(duplicate),
            ))

    if beats:
        role_start = beats[0]["role"].casefold()
        if ROLE_START in role_start:
            checks.append(_check(
                "peran_awal", "First beat role", "ok",
                f"{beats[0]['role']!r}",
            ))
        else:
            checks.append(_check(
                "peran_awal", "First beat role", warn_status(),
                f"first beat has role {beats[0]['role']!r}, not Hook",
            ))

        role_end = beats[-1]["role"].casefold()
        if any(k in role_end for k in ROLE_END):
            checks.append(_check(
                "peran_akhir", "Last beat role", "ok",
                f"{beats[-1]['role']!r}",
            ))
        else:
            checks.append(_check(
                "peran_akhir", "Last beat role", warn_status(),
                f"last beat has role {beats[-1]['role']!r}; "
                "mark it Loop/Closing",
            ))

        object_start = {o.casefold() for o in beats[0]["objects"]}
        object_end = {o.casefold() for o in beats[-1]["objects"]}
        if object_start and object_end:
            same = sorted(object_start & object_end)
            if same:
                checks.append(_check(
                    "loop_visual", "Visual loop", "ok",
                    "hook object returns in the last beat: " + ", ".join(same),
                ))
            else:
                checks.append(_check(
                    "loop_visual", "Visual loop", warn_status(),
                    f"first beat objects ({_cut(sorted(object_start))}) "
                    f"do not appear in the last beat "
                    f"({_cut(sorted(object_end))})",
                ))
        else:
            checks.append(_check(
                "loop_visual", "Visual loop", warn_status(),
                "first/last beat objects are empty; visual loop cannot "
                "be checked",
            ))

        if WORD_LOOP_POSE_RE.search(beats[-1].get("detail", "")):
            checks.append(_check(
                "loop_pose", "Loop pose", "ok",
                "last beat mentions returning to the first frame/pose",
            ))
        else:
            checks.append(_check(
                "loop_pose", "Loop pose", warn_status(),
                "last beat does not yet mention the camera/pose returning to "
                "the first frame. Write e.g. 'kamera kembali ke posisi awal, "
                "benda sama seperti frame pertama'; frame N+1 must be identical "
                "to frame 1",
            ))

    return _report(production, storyboard_path, narration_path, strict, beats, checks)


def print_human_report(report: dict) -> None:
    print(f"Production : {report['production']}")
    print(f"Storyboard : {report['storyboard_path']}")
    print(f"Narration  : {report['narration_path']}")
    print(f"Mode       : {'strict' if report['strict'] else 'normal'}")
    print(f"Measure    : {report['beat_count']} beats")
    print()
    for c in report["checks"]:
        print(f"[{c['status']}]".ljust(7) + f"{c['name']:<26} {c['detail']}")
    print()
    r = report["summary"]
    print(f"Summary: {r['ok']} ok, {r['warn']} warn, "
          f"{r['fail']} fail, {r['info']} info")
    if report["verdict"] == "FAIL":
        print("VERDICT: FAIL — fix 01-research/storyboard.md before TTS "
              f"(strict={report['strict']}).")
    elif r["warn"]:
        print(f"VERDICT: PASS — {r['warn']} warnings "
              "(note them; use --strict to fail).")
    else:
        print("VERDICT: PASS — no warnings")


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint the storyboard plan 01-research/storyboard.md (Gate 0).",
    )
    parser.add_argument(
        "--production",
        help="Production folder, e.g. production/<slug> (default: find automatically)",
    )
    parser.add_argument(
        "--strict", action="store_true",
        help="WARN also fails (e.g. storyboard.md missing or SID not covered)",
    )
    parser.add_argument("--json", action="store_true", help="JSON output")
    args = parser.parse_args(argv)

    production = resolve_production(args.production)
    report = lint_storyboard(production, strict=args.strict)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human_report(report)
    return report["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
