# Phase 3 — independent verification

Scope: Phase 3 of `threejs-plate-renderer-migration.md` — the wiring that makes
`run.py`, `jobcfg.py`, Gate 2 and the stage-4 command drive the Chrome/Three.js
renderer. Everything below was run on this machine during this pass; nothing is
copied from the commit messages or from an earlier report.

**Verdict: PASS WITH NOTES.**

Acceptance 1 is proven end to end: `--only 3` exits 0, prints the PART
CONTRACT, TIMELINE CONTRACT and GATE 2 blocks, writes the GLB + parts + timeline
+ contact sheet, Gate 2 reports 0 critical, and the GLB is byte-identical across
runs. Acceptance 2 is **partly exercised, honestly labelled**: I did not run
`run.py --only 4` against a fixture production, so I do not claim the fixture's
66+1 split was produced by `run.py`. I did render 67 frames through the real
`render.mjs` into `/tmp` and counted 67 PNGs, and I verified the number plumbing
that would make the fixture render 67. Two real defects were found in the
wiring and are reported below, not fixed (D1, D2), plus three smaller
inconsistencies (D3–D5).

**Caveat about the repo state:** a *concurrent* session was committing to this
repo during the pass. `HEAD` moved from `e8f4a27` (when I started) to `477dcb1`
(when I finished), and `production/…3js/report.md` was rewritten by that session
while I worked. I never edited any tracked file; see *Commands run* and
*Deviations found*. Every quoted command below was run against the files whose
sha256 is recorded in this document.

---

## jobcfg keys

`DEFAULTS` order, read from `scripts/jobcfg.py` and then confirmed by executing
`scripts/jobcfg.py --key` against the proof production:

| Key | Command run | Value |
|---|---|---|
| `AUTHOR` | `.venv/bin/python scripts/jobcfg.py --production production/kenapa-belakang-ac-jendela-panas-3js --key AUTHOR` | `02-blender/author.py` |
| `PLATE_WIDTH` | same, `--key PLATE_WIDTH` | `1080` |
| `PLATE_HEIGHT` | same, `--key PLATE_HEIGHT` | `1920` |
| `SUPERSAMPLE` | same, `--key SUPERSAMPLE` | `1` |
| `ANTIALIAS` | same, `--key ANTIALIAS` | `1` |
| `FRAMES` | same, `--key FRAMES` | `1812` |
| `RENDER_FRAMES` | same, `--key RENDER_FRAMES` | `1813` |
| `DUR` | same, `--key DUR` | `60.402` |

The same keys also resolve from `DEFAULTS` alone (checked against an empty
production with no `job.env`): `AUTHOR 02-blender/author.py`, `PLATE_WIDTH 1080`,
`PLATE_HEIGHT 1920`, `SUPERSAMPLE 1`, `ANTIALIAS 1`. So the default and the
proof `job.env` agree; a production that forgets the four plate keys still gets
1080×1920, SS=1, AA=1.

`FRAMES`/`RENDER_FRAMES` are derived, not stored: `DUR = OFFSET + words.dur +
TAIL`, `FRAMES = round(DUR*FPS)`, `RENDER_FRAMES = FRAMES + 1` — 60.4×30 = 1812,
guard = 1813. Consistent with the manifest on disk (`frames: 1813,
video_frames: 1812, guard_frame: 1813`).

### SCENE / SPP are gone

```
$ .venv/bin/python -c "import sys; sys.path.insert(0,'scripts'); import jobcfg; \
    print('SCENE' in jobcfg.JOB_KEYS, 'SPP' in jobcfg.JOB_KEYS)"
False False
```

