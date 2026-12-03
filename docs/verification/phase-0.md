# Phase 0 — independent verification

**Verdict: PASS WITH NOTES.** Every acceptance item in the plan holds: `three` and
`puppeteer-core` resolve, the installed versions match the pins, `node_modules/` is
ignored, the `template/.gitignore` rules do what they claim, and the tree is clean. The
notes are (a) the brief's own version check `require('three/package.json')` cannot work
by design in three 0.186.0, and (b) the commit contains a few additions beyond the
literal three-bullet description in the plan.

Commit verified: `fdaeb31598f035f15e1ba53f6410f0f66c1b5ff2`
(`chore(three): phase 0 — node deps, gitignore, 02-three skeleton`,
Thu Dec 3 23:18:32 2026 +0700). It is an ancestor of HEAD (`7112baf`).

## Acceptance re-checked

| # | Acceptance item | Exact command | Actual output | Result |
|---|---|---|---|---|
| 1 | `three` resolves | `node -e "require.resolve('three')"` | *(no stdout)*, exit 0. Resolved to `.../node_modules/three/build/three.cjs` | OK |
| 2 | `puppeteer-core` resolves | `node -e "require.resolve('puppeteer-core')"` | *(no stdout)*, exit 0. Resolved to `.../node_modules/puppeteer-core/lib/cjs/puppeteer/puppeteer-core.js` | OK |
| 3 | Installed `three` version equals the pin | `node -e "console.log(require('three/package.json').version)"` | **exit 1** — `Error [ERR_PACKAGE_PATH_NOT_EXPORTED]: Package subpath './package.json' is not defined by "exports" in .../node_modules/three/package.json` | FAIL (command, not install) — see note 1 |
| 3b | Same question, working method | `node -e "console.log(JSON.parse(require('fs').readFileSync('node_modules/three/package.json','utf8')).version)"` | `0.186.0`, exit 0 | OK |
| 4 | `node_modules/` is ignored | `git check-ignore -v node_modules` | `.gitignore:18:node_modules/	node_modules`, exit 0 | OK |
| 4b | Contents of `node_modules` covered too | `git check-ignore -v node_modules/three/package.json` | `.gitignore:18:node_modules/	node_modules/three/package.json` | OK |
| 5 | `node_modules` is not tracked | `git ls-files --error-unmatch node_modules` | `error: pathspec 'node_modules' did not match any file(s) known to git` | OK |
| 6 | Dependency tree is consistent | `npm ls --depth=0` | `motion-graphics-pipeline@1.0.0 ...` / `├── puppeteer-core@24.43.1` / `└── three@0.186.0`, exit 0 | OK |
| 6b | No unmet peers / extraneous | `npm ls --all` | exit 0; only `UNMET OPTIONAL DEPENDENCY bare-abort-controller@*`, `... react-native-b4a@*`, `... bufferutil@^4.0.1`, `... utf-8-validate@>=5.0.2` | OK (all optional) |
| 7 | Lockfile matches the installed tree | `node -e "const l=require('./package-lock.json'); ..."` | root deps `puppeteer-core ^24.43.1, three 0.186.0`; `three: 0.186.0`; `ppt: 24.43.1` | OK |
| 8 | `!02-blender/author.py` negation works | `git check-ignore --no-index template/02-blender/author.py` | *(no stdout)*, **exit 1** (1 = not ignored) | OK |
| 8b | The `.example` stays committable | `git check-ignore --no-index template/02-blender/author.py.example` | *(no stdout)*, exit 1 | OK |
| 8c | Sibling files are still ignored | `git check-ignore --no-index template/02-blender/whatever.py` | `template/02-blender/whatever.py`, exit 0 | OK |
| 9 | `02-three/timeline.json` ignored | `git check-ignore -v --no-index template/02-three/timeline.json` | `template/.gitignore:14:02-three/timeline.json	template/02-three/timeline.json` | OK |
| 10 | `02-three/parts.json` ignored | `git check-ignore -v --no-index template/02-three/parts.json` | `template/.gitignore:15:02-three/parts.json	template/02-three/parts.json` | OK |
| 11 | `02-three/assets/*` ignored | `git check-ignore -v --no-index template/02-three/assets/scene.glb` | `template/.gitignore:12:02-three/assets/*	template/02-three/assets/scene.glb` | OK |
| 12 | Template sources are *not* ignored | loop over `template/02-three/{scene.js,index.html,beats.json.example,shots/s1.js.example}` | each `check-ignore` exit 1 (not ignored) | OK |
| 13 | Working tree clean | `git status --short` | *(no output)*, exit 0. `git status` → `nothing to commit, working tree clean` | OK |
| 14 | Nothing else changed by Phase 0 | `git show fdaeb31 --name-status` | `M .gitignore` / `A package-lock.json` / `A package.json` / `M template/.gitignore` / `A template/02-three/.gitkeep` | OK, with notes 3–4 |

