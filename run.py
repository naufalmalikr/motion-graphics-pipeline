#!/usr/bin/env python3
"""
run.py — pipeline orchestrator (multi-production).

One video = one folder in production/<slug>/. Shared pipeline scripts live in
scripts/, the new-video skeleton lives in template/.

Usage:
    python run.py --new "video title"        # create production/<slug> from template
    python run.py --list                     # list productions
    python run.py                            # run the single production
    python run.py --production <slug>        # select a production
    python run.py <slug> --from 3            # start at the 3D model stage
    python run.py <slug> --only 6            # only build the overlay
    python run.py <slug> --skip-tts          # narration exists, just realign
    python run.py <slug> --skip-check-narration  # skip narration lint (Gate 0)
    python run.py <slug> --skip-check-storyboard # skip storyboard check (Gate 0)
    python run.py <slug> --skip-qa           # skip frame QA before encoding
    python run.py <slug> --skip-check-labels  # skip the labels.json check
    python run.py <slug> --skip-qa-three     # skip Gate 2 (qa_three) after stage 3
    python run.py <slug> --only 4 --range 100-200   # render part of the frames
    # TTS settings live in .env (TTS_ENGINE=edge|google|piper|openrouter)
    python run.py <slug> --pause 2,3,6,8     # stop at the checkpoints
    python run.py <slug> --pause none        # no checkpoints
    python run.py <slug> --yes               # skip every checkpoint

Stages:
    1  research & narration  (manual / LLM — not automated)
    2  voice + align         python 04_tts_align.py
    3  author 3D & GLB       blender 02-blender/author.py
    4  render plate          scripts/02_render_plate.sh (Chrome + Three.js)
    5  encode plate          ffmpeg
    6  build overlay         python 05-overlay/build.py
    7  render final          hyperframes render
    8  finalization          ffmpeg mux + cover + caption

Audio deliberately runs BEFORE the 3D render. That way the plate length
follows the narration duration automatically, so there is no freeze at the end.

Blender only authors geometry (one GLB + `02-three/parts.json`); it never
renders. The plate is rendered by Chrome headless + Three.js WebGL2, from
`02-three/{index.html,scene.js,shots/*.js}` and `02-three/timeline.json`
(derived from `words.json` by `scripts/three_timeline.py`).
"""

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = ROOT / "scripts"
TEMPLATE = ROOT / "template"
PRODUCTIONS = ROOT / "production"
VENV_DIR = ROOT / ".venv"
VENV_PY = VENV_DIR / ("Scripts/python.exe" if os.name == "nt" else "bin/python")

sys.path.insert(0, str(SCRIPTS))
from blender_version import (  # noqa: E402
    find as find_blender,
    problem as blender_version_problem,
    version_of as blender_version_of,
    version_text as blender_version_text,
)
from check_brand import check as check_brand  # noqa: E402
from envfile import tts_config, VALID_TTS_ENGINES  # noqa: E402
from jobcfg import JOB_KEYS as ORDER_JOBCFG  # noqa: E402
from jobcfg import load as load_jobcfg  # noqa: E402
from jobcfg import last_version  # noqa: E402
from model_kit import ModelError, prepare as prepare_model_3d  # noqa: E402
import sfx_default  # noqa: E402

# Stages that have a human gate (see template/CHECKPOINTS.md.example).
PAUSE_GATE = (2, 3, 6, 8)
GATE_FOR_STAGE = {2: 1, 3: 2, 6: 3, 8: 4}

# Used when production/<slug>/CHECKPOINTS.md does not exist yet.
BUILTIN_CHECKLIST = {
    2: [
        "- [ ] Listen to the narration on a phone, not a laptop speaker.",
        "- [ ] Pace and pauses feel natural.",
        "- [ ] Term spelling matches spelling.json.",
        "- [ ] words.json word count matches the narration.",
    ],
    3: [
        "- [ ] Open 06-output/qa/preview/contact-sheet.jpg and 3–5 stills.",
        "- [ ] Composition and camera are right; nothing is cropped.",
        "- [ ] Labels stay out of the top 10% / bottom 20% (safe area).",
        "- [ ] Seam: frame 1 vs guard N+1 equal, velocity continuous.",
        "- [ ] check_parts.py and qa_three.py have been run (no critical).",
        "- [ ] Camera travel, jumps, flash peaks, HUD children are "
        "human-checked.",
    ],
    4: [
        "- [ ] Check 3–5 frames in 03-plate/f_*.png.",
        "- [ ] Resolution is 1080×1920 and no frame is black/empty.",
    ],
    5: [
        "- [ ] plate.mp4 plays through to the end.",
        "- [ ] Plate duration matches the narration.",
        "- [ ] Guard f_{N+1}.png exists; frame 1 vs N+1 checked (check_loop).",
    ],
    6: [
        "- [ ] Open the overlay/preview in HyperFrames.",
        "- [ ] Labels appear exactly when the anchor word is spoken.",
        "- [ ] Caption max 6 words / 34 characters, no overlap.",
        "- [ ] 3-second test render: caption and labels animate.",
    ],
    7: [
        "- [ ] film-silent.mp4 plays through to the end.",
        "- [ ] Overlay motion and caption are in sync with the narration.",
        "- [ ] No black frame at the end.",
    ],
    8: [
        "- [ ] Watch film-final.mp4 twice, all the way through.",
        "- [ ] Loop: the last sentence connects to the hook.",
        "- [ ] Loudness −16 LUFS ±1, true peak ≤ −1.5 dBTP.",
        "- [ ] Every on-screen number is in facts.md.",
        "- [ ] Cover and posting caption checked at small size.",
    ],
}


