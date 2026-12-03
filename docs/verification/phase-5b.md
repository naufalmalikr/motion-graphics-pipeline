# Phase 5b — independent verification

Scope: independent re-check of the second half of **Fase 5 — Hapus jalur Blender**
in `~/.opencode/plan/threejs-plate-renderer-migration.md`: the deletion of the
retired production `production/kenapa-belakang-ac-jendela-panas/`, committed
separately as `653f072` so the approved work stays revertible (plan §8).

Read-only pass. Nothing in the main tree was restored, deleted, or edited. The
revert experiment ran in throwaway worktrees under `/tmp/opencode/`, all removed
afterwards. No render, Blender, HyperFrames, ffmpeg, TTS, or `npx` command ran.
`run.py --list` and the unit suite were the only repo commands executed.

`HEAD` moved during this pass (`7112baf` → `4199eae` → `9d79607`, other processes
committing `docs(verify): …` and `fix(check_parts): …` and briefly leaving
`scripts/check_brand.py`, `scripts/check_parts.py`, `tests/test_check_parts.py`
modified in the working tree). Every quoted result below was therefore
re-confirmed in a clean throwaway worktree at a fixed commit (`4199eae`), and the
main-tree movement is called out where it matters. None of it touches the
deleted path or `653f072`: `git log 653f072..HEAD -- production/kenapa-belakang-ac-jendela-panas/*`
is still empty.

---

## Verdict

**PASS WITH NOTES.**

All six acceptance points pass **inside the repository and its history**. One
acceptance point — #6, "the disk was actually freed and no stray archive copy was
left" — **fails as literally written**: a full 3.0 GB copy of the deleted
production exists at `~/Projects/backup/kenapa-belakang-ac-jendela-panas/` on the
same filesystem. That copy was made on 2026-12-03 22:48, ~5 hours *before* the
deletion commit (2026-12-04 03:41), so it is a pre-existing operator backup, not
a leftover of Phase 5b. It is outside the repo, untracked, and reads as a
deliberate sibling-backup habit (`~/Projects/backup/` also holds three other
productions). But the commit message's "Disk freed: 2.9 GB" is factually false
at the device level.

The deletion itself is complete, the tree/index/list are clean, the history is
intact, and the revert is clean — that part is solid.

| # | Acceptance | Result |
|---|---|---|
| 1 | Directory gone from the working tree | **PASS** |
| 2 | Gone from the git index, with a removal commit | **PASS** (30 paths, `653f072`) |
| 3 | Recoverable from the parent revision | **PASS** (`git show 653f072^:<path>` works) |
| 4 | `run.py --list` lists only the `-3js` slug | **PASS** |
| 5 | Unit suite still passes | **PASS** (447 tests OK at `4199eae`) |
| 6 | Disk actually freed, no stray/archive copy | **FAIL as written** — repo clean, but a 3.0 GB pre-existing backup remains on disk |

Two secondary notes, non-blocking:

- The **rollback restores definitions, not artefacts.** `git revert 653f072`
  returns 228,180 B of tracked sources/config; the 2.7 GB plate, ~12 MB of
  narration WAVs, and ~193 MB of `06-output` were gitignored and never in git.
  So "revert restores the production" means "you get the recipe back and must
  re-render", not "the film comes back".
- The **plan-level rollback is not clean today** for the *code* half: reverting
  `880cd73` conflicts on `template/README.md`. The 5b deletion commit itself
  reverts cleanly. Details in **Rollback test** below.

---

## Gone from disk / index / list

### 1. Working tree

```
$ test -d production/kenapa-belakang-ac-jendela-panas; echo $?
1
```

### 2. Git index

```
$ git ls-files production/kenapa-belakang-ac-jendela-panas | wc -l
0
```

The removal commit is `653f072`, 30 files deleted, 3,317 lines, 0 insertions, no
binaries, every entry `mode 100644`:

```
$ git show --name-status --format="" 653f072 | awk '{print $1}' | sort | uniq -c
     30 D

$ git show --stat 653f072 | tail -1
 30 files changed, 3317 deletions(-)
```

The deleted set is exactly the tracked set of the parent (30 = 30, same paths):