### Note 1 — the brief's version command fails by design

`require('three/package.json')` cannot work in three 0.186.0. Its `exports` map is:

```
0.186.0 [".","./examples/fonts/*","./examples/jsm/*","./addons","./addons/*","./src/*","./webgpu","./tsl"]
```

There is no `./package.json` subpath, so Node rejects the require regardless of what was
installed. This is a property of the package, not a Phase 0 defect. Reading the file
directly (row 3b) confirms `0.186.0`, and `npm ls --depth=0` confirms `three@0.186.0`
in the tree, so the pin is correct.

### Note 2 — `check-ignore -v` exit 0 is not "ignored"

The brief asks to run
`git check-ignore -v --no-index template/02-blender/author.py.example`. It exits 0:

```
template/.gitignore:7:!02-blender/author.py.example	template/02-blender/author.py.example
```

Exit 0 here only means *a pattern matched*; the leading `!` says that pattern
re-includes the file. The non-verbose form (`git check-ignore ...`, exit 1) is the
authoritative test and shows the file is **not** ignored. Also, that command tests the
line-7 rule for `author.py.example`, not the line-6 rule for `author.py` that the plan
names. I tested the `author.py` rule separately (row 8) and it passes.

### Note 3 — rule ordering is correct

`template/.gitignore` order is:

```
2  02-blender/*
3  !02-blender/.gitkeep
4  !02-blender/scene.py
5  !02-blender/scene.py.example
6  !02-blender/author.py
7  !02-blender/author.py.example
...
12 02-three/assets/*
13 !02-three/assets/.gitkeep
14 02-three/timeline.json
15 02-three/parts.json
```

Each broad ignore precedes its negations, so last-match-wins re-includes the named files.
`02-blender/*` matches only direct children, so the `02-blender/assets/models/*` rule on
line 9 still applies independently. The three `02-three` rules are exact paths, so
`index.html`, `scene.js`, `shots/*.js`, and `beats.json.example` remain tracked (verified
in row 12).

## Deviations found

Text of the plan (`threejs-plate-renderer-migration.md:370-374`) asks for: `package.json`
with `three@0.186.0` and `puppeteer-core@^24`, then `npm install`; root `.gitignore` with
`node_modules/`; and `template/.gitignore` changes — "Tidak ada perubahan lain" (nothing
else changed). The actual commit differs in these small ways:

1. **`package.json:7-10` adds a `scripts` block** (`probe`, `render`) pointing at
   `scripts/three/probe.mjs` and `scripts/three/render.mjs`. Neither file existed at
   `fdaeb31` — they were added later by `354014f feat(three): phase 1`. At the Phase 0
   commit, `npm run probe` / `npm run render` would fail with "Cannot find module". The
   plan's file map (`:228-237`) does list those scripts, but only for later phases, so
   this is a forward reference rather than a broken deliverable. Harmless in the final
   tree: both files exist now.
2. **`package.json:13` pins `puppeteer-core@^24.43.1`, not `^24`.** This is inside the
   requested major range and resolves as required; it is merely narrower than the plan's
   literal text.
3. **`package.json:6` adds `"type": "commonjs"`** and `:4-5` add `private`/`description`
   — not named in the plan, no behavioural effect here.
4. **`package-lock.json` (941 lines) was committed.** It is not in the Phase 0 bullet
   list, but it is a normal `npm install` artifact, it is listed in the plan's file map
   (`:225`), and it is consistent with the installed tree (row 7). Not a problem.
5. **`template/02-three/.gitkeep` was added** (empty file). The plan's file map lists
   `template/02-three/.gitkeep` (`:251`), so this matches the plan even though the short
   Phase 0 paragraph did not mention it.
6. **`template/.gitignore:13` negates `02-three/assets/.gitkeep`, but no such file
   exists** and `template/02-three/assets/` does not exist either. The rule is dead until
   someone creates that directory. The rule itself is correct (a `check-ignore
   --no-index` on that path exits 1), so this is cosmetic, not broken.
