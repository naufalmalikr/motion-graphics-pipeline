# Phase 2 — independent verification

Scope: Phase 2 of `threejs-plate-renderer-migration.md` (authoring kit +
validator + timeline). Everything below was reproduced on this machine; no
result is copied from the existing tests or from a previous report.

**Verdict: PASS WITH NOTES.**

All three acceptance points hold. The three required negative cases were
proven against the **real** `scripts/check_parts.py` with the real Phase 4
production GLB, each producing a non-zero exit and a specific message
(core section below). Two genuine validator gaps were found and are reported,
not fixed: `check_parts.py` never derives `bbox` from GLB geometry, and an
emptied `required` list passes. Neither is required by the Phase 2 acceptance
line, so they are notes, not a FAIL.

## Unit tests

Run separately from the repo root, no Blender and no Chrome. `bpy` is `None` in
this interpreter, so the Blender-free path is genuinely exercised.

```
$ .venv/bin/python -m unittest tests.test_author_kit -v
...
Ran 20 tests in 0.008s
OK

$ .venv/bin/python -m unittest tests.test_check_parts -v
...
Ran 26 tests in 0.010s
OK

$ .venv/bin/python -m unittest tests.test_three_timeline -v
...
Ran 20 tests in 0.030s
OK
```

The following ran without Blender or Chrome:

- `Ran 20 tests in 0.008s / OK`
- `Ran 26 tests in 0.010s / OK`
- `Ran 20 tests in 0.030s / OK`

## The three negative cases, proven independently

Base fixture: the production proof GLB and its `parts.json`, copied to
`/tmp/opencode/p2-verify/`:

```
production/kenapa-belakang-ac-jendela-panas-3js/02-three/assets/scene.glb
production/kenapa-belakang-ac-jendela-panas-3js/02-three/parts.json
```

The GLB has 34 nodes and 34 meshes. Each case is a copied production folder
under `/tmp/opencode/p2-verify/case-*`, mutated, then checked with the real
tool:

```
.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/<case>
```

A pristine copy (`baseline`) was run first to prove the fixture itself passes:

```
=== parts contract: baseline ===
summary: 182 pass, 0 warn, 0 fail
verdict: PASS
EXIT=0
```

### (a) GLB is missing one `required` name — PASS (rejected)

Mutation: in the GLB's JSON chunk, the node named `Compressor` was renamed to
`Compressor_001`. `parts.json` still lists `Compressor` in `required` and in
`objects`. This is the realistic failure — a part renamed at export.

```
FAIL nodes_required       missing: Compressor
FAIL nodes_objects        missing: Compressor
FAIL nodes_orphans        unlisted mesh nodes: Compressor_001
FAIL objects_orphans      non-mesh or missing: Compressor
summary: 178 pass, 0 warn, 4 fail
verdict: FAIL
EXIT=1
```

Correct reason: the required name is absent from the GLB node list, and the
renamed mesh is flagged as an orphan. `check_parts.py` rejects it.

### (b) Pivot outside the bbox — PASS (rejected)