```
$ diff <(git ls-tree -r 653f072^ --name-only production/kenapa-belakang-ac-jendela-panas | sort) \
       <(git show --name-status --format="" 653f072 | awk '{print $2}' | sort) \
  && echo "SAME SET"
SAME SET
```

Full commit message head (it states its own scope and the "2.9 GB" claim that
note #6 contradicts):

```
$ git show 653f072 --format="%B" | head -12
phase 5b: delete the retired AC production (human Gate 4 passed)

The human watched kenapa-belakang-ac-jendela-panas-3js and approved Gate 4, so
the old Blender production is removed as plan §8 requires, in its own commit
so 'git revert' restores it:

  production/kenapa-belakang-ac-jendela-panas/   (2.9 GB: 2.7 GB plate)

Sources and history remain in git (last at f164dd3). Disk freed: 2.9 GB.

Verified after deletion: run.py --list shows only the 3js slug; 438 tests OK.
```

`653f072` is on `main`, an ancestor of the current `HEAD`, and **no later commit
touched the path** (0 commits in `653f072..HEAD`).

### 3. `run.py --list`

```
$ .venv/bin/python run.py --list
  ✅ final  v1   kenapa-belakang-ac-jendela-panas-3js
           output: final, v1, phone, cover, caption
```

This is disk-driven, not a hardcoded list: `list_productions()` (`run.py:354`)
iterates `production/` and skips dot-entries, so a restored directory would
reappear automatically (confirmed in the revert test). `run.py` contains no
hardcoded slug.

---

## Recoverable from git

The parent revision still has the whole tracked tree:

```
$ git show 653f072^:production/kenapa-belakang-ac-jendela-panas/report.md | head -3
# Production Report — "Kenapa belakang AC jendela panas?"

Status: **finished — Gate 4 approved 2026-12-01 (MNR); one documented `caption_crops` WARN accepted**
```

The parent has 30 tracked files under the path; the commit deleted exactly those
30. `git show 653f072^:` therefore succeeds for every one of them.

**What is *not* recoverable from git** — and this is the honest limit of the
word "recoverable":

```
$ git ls-tree -r -l 653f072^ -- production/kenapa-belakang-ac-jendela-panas \
    | awk '{s+=$4} END{print s}'
228180

$ git rev-list --objects --all | grep "jendela-panas/" | grep -Ei '\.(mp4|png|wav|jpg|mp3)$'
(none)

$ git log --oneline --all -- 'production/kenapa-belakang-ac-jendela-panas/04-audio/narration.wav'
(none — never committed)
```

So git holds 228 KB of source/config, not the 2.9 GB of artefacts. The parent
`.gitignore` shows why: `03-plate/*`, `04-audio/*` (except `words.json` /
`script.json`), and `06-output/*` were all ignored. Reverting gives you the
recipe and the inputs' metadata; it does not give you the rendered plate, the
narration audio, or the approved film.

---

## Rollback test

Performed for real, read-only, in throwaway worktrees under `/tmp/opencode/`,
never in the main tree. Tested at two different `HEAD`s to prove it survives the
commits landed after the deletion.

### `git revert 653f072` — clean

At `HEAD = 7112baf` (`--no-commit`), and again at `HEAD = 4199eae`:

```
$ git worktree add /tmp/opencode/p5b-wtA HEAD
$ cd /tmp/opencode/p5b-wtA
$ git revert --no-commit --no-edit 653f072
revert exit=0

$ git status --porcelain | cut -c1-2 | sort | uniq -c
     30 A

$ git diff --name-only --diff-filter=U
(empty — no conflicts)

$ git ls-files production/kenapa-belakang-ac-jendela-panas | wc -l
30

$ git diff --exit-code 653f072^ -- production/kenapa-belakang-ac-jendela-panas >/dev/null \
    && echo IDENTICAL
IDENTICAL
```

The restored tree is **byte-identical to the parent revision** — `git revert`
reproduces the deleted content exactly, not an approximation. A committed revert
also succeeds (33/17 lines, 30 creates, no conflict):

```
$ git revert --no-edit 653f072
b715d04 Revert "phase 5b: delete the retired AC production (human Gate 4 passed)"
 30 files changed, 3317 insertions(+)
```

`run.py --list` inside the reverted worktree then shows both productions, i.e.
the list is sensitive to the directory and does not need code changes:

```
  ...  draft  v7   kenapa-belakang-ac-jendela-panas
           output: no output yet
  ...  draft  v1   kenapa-belakang-ac-jendela-panas-3js
           output: no output yet
```

The suite still passes with the old production restored: **447 tests OK**
(same worktree, `node_modules` symlinked and template SFX wavs copied in — see
**Suite result**). So the revert is not just conflict-free, it is runnable.

**Verdict on the question asked: yes, `git revert 653f072` is clean today.**

### Plan-level rollback (`880cd73` + `653f072`) — **not** clean, and this is not 5b's fault

Plan §8 describes rollback as reverting the migration commits. The *code* half
does not revert cleanly because a later docs commit edited the same hunk:

```
$ git revert --no-commit --no-edit 880cd73
revert 880cd73 alone=1
CONFLICT (content): Merge conflict in template/README.md

$ git log --oneline 880cd73..HEAD -- template/README.md
a55e5ff phase 6: tests + docs describe the WebGL renderer
```

The conflict is a docs table listing `02-blender/scene.py` vs
`02-blender/author.py` — a prose merge, not a code break. Reverting 5b first and
then `880cd73` gives the same single conflict, so 5b does not cause it. Reverting
the whole Phase 6 docs commit `a55e5ff` also conflicts (5 files). None of this
affects `653f072`, which reverts cleanly on its own — which is exactly why the
split was made.

---

## Stray copies

Inside the repo: clean.

```
$ find . -maxdepth 2 -name '*jendela-panas*' -not -path './.git/*'
./production/kenapa-belakang-ac-jendela-panas-3js

$ ls production/
kenapa-belakang-ac-jendela-panas-3js

$ find . -maxdepth 3 \( -name '*.old' -o -name '*.bak' -o -name '*~' \) \
    -not -path './.git/*' -not -path './graphify-out/*'
(none)

$ du -sh production/*
681M	production/kenapa-belakang-ac-jendela-panas-3js
```

No `production/kenapa-belakang-ac-jendela-panas.old`, no `03-plate.old`, no
`.zip`/`.tar` inside the repo.

**Outside the repo, a full 3.0 GB copy exists:**

```
$ ls -d /home/malik/Projects/backup/kenapa-belakang-ac-jendela-panas
/home/malik/Projects/backup/kenapa-belakang-ac-jendela-panas

$ du -sh /home/malik/Projects/backup/kenapa-belakang-ac-jendela-panas
3.0G

$ du -sh .../kenapa-belakang-ac-jendela-panas/*
2.7G   03-plate
193M   06-output
18M    02-blender
12M    04-audio
7.3M   03-plate.control
6.4M   05-overlay

$ ls .../03-plate/f_*.png | wc -l
1813
```

It contains all 1,813 plate frames, all seven versioned MP4s plus `film-final.mp4`
and `cover.jpg`. Content is the same revision of the production: `report.md`,
`CHECKPOINTS.md`, `job.env`, `01-research/narration.txt` all hash-identical to
`653f072^`. No `.git` inside; it is a plain copy. Timestamps put it *before* the
deletion:

```
$ stat -c '%n mtime=%y' ~/Projects/backup/kenapa-belakang-ac-jendela-panas
... mtime=2026-12-03 22:48:55   (commit is 2026-12-04 03:41:09)
```

Filesystem at the end of the pass: `/dev/nvme0n1p2 468G 231G used 213G avail`.
The 2.9 GB was reclaimed from the repo tree but not from the device — the backup
accounts for essentially all of it (3,123,329,872 B ≈ 2.91 GiB). Hard links are
not involved (sampled files have `links=1`), so this is real duplicate storage.

It is not a 5b leftover and not a repo problem, but it directly contradicts plan
decision #12 ("Dihapus **tanpa arsip**") and the commit's "Disk freed" line. A
human should decide whether that backup is the intended safety net or should be
removed; I was told to report, not fix.

---

## Live references to the old slug

Command: `git grep -nP "kenapa-belakang-ac-jendela-panas(?!-3js)" -- .`

**13 tracked hits, 0 in runnable code paths.** Class: **(a)** live/actionable ·
**(b)** historical note · **(c)** verification/audit record · **(d)** generated
index (untracked).

| # | file:line | Quoted | Class | Why |
|---|---|---|---|---|
| 1 | `production/kenapa-belakang-ac-jendela-panas-3js/02-blender/author.py:11` | `` (`production/kenapa-belakang-ac-jendela-panas/02-blender/scene.py`) with `` | (b) | Comment saying `author.py` is a port of the old scene. Historically accurate; names a deleted file but instructs nothing. |
| 2 | `...-3js/CHECKPOINTS.md:75` | ``audio byte-for-byte from `production/kenapa-belakang-ac-jendela-panas`, which `` | (b) | Gate 1 inheritance record. The hash table below it was filled in before deletion. Path is now dangling, but it is a record of a completed comparison, not a step. |
| 3 | `...-3js/CHECKPOINTS.md:96` | ``Gate 1 inherited from `kenapa-belakang-ac-jendela-panas` (approved 2026-12-01)`` | (b) | Gate log row. Intentionally names the source production; no `-3js` because the old one is the thing being inherited. Correct. |
| 4 | `...-3js/report.md:11` | ``same approved narration and audio as `` + `` `kenapa-belakang-ac-jendela-panas` `` | (b) | Provenance prose. |
| 5 | `...-3js/report.md:82` | `` `kenapa-belakang-ac-jendela-panas`, reachable via `git show 653f072^`), so `` | (b) | **Best practice**: explicitly gives the recovery command. Not dangling in a harmful way. |
| 6 | `...-3js/report.md:154` | ``narration reused from `kenapa-belakang-ac-jendela-panas` (no new TTS)`` | (b) | Provenance table row. |
| 7–13 | `docs/verification/phase-5.md:202,209,217,331,333,334,338` | `test -d production/...`, `git ls-files | grep ...`, etc. | (c) | The earlier Phase 5 audit quoting its own commands and output. Inert record. |