def now_iso() -> str:
    """Local time as ISO 8601 (e.g. 2026-11-26T10:00:00+07:00)."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def parse_pause(value: str) -> set[int]:
    """Turn '2,3,6,8' / 'all' / 'none' into a set of stage numbers."""
    text = value.strip().lower()
    if text in ("", "none"):
        return set()
    if text == "all":
        return set(range(2, 9))

    result: set[int] = set()
    for part in text.split(","):
        part = part.strip()
        if not part:
            raise ValueError(
                f"--pause {value!r} has an empty part; "
                "a correct example: 2,3,6,8"
            )
        if not part.isdigit():
            raise ValueError(
                f"--pause {value!r} is not a stage number; "
                "use 2,3,6,8, all, or none"
            )
        number = int(part)
        if not 2 <= number <= 8:
            raise ValueError(
                f"--pause {value!r}: stage {number} is outside 2–8"
            )
        result.add(number)
    return result


def resolve_pause_stages(value: str | None, ya: bool,
                   stdin_tty: bool) -> set[int]:
    """Determine which stages stop at a checkpoint.

    Default: 2,3,6,8 when stdin is a TTY; none when it is not. --yes wins.
    """
    if ya:
        if value is not None:
            try:
                parse_pause(value)
            except ValueError as e:
                sys.exit(f"ERROR: {e}")
        return set()

    if value is None:
        return set(PAUSE_GATE) if stdin_tty else set()

    try:
        stages = parse_pause(value)
    except ValueError as e:
        sys.exit(f"ERROR: {e}")

    if not stdin_tty and stages:
        sys.exit(
            "ERROR: --pause needs interactive stdin, but stdin is not a TTY.\n"
            "For non-interactive mode use --yes (skip all checkpoints) "
            "or --pause none."
        )
    return stages


def write_json_atomic(path: Path, data: dict) -> None:
    """Write JSON via .tmp then os.replace, so the file is never half-written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def gate_for_stage(number: int) -> int | None:
    return GATE_FOR_STAGE.get(number)


def read_gate_checklist(production: Path, number: int) -> list[str] | None:
    """Take the '- [ ]' lines from the Gate section matching the stage number.

    Gates are mapped via GATE_FOR_STAGE (stage 2 → Gate 1, etc.). A title that
    says 'after stage N' is also accepted, so the file may carry extra notes.
    'before stage N' intentionally does not match (that is Gate 0).
    """
    path = production / "CHECKPOINTS.md"
    if not path.exists():
        return None

    gate = gate_for_stage(number)
    text = path.read_text(encoding="utf-8")
    for block in re.split(r"(?m)^##\s+", text)[1:]:
        title, _, content = block.partition("\n")
        title_match = re.match(
            r"Gate\s+(\d+)\b(.*)$", title.strip(), re.IGNORECASE
        )
        if not title_match:
            continue
        gate_number = int(title_match.group(1))
        description = title_match.group(2).casefold()
        matches = (
            (gate is not None and gate_number == gate)
            or f"after stage {number}" in description
        )
        if not matches:
            continue
        line: list[str] = []
        for b in content.splitlines():
            clean = b.strip()
            if clean.startswith(("- [ ]", "- [x]", "- [X]")):
                line.append(clean)
            elif line and clean and b[:1].isspace():
                # A bullet continued on the next line.
                line[-1] += " " + clean
        return line or None
    return None


def default_checklist(number: int) -> list[str]:
    return BUILTIN_CHECKLIST.get(
        number,
        [
            f"- [ ] Check the output of stage {number} before continuing.",
            "- [ ] There are no errors in this stage's log.",
        ],
    )


def write_checkpoint(production: Path, number: int, name: str,
                     start_stage: str, finished: str, wait: float,
                     decision: str, note: str = "") -> Path:
    """Write 06-output/.checkpoint-N.json (atomically)."""
    data = {
        "stage": number,
        "name": name,
        "started_at": start_stage,
        "finished_at": finished,
        "wait_seconds": round(wait, 1),
        "decision": decision,
        "note": note,
    }
    path = production / "06-output" / f".checkpoint-{number}.json"
    write_json_atomic(path, data)
    return path


def wait_at_checkpoint(number: int, name: str, production: Path,
                      recording: "Recording", stage_start: str,
                      input_fn=input, cetak=print) -> None:
    """Print the gate checklist, wait for the human decision, write checkpoint."""
    gate = gate_for_stage(number)
    origin = "CHECKPOINTS.md" if (production / "CHECKPOINTS.md").exists() \
        else "built-in checklist"

    cetak("")
    cetak("─" * 64)
    gate_label = f"Gate {gate}" if gate is not None else f"stage {number}"
    cetak(f"  CHECKPOINT — {gate_label} after stage {number}: {name}")
    cetak(f"  Checklist: {origin}")
    cetak("─" * 64)

    checklist = read_gate_checklist(production, number) or default_checklist(number)
    for line in checklist:
        cetak(f"  {line}")
    cetak("")
    cetak("  AI cannot hear or watch. The decision belongs to the human.")

    start_wait = time.monotonic()
    while True:
        try:
            answer = input_fn(
                "  Continue? [Enter/y = continue, n/q = cancel] "
            )
        except EOFError:
            answer = "q"
            cetak("  ⚠️  stdin closed; treated as cancel.")
        answer = answer.strip().casefold()
        if answer in ("", "y", "ya", "yes"):
            decision = "continue"
            break
        if answer in ("n", "no", "tidak", "q", "quit", "batal"):
            decision = "cancel"
            break
        cetak("  ⚠️  Unknown answer. Type Enter/y, or n/q to cancel.")

    wait = time.monotonic() - start_wait
    path = write_checkpoint(
        production, number, name, stage_start, now_iso(), wait, decision,
    )
    recording.add_checkpoint(number, wait, decision)

    cetak("")
    if decision == "continue":
        cetak(f"  ✅ Continue (waited {wait:.1f} seconds).")
        cetak(f"  → Checkpoint: {path.name}")
        return

    cetak(f"  ❌ Cancelled at the checkpoint after stage {number}.")
    cetak("     Completed stages are still recorded in 06-output/timing.json.")
    raise SystemExit(130)


def use_venv() -> None:
    """Restart with .venv when the Python dependencies are not available."""
    if not VENV_PY.exists():
        return
    if Path(sys.prefix).resolve() == VENV_DIR.resolve():
        return
    try:
        import edge_tts  # noqa: F401
        import faster_whisper  # noqa: F401
        return
    except ImportError:
        pass

    print(f"→ Switching to the Python venv: {VENV_PY}", flush=True)
    os.execv(str(VENV_PY), [str(VENV_PY), str(ROOT / "run.py"), *sys.argv[1:]])


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)[:80].strip("-")
    if not slug:
        sys.exit(f"ERROR: the production name produced no slug: {name!r}")
    return slug