7. **`template/.gitignore:6-7` negate `author.py` / `author.py.example`, but
   `template/02-blender/author.py.example` was only added in Phase 2 (`8657b82`).** At
   Phase 0 the negations pointed at files that did not yet exist. Again harmless in the
   final tree and arguably the right thing to land early.

Nothing else was added or removed by `fdaeb31`: version pin is exact, dependency section
is correct, and there is no stray dependency, dev-dependency, or `node_modules` content
in git.

## What I could not verify

- **That `npm install` actually ran at Phase 0 time.** The commit is self-consistent and
  `node_modules/` currently satisfies the lockfile, but `node_modules/` is not committed,
  so I cannot prove the tree was installed by that commit rather than by a later one. `npm
  install` was forbidden by the brief, so I did not re-run it.
- **Whether `npm run probe` / `npm run render` work.** Both would launch Chrome; the brief
  forbids render/probe commands. I only confirmed the target files exist.
- **That the lockfile has no hidden drift beyond `npm ls`.** I did not run `npm ci`
  (would mutate `node_modules`). `npm ls --depth=0` and `--all` were clean, which is the
  available signal.
- **Historical working-tree cleanliness at `fdaeb31`.** `git status` is clean *now*;
  ignored artifacts from later phases (1,867 ignored entries, e.g. rendered frames) mean
  I cannot reconstruct whether the tree was clean at the exact commit without a separate
  worktree, which the brief did not ask for.
- **The upstream npm registry / integrity hashes.** I did not fetch tarballs; I only
  compared the committed lockfile entries to the installed `package.json` files.

## Commands run

```bash
cd /home/malik/Projects/motion-graphics-pipeline

git log --oneline -15
git cat-file -t fdaeb31
git show fdaeb31 --stat
git show fdaeb31
git show fdaeb31 --name-status --format=""
git merge-base --is-ancestor fdaeb31 HEAD

cat package.json
cat -n package.json
cat .gitignore
cat -n template/.gitignore
cat -n .gitignore

node --version                       # v26.13.1
npm --version                        # 11.20.0

node -e "require.resolve('three')"
node -e "require.resolve('puppeteer-core')"
node -e "console.log(require('three/package.json').version)"          # exits 1, by design
node -e "console.log(JSON.parse(require('fs').readFileSync('node_modules/three/package.json','utf8')).version)"
node -e "console.log(JSON.parse(require('fs').readFileSync('node_modules/puppeteer-core/package.json','utf8')).version)"
node -e "const l=require('./package-lock.json'); console.log(JSON.stringify({root:l.packages[''], three:l.packages['node_modules/three'].version, ppt:l.packages['node_modules/puppeteer-core'].version},null,2))"
node -e "const p=JSON.parse(require('fs').readFileSync('node_modules/three/package.json'));console.log(p.version, JSON.stringify(p.exports&&Object.keys(p.exports)))"

npm ls --depth=0
npm ls --all
npm ls three puppeteer-core

git check-ignore -v node_modules
git check-ignore -v node_modules/three/package.json
git check-ignore -v --no-index node_modules/foo.js
git ls-files --error-unmatch node_modules

git check-ignore -v --no-index template/02-blender/author.py.example
git check-ignore --no-index template/02-blender/author.py.example
git check-ignore --no-index template/02-blender/author.py
git check-ignore --no-index template/02-blender/whatever.py
git check-ignore -v --no-index template/02-blender/scene.py

git check-ignore -v --no-index template/02-three/timeline.json
git check-ignore -v --no-index template/02-three/parts.json
git check-ignore -v --no-index template/02-three/assets/scene.glb
git check-ignore -v --no-index template/02-three/assets/.gitkeep
git check-ignore --no-index template/02-three/assets/.gitkeep
for f in template/02-three/scene.js template/02-three/index.html \
         template/02-three/beats.json.example template/02-three/shots/s1.js.example; do
  git check-ignore -q --no-index "$f"; echo "$f ignored_exit=$?"; done

git status
git status --short
git status --short --ignored | wc -l
git log --oneline --follow -- package.json
git log --oneline --follow -- package-lock.json
git log --oneline --follow -- template/.gitignore
git log --oneline --diff-filter=A -- scripts/three/probe.mjs
git log --oneline --diff-filter=A -- template/02-blender/author.py.example
git diff --stat fdaeb31 HEAD -- package.json package-lock.json .gitignore template/.gitignore
git diff fdaeb31 HEAD -- package.json
find . -name package.json -not -path './node_modules/*' -not -path './.git/*'
ls -la template/02-three/
git ls-files template/02-three/
git ls-files template/02-blender/
```