`jobcfg.JOB_KEYS` is:
`['NAME','AUTHOR','OVERLAY','FPS','OFFSET','TAIL','TARGET_DUR','AUDIO_PREP',
'CAPTION_STYLE','CAPTION_MAX_WORDS','CAPTION_MAX_CHARS','CAPTION_BOTTOM',
'BRAND_GUARD','SFX_DEFAULT','PLATE_WIDTH','PLATE_HEIGHT','SUPERSAMPLE',
'ANTIALIAS']`. Neither `SCENE` nor `SPP` appears in `JOB_KEYS` **or**
`DEFAULTS` (both printed `False`). Grepping the working tree for a consumer of
`cfg["SCENE"]` / `cfg["SPP"]` finds none; the only remaining hits are the
retirement tests (`tests/test_jobcfg.py`, `tests/test_run_new.py`) that assert
their absence, and a stale comment reference in `scripts/05_build_overlay.py`
(D4 below).

---

## Acceptance 1 — `run.py <slug> --only 3 --yes`, run for real

Command (from the repo root, `.venv` Python):

```
$ .venv/bin/python run.py kenapa-belakang-ac-jendela-panas-3js --only 3 --yes
EXIT=0
```

The run printed the configuration line, the stage, then the two hard contracts
and Gate 2, then `DONE`. Tail of `--only 3` (full log kept in
`/tmp/opencode/p3-verify/only3.log`, 398 lines):

```
→ Production: kenapa-belakang-ac-jendela-panas-3js
→ Configuration: job.env (FPS 30, DUR 60.40s, 1812 video frames + guard = 1813 rendered)
→ Running stages: 3
→ Checkpoints: off

================================================================
  STAGE 3: Author 3D & export GLB
================================================================
✅ Author 3D & export GLB — 1.3 seconds

================================================================
  PART CONTRACT: parts.json ↔ GLB
================================================================

================================================================
  TIMELINE CONTRACT: words.json + beats.json → timeline.json
================================================================

================================================================
  GATE 2: WebGL stills + QA (before the expensive render)
================================================================

================================================================
  DONE
================================================================
  Film: production/kenapa-belakang-ac-jendela-panas-3js/06-output/film-final.mp4  (with audio)
  Cover: production/kenapa-belakang-ac-jendela-panas-3js/06-output/cover.jpg

→ Machine/human time: production/kenapa-belakang-ac-jendela-panas-3js/06-output/timing.json
```