Mutation: only `parts.json`, `objects.Unit_Fan.pivot` changed from
`[0.21315, 1.33480, -0.06966]` to `[0.21315, 6.0, -0.06966]` (Y far above the
part's 1.07–1.59 m bbox). The GLB is untouched.

```
FAIL pivot:Unit_Fan       [0.21315079927444458, 6.0, -0.06966409087181091] outside [[-0.06994166970252991, 1.072046160697937, -0.09153915196657181], [0.4856679141521454, 1.5893809795379639, -0.04778903350234032]] (+0.001 m)
summary: 181 pass, 0 warn, 1 fail
verdict: FAIL
EXIT=1
```

Correct reason: the pivot is compared against the object bbox with the 1 mm
slack, and the message prints both the pivot and the bbox.

### (c) Morph target missing — PASS (rejected), with an important nuance

The production GLB ships **zero** morph targets, so this case needed two
variants to be meaningful. Both were run.

**(c1) `role: "morph"` but the GLB mesh has no morph targets.** Mutation:
`parts.json` sets `objects.Unit_Fan.role = "morph"`; GLB untouched (0 targets).

```
FAIL morph:Unit_Fan       mesh has 0 morph targets in the GLB
summary: 181 pass, 0 warn, 1 fail
verdict: FAIL
EXIT=1
```

**(c2) GLB gains a morph target named `Swing`, `parts.json` declares `Bend`.**
Mutation: added one `targets` entry to the `Unit_Fan` mesh with
`extras.targetNames = ["Swing"]`, and declared `morph_targets = ["Bend"]`.
This is the name-mismatch case the plan actually cares about.

```
FAIL morph:Unit_Fan       missing: Bend
summary: 182 pass, 0 warn, 1 fail
verdict: FAIL
EXIT=1
```

So "missing morph target" is genuinely covered: a morph role with no target
fails, and a declared target name that is absent from
`mesh.extras.targetNames` fails.

**Nuance (note, not a defect in the acceptance):** when the GLB has one morph
target but omits `mesh.extras.targetNames`, the name cannot be proven. The
validator says so and returns `WARN`, and `WARN` does **not** fail the
process. I built that exact fixture (`case-c4-warn`: 1 target, no
`targetNames`, `parts.json` claims `Bend`):

```
WARN morph:Unit_Fan       GLB has no extras.targetNames; count 1 listed vs 1 in GLB
summary: 182 pass, 1 warn, 0 fail
verdict: PASS
EXIT=0
```

This matches the documented behaviour ("only the count is compared and a WARN
is reported") and is honest about what it cannot prove. It is only a hole if a
future exporter drops `targetNames`; Blender's glTF exporter emits them, so the
Phase 4 production is unaffected. Worth knowing before a different exporter is
introduced.

## Timeline guards

`scripts/three_timeline.py` has real, independent guards for each rule the
brief asked about. Line references are to the committed file:

| Rule | Code | Mechanism |
|---|---|---|
| Every SID covered exactly once | L160–166 | `duplicated` = SIDs appearing >1×; `uncovered` = words.json SIDs absent from every beat. Both are errors. |
| SIDs in narration order | L171–180 | Flattened beats compared against `_sid_order(cue)`; first mismatch reported with position. |
| Contiguous beats | L182–200 | For each adjacent beat pair, `last` and `first` must be consecutive indices in narration order; otherwise the skipped SIDs are named. |
| Shot id `^s[0-9]+$` | L56, L134–137 | `SHOT_PATTERN.match`; bad id is an error naming the pattern. |
| Shot ids unique | L138–140 | `seen_shots`; duplicate is an error. |
| Durations sum to `DUR` within one frame | L104, L250–259 | `frame = 1/FPS`; `abs(sum(dur) - DUR) > frame` is an error printing both values and the difference. |

The order guard reads its order from the same `cues.Cues` object that supplies
the times (L66–79 comment), so order and timing cannot come from two different
reads.

I did not trust the tests here either. Against the real production
`words.json` (15 SIDs, `DUR` 60.402 s, 30 fps) and a valid copy of its
`beats.json`, the clean run is:

```
$ python scripts/three_timeline.py --production /tmp/opencode/p2-verify/tl --check
PASS s1   start   0.000  dur  10.580  sids S01, S02, S03
...
total 60.402s @ 30fps, 6 shot(s)
verdict: PASS
EXIT=0
```

I then wrote six distinct bad `beats.json` files and ran `--check` on each.
Every one exited 1:

| Mutation | Exit | Quoted failure |
|---|---|---|
| Drop shot `s3` (loses S07) | 1 | `FAIL SID S07 from words.json is not covered by any beat` + `FAIL beat s2 → s4 is not contiguous: S06 is followed by S07, not S08` |
| Duplicate S07 into `s4` | 1 | `FAIL SID S07 appears more than once in beats.json` |
| Swap S01/S02 inside `s1` | 1 | `FAIL SID order: expected S01 at position 1, beats.json has S02` |
| Move S07 after S10 | 1 | `FAIL SID order: expected S07 at position 7, beats.json has S08` + two contiguity errors |
| Shot id `shot1` | 1 | `FAIL beat 1: shot 'shot1' must match ^s[0-9]+$ (e.g. s1)` |
| Duplicate shot id `s1` | 1 | `FAIL beat 2: shot 's1' is duplicated` |

Duration-sum guard: shifting S01's start +2.0 s (leading silence) makes the
shots span 58.402 s against `DUR` 60.402 s:

```
FAIL shot durations sum to 58.402s but DUR is 60.402s (difference 2.000s > one frame 0.033333s); the shots must cover the film from 0.0 to DUR (check the first SID start, OFFSET/TAIL, and words.json)
EXIT=1
```

`--check` wrote no `timeline.json` (verified: the output folder still contains
only `beats.json`), and `--json` returns `{"ok": false, ...}` with exit 1.

**Minor note:** the order check is gated by
`if got != expected and not uncovered and not duplicated` (L173). When a
duplicate SID *and* an out-of-order SID are both present, only the duplicate is
reported; the reorder is suppressed. The run still exits 1, so bad input is
never accepted — but "all violations are collected" is not literally true for
that combination. Example: a swap plus a duplicate produced only
`FAIL SID S04 appears more than once…` and the contiguity message, not the
`SID order` line.

## Authoring-only check

`scripts/author_kit.py` was grepped for `camera`, `lamp`, `light`, `render`,
`setup_render`, `save_blend`, `frame_end`, `marker`.

- No `lamp`, `setup_render`, `save_blend`, `frame_end`, `marker`, no
  `anim_range`, no `frame_list`, no visibility schedule. All the retired render
  helpers named in `tests/test_author_kit.py` (`REMOVED`) are genuinely absent.
- Export explicitly disables them: `export_cameras=False`,
  `export_lights=False`, `export_animations=False` (L679–682), and imported
  model cameras/lights are deleted (L294–296).
- One camera/render helper **survives**: `Kit._preview()` (L817–869) plus the
  `--preview` flag (L138). It builds a throwaway ortho camera and calls
  `bpy.ops.render.opengl(write_still=True)` to write a 360 px
  `02-blender/preview.png` for model debug.

Assessment: this is a **note, not a failure**, exactly the case the brief
allows. It is opt-in (only runs under `--preview`), unused by `run.py` and by
the production `author.py` (which mentions `--preview` only in its usage
docstring), and it never touches the plate. But it means the module docstring's
"deliberately has no camera/…/render code" is not literally accurate —
`--preview` contains `bpy.data.cameras.new`, `scene.camera`, and
`bpy.ops.render.opengl`. If the intent is a hard ban, the docstring should
carve out the debug preview; the code does not need to change.

Template `template/02-blender/author.py.example`:

```
$ .venv/bin/python -c "import ast; ast.parse(open('template/02-blender/author.py.example').read()); print('AST OK')"
AST OK
```

It imports `from author_kit import run`, has no `scene_kit` reference, and
`template/02-blender/scene.py.example` is gone (`scripts/scene_kit.py` also no
longer exists). The only remaining `scene_kit` references in the tree are in
`docs/archive/plan-beban-render.md`, older `graphify-out/` snapshots, and the
`test_docs_consistency.py` deleted-tools list — all historical, none active.

## Deviations found

1. **`check_parts.py` trusts `parts.json` bbox; it never computes bbox from the
   GLB.** The module docstring and check 5 promise "pivot and every anchors
   value are finite and inside the bbox", but `bbox`, `pivot`, and `anchors` are
   all read from `parts.json` verbatim (no accessor/POSITION read anywhere in
   the file). I proved the consequence: I set `Unit_Fan`'s bbox to
   `[[90,90,90],[100,100,100]]` and its pivot to `[99,99,99]` while leaving the
   real GLB untouched (the real mesh is ~1.1–1.6 m). The tool passed:

   ```
   PASS bbox:Unit_Fan        min [90.0, 90.0, 90.0] max [100.0, 100.0, 100.0]
   PASS pivot:Unit_Fan       [99.0, 99.0, 99.0]
   summary: 182 pass, 0 warn, 0 fail
   verdict: PASS
   EXIT=0
   ```

   This does **not** violate the Phase 2 acceptance (a pivot outside the
   *declared* bbox is still rejected, case b). But the validator can only catch
   an inconsistent `parts.json`, not a `parts.json` that lies about the GLB.
   In practice `author_kit.parts_document()` writes the bbox from the same
   in-memory geometry, so the pair is consistent by construction; the gap only
   matters if `parts.json` is hand-edited or produced by another tool.

2. **An empty `required` list passes.** Replacing `parts.json`'s 34-name
   `required` list with `[]` yields
   `PASS nodes_required   0 required name(s)` / `verdict: PASS` / `EXIT=0`.
   That is arguably correct (nothing is required), but it means the "missing
   required name" protection is only as strong as the list the author wrote.
   No tool check ensures `required` is non-empty.

3. **`WARN` is not a failure.** As covered under case (c), a missing
   `extras.targetNames` downgrades the morph-name check to `WARN` and the
   process still exits 0. Documented, and safe for Blender's exporter, but a
   reader of `verdict: PASS` will not see that one morph-target name was never
   proven.

4. **The `--preview` helper contradicts the module docstring** (see
   Authoring-only check). Code is opt-in and harmless; the documentation claim
   is slightly overstated.

None of these are regressions introduced by Phase 2 relative to the plan's
acceptance; they are limits of the validator worth recording.

## What I could not verify

- I did not run Blender, so I did not exercise `author_kit`'s `bpy` paths
  (`parts_document`, `export_glb`, `_preview`, `model`). The in-memory
  validation in `parts_document` (missing required, pivot outside bbox, morph
  role without shape key, L735–774) was read, not executed. Only its pure
  helpers and the "fails clearly without bpy" path were tested.
- I did not run `run.py`, the WebGL plate, HyperFrames, or any render command,
  per the brief. The claim that stage 3 wires `check_parts` → `three_timeline`
  → `qa_three` is Phase 3 and was out of scope.
- N/A for audio/visual judgement — this phase produces no film.

## Commands run

All scratch under `/tmp/opencode/p2-verify/`; the repo was not modified except
for this file.

```
.venv/bin/python -m unittest tests.test_author_kit -v
.venv/bin/python -m unittest tests.test_check_parts -v
.venv/bin/python -m unittest tests.test_three_timeline -v

cp production/kenapa-belakang-ac-jendela-panas-3js/02-three/{assets/scene.glb,parts.json} /tmp/opencode/p2-verify/
# fixture builder: /tmp/opencode/p2-verify/make_cases.py (renames a GLB node,
# moves a pivot, flips a role to morph, injects/swaps morph target names)

.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/baseline
.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/case-a
.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/case-b
.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/case-c1
.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/case-c2
.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/case-c4-warn
.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/case-fake-bbox
.venv/bin/python scripts/check_parts.py --production /tmp/opencode/p2-verify/case-empty-required
.venv/bin/python scripts/check_parts.py --parts .../case-c1/02-three/parts.json --glb .../case-c1/02-three/assets/scene.glb

.venv/bin/python scripts/three_timeline.py --production /tmp/opencode/p2-verify/tl --check
.venv/bin/python scripts/three_timeline.py --production /tmp/opencode/p2-verify/tl --check   # ×7 bad beats
.venv/bin/python scripts/three_timeline.py --production /tmp/opencode/p2-verify/tl --check --json

grep -nE "camera|lamp|light|render|setup_render|save_blend|frame_end|marker" scripts/author_kit.py
.venv/bin/python -c "import ast; ast.parse(open('template/02-blender/author.py.example').read())"
grep -rn "scene_kit" --include='*.py' --include='*.example' --include='*.sh' --include='*.md' .
git status --porcelain
```