def list_productions() -> list[Path]:
    """Production folders that look like a production (input + overlay).

    The output folders of old runs are ignored and can survive a checkout; a
    folder without `01-research/` and `05-overlay/` is not a production and
    must not appear in `--list` on the public pipeline-only branch.
    """
    if not PRODUCTIONS.is_dir():
        return []
    return sorted(
        p for p in PRODUCTIONS.iterdir()
        if p.is_dir()
        and not p.name.startswith(".")
        and (p / "01-research").is_dir()
        and (p / "05-overlay").is_dir()
    )


def summarize_output(production: Path) -> tuple[str, str, str]:
    """--list status: (status, version label, output list).

    The last version is read from `history.md` (P2-1), not from file names, so
    old output that has no version is not mistaken for version 1.
    """
    out = production / "06-output"
    slug = production.name
    version = last_version(production)

    final = (out / "film-final.mp4").is_file()
    status = "✅ final" if final else "...  draft"

    output_list = []
    if final:
        output_list.append("final")
    if version:
        if (out / f"{slug}-v{version}.mp4").is_file():
            output_list.append(f"v{version}")
        if (out / f"{slug}-v{version}-phone.mp4").is_file():
            output_list.append("phone")
        if (out / f"{slug}-v{version}-nomusic.mp4").is_file():
            output_list.append("nomusic")
    if (out / "cover.jpg").is_file():
        output_list.append("cover")
    if (out / "caption.txt").is_file():
        output_list.append("caption")
    if not output_list:
        output_list.append("no output yet")

    label = f"v{version}" if version else "-"
    return status, label, ", ".join(output_list)


def create_production(name: str) -> Path:
    slug = slugify(name)
    target_2 = PRODUCTIONS / slug

    if target_2.exists():
        sys.exit(f"ERROR: {target_2} already exists. Choose another name.")
    if not TEMPLATE.is_dir():
        sys.exit(f"ERROR: template not found at {TEMPLATE}")

    PRODUCTIONS.mkdir(exist_ok=True)
    # The template README explains the template folder, not a new production.
    # Bytecode caches are build residue (created when a template script was
    # imported during a test), never part of a production.
    shutil.copytree(
        TEMPLATE, target_2,
        ignore=shutil.ignore_patterns("README.md", "__pycache__", "*.pyc"),
    )

    # narration.txt.example → narration.txt, facts.md.example → facts.md, etc.
    # music.json.example intentionally STAYS an example: renaming it would give
    # every new production "music" with assets that do not exist.
    for file in sorted(target_2.rglob("*.example")):
        if file.name == "music.json.example":
            continue
        file.rename(file.with_name(file.name[:-len(".example")]))

    # NAME in the template is still "production-title". Replace only that line so
    # the film label matches the slug; other job.env values must not change.
    job_env = target_2 / "job.env"
    if job_env.exists():
        line = job_env.read_text(encoding="utf-8").splitlines(keepends=True)
        for i, b in enumerate(line):
            if b.strip() == "NAME=production-title":
                end = b[len(b.rstrip("\r\n")):]
                line[i] = f"NAME={slug}{end}"
                break
        job_env.write_text("".join(line), encoding="utf-8")

    print(f"✅ Production created: {target_2.relative_to(ROOT)}")
    print("")
    print("Fill in the source files first:")
    print(f"  {target_2.relative_to(ROOT)}/01-research/narration.txt")
    print(f"  {target_2.relative_to(ROOT)}/01-research/facts.md")
    print(f"  {target_2.relative_to(ROOT)}/01-research/caption.txt")
    print(f"  {target_2.relative_to(ROOT)}/01-research/models.json")
    print("")
    print("Add an open-source 3D model (optional, but preferred):")
    print(f"  python scripts/model_kit.py -p {target_2.relative_to(ROOT)} "
          "add-polyhaven <slug> --id <id>")
    print("")
    print("Audio: no music, default SFX enabled (label tick + punchline "
          "thump).")
    print("Change cues in 05-overlay/music.json; SFX_DEFAULT=0 prevents "
          "automatic creation.")
    print("")
    print("Then run:")
    print(f"  python run.py --production {slug}")
    return target_2


def resolve_production(target: str) -> Path:
    candidates = [Path(target).expanduser(), PRODUCTIONS / target]

    for p in candidates:
        if not p.is_dir():
            continue
        p = p.resolve()
        if not (p / "01-research").is_dir() or not (p / "05-overlay").is_dir():
            sys.exit(
                f"ERROR: {p} is not a production folder "
                "(it must have 01-research/ and 05-overlay/)."
            )
        return p

    available = list_productions()
    listing = "\n".join(f"  - {p.name}" for p in available) or "  (none yet)"
    sys.exit(f"ERROR: production {target!r} not found.\n{listing}")


def select_production(args: argparse.Namespace) -> Path:
    target = args.production or args.slug
    if target:
        return resolve_production(target)

    # If run from inside a production folder, use that one.
    cwd = Path.cwd().resolve()
    for p in [cwd, *cwd.parents]:
        if p.parent == PRODUCTIONS.resolve() and (p / "01-research").is_dir():
            return p

    available = list_productions()
    if len(available) == 1:
        return available[0]
    if not available:
        sys.exit(
            "ERROR: no production yet.\n"
            'Create one first: python run.py --new "<video title>"'
        )

    listing = "\n".join(f"  - {p.name}" for p in available)
    sys.exit(
        "ERROR: more than one production exists. Pick one:\n"
        f"{listing}\n\n"
        "Example: python run.py --production <slug>"
    )


def ensure_overlay_assets(production: Path) -> None:
    """Copy the required overlay assets from the template when missing."""
    overlay = production / "05-overlay"
    overlay.mkdir(parents=True, exist_ok=True)

    for rel in ("hyperframes.json", "assets/vendor/gsap.min.js"):
        source = TEMPLATE / "05-overlay" / rel
        target_2 = overlay / rel
        if not target_2.exists() and source.exists():
            target_2.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target_2)
            print(f"→ Overlay asset copied from the template: {rel}")

    (overlay / "assets" / "sfx").mkdir(parents=True, exist_ok=True)
    (overlay / "assets" / "music").mkdir(parents=True, exist_ok=True)


