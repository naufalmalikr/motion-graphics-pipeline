# Phase 5 — independent verification

Scope: independent re-check of **Fase 5 — Hapus jalur Blender** in
`~/.opencode/plan/threejs-plate-renderer-migration.md`, on the committed tree
(`main` @ `7112baf`). Read-only: no file was deleted, restored, or edited.

---

## Verdict

**PASS WITH NOTES.**

The plan's acceptance grep leaves **zero class-(a) hits** — no surviving doc or
script tells a reader to run or rely on a deleted tool. Every hit is an archive
banner, an explicit "retired" note, a test that asserts absence, a legacy CLI
alias retargeted to `qa_three`, or a generated/untracked index.

The notes are non-blocking residuals, not failures:

1. `scripts/check_brand.py:45` still lists `02-blender/scene.py` in the files it
   scans. No production has that file any more, so the entry is dead config.
   It is skipped when missing (`if not path.is_file(): continue`), so it cannot
   break a run — but its comment ("kept only while old productions still
   exist") is now false. Low severity.
2. `run.py` keeps `--skip-qa-scene` / `--strict-qa-scene` as documented
   back-compat aliases for `--skip-qa-three` / `--strict-qa-three`. The *name*
   survives; the behaviour is `check_qa_three`. It does not point at
   `qa_scene.py`.
3. `graphify-out/` (gitignored, untracked) still indexes the deleted modules;
   it is a stale cache, not a source of truth.

Neither the old production nor the `SPP` key is referenced anywhere active.

---

## The plan's exact grep, with every hit classified

Command (verbatim from plan §Fase 5):

```
grep -rn "scene.blend\|02_render_plate.*blender\|qa_scene\|preview_cues\|rerender_plate" \
  --include='*.py' --include='*.sh' --include='*.md' .
```

Result: 80 matching lines across 11 files. Per file:

```
./docs/benchmark-render-gpu.md:1
./docs/archive/plan-beban-render.md:6
./run.py:4
./graphify-out/2026-11-28/GRAPH_REPORT.md:11
./graphify-out/2026-11-29/GRAPH_REPORT.md:12
./graphify-out/2026-11-30/GRAPH_REPORT.md:12
./graphify-out/2026-12-01/GRAPH_REPORT.md:12
./graphify-out/GRAPH_REPORT.md:12
./tests/test_render_plate_sh.py:1
./tests/test_run_new.py:4
./tests/test_docs_consistency.py:5
```

Classes: **(a)** active claim (defect) · **(b)** deliberate retirement note ·
**(c)** historical / archived / generated · **(d)** test asserting absence ·
**(e)** explanatory comment about a past deviation.

| # | file:line | Hit (quoted) | Class | Why |
|---|---|---|---|---|
| 1 | `docs/benchmark-render-gpu.md:11` | `**Scene:** production/kenapa-rice-cooker-tahu-nasi-sudah-matang/02-blender/scene.blend` | (c) | Line 3–7 carries a `> **Historical — Blender/EEVEE.** … the **retired** … plate path` banner; §0 above it is the current WebGL numbers. |
| 2 | `docs/archive/plan-beban-render.md:4` | ``renderer (`scene.blend`, `SPP`, `qa_scene.py`, `GLARE_QUALITY`,`` | (b) | Inside the `> **ARCHIVED — superseded.**` banner; names them to say they are retired. |
| 3 | `docs/archive/plan-beban-render.md:53` | ``**Acceptance:** two productions … `qa_scene.py --dump` can show them.`` | (c) | Archived plan body, under the archived banner. |
| 4 | `docs/archive/plan-beban-render.md:57` | ``## 3. R-2. Record render settings in the manifest and `qa_scene``` | (c) | Same. |
| 5 | `docs/archive/plan-beban-render.md:59` | ``**Files:** `scripts/02_render_plate.sh`, `scripts/qa_scene.py``` | (c) | Same. |
| 6 | `docs/archive/plan-beban-render.md:65` | ``- `qa_scene.py` warns if the scene in `.blend` does not match `job.env`.`` | (c) | Same. |
| 7 | `docs/archive/plan-beban-render.md:138` | ``- `job.env` has `GLARE_QUALITY` and `PERSISTENT_DATA`; `scene.blend` follows them.`` | (c) | Same. |
| 8 | `run.py:1139` | `dest="skip_qa_scene",` | (e) | argparse dest name for the alias below; not a call to `qa_scene.py`. |
| 9 | `run.py:1145` | `dest="strict_qa_scene",` | (e) | Same. |
| 10 | `run.py:1339` | `if not args.skip_qa_scene:` | (e) | Guard around `check_qa_three(...)` (line 1340), not `qa_scene.py`. |
| 11 | `run.py:1340` | `check_qa_three(production, py, args.strict_qa_scene)` | (e) | Calls the live `qa_three`; the arg name is the only legacy thing. |
| 12 | `graphify-out/GRAPH_REPORT.md:44` | `- qa_scene.py` | (c) | Generated graph index; `graphify-out/` is untracked and gitignored. |
| 13 | `graphify-out/GRAPH_REPORT.md:71` | `- preview_cues.py` | (c) | Same. |
| 14 | `graphify-out/GRAPH_REPORT.md:98` | `- test_preview_cues.py` | (c) | Same. |
| 15 | `graphify-out/GRAPH_REPORT.md:184` | `… check_qa_scene(), …` | (c) | Same. |
| 16 | `graphify-out/GRAPH_REPORT.md:204` | `Unit tests for qa_scene.py analysis …` | (c) | Same. |
| 17 | `graphify-out/GRAPH_REPORT.md:278` | `### Community 26 - "qa_scene.py"` | (c) | Same. |
| 18 | `graphify-out/GRAPH_REPORT.md:386` | `### Community 53 - "preview_cues.py"` | (c) | Same. |
| 19 | `graphify-out/GRAPH_REPORT.md:482` | `### Community 80 - "test_preview_cues.py"` | (c) | Same. |
| 20 | `graphify-out/GRAPH_REPORT.md:484` | ``Unit tests for cue selection in `scripts/preview_cues.py` …`` | (c) | Same. |
| 21 | `graphify-out/GRAPH_REPORT.md:548` | `… 2. R-2. Record render settings in the manifest and qa_scene …` | (c) | Same. |
| 22 | `graphify-out/GRAPH_REPORT.md:620` | `… preview_cues.py, qa_frames.py, run, check_loop.py, jobcfg.py` | (c) | Same. |
| 23 | `graphify-out/GRAPH_REPORT.md:622` | `… test_preview_cues.py, scene_kit.py, preview_cues.py, music.py …` | (c) | Same. |
| 24 | `graphify-out/2026-11-28/GRAPH_REPORT.md:44,48,98,179,277,293,493,495,575,611,613` | (index of `qa_scene.py`, `preview_cues.py`, `test_preview_cues.py` …) | (c) | Dated snapshot, same generated cache. |
| 25 | `graphify-out/2026-11-29/GRAPH_REPORT.md:44,49,94,153,173,247,267,431,433,469,499,503` | (same) | (c) | Same. |
| 26 | `graphify-out/2026-11-30/GRAPH_REPORT.md:44,71,98,155,175,249,357,437,439,475,507,509` | (same) | (c) | Same. |
| 27 | `graphify-out/2026-12-01/GRAPH_REPORT.md:44,71,98,184,204,278,386,482,484,548,620,622` | (same) | (c) | Same. |
| 28 | `tests/test_render_plate_sh.py:32` | `self.assertNotIn("scene.blend", self.text)` | (d) | Asserts the plate script does not mention the old scene. |
| 29 | `tests/test_run_new.py:159` | `self.assertNotIn("scene.blend", message)` | (d) | Assertion on an error message. |
| 30 | `tests/test_run_new.py:176` | `self.assertNotIn("scene.blend", message)` | (d) | Same. |
| 31 | `tests/test_run_new.py:195` | `self.assertNotIn("scene.blend", message)` | (d) | Same. |
| 32 | `tests/test_run_new.py:224` | `self.assertNotIn("scene.blend", message)` | (d) | Same. |
| 33 | `tests/test_docs_consistency.py:43` | `"qa_scene.py",` | (d) | Element of `DELETED_TOOLS`, consumed by `assertNotIn(tool, text)` on `AGENTS.md` (line 229–231). |
| 34 | `tests/test_docs_consistency.py:44` | `"preview_cues.py",` | (d) | Same tuple. |
| 35 | `tests/test_docs_consistency.py:46` | `"rerender_plate.sh",` | (d) | Same tuple. |
| 36 | `tests/test_docs_consistency.py:254` | `"""`rerender_plate.sh` was deleted; a range is a 02_render_plate.sh flag."""` | (d) | Docstring of a test that asserts the deletion. |
| 37 | `tests/test_docs_consistency.py:259` | `self.assertNotIn("rerender_plate.sh", text)` | (d) | The assertion itself. |

Per-line tally (the table bundles graphify and multi-line test rows):
**(a) 0**, (b) 1, (c) 65, (d) 10, (e) 4 = 80 lines.

- (c) 65 = 1 `benchmark-render-gpu.md` + 5 `docs/archive/` + 59 `graphify-out/`
  (11 + 12 + 12 + 12 + 12).
- (b) 1 = the `docs/archive/` banner line that names the tools as retired.
- (d) 10 = 1 `test_render_plate_sh` + 4 `test_run_new` + 5 `test_docs_consistency`.
- (e) 4 = the `run.py` legacy-alias lines.

**No class-(a) hit exists.** The only text that names a deleted tool and could
be read as instruction is inside `docs/archive/`, under an archived banner
(rows 3–7), and inside a generated index that is not tracked (rows 12–27).

---

## Sibling names the plan grep did not cover

| Name | Hits outside `graphify-out/` | Class |
|---|---|---|
| `preview_frames.py` | `tests/test_docs_consistency.py:45` (`DELETED_TOOLS` → `assertNotIn`) | (d) |
| `scene_kit.py` | `docs/archive/plan-beban-render.md:44,46`; `tests/test_author_kit.py:172` (`assertNotIn("scene_kit", source)`); `tests/test_docs_consistency.py:47` | (c), (c), (d), (d) |
| `scene.py.example` | `tests/test_run_new.py:52,53` — `assertFalse((target / rel).exists(), rel)` for `02-blender/scene.py.example` and `template/02-blender/scene.py.example` | (d) |
| `test_scene_kit.py` | none (only `graphify-out/` cache + a stale `.pyc`) | — |
| `test_qa_scene.py` | none (only cache + `.pyc`) | — |
| `test_preview_cues.py` | none (only cache + `.pyc`) | — |

`template/02-blender/` now contains only `.gitkeep` and `author.py.example`:

```
$ ls template/02-blender/
.gitkeep  __pycache__  author.py.example
```

(The `__pycache__` is gitignored build residue containing only
`author.py.cpython-314.pyc`; no deleted module.)

Imports of a deleted module — checked explicitly, none:

```
$ git grep -n "import qa_scene\|from qa_scene\|import scene_kit\|from scene_kit\|import preview_cues\|from preview_cues\|import preview_frames\|from preview_frames" -- . ':!graphify-out'
(none)
```

Surviving tests that still assert old behaviour — none found. `tests/test_jobcfg.py`
(164–165, 175, 190) and `tests/test_run_new.py` (66–67) assert the **absence** of
`SPP`/`SCENE`, not their presence; `tests/test_author_kit.py` asserts the template
no longer uses `scene_kit`. These are (d), not stale-behaviour tests.

---

## Deleted-file confirmation

`git ls-files` for the deleted scripts is empty:

```
$ git ls-files scripts | grep -E 'qa_scene|preview_cues|preview_frames|rerender_plate|scene_kit'
(empty — none tracked)
```

Each deletion is in the same Phase 5 commit, `880cd73`:

```
$ git log --oneline --diff-filter=D -1 -- <path>
scripts/qa_scene.py                   880cd73 phase 5: retire the Blender render path (code only)
scripts/preview_cues.py               880cd73 …
scripts/preview_frames.py             880cd73 …
scripts/rerender_plate.sh             880cd73 …
scripts/scene_kit.py                  880cd73 …
template/02-blender/scene.py.example  880cd73 …
tests/test_scene_kit.py               880cd73 …
tests/test_qa_scene.py                880cd73 …
tests/test_preview_cues.py            880cd73 …
```

`git show --stat 880cd73` confirms the removals:

```
scripts/preview_cues.py            |  592 ----------
scripts/preview_frames.py          |   28 -
scripts/qa_scene.py                |  879 ---------------
scripts/rerender_plate.sh          |  235 ----
scripts/scene_kit.py               | 1144 --------------------
template/02-blender/scene.py.example |  101 --
tests/test_preview_cues.py         |   75 --
tests/test_qa_scene.py             |  266 -----
tests/test_scene_kit.py            |  124 ---
```

That commit also removed the `LEGACY_SCENE_KIT_SAMPLES` shim from
`scripts/jobcfg.py` (see `SPP` below).

---

## Old production

- **Working tree:** absent.
  ```
  $ test -d production/kenapa-belakang-ac-jendela-panas && echo EXISTS || echo ABSENT
  ABSENT
  $ ls production/
  kenapa-belakang-ac-jendela-panas-3js
  ```
- **Git index:** no tracked file under the old slug.
  ```
  $ git ls-files | grep 'production/kenapa-belakang-ac-jendela-panas/' | grep -v -- '-3js'
  (none)
  ```
  Only `production/kenapa-belakang-ac-jendela-panas-3js/` (39 tracked files) remains.
- **Deletion commit:** `653f072 phase 5b: delete the retired AC production (human Gate 4 passed)` — 31 deleted paths.
- **`run.py --list`:** cannot mention it. `list_productions()` (run.py:354) lists
  directories on disk; there is no hardcoded slug:
  ```
  $ grep -n "kenapa-belakang-ac-jendela-panas" run.py
  (no hardcoded slug)
  ```
  A repo-wide `git grep` for the non-`-3js` slug outside `production/` returns
  nothing.

---

## `SPP`

Gone from the config contract:

- `grep -n "SPP" scripts/jobcfg.py` → none. `DEFAULTS` (line 75) and
  `JOB_KEYS = list(DEFAULTS)` (line 101) have no `SPP`; `shell_lines` and
  `--key` only iterate `JOB_KEYS + ["DUR","FRAMES","RENDER_FRAMES"]`.
- `template/job.env.example` has `AUTHOR`, `PLATE_WIDTH`, `PLATE_HEIGHT`,
  `SUPERSAMPLE`, `ANTIALIAS` — no `SCENE`, no `SPP`.
- Nothing reads it: `git grep -n '\["SPP"\]\|\.get("SPP"' -- '*.py' '*.sh'` → none.

Surviving mentions are all one of: a retirement statement (`AGENTS.md:159`,
`README.md:48` "SCENE and SPP no longer exist"), an archive/historical doc
(`docs/archive/plan-beban-render.md`, `docs/benchmark-render-gpu.md` §1–§6),
a production `report.md` history line (`…/report.md:196`), or a test asserting
absence (`tests/test_jobcfg.py:164-165,175,190`, `tests/test_run_new.py:67`).
The `test_docs_consistency.py:241` line asserts AGENTS.md still says
`` `SCENE` and `SPP` are retired `` — i.e. it locks in the retirement wording.

---

## Judgement on `docs/archive/`

`docs/archive/plan-beban-render.md` is **genuinely bannered**, and the banner is
strong: the first ten lines say `> **ARCHIVED — superseded.**`, name the retired
renderer and the removed modules, say "None of it was implemented", say it is
"Kept for the reasoning … not as instruction", and point to the current
documents. `git grep "docs/archive"` returns no cross-reference from any code or
doc, so nothing routes a reader there.

It is defensible to keep. The one residual risk: after the banner the body is a
live-looking plan with `**Files:**`, `**Acceptance:**`, and imperative bullet
lists referencing `qa_scene.py`. A reader who jumps straight to §2–§6 could
mistake it for actionable. That is a low probability (the banner is at the top
and there is no inbound link), and not a Phase 5 regression — the file predates
the migration. If the team wants zero risk, repeat the banner at each `##`
section or move the body into a fenced block; that is a copy edit, not a
verification failure.

`docs/benchmark-render-gpu.md` is the same pattern done slightly better: the
historical banner is at the top and §0 above §1 is explicitly the current
WebGL numbers, so the single `scene.blend` line (row 1) sits under a clear
"retired" label.

---

## Deviations found

1. **`scripts/check_brand.py:45` — dead scan target.** `FILE_ACTIVE` still lists
   `02-blender/scene.py` with the comment "kept only while old productions still
   exist", but no production has one. `check()` skips non-existent files, so the
   tool works; the entry and its comment are now misleading. Recommend deleting
   both when someone next touches that file (out of scope here — read-only).
2. **Legacy CLI aliases survive.** `run.py:1138-1146` maps `--skip-qa-scene` →
   `--skip-qa-three` and `--strict-qa-scene` → `--strict-qa-three`;
   `TUTORIAL.md:143-144` documents them as "the old spelling [that] still
   works". Intentional back-compat, and they run `qa_three`, not `qa_scene.py`.
   Not a defect; noted so a future cleanup does not think the name is a leak.
3. **Stale generated artefacts (untracked).**
   - `graphify-out/*/GRAPH_REPORT.md` still index the deleted modules (rows
     12–27). `graphify-out/` is gitignored (`.gitignore:23`) and untracked;
     `graphify update .` would refresh it.
   - `tests/__pycache__/test_{preview_cues,qa_scene,scene_kit}.cpython-314.pyc`
     are stale bytecode for deleted tests. Gitignored; harmless.

No deviation affects the acceptance criterion: none of these tells a reader to
run a deleted tool.

---

## What I could not verify

- **I did not run the test suite** (`python -m unittest discover tests`) or
  `tests/selftest.sh`. The brief restricted this pass to read-only + grep/git,
  and the suite exercises the pipeline. I read the relevant assertions instead
  and confirmed they assert absence.
- **Disk reclamation.** The plan said the old production freed ~2.7 GB of frames
  and output. I confirmed the directory is gone from tree and index, but I
  cannot prove how much space was actually released (no prior measurement).
- **Other worktrees.** `git worktree list` shows ~25 historic worktrees
  (`p0-*`, `p1-*`, `p2-*`, `steady-octopus`, `review-fixes`). They predate or
  branch away from `main`; I did not audit them for the old production or the
  deleted scripts, because the acceptance criterion is about the main working
  tree. Any of them may still contain the old paths on its own branch — that is
  expected and is the rollback path, not a live reference in `main`.
- **Lint of the archived plan's prose.** I judged the banner by reading it; the
  body's imperative tone is a copy-editing risk, not something a script checks.

---

## Commands run

```
git status --short
git log --oneline -5
grep -rn "scene.blend\|02_render_plate.*blender\|qa_scene\|preview_cues\|rerender_plate" \
  --include='*.py' --include='*.sh' --include='*.md' .
grep -rc <same pattern> --include='*.py' --include='*.sh' --include='*.md' .
grep -rn "preview_frames|scene_kit|scene.py.example|test_scene_kit|test_qa_scene|test_preview_cues" \
  --include='*.py' --include='*.sh' --include='*.md' --include='*.json' --include='*.example' .
git grep -n "import qa_scene|from qa_scene|import scene_kit|from scene_kit|…" -- . ':!graphify-out'
git ls-files scripts | grep -E 'qa_scene|preview_cues|preview_frames|rerender_plate|scene_kit'
git log --oneline --diff-filter=D -1 -- <each deleted path>
git show --stat --oneline 880cd73
git show --stat --oneline 653f072
git show 880cd73 -- run.py scripts/jobcfg.py
test -d production/kenapa-belakang-ac-jendela-panas
git ls-files production
git ls-files | grep 'production/kenapa-belakang-ac-jendela-panas/'
git log --oneline --diff-filter=D -5 -- 'production/kenapa-belakang-ac-jendela-panas/*'
grep -n "SPP" scripts/jobcfg.py
git grep -n "SPP" -- . ':!graphify-out' ':!docs/verification'
grep -n "SCENE|SPP|SUPERSAMPLE|AUTHOR" template/job.env.example
git grep -n "kenapa-belakang-ac-jendela-panas" -- . ':!production'
grep -n "def list_productions" -A 10 run.py
grep -n "SPP|SCENE|DELETED_TOOLS|rerender_plate" tests/test_jobcfg.py tests/test_run_new.py tests/test_docs_consistency.py
grep -nE "^\s*(\S+/)?blender\b" scripts/02_render_plate.sh
git check-ignore -v graphify-out/GRAPH_REPORT.md tests/__pycache__/test_preview_cues.cpython-314.pyc
git worktree list
sed -n '1,20p' docs/archive/plan-beban-render.md
sed -n '1,14p' docs/benchmark-render-gpu.md
ls template/02-blender/ docs/archive/ docs/verification/
```

No render tool (`run.py`, Blender, HyperFrames, Chrome/still.mjs/render.mjs,
ffmpeg, TTS) was executed.