No hits in `run.py`, `scripts/*.py`, `scripts/*.sh`, `*.json`, `*.env`, or
`*.html`. The only code-adjacent hit is the comment in row 1; nothing imports,
reads, or executes the old path.

Untracked and gitignored: `graphify-out/` still indexes the deleted tree
(`manifest.json`, cache ASTs, dated `GRAPH_REPORT.md`s). It is a stale cache
(`.gitignore:23`), not a source of truth, and `graphify update .` would clear it.
Not counted in the 13.

One factual slip in the earlier audit, not in 5b's files:
`docs/verification/phase-5.md:213` says "**31** deleted paths"; the commit has
**30**. The set matches the parent exactly (30), so the commit is right and that
sentence is off by one.

---

## Suite result

Measured in a clean throwaway worktree at `HEAD = 4199eae`, because the main
tree was dirty and being edited by a concurrent process:

```
$ git worktree add /tmp/opencode/p5b-wtA HEAD
$ ln -s ../../node_modules node_modules
$ cp ../../template/05-overlay/assets/sfx/*.wav template/05-overlay/assets/sfx/
$ .venv/bin/python -m unittest discover tests
Ran 447 tests in 2.533s
OK
```

Both preconditions are gitignored and therefore absent from a fresh worktree:
`node_modules/` (three/puppeteer) and the template SFX `.wav` kit. Without them
the same run reports 2 failures (`test_stage_3_warning_mentions_target_dur`,
`test_template_copied_complete_and_name_filled`) that are purely environmental —
they reproduce on an unmodified checkout and disappear once those files are
present. With them: 447/447 OK. The same `447 OK` was also seen in the main tree
earlier, before the concurrent edits landed.