def prepare_default_sfx(production: Path, cfg: dict) -> None:
    """Write the default music.json (label tick + punchline thump) once.

    Called after stage 2 (words.json ready) and before the overlay build so the
    HyperFrames preview includes the SFX too. If music.json already exists, the
    human's cues are never overwritten. A failure here does not stop the
    render: SFX is an extra layer, not a prerequisite.
    """
    if str(cfg.get("SFX_DEFAULT", "1")) != "1":
        return
    music = production / "05-overlay" / "music.json"
    if music.exists():
        return
    try:
        cue = sfx_default.build_cues(production)
        if cue:
            sfx_default.write(production, cue)
    except (OSError, ValueError, KeyError, SystemExit) as e:
        print(f"⚠️  Could not create default SFX: {e}. Continuing without SFX.")


class Recording:
    """Machine + human timing for one run, written to timing.json."""

    def __init__(self, production: Path, slug: str):
        self.production = production
        self.slug = slug
        self.started_at = now_iso()
        self.finished_at: str | None = None
        self.path = production / "06-output" / "timing.json"
        self.path.parent.mkdir(parents=True, exist_ok=True)

        # `timing.json` is an accumulating record: `--only N` and re-renders
        # must not erase other stages. A stage with the same number is replaced
        # (latest run result), not duplicated.
        old_stage: dict[int, dict] = {}
        old_checkpoint: dict[int, dict] = {}
        try:
            old = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            old = {}
        for item in old.get("stages", []):
            if isinstance(item, dict) and isinstance(item.get("stage"), int):
                old_stage[item["stage"]] = item
        for item in old.get("checkpoints", []):
            if isinstance(item, dict) and isinstance(item.get("stage"), int):
                old_checkpoint[item["stage"]] = item
        self.stages: list[dict] = [old_stage[k] for k in sorted(old_stage)]
        self.checkpoints: list[dict] = [
            old_checkpoint[k] for k in sorted(old_checkpoint)
        ]

    def add_stage(self, number: int, name: str, command: list[str],
                     start: str, finished: str, seconds: float,
                     status: str = "finished") -> dict:
        note = {
            "stage": number,
            "name": name,
            "seconds": round(seconds, 2),
            "command": shlex.join(command),
            "started_at": start,
            "finished_at": finished,
            "status": status,
        }
        self.stages = [s for s in self.stages if s.get("stage") != number]
        self.stages.append(note)
        self.stages.sort(key=lambda s: s.get("stage", 0))
        self.write()
        return note

    def add_checkpoint(self, number: int, wait: float,
                          decision: str) -> None:
        self.checkpoints = [
            c for c in self.checkpoints if c.get("stage") != number
        ]
        self.checkpoints.append({
            "stage": number,
            "wait_seconds": round(wait, 1),
            "decision": decision,
        })
        self.checkpoints.sort(key=lambda c: c.get("stage", 0))
        self.write()

    def finished(self) -> None:
        if self.finished_at is None:
            self.finished_at = now_iso()

    def data(self) -> dict:
        return {
            "production": self.slug,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "stages": self.stages,
            "checkpoints": self.checkpoints,
            "total_machine_seconds": round(
                sum(float(s["seconds"]) for s in self.stages), 2
            ),
            "total_human_seconds": round(
                sum(float(c["wait_seconds"]) for c in self.checkpoints), 1
            ),
        }

    def write(self) -> None:
        write_json_atomic(self.path, self.data())


def run(number: int, name: str, cmd: list[str], cwd: Path,
             env: dict[str, str], recording: Recording) -> dict:
    print("")
    print("=" * 64)
    print(f"  STAGE {number}: {name}")
    print("=" * 64)

    start_iso = now_iso()
    start = time.monotonic()
    result = subprocess.run(cmd, cwd=cwd, env=env)
    duration = time.monotonic() - start
    finished_iso = now_iso()

    status = "finished" if result.returncode == 0 else "failed"
    note = recording.add_stage(
        number, name, cmd, start_iso, finished_iso, duration, status=status,
    )

    if result.returncode != 0:
        print("")
        print(f"❌ FAILED at stage: {name}")
        print(f"   Command: {' '.join(cmd)}")
        sys.exit(result.returncode)

    print(f"✅ {name} — {duration:.1f} seconds")
    return note


def check_production_brand(production: Path) -> None:
    """Stop the production when a forbidden brand word appears in the content."""
    finding = check_brand(production)
    if not finding:
        print("→ Brand guard: clean")
        return
    print("❌ Forbidden brand word found:")
    for item in finding:
        print(f"   {item['path']}:{item['line']}: {item['text']}")
    sys.exit(
        "ERROR: replace the forbidden word with a neutral one "
        "(e.g. dibongkar, dibuka, dijelaskan)."
    )


def prepare_production_models(production: Path) -> None:
    """Download open-source 3D models before the Blender authoring runs."""
    try:
        prepare_model_3d(production)
    except ModelError as err:
        sys.exit(f"ERROR: model 3D: {err}")


def node_module(name: str) -> Path | None:
    """Locate a node dependency installed at the repo root, or None.

    Checks the package manifest rather than the directory: an empty folder
    left by a failed install is not a usable dependency.
    """
    path = ROOT / "node_modules" / name
    if (path / "package.json").is_file():
        return path
    return None


def node_dependency_problems() -> list[str]:
    """One problem line per missing node dependency (npm install hint)."""
    missing = [name for name in ("three", "puppeteer-core")
               if node_module(name) is None]
    if not missing:
        return []
    return [
        "  - node_modules/" + ", node_modules/".join(missing)
        + " is missing (run `npm install` at the repo root; the plate "
        "renderer imports three and drives Chrome through puppeteer-core)"
    ]


def chrome_binary() -> str | None:
    """Chrome/Chromium executable for the WebGL plate renderer.

    `CHROME` from `.env`/the environment may be a command name or a path. When
    it is not set, keep auto-detecting the usual binaries.
    """
    configured = os.environ.get("CHROME", "").strip()
    if configured:
        found = shutil.which(configured)
        if found:
            return found
        path = Path(configured).expanduser()
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
        return None
    return shutil.which("google-chrome") or shutil.which("chromium")