The blocks above the `STAGE 3` banner (Blender import/export, the part
contract's per-object PASS lines, the timeline PASS lines, the still listing)
appear in the body of the log; the ordering in the file matches the plan:
`check_parts.py` → `three_timeline.py` → `qa_three.py`, all *after* the Blender
export. Key quotes from the log:

```
[OK] glb:     …/02-three/assets/scene.glb (530864 bytes)
[OK] parts:   …/02-three/parts.json (34 mesh objects, 34 required)
[OK] frames:  not needed — timing and rendering belong to Three.js (30fps, 60.40s)
...
summary: 216 pass, 0 warn, 0 fail
verdict: PASS
report: …/06-output/qa/parts.json

PASS s1   start   0.000  dur  10.580  sids S01, S02, S03
...
total 60.402s @ 30fps, 6 shot(s)
verdict: PASS
output: …/02-three/timeline.json

contact sheet: …/06-output/qa/preview/contact-sheet.jpg (17/17 stills)
report: …/06-output/qa/qa-three.json  (5.2 s)
PASS (tool checks only; composition/camera are human-checked).
→ Brand guard: clean
```

Note the port handling (robustness, not a defect): this machine already has an
unrelated service on 8787, and Gate 2 detected it and moved on:

```
⚠️  Port 8787 is answered by a server that is not this repo's plate loader; trying 8788
```

### The four expected outputs exist

Checked with `ls -l` immediately after the run:

| Path | Exists | Size |
|---|---|---|
| `02-three/assets/scene.glb` | yes | 530,864 B |
| `02-three/parts.json` | yes | 17,804 B |
| `02-three/timeline.json` | yes | 2,608 B |
| `06-output/qa/preview/contact-sheet.jpg` | yes | 258,188 B |

Plus `06-output/qa/preview/still-*.png` = **17** files, matching the 17 frame
times the timeline selects.

### Gate 2: zero critical

From `06-output/qa/qa-three.json` (read as JSON, not eyeballed):

```
critical: 0 []
advisory: 5
stills: 17   contact_sheet: …/contact-sheet.jpg
still_size: [270, 480]   frames: {'video':1812,'render':1813, …}
```

The five advisories are all `colour_outlier` on frames 1, 122, 1641, 1812 and
1813 — the same five that the earlier approved Gate 2 record carries. They are
advisory only; `run.py` exits 0 because `--strict-qa-scene` was not passed. Gate
2's own line is explicit that these are **tool checks only** and a human checks
composition/camera. I did not look at the images (see *What I could not verify*).

### The GLB is deterministic

Hash recorded before the first run and after each subsequent run:

```
before: 2b4c63130d86cc8f9f36b512673a6d3dc3b13da3790890aa9b7b1c8dce22fb18  scene.glb
after : 2b4c63130d86cc8f9f36b512673a6d3dc3b13da3790890aa9b7b1c8dce22fb18  scene.glb   ← unchanged
```

A stronger check across five consecutive `--only 3` runs (hash-before file +
`sha256sum -c`):

```
scene.glb       2b4c6313…fb18   OK
parts.json      b02a7aae…baab   OK
timeline.json   ec42a985…6964   OK
```

So Blender authoring and `three_timeline.py` are byte-deterministic on this
machine. **The contact sheet is deterministic too**: two consecutive runs
produced `311ba79a657c85ee071a609a784bf930725927ceb48c600de857d5a52bcae178` both
times, and a pixel diff of the two JPEGs gave `max delta 0` over 2722×1120.

The *stills* are not quite byte-stable, and this is worth recording rather than
hiding: across two consecutive runs, **14 of 17 stills were byte-identical and 3
differed by 1–2 LSB on 1–5 pixels out of 129,600** (`still-29_133.png` 1 px,
`still-4_033.png` 1 px, `still-54_667.png` 5 px, max channel delta 2). This is
GPU raster noise in Chrome, not a wiring defect; it does not affect the GLB,
parts, timeline or contact sheet (which is built from a downscale and came out
byte-identical). I record it because "deterministic" should not be overstated.

### `--only 3` does not touch the plate

Frames in `03-plate` were 1813 before and after every `--only 3` run, and
`03-plate/manifest.json` kept its original mtime (2026-12-04 04:11:25). Stage 3
is authoring + stills, as intended; no render was done into the proof
production.

---

## Acceptance 2 (67 frames) — **partly exercised; the `run.py --only 4` path was not exercised**

I did **not** run `run.py <fixture> --only 4`. Reasons, stated plainly:

- `tests/fixtures/selftest/` is *not* a production: it has `01-research/` and
  `05-overlay/` but no `02-blender/author.py` and no `02-three/`. `run.py`'s
  `resolve_production()` requires `01-research/` + `05-overlay/` (it would
  *accept* the fixture folder), but stage 4 with `3 not in order` first reruns
  `run_three_contract`, then `02_render_plate.sh` exits 1 on the missing
  `02-three/*`. So `--only 4` against `tests/fixtures/selftest` cannot render.
- The nearest real fixture is what `tests/selftest.sh` builds in a temp dir
  (copy `template/` → move `*.example` → drop the fixture files in). That script
  also runs encode, overlay, HyperFrames and finalize, which the brief forbids
  in this pass, and a half-built copy would have to be left in
  `.selftest.*/` — a repo mutation I was told not to make.

What I verified instead, in increasing strength:

1. **The fixture's numbers, by running jobcfg on it (read-only):**

```
$ .venv/bin/python scripts/jobcfg.py --production tests/fixtures/selftest --key FRAMES
66
$ … --key RENDER_FRAMES
67
$ … --key PLATE_WIDTH
270
$ … --key PLATE_HEIGHT
480
```

   `tests/fixtures/selftest/job.env` confirms the inputs: `TARGET_DUR=2`,
   `PLATE_WIDTH=270`, `PLATE_HEIGHT=480`, `TAIL=0.2`; `words.json` has
   `dur=2.0`, so `DUR=2.2` and `FRAMES=66`, guard 67.

2. **The stage-4 command, by reading the code and printing the built list.**
   `plate_command(None)` returns exactly:

```
['bash', '/home/malik/Projects/motion-graphics-pipeline/scripts/02_render_plate.sh', '--resume', '--force']
```

   and the shell's single `render_three()` builder is:

```
node "$SCRIPT_DIR/three/render.mjs" \
  --scene "$SCENE_DIR" --out "$OUT_DIR" \
  --first 1 --last "$RENDER_FRAMES" --fps "$FPS" \
  --width "$PLATE_WIDTH" --height "$PLATE_HEIGHT" \
  --supersample "$SUPERSAMPLE" --antialias "$ANTIALIAS" \
  --port "$PORT" "$@"
```

   so for the fixture it would run `--first 1 --last 67 --width 270 --height
   480`. I confirmed the shell/JS agree by pointing the real shell at a throwaway
   fixture in `/tmp` (no `MGP_PRODUCTION` change to the repo) and running
   `--dry-run`, which prints the plan without launching Chrome:

```
→ Plate: 67 frames, 270×480 @ 30fps
   renderer: Chrome headless + Three.js WebGL2 (supersample 1, antialias 1)
   guard: f_0067 (not encoded); frames in 03-plate: 0
   range       1–67 (66 video + 1 guard)
```

   (The first attempt on an *empty* `04-audio` gave `61 frames / 60 video`, i.e.
   it fell back to `TARGET_DUR=2`, which is the documented behaviour when
   `words.json` is missing. Copying the fixture's `words.json` in produced the
   correct `67 (66 video + 1 guard)`.)

3. **The renderer itself, for real, into `/tmp` — 67 PNGs were produced and
   counted.** Because the brief allows *render output* under
   `/tmp/opencode/p3-verify/` (only the *scene* was read from the proof
   production, and nothing was written into `production/<slug>/03-plate`), I ran
   the same command the shell would build, with `--last 67`:

```
$ node scripts/three/render.mjs --scene production/…-3js/02-three \
    --out /tmp/opencode/p3-verify/plate67 --first 1 --last 67 --fps 30 \
    --width 270 --height 480 --supersample 1 --antialias 1 --port 8790
→ full: 67 frame(s) at 270×480 (ss=1, aa=1), 30 fps
   ANGLE (NVIDIA Corporation, NVIDIA GeForce GTX 1050 Ti …, OpenGL ES 3.2)
   f_0001  1/67  12.99 fps  eta 5s
   f_0067  67/67  13.29 fps  eta 0s
done 67 frames in 5.0s
EXIT=0
$ find /tmp/opencode/p3-verify/plate67 -maxdepth 1 -name 'f_*.png' | wc -l
67
```

   Every PNG is 270×480 (checked with PIL). **I counted 67 files myself** — this
   is not inferred from a log line.

**But:** that 67 is a `--last 67` override on the *60 s* proof scene, not the
2-second fixture, so it is **not** the fixture's 66+1 split. The manifest proves
the difference, and this is the honest boundary of what I exercised:

```
"frames": 67, "video_frames": 67, "guard_frame": null, "last": 67
```

`render.mjs` only labels a guard frame when `LAST === round(timeline.total*fps)+1`.
The proof timeline is 60.402 s → `VIDEO_LAST = 1812`, so a `--last 67` render is
treated as a *partial full render with no guard* (`video_frames = 67`,
`guard_frame = null`), and `f_0067.png` is t = 66/30 = 2.2 s, not t = 0. That
also means a `check_loop.py` on these 67 frames would (correctly) fail, and I did
not run it. For the *real* fixture, `total = 2.2` → `VIDEO_LAST = 66`, `LAST = 67`
→ `guard_frame = 67`, `video_frames = 66`.

**Bottom line for Acceptance 2:** the number plumbing is right (66 video / 67
rendered, `--first 1 --last 67`, 270×480) and the renderer demonstrably writes
67 correctly sized PNGs at ~13 fps, but **`run.py --only 4` on a real fixture
production was not exercised**, and no claim is made that a fixture's
`f_0067.png` existed as a guard frame. The code path and the frame arithmetic
are verified; the integrated fixture render is not.

---

## Prerequisites, labels, flags

### `check_prerequisites`

Read from `run.py`. For stage 3 it requires a per-production `AUTHOR` file,
`blender`, `node`, and the two node modules; for stage 4 it requires `node`,
Chrome/Chromium, the two modules, `02-three/{index.html,scene.js,beats.json}`,
and (when stage 3 is not also running) `assets/scene.glb`, `parts.json`,
`timeline.json`.

The node-dependency message is built in `node_dependency_problems()`. I proved
the **exact** text without touching the repo by swapping the module lookup in a
throwaway interpreter (no file edited):

```
$ .venv/bin/python -c "…monkeypatch node_module to return None…"
  - node_modules/three, node_modules/puppeteer-core is missing (run `npm install`
    at the repo root; the plate renderer imports three and drives Chrome through
    puppeteer-core)
```

With the real modules present it returns `[]`. Both `node_modules/three/package.json`
and `node_modules/puppeteer-core/package.json` exist on this machine.

A negative check on a genuinely empty folder (a `/tmp` dir with only
`01-research/` and `05-overlay/`) produced, for `order=[3]`:

```
❌ Prerequisites are incomplete:
  - /tmp/opencode/p3-verify/emptyp/02-blender/author.py (a per-production authoring file is required)

See TUTORIAL.md section 2 (Prerequisites & installation).
```
exit 1. For `order=[4]` it listed the three `02-three/*` sources plus
`assets/scene.glb`, `parts.json`, `timeline.json`, each with the hint
`(run stage 3: blender -b --python 02-blender/author.py, then three_timeline.py)`,
exit 1. So the prerequisites are real, not decorative.

### Stage labels

From `run.py`'s stage dict, and reproduced in `timing.json` by the actual run:

| Stage | Label string | Command built |
|---|---|---|
| 3 | `"Author 3D & export GLB"` | `blender -b --python <production>/02-blender/author.py` |
| 4 | `"Render plate (WebGL)"` | `bash scripts/02_render_plate.sh …` (see `plate_command`) |

The command actually recorded for stage 3 was:

```
blender -b --python /home/malik/Projects/motion-graphics-pipeline/production/kenapa-belakang-ac-jendela-panas-3js/02-blender/author.py
```

and `timing.json` lists stage names
`['Author 3D & export GLB','Render plate (WebGL)','Encode plate','Build overlay','Render final','Finalization']`
(stages 4–8 are the earlier full run's records, untouched).

`run.py --help`'s summary list is phrased differently (`3  author 3D & GLB`,
`4  render plate  scripts/02_render_plate.sh (Chrome + Three.js)`) and it states
`Blender only authors geometry (one GLB + 02-three/parts.json); it never renders.`
The stage *labels* themselves match the plan exactly.

### `--skip-qa-scene` / `--skip-qa-three`

The argparse definition is one option with two names:

```
--skip-qa-scene, --skip-qa-three
                      skip Gate 2 (qa_three WebGL stills + part/timeline
                      contracts) after stage 3
```

`--skip-qa-three` is genuinely accepted (argparse rejects unknown options, and
the run below exited 0): the `--help` synopsis line lists `--skip-qa-scene` and
`[--strict-qa-scene]`, while the options block shows both aliases.

Call site: after stage 3, `run_three_contract(...)` always runs, then
`if not args.skip_qa_scene: check_qa_three(production, py, args.strict_qa_scene)`.
The mapping works; the only defect is the help **text** (D3).

I exercised it for real:

```
$ .venv/bin/python run.py …-3js --only 3 --yes --skip-qa-three
EXIT=0
  STAGE 3: Author 3D & export GLB
  PART CONTRACT: parts.json ↔ GLB
  TIMELINE CONTRACT: words.json + beats.json → timeline.json
  DONE
```

No `GATE 2` block — skip works — and the two hard contracts still ran, which is
what the code comment promises.

---

## Deviations found

**D1 — `--only 3` does not require Chrome, then exits 0 when Gate 2 cannot run
(medium).** The plan lists `google-chrome` among the `check_prerequisites`
requirements. In the code, Chrome is only required for stage 4; stage 3 runs
Gate 2, which drives Chrome through `still.mjs`. Proven by forcing a broken
Chrome (`CHROME=/bin/false`, no repo change):

```
$ CHROME=/bin/false .venv/bin/python run.py …-3js --only 3 --yes
ERROR: still.mjs failed (exit 1); Gate 2 cannot be evaluated
…
⚠️  Gate 2 could not be evaluated (still.mjs/Chrome failed). A human must check
   the stills; do not treat it as passed.
  STAGE 3: Author 3D & export GLB
  GATE 2: WebGL stills + QA (before the expensive render)
  DONE
EXIT=0
```

Three problems in that one state:
- the command reported success (`EXIT=0`) after Gate 2 could not be evaluated;
- `qa_three.py` deletes the old `still-*.png` **before** launching Chrome
  (`for old in out_dir.glob("still-*.png"): old.unlink()` runs ahead of
  `render_stills`), so the failed run left `06-output/qa/preview/` with **0
  stills** while keeping the old `contact-sheet.jpg`;
- `qa-three.json` was left from the previous run (mtime 04:45:56, unchanged),
  so a later reader could believe Gate 2 passed.
  I restored the directory by re-running `--only 3` normally afterwards (17
  stills, contact sheet rebuilt, exit 0), and I record it because the stale
  preview existed for a few minutes.

**D2 — the `DONE` block claims a film after an author-only run (low).**
`--only 3` printed:

```
  Film: production/…/06-output/film-final.mp4  (with audio)
  Cover: production/…/06-output/cover.jpg
```

because the branch only tests `film_final.exists()`, not whether stage 7/8 ran.
The source comment says the opposite is intended ("an author-only run
(`--only 3`) must not tell the human to watch a film that was not made") — the
"watch twice" line *is* guarded, the "Film:" line is not. Cosmetic, but it made
the `--only 3` output read like a finished film.

**D3 — the `--skip-qa-scene` help text overstates what it skips (low).**
The help says it skips "qa_three WebGL stills **+ part/timeline contracts**".
The code always runs `run_three_contract()`; only the stills are skipped. The
inline comment in `run.py` is correct ("`--skip-qa-scene` only skips the
stills"), so the help string is the odd one out. Behaviour is the safer
choice; text is wrong.

**D4 — a retired name lingers in a docstring (low).**
`scripts/05_build_overlay.py` line 6 still says "see `SCENE`/`OVERLAY` in
`job.env`", although `SCENE` is retired. Comment only, no code path.

**D5 — `qa_three` still size is independent of `PLATE_WIDTH/HEIGHT` (note, by
design).** Gate 2 renders 270×480 (`STILL_W`/`STILL_H`, default 270×480)
regardless of the 1080×1920 plate. That matches plan §4.4 ("270×480, dapat
dikonfigurasi") and is intentional; noted only so nobody reads
`still_size: [270,480]` as a plate-size regression.

**Side effect I caused (disclosed):** the proof production's
`06-output/timing.json` stage-3 record now reads **1.17 s** (my last run,
04:52:13) instead of the 1.2 s the committed `report.md` table cites. The file is
gitignored and stage records 4–8 from the earlier full run are preserved
(`add_stage` replaces by stage number only), but the discrepancy is real and is
mine.

---

## What I could not verify

- **Gate 2 visual quality.** I cannot see images. `qa_three.py` itself says
  `PASS (tool checks only; composition/camera are human-checked)`, and the 5
  `colour_outlier` advisories are for a human to judge on the contact sheet. No
  claim is made that the stills look right.
- **`run.py --only 4` against a real 2-second fixture production.** Not run; see
  Acceptance 2. So the integrated "66 video + guard 67 → encode 66" chain was
  not executed end to end. The renderer wrote 67 PNGs at 270×480 and the
  arithmetic/arg plumbing is verified, but the fixture's guard semantics were
  only derived from code, not observed.
- **A full 1813-frame plate render.** Forbidden in this pass; not run.
- **The plate render (stage 4) command end to end.** I read `plate_command()`
  and the shell, and exercised the shell's `--dry-run` and `render.mjs`
  directly, but did not let `run.py` launch stage 4.
- **Determinism across machines / driver versions.** Only this machine's
  GTX 1050 Ti + Chrome 158 was tested. The 1–2 LSB still drift shows the
  pipeline is not bit-reproducible at the raster level.

---

## Commands run

All from `/home/malik/Projects/motion-graphics-pipeline`. Heavy commands ran one
at a time; no plate render, no HyperFrames, no ffmpeg finalize.

```
git status --short ; git log --oneline -5
grep -n "Fase 3" -A 80 ~/.opencode/plan/threejs-plate-renderer-migration.md
.venv/bin/python scripts/jobcfg.py --production production/kenapa-belakang-ac-jendela-panas-3js --key {AUTHOR,PLATE_WIDTH,PLATE_HEIGHT,SUPERSAMPLE,ANTIALIAS,FRAMES,RENDER_FRAMES,DUR}
.venv/bin/python -c "import sys; sys.path.insert(0,'scripts'); import jobcfg; print('SCENE' in jobcfg.JOB_KEYS, 'SPP' in jobcfg.JOB_KEYS)"
.venv/bin/python scripts/jobcfg.py --production tests/fixtures/selftest --key {FRAMES,RENDER_FRAMES,PLATE_WIDTH,PLATE_HEIGHT}
.venv/bin/python scripts/jobcfg.py --production /tmp/opencode/p3-verify/fixture --key {FRAMES,RENDER_FRAMES}
sha256sum production/…-3js/02-three/assets/scene.glb        # before
.venv/bin/python run.py kenapa-belakang-ac-jendela-panas-3js --only 3 --yes      # EXIT=0 (x5)
sha256sum -c <before-hashes>                                 # GLB/parts/timeline OK
sha256sum production/…-3js/06-output/qa/preview/*.png        # stills before/after
.venv/bin/python run.py …-3js --only 3 --yes --skip-qa-three # EXIT=0, no GATE 2
CHROME=/bin/false .venv/bin/python run.py …-3js --only 3 --yes  # EXIT=0, Gate 2 skipped (D1)
.venv/bin/python run.py --help
.venv/bin/python -m unittest tests.test_jobcfg tests.test_run_new -q   # 32 tests OK
.venv/bin/python -c "… import run.py; print(run.plate_command(None), plate_command('5-6'))"
.venv/bin/python -c "… check_prerequisites(empty,[3]) / ([4]) …"        # exit 1, real messages
.venv/bin/python -c "… monkeypatch node_module → None …"                # npm install message
node scripts/three/server.mjs --port 8790 &                             # test server, then killed
node scripts/three/render.mjs --scene production/…-3js/02-three --out /tmp/opencode/p3-verify/plate67 --first 1 --last 67 --fps 30 --width 270 --height 480 --supersample 1 --antialias 1 --port 8790
find /tmp/opencode/p3-verify/plate67 -maxdepth 1 -name 'f_*.png' | wc -l   # 67
MGP_PRODUCTION=/tmp/opencode/p3-verify/fixture bash scripts/02_render_plate.sh --dry-run
```

Read-only inspections (no execution): `run.py` stage dict / `run_three_contract`
/ `check_qa_three` / `check_prerequisites` / `node_dependency_problems` /
`plate_command` / `run`; `scripts/jobcfg.py` `DEFAULTS`/`load`; 
`scripts/02_render_plate.sh` `render_three`, `manifest_matches`, resume/range
branches; `scripts/three/render.mjs` frame plan and guard labelling;
`scripts/qa_three.py` `ensure_server`, still-size handling; `tests/selftest.sh`
steps 1–4.

**Writes:** only this file (`docs/verification/phase-3.md`). Generated artifacts
under `production/…3js/02-three/` and `06-output/` were rewritten by the allowed
`--only 3` runs and are gitignored; `git status --short` showed no tracked file
changed by me (the only tracked diff during the pass was `report.md`, written by
the concurrent session). `/tmp/opencode/p3-verify/` holds the logs, the 67-frame
render and the hash snapshots.