A later main-tree run showed `451 tests, 1 failure` while
`scripts/check_parts.py`, `tests/test_check_parts.py`, and
`scripts/check_brand.py` were mid-edit by another process. That failure is in the
morph/parts validator, not in anything Phase 5b touched, and I did not treat it
as 5b evidence.

The reverted worktree (old production restored) also ran **447 OK**, so the
deletion did not break any test that depends on the old tree being absent.

---

## What I could not verify

- **Whether the `~/Projects/backup/` copy is intentional.** I can prove it
  exists, predates the commit, and is byte-identical in the files I sampled. I
  cannot prove the human meant to keep it, or that plan §8's "tanpa arsip" was
  meant to cover copies outside the repo. That is a human call.
- **That the 2.9 GB figure was accurate when the commit was made.** There is no
  prior `du` recorded in the repo; the commit message asserts it, and the backup
  (2.91 GiB) corroborates the order of magnitude. I cannot reconstruct the exact
  pre-deletion `du` from git because the artefacts were never tracked.
- **That the deleted plate was valid.** Step 4's acceptance is about deletion,
  not render correctness; the retired production's own `report.md` (in history)
  records Gate 4 and a `caption_crops` WARN. I did not open frames.
- **The other 23 worktrees.** `git worktree list` shows 24 entries (`p0-*`,
  `p1-*`, `p2-*`, `steady-octopus`, `review-fixes`). None is mine; I did not
  audit them for the old slug, since acceptance is about `main`. They are also
  rollback path, not live reference.