def check_prerequisites(production: Path, order: list[int],
                  skip_tts: bool,
                  author_rel: str = "02-blender/author.py",
                  overlay_rel: str = "05-overlay/build.py") -> None:
    """Ensure the input files & tools required by the selected stages exist."""
    narration = production / "01-research" / "narration.txt"
    narration_raw = production / "04-audio" / "narration.wav"
    narration_clean = production / "04-audio" / "narration-clean.wav"
    words_json = production / "04-audio" / "words.json"
    three = production / "02-three"
    plate_mp4 = production / "05-overlay" / "assets" / "plate.mp4"
    index_html = production / "05-overlay" / "index.html"
    film_silent = production / "06-output" / "film-silent.mp4"
    film_final = production / "06-output" / "film-final.mp4"

    problem = []
    warning = []

    def needs(number: int) -> bool:
        return number in order

    if needs(2):
        if skip_tts:
            if not narration_clean.exists() and not narration_raw.exists():
                problem.append(
                    "  - --skip-tts needs 04-audio/narration-clean.wav "
                    "(or narration.wav)"
                )
        else:
            if not narration.exists():
                problem.append(f"  - {narration} (narration 150-158 words)")
            tts = tts_config(ROOT)
            engine = tts["TTS_ENGINE"]
            if engine not in VALID_TTS_ENGINES:
                problem.append(
                    f"  - TTS_ENGINE={engine!r} is not valid; set "
                    f"TTS_ENGINE to one of {', '.join(VALID_TTS_ENGINES)} "
                    "in .env"
                )
            elif engine == "openrouter" and not tts["OPENROUTER_API_KEY"]:
                problem.append(
                    "  - OPENROUTER_API_KEY is empty; set it in .env "
                    "(copy .env.example to .env), or set TTS_ENGINE=edge."
                )

    if needs(3):
        blender_issue = blender_version_problem()
        if blender_issue:
            problem.append(blender_issue)
        if not (production / author_rel).is_file():
            problem.append(
                f"  - {production / author_rel} "
                "(a per-production authoring file is required)"
            )
        if not shutil.which("node"):
            problem.append("  - node is not on PATH")
        problem.extend(node_dependency_problems())
        # Gate 2 renders real stills through Chrome after authoring, so a
        # missing Chrome must stop stage 3 here rather than silently downgrade
        # the gate to "could not be evaluated".
        if not chrome_binary():
            problem.append(
                "  - google-chrome (or chromium) is not on PATH; stage 3 ends "
                "with Gate 2 stills, which are rendered through Chrome"
            )
        if not words_json.exists() and not narration_clean.exists():
            warning.append(
                "  - No narration yet: the plate duration uses TARGET_DUR from "
                "job.env, not the narration duration.\n"
                "    Run stage 2 first so the duration follows the narration."
            )

    if needs(4):
        if not shutil.which("node"):
            problem.append("  - node is not on PATH")
        if not chrome_binary():
            problem.append(
                "  - google-chrome (or chromium) is not on PATH; the plate "
                "renderer is Chrome headless + WebGL2"
            )
        problem.extend(node_dependency_problems())
        for rel in ("index.html", "scene.js", "beats.json"):
            path = three / rel
            if not path.is_file():
                problem.append(
                    f"  - {path} (02-three needs the shared loader, the shot "
                    "registry, and beats.json)"
                )
        if not needs(3):
            for rel in ("assets/scene.glb", "parts.json", "timeline.json"):
                path = three / rel
                if not path.is_file():
                    problem.append(
                        f"  - {path} (run stage 3: blender -b --python "
                        f"02-blender/author.py, then three_timeline.py)"
                    )

    if needs(6):
        if not (production / overlay_rel).is_file():
            problem.append(
                f"  - {production / overlay_rel} (an overlay build is required)"
            )
        if not needs(2) and not words_json.exists():
            problem.append(f"  - {words_json} (run stage 2)")
        if not narration.exists():
            problem.append(f"  - {narration}")

    if needs(7):
        if not index_html.exists() and not needs(6):
            problem.append(f"  - {index_html} (run stage 6)")
        if not plate_mp4.exists() and not needs(5):
            problem.append(f"  - {plate_mp4} (run stages 4–5)")
        if not shutil.which("hyperframes") and not shutil.which("npx"):
            problem.append("  - hyperframes / npx is not on PATH")
        if not (production / "05-overlay" / "hyperframes.json").exists():
            problem.append("  - 05-overlay/hyperframes.json is missing")

    if needs(8) and not needs(7) \
            and not film_silent.exists() and not film_final.exists():
        problem.append(
            f"  - {film_silent} (run stage 7 / HyperFrames render)"
        )

    if shutil.which("ffmpeg") is None and any(needs(n) for n in (2, 5, 7, 8)):
        problem.append("  - ffmpeg is not on PATH")

    for message in warning:
        print(f"⚠️  {message}")

    if problem:
        print("❌ Prerequisites are incomplete:")
        print("\n".join(problem))
        print("")
        print("See TUTORIAL.md section 2 (Prerequisites & installation).")
        sys.exit(1)


def run_check_narration(production: Path, py: str) -> None:
    """Gate 0: lint the narration before TTS. Failure = stop the pipeline."""
    script = SCRIPTS / "check_narration.py"
    if not script.exists():
        print("⚠️  scripts/check_narration.py is missing; Gate 0 skipped.")
        return

    cmd = [py, str(script), "--production", str(production)]

    print("")
    print("=" * 64)
    print("  GATE 0: narration check (before TTS)")
    print("=" * 64)

    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print("")
        print("❌ Gate 0 failed: the narration did not pass lint.")
        print("   Fix the narration, or use --skip-check-narration.")
        sys.exit(result.returncode)