- **Feel, pacing, composition** — not applicable to a deletion, and AI cannot
  watch or listen anyway.

---

## Commands run

```
# state
git rev-parse --short HEAD                       # 7112baf, later 4199eae
git log --oneline -15
git status --porcelain
git worktree list

# acceptance 1–3
test -d production/kenapa-belakang-ac-jendela-panas; echo $?
git ls-files production/kenapa-belakang-ac-jendela-panas | wc -l
git show --stat 653f072
git show --name-status --format="" 653f072
git show 653f072 --format="%B"
git show 653f072^:production/kenapa-belakang-ac-jendela-panas/report.md | head -3
git ls-tree -r 653f072^ --name-only production/kenapa-belakang-ac-jendela-panas
git ls-tree -r -l 653f072^ -- production/kenapa-belakang-ac-jendela-panas | awk '{s+=$4} END{print s}'

# acceptance 4
.venv/bin/python run.py --list

# acceptance 5
.venv/bin/python -m unittest discover tests

# acceptance 6
du -sh production/*
ls production/
find . -maxdepth 2 -name '*jendela-panas*' -not -path './.git/*'
find . -maxdepth 3 \( -name '*.old' -o -name '*.bak' -o -name '*~' \) -not -path './.git/*'
df -h .
find /home/malik/Projects -maxdepth 3 -name '*jendela-panas*' -not -path '*/motion-graphics-pipeline/production/*'
du -sh /home/malik/Projects/backup/kenapa-belakang-ac-jendela-panas
ls /home/malik/Projects/backup/kenapa-belakang-ac-jendela-panas/03-plate/f_*.png | wc -l
sha256sum <parent blob> <backup copy>   # report/CHECKPOINTS/job.env/narration.txt: SAME
stat -c '%n mtime=%y' ~/Projects/backup/kenapa-belakang-ac-jendela-panas

# rollback (throwaway worktrees, removed after each)
git worktree add /tmp/opencode/p5b-wtA HEAD
  git revert --no-commit --no-edit 653f072
  git revert --no-edit 653f072
  git diff --exit-code 653f072^ -- production/kenapa-belakang-ac-jendela-panas
  git diff --name-only --diff-filter=U
  .venv/bin/python run.py --list
  .venv/bin/python -m unittest discover tests
git worktree add /tmp/opencode/p5b-wtB HEAD
  git revert --no-commit --no-edit 880cd73      # conflict: template/README.md
  git revert --no-commit --no-edit a55e5ff      # conflict: 5 doc files
git worktree remove --force <each>
git worktree prune

# references
git grep -nP "kenapa-belakang-ac-jendela-panas(?!-3js)" -- .
git grep -nP "kenapa-belakang-ac-jendela-panas(?!-3js)" -- '*.py' '*.sh' '*.json' '*.env' '*.html'
git log --oneline 653f072..HEAD -- 'production/kenapa-belakang-ac-jendela-panas/*'
git log --oneline 880cd73..HEAD -- template/README.md
git check-ignore -v graphify-out/manifest.json
```

Worktree hygiene: six throwaway worktrees were created and all removed; the final
`git worktree list` has 24 entries and **zero** containing `p5b`. The main tree
was not modified by this pass (its only tracked changes are another process's
in-flight edits to `scripts/check_brand.py`, `scripts/check_parts.py`,
`tests/test_check_parts.py`).