def check_production_storyboard(production: Path, py: str) -> None:
    """Gate 0: storyboard required, detailed, SIDs match, hook object returns.

    A missing `storyboard.md` = FAIL (not silently skipped): without a plan
    there is no basis for judging the visual loop at Gate 2/4.
    """
    script = SCRIPTS / "check_storyboard.py"
    storyboard = production / "01-research" / "storyboard.md"

    if not script.exists():
        print("⚠️  scripts/check_storyboard.py is missing; storyboard check "
              "skipped (repo tool missing).")
        return

    print("")
    print("=" * 64)
    print("  GATE 0: storyboard check (before TTS)")
    print("=" * 64)

    if not storyboard.exists():
        print("❌ 01-research/storyboard.md is missing: a storyboard is required.")
        print("   Copy template/01-research/storyboard.md.example, fill one row "
              "per beat,")
        print("   detailing objects, motion, illustration, the moving part,")
        print("   camera, and surrounding objects.")
        print("   Then run scripts/check_storyboard.py --strict.")
        sys.exit(1)

    result = subprocess.run(
        [py, str(script), "--production", str(production), "--strict"],
        cwd=ROOT,
    )
    if result.returncode != 0:
        print("❌ storyboard check failed: fix the storyboard, "
              "or use --skip-check-storyboard.")
        sys.exit(result.returncode)


def check_qa_frames(production: Path, py: str) -> None:
    """Frame QA before encoding: reject suspects and a mixed plate."""
    plate = production / "03-plate"
    if not plate.is_dir() or not any(plate.glob("f_*.png")):
        print("⚠️  03-plate is empty; frame QA skipped.")
        return

    script = SCRIPTS / "qa_frames.py"
    if not script.exists():
        print("⚠️  scripts/qa_frames.py is missing; frame QA skipped.")
        return

    print("")
    print("=" * 64)
    print("  FRAME QA: scan before encoding")
    print("=" * 64)

    result = subprocess.run(
        [py, str(script), "--production", str(production)], cwd=ROOT
    )
    if result.returncode != 0:
        print("❌ qa_frames failed to run.")
        sys.exit(result.returncode)

    script_seam = SCRIPTS / "check_loop.py"
    if script_seam.exists():
        print("")
        print("=" * 64)
        print("  SEAM CHECK: frame 1 vs guard N+1")
        print("=" * 64)
        result = subprocess.run(
            [py, str(script_seam), "--production", str(production)],
            cwd=ROOT,
        )
        if result.returncode != 0:
            print("❌ seam check failed: guard N+1 is not identical to frame 1 "
                  "or is missing. Fix the scene, do not encode.")
            sys.exit(result.returncode)
    else:
        print("⚠️  scripts/check_loop.py is missing; seam check skipped.")

    report = production / "06-output" / "qa" / "scan.json"
    try:
        data = json.loads(report.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("⚠️  scan.json is unreadable; frame QA skipped.")
        return

    suspect = int(data.get("suspect_count", 0))
    if "critical_count" in data:
        critical = int(data.get("critical_count", 0) or 0)
        advisory = int(data.get("advisory_count", 0) or 0)
    else:
        # An old scan.json has no severity: every suspect counts as critical.
        critical, advisory = suspect, 0

    if critical:
        print(f"❌ {critical} critical suspect frames (near-black). "
              f"See {report.relative_to(ROOT)}")
        critical_items = [item for item in data.get("suspects", [])
                          if item.get("severity", "critical") == "critical"]
        for item in critical_items[:10]:
            print(f"   - {item.get('frame')} "
                  f"({item.get('kind', 'delta')}, score {item.get('score')})")
        print("   Fix with scripts/02_render_plate.sh --range A-B "
              "(re-render just those frames), or use --skip-qa.")
        sys.exit(1)

    if advisory:
        print(f"⚠️  {advisory} frames differ from their neighbours (advisory, "
              f"not near-black): see {report.relative_to(ROOT)}")
        diff = [item for item in data.get("suspects", [])
                if item.get("severity") == "advisory"]
        for item in diff[:5]:
            print(f"   - {item.get('frame')} (score {item.get('score')})")
        if len(diff) > 5:
            print(f"   … {len(diff) - 5} more not shown")

    manifest = plate / "manifest.json"
    partial = False
    if manifest.exists():
        try:
            partial = bool(json.loads(
                manifest.read_text(encoding="utf-8")).get("partial", False)
            )
        except (OSError, ValueError):
            partial = False
    if partial:
        print("❌ manifest marks a partial render (partial=true): "
              "mixed old/new scene plate. Do a full re-render.")
        sys.exit(1)

    print(f"✅ QA frame: 0 critical, {advisory} advisory, partial={partial}")


def check_overlay_labels(production: Path, py: str) -> None:
    """Ensure labels have valid anchors before the overlay is built."""
    labels = production / "01-research" / "labels.json"
    script = SCRIPTS / "check_labels.py"

    if not script.exists():
        print("⚠️  scripts/check_labels.py is missing; label check skipped "
              "(repo tool missing).")
        return

    if not labels.exists():
        print("❌ labels.json is missing: 01-research/labels.json is required.\n"
              "   Create labels.json, then run "
              "scripts/check_labels.py --production <slug> --strict.\n"
              "   The overlay build has no fallback labels.")
        sys.exit(1)

    print("")
    print("=" * 64)
    print("  LABEL CHECK: anchors & timing before the overlay build")
    print("=" * 64)

    result = subprocess.run(
        [py, str(script), "--production", str(production), "--strict"],
        cwd=ROOT,
    )
    if result.returncode != 0:
        print("❌ label check failed: fix labels.json/anchors, "
              "or use --skip-check-labels.")
        sys.exit(result.returncode)


def run_three_contract(production: Path, py: str, *,
                       timeline_check: bool) -> None:
    """Run the hard 02-three contracts: parts.json ↔ GLB, then the timeline.

    These are not warnings. A missing/renamed part or a timeline that does not
    match `words.json`/`beats.json` renders the wrong film for 60–90 minutes,
    so the pipeline stops here. Used after stage 3 (writes timeline.json) and
    again before stage 4 alone (`--check`, so a stale file cannot render).
    """
    steps = [
        ("PART CONTRACT: parts.json ↔ GLB", [
            py, str(SCRIPTS / "check_parts.py"),
            "--production", str(production),
        ]),
        ("TIMELINE CONTRACT: words.json + beats.json → timeline.json", [
            py, str(SCRIPTS / "three_timeline.py"),
            "--production", str(production),
            *(["--check"] if timeline_check else []),
        ]),
    ]
    for title, cmd in steps:
        print("")
        print("=" * 64)
        print(f"  {title}")
        print("=" * 64)
        result = subprocess.run(cmd, cwd=ROOT)
        if result.returncode != 0:
            print("")
            print(f"❌ {title.split(':')[0]} failed (exit {result.returncode}).")
            print("   This is a hard contract failure, not a warning: fix the "
                  "authoring file / beats.json / words.json and rerun stage 3.")
            sys.exit(result.returncode)


def check_qa_three(production: Path, py: str, strict: bool) -> None:
    """Gate 2: renderer stills + part/timeline contracts after stage 3.

    `qa_three.py` renders real stills through Chrome + Three.js and checks
    near-black frames, still size, and the colour grid. Camera travel, camera
    jumps, flash peaks, and HUD children are no longer analysed by a tool:
    they are checked by a human opening the contact sheet.
    """
    script = SCRIPTS / "qa_three.py"
    if not script.exists():
        print("⚠️  scripts/qa_three.py is missing; Gate 2 skipped.")
        return

    cmd = [py, str(script), "--production", str(production)]
    if strict:
        cmd.append("--strict")

    print("")
    print("=" * 64)
    print("  GATE 2: WebGL stills + QA (before the expensive render)")
    print("=" * 64)

    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode == 2:
        # "Could not evaluate" is not a pass. Exiting 0 here let an author-only
        # run print DONE with a green Gate 2 that never rendered a still.
        print("❌ Gate 2 could not be evaluated (still.mjs/Chrome failed). "
              "Fix the environment and re-run; a human must see the stills "
              "before an expensive render.")
        sys.exit(2)
    if result.returncode != 0:
        print("❌ Gate 2 failed: critical still defect. "
              "Fix 02-three/, or use --skip-qa-scene.")
        sys.exit(result.returncode)


def plate_command(frame_range: str | None) -> list[str]:
    """Command for stage 4 (the WebGL plate render).

    `--range` and `--resume` are mutually exclusive in `02_render_plate.sh`:
    `--resume` means "continue a full plate", `--range` means "replace this
    window". Passing both made `run.py --only 4 --range A-B` exit 1 before
    Chrome started, so a range drops `--resume`.
    """
    cmd = ["bash", str(SCRIPTS / "02_render_plate.sh"), "--force"]
    if frame_range:
        cmd.extend(["--range", frame_range])
    else:
        cmd.insert(2, "--resume")
    return cmd


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "slug", nargs="?", metavar="SLUG",
        help="production slug (e.g. new-video)",
    )
    parser.add_argument(
        "-p", "--production", dest="production", metavar="SLUG",
        help="same as the positional SLUG argument",
    )
    parser.add_argument(
        "--new", metavar="TITLE",
        help="create a new production/<slug> from the template, then exit",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="list productions",
    )
    parser.add_argument("--from", dest="start", type=int, default=2,
                        choices=range(1, 9), metavar="N",
                        help="start from stage N (default: 2)")
    parser.add_argument("--only", type=int, default=None,
                        choices=range(2, 9), metavar="N",
                        help="run only stage N")
    parser.add_argument("--skip-tts", action="store_true",
                        help="skip TTS (narration already exists), still realign")
    parser.add_argument(
        "--skip-check-narration", action="store_true",
        help="skip Gate 0 (narration lint) before stage 2",
    )
    parser.add_argument(
        "--skip-check-storyboard", action="store_true",
        help="skip Gate 0 (storyboard check) before stage 2",
    )
    parser.add_argument(
        "--skip-qa", action="store_true",
        help="skip frame QA before encoding (stage 5)",
    )
    parser.add_argument(
        "--skip-check-labels", action="store_true",
        help="skip the labels.json check before the overlay build (stage 6)",
    )
    parser.add_argument(
        "--skip-qa-scene", "--skip-qa-three", action="store_true",
        dest="skip_qa_scene",
        help="skip the Gate 2 stills after stage 3; the part and timeline "
             "contracts always run",
    )
    parser.add_argument(
        "--strict-qa-scene", "--strict-qa-three", action="store_true",
        dest="strict_qa_scene",
        help="treat a qa_three advisory warning as a failure",
    )
    parser.add_argument(
        "--range", dest="frame_range", metavar="A-B", default=None,
        help="render only the frame range A-B (used with --only 4)",
    )
    parser.add_argument(
        "--pause", dest="pause", metavar="N,N,...", default=None,
        help="stop at the checkpoint after stage N "
             "(e.g. 2,3,6,8; all = every stage 2-8; none = no pause). "
             "Default: 2,3,6,8 when stdin is a TTY, none when it is not",
    )
    parser.add_argument(
        "-y", "--yes", action="store_true",
        help="skip all checkpoints (non-interactive mode)",
    )
    args = parser.parse_args()

    if args.list:
        ada = list_productions()
        if not ada:
            print("No production yet. Create one: python run.py --new \"<video title>\"")
        else:
            for p in ada:
                status, version, output = summarize_output(p)
                print(f"  {status}  {version:<4} {p.name}")
                print(f"           output: {output}")
        return

    if args.new:
        create_production(args.new)
        return

    use_venv()

    list_pause = resolve_pause_stages(
        args.pause, args.yes, sys.stdin.isatty()
    )

    production = select_production(args)
    slug = production.name

    # Read job.env before any stage runs. AUTHOR/OVERLAY must point to
    # per-production files; there is no fallback content.
    cfg = load_jobcfg(production)
    author_rel = cfg["AUTHOR"]
    overlay_rel = cfg["OVERLAY"]
    author_file = production / author_rel
    overlay_file = production / overlay_rel

    if args.only:
        order = [args.only]
    else:
        order = list(range(max(2, args.start), 9))

    if list_pause:
        not_running = sorted(list_pause - set(order))
        if not_running:
            print(
                "⚠️  --pause ignored for stages that are not running: "
                f"{', '.join(map(str, not_running))}"
            )

    if args.frame_range and args.only != 4:
        print("⚠️  --range is only used with --only 4; ignored.")
        args.frame_range = None

    recording = Recording(production, slug)

    try:
        ensure_overlay_assets(production)
        check_prerequisites(production, order, args.skip_tts,
                      author_rel=author_rel, overlay_rel=overlay_rel)
        if str(cfg.get("BRAND_GUARD", "1")) == "1":
            check_production_brand(production)

        py = str(VENV_PY) if VENV_PY.exists() else sys.executable

        if 2 in order:
            if not args.skip_check_narration:
                run_check_narration(production, py)
            if not args.skip_check_storyboard:
                check_production_storyboard(production, py)

        if 3 in order:
            prepare_production_models(production)

        tts_cmd = [py, str(SCRIPTS / "04_tts_align.py")]
        if args.skip_tts:
            tts_cmd.append("--skip-tts")

        hyperframes = shutil.which("hyperframes")
        # The HyperFrames render always has no audio; 06_finalize.sh adds the
        # narration. The "silent" name keeps anyone from mistaking it for final.
        render_cmd = (
            [hyperframes, "render", "-o", "../06-output/film-silent.mp4"]
            if hyperframes else
            ["npx", "hyperframes", "render", "-o", "../06-output/film-silent.mp4"]
        )

        build_cmd = [py, str(overlay_file)]

        stage = {
            2: ("Voice + alignment", tts_cmd),
            3: ("Author 3D & export GLB", [
                "blender", "-b", "--python", str(author_file),
            ]),
            4: ("Render plate (WebGL)", plate_command(args.frame_range)),
            5: ("Encode plate", [
                "bash", str(SCRIPTS / "03_encode_plate.sh"),
            ]),
            6: ("Build overlay", build_cmd),
            7: ("Render final", render_cmd),
            8: ("Finalization", [
                "bash", str(SCRIPTS / "06_finalize.sh"),
            ]),
        }


        (production / "02-blender").mkdir(exist_ok=True)
        # Stage 3 writes the GLB + parts.json here; the loader/shots live here.
        (production / "02-three").mkdir(exist_ok=True)

        env = os.environ.copy()
        env["MGP_PRODUCTION"] = str(production)
        # Pass the merged job.env numbers through to the stage scripts. Scripts
        # that read the environment (e.g. FPS in 03_encode_plate.sh) stay
        # consistent without a second source of numbers.
        for key in ORDER_JOBCFG:
            env[key] = str(cfg[key])

        print(f"→ Production: {slug}")
        origin_cfg = "job.env" if (production / "job.env").exists() else "default"
        origin_dur = "" if cfg["words"] else " (TARGET_DUR, words.json not ready)"
        print(f"→ Configuration: {origin_cfg} (FPS {cfg['FPS']}, "
              f"DUR {cfg['DUR']:.2f}s{origin_dur}, {cfg['FRAMES']} video frames "
              f"+ guard = {cfg['RENDER_FRAMES']} rendered)")
        if 3 in order:
            blender_path = find_blender()
            blender_ver = (blender_version_of(blender_path)
                           if blender_path else None)
            if blender_ver:
                print(f"→ Blender: {blender_version_text(blender_ver)} "
                      f"({blender_path})")
        print(f"→ Running stages: {', '.join(map(str, order))}")
        if list_pause:
            active = sorted(list_pause & set(order))
            if active:
                print(
                    "→ Checkpoints after stage: "
                    f"{', '.join(map(str, active))}"
                )
            else:
                print("→ No checkpoints in this order.")
        else:
            print("→ Checkpoints: off")

        for number in order:
            # The HyperFrames preview (stage 6) reads music.json at build time;
            # create default cues before the build when --only 6 skips stage 2.
            if number == 6:
                prepare_default_sfx(production, cfg)
            if number == 5 and not args.skip_qa:
                check_qa_frames(production, py)
            if number == 6 and not args.skip_check_labels:
                check_overlay_labels(production, py)
            name, cmd = stage[number]
            cwd = production / "05-overlay" if number == 7 else production
            if number == 4 and 3 not in order:
                # A stale or missing contract must never start a long render.
                run_three_contract(production, py, timeline_check=True)
            note = run(number, name, cmd, cwd=cwd, env=env,
                               recording=recording)
            if number == 2:
                prepare_default_sfx(production, cfg)
            if number == 3:
                # Hard contracts first (parts ↔ GLB, then timeline), then
                # Gate 2 stills. --skip-qa-scene only skips the stills.
                run_three_contract(production, py, timeline_check=False)
                if not args.skip_qa_scene:
                    check_qa_three(production, py, args.strict_qa_scene)
            if number in list_pause:
                wait_at_checkpoint(
                    number, name, production, recording,
                    stage_start=note["started_at"],
                )

        film_final = production / "06-output" / "film-final.mp4"
        film_silent = production / "06-output" / "film-silent.mp4"
        cover = production / "06-output" / "cover.jpg"

        print("")
        print("=" * 64)
        print("  DONE")
        print("=" * 64)
        if 8 in order and film_final.exists():
            print(f"  Film: {film_final.relative_to(ROOT)}  (with audio)")
        elif 7 in order and film_silent.exists():
            print(f"  Silent render: {film_silent.relative_to(ROOT)}")
            print("  No audio yet — run stage 8 to mux the narration.")
        elif 8 in order or 7 in order:
            print("  No final film yet.")
        else:
            # An author-only run (--only 3) must not announce a film that this
            # run did not make, even if an older one is still on disk.
            print(f"  Authored: {(production / '02-three').relative_to(ROOT)}")
        if cover.exists() and 8 in order:
            print(f"  Cover: {cover.relative_to(ROOT)}")
        print("")
        # Only an actual final film is "ready to review"; an author-only run
        # (--only 3) must not tell the human to watch a film that was not made.
        if 8 in order and film_final.exists():
            print("  Before posting: watch twice, check the numbers, save the "
                  "judge v4 score, then a human decides Gate 4.")
            print("  AI cannot approve publishing.")
    finally:
        recording.finished()
        recording.write()
        try:
            label_time = recording.path.relative_to(ROOT)
        except ValueError:
            label_time = recording.path
        print("")
        print(f"→ Machine/human time: {label_time}")


if __name__ == "__main__":
    main()
