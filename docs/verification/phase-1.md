# Phase 1 — independent verification

**Verdict: PASS WITH NOTES.**

All three acceptance items in the plan hold, and determinism is stronger than the
contract demands (bit-identical PNGs, not just `maxdiff ≤ 1`). The notes are about the
*resume* contract being narrower than a plate operator would assume, and about one
metadata field that is wrong only when `--last` is overridden by hand — which is exactly
what acceptance item 2 does. Neither defect affects the pipeline's own invocation
(`--first 1 --last RENDER_FRAMES`, driven by `02_render_plate.sh`).

Verified at commit `31d9d4061693ec58cc849249ffe9e1f4f1af99fe`, Node v26.13.1, three
0.186.0, Google Chrome 158.0.8127.107. Phase 1 itself landed as `354014f`
(`feat(three): phase 1 — shared WebGL runtime + template`), with the guard-frame fix as
`e3bf25e`.

Everything below was run in this session; every quoted line is real output. No file
under `production/` was written; all render output went to `/tmp/opencode/p1-verify/`.

## Acceptance re-checked

| # | Acceptance item | Command | Quoted output | Result |
|---|---|---|---|---|
| 1 | Probe prints `NVIDIA GeForce GTX 1050 Ti`, not SwiftShader, exit 0 | `node scripts/three/probe.mjs; echo "exit=$?"` | `renderer: ANGLE (NVIDIA Corporation, NVIDIA GeForce GTX 1050 Ti with Max-Q Design/PCIe/SSE2, OpenGL ES 3.2)` / `vendor: Google Inc. (NVIDIA Corporation)` / `webgl2: ok` / `exit=0` | OK |
| 2a | 10 frames at 270×480, no error | `node scripts/three/render.mjs --scene production/kenapa-belakang-ac-jendela-panas-3js/02-three --out /tmp/opencode/p1-verify/a --first 30 --last 39 --width 270 --height 480 --port 8794` | `→ full: 10 frame(s) at 270×480 (ss=1, aa=1), 30 fps` / `done 10 frames in 0.7s` / `→ manifest: /tmp/opencode/p1-verify/a/manifest.json` / exit 0 | OK |
| 2b | All 10 files exist and are 270×480 | `ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=p=0 a/f_*.png` | 10 files, every one `270,480`; `ls f_*.png \| wc -l` → `10` | OK |
| 2c | No `window.__error` in the log | `grep -ci "error\|__error\|PAGEERR\|CONSOLE" render-a.log` | `0` (grep exit 1 = no matching line) | OK |
| 2d | Same frame rendered twice is identical, `maxdiff ≤ 1` | two runs of `--first 40 --last 40 --out b` / `--out c`, compared with PIL | `max per channel (R,G,B): ((0, 0), (0, 0), (0, 0))`, `pixels differing: 0 of 129600`; `sha256sum` equal (`7cc5824439ae…`) | OK (maxdiff 0) |
| 3a | `--resume` renders nothing when all frames exist | same command + `--resume` | `✅ resume: all 10 frames exist and the manifest matches. Nothing rendered.` exit 0 | OK |
| 3b | `--resume` renders exactly the one missing frame | `rm a/f_0034.png` then `--resume` | `→ resume: 1/10 frame(s) missing — 34…34` / `f_0034  1/1  13.89 fps` / exit 0; mtimes of `f_0033`/`f_0035` unchanged (`1796333396`), `f_0034` new (`1796333436`) | OK |

The 10-frame 270×480 run takes **0.7 s of render time** (2.1 s wall including Chrome
launch) on the GTX 1050 Ti, i.e. ~14 fps at 1/16 of the plate's pixel count.

## Determinism

Contract is `maxdiff ≤ 1`. Measured: **0, byte-identical**, in every case below.

Frame 40, 270×480, two separate `render.mjs` invocations (separate Chrome processes):

```
size (270, 480) (270, 480) mode RGB RGB
bbox of differences: None
max per channel (R,G,B): ((0, 0), (0, 0), (0, 0))
max over all channels: 0
pixels differing: 0 of 129600
7cc5824439aeb26f6f41bf01ae799dae7329c4206697a63195072420eee875eb  b/f_0040.png
7cc5824439aeb26f6f41bf01ae799dae7329c4206697a63195072420eee875eb  c/f_0040.png
```

Ten consecutive frames (30–39), two whole 10-frame passes into different dirs:

```
f_30: sha_equal=True maxdiff=0
…
f_39: sha_equal=True maxdiff=0
worst maxdiff across 10 frames: 0 | frames failing (sha unequal or maxdiff>1): []
```

Three harder cases, all 0:

- **Frame rendered inside a sequential pass vs alone** — `a/f_0031.png` (from the
  30–39 run) vs `solo31/f_0031.png` (single-frame run): `bbox=None`, maxdiff 0. So the
  rAF presentation loop and the previous frame's state do not leak into the next frame.
- **Frame 900 alone, rendered twice** (`d/`, `e/`): `bbox=None`, maxdiff 0.
- **Full plate resolution, 1080×1920, frame 900 twice**: `sha256` equal
  (`f50e8f9a86a9…`), `max_per_channel ((0,0),(0,0),(0,0))`, `bbox None`.

A sanity control, so "0" is not the diff function being broken: two *different* frames
differ — `seq f30 vs seq f31` gives `bbox=(58, 137, 194, 293)`,
`max_per_channel=((0, 78), (0, 75), (0, 85))`, `pixels_differing=7513`.

**Deviations from the plan's wording:** the plan says "frame ke-5 dan ke-5 yang
dirender ulang identik (`maxdiff ≤ 1`)". I measured 0, i.e. the ≤1 tolerance is simply
not spent. That is worth stating rather than assuming, because a 0 means the float path
is reproducible end-to-end (same GPU, same driver, same Chrome build, same three
revision). It does **not** promise cross-driver or cross-machine reproducibility, and I
did not test that.

## Resume

Three experiments, all with the same 10-frame range (30–39) at 270×480.

1. **All frames present, nothing to do:**

   ```
   ✅ resume: all 10 frames exist and the manifest matches. Nothing rendered.
   exit=0
   ```

   Chrome is never launched in this path — `render.mjs:351-354` exits before
   `puppeteer.launch()`, and `02_render_plate.sh:492-501` has a second, earlier guard
   that avoids even starting the server.

2. **One frame deleted (`f_0034.png`), then `--resume`:**

   ```
   → resume: 1/10 frame(s) missing — 34…34
   → resume: 1 frame(s) at 270×480 (ss=1, aa=1), 30 fps
      ANGLE (NVIDIA Corporation, NVIDIA GeForce GTX 1050 Ti with Max-Q Design/PCIe/SSE2, OpenGL ES 3.2)
      f_0034  1/1  13.89 fps  eta 0s
   done 1 frames in 0.1s
   exit=0
   ```

   Exactly one frame re-rendered. `stat` confirms the neighbours were untouched
   (`f_0033` and `f_0035` keep mtime `1796333396`; `f_0034` becomes `1796333436`).

3. **Manifest mismatch is refused, not silently accepted:**

   ```
   ERROR: --resume cannot continue: scene changed (f3a7a4275980 → 000000000000).
          The shell script should archive the old frames and do a full render.
   exit=1
   ```

   ```
   ERROR: --resume: no manifest at /tmp/opencode/p1-verify/noresume/manifest.json.
          Cannot confirm the existing frames match; do a full render.
   exit=1
   ```

   ```
   ERROR: --resume cannot continue: manifest marks the plate partial.
   exit=1
   ```

   ```
   ERROR: --range and --resume cannot be combined.
   exit=2
   ```

### Resume is narrower than it looks (deviation, `render.mjs:336-343`)

`--resume` compares only `scene_sha256`, `frames`, `fps`, `samples`, `partial`. It does
**not** compare `width`, `height`, `antialias`, `three`, `chrome` or `gpu`, and
`exists()` (`render.mjs:151`) only checks "file exists and size > 0". Two observed
consequences:

- **A differently sized resume splices a frame into an existing plate.** Same out dir,
  `--width 540 --height 960 --resume`:

  ```
  → resume: 1/10 frame(s) missing — 35…35
  → resume: 1 frame(s) at 540×960 (ss=1, aa=1), 30 fps
  ```

  Resulting plate: `f_0030 270,480`, `f_0034 270,480`, **`f_0035 540,960`**,
  `f_0039 270,480`, and `manifest.json` now says `"width": 540, "height": 960`. The
  manifest's own `width`/`height` describe only the last invocation, so nothing in the
  plate records that 9 of its 10 frames are a different size. `02_render_plate.sh`'s
  `manifest_matches()` (`02_render_plate.sh:172-184`) has the same blind spot: it checks
  `renderer/frames/fps/samples/partial/scene_sha256` and no dimensions. In practice the
  pipeline always re-renders the full range after a `PLATE_WIDTH` change, so this is a
  manual-operator footgun, not a production break — but it is not a guard.

- **`--antialias` is not part of the resume contract.** With a manifest doctored to
  `"antialias": 0` and `--antialias 1 --resume`, it printed
  `✅ resume: all 10 frames exist and the manifest matches. Nothing rendered.` The AA
  setting changes the composer's MSAA sample count (`index.html:265`), so those 10
  frames are not the frames the flag asked for.

- **A corrupt frame is trusted.** Overwriting `f_0038.png` with 400 bytes of
  `/dev/urandom` and running `--resume` printed
  `✅ resume: all 10 frames exist and the manifest matches. Nothing rendered.`
  (`file` on it says `data`). A frame truncated to 0 bytes *is* caught (experiment 2
  above: `truncate -s 0 f_0037.png` → `→ resume: 1/10 frame(s) missing — 37…37`),
  because `exists()` tests `size > 0`. Anything non-empty is accepted.

- **`--first/--last` are not checked either, only the count.** A plate rendered as
  1–10, then resumed with `--first 30 --last 39 --resume`, happily rendered 10 *more*
  frames: `→ resume: 10/10 frame(s) missing — 30…39`, leaving 20 PNGs in the directory
  and a manifest that claims `"first": 30, "last": 39, "frames": 10`. `FRAMES` is
  `LAST - FIRST + 1`, so two different windows of equal size look identical to the
  resume check.

None of these are reachable from `02_render_plate.sh`, which hardcodes
`--first 1 --last "$RENDER_FRAMES"` and only forwards `--resume` / `--range`
(`02_render_plate.sh:398-405`). I did not change anything; this is recorded as a note.

## Guard contract

`render.mjs:287-299`, verbatim:

```js
/**
 * Frame number -> absolute seconds.
 *
 * Frames 1..N are the film: frame 1 is t=0, frame N is the last video frame.
 * The guard frame (N+1) is rendered from t=0 as well, so it is identical to
 * frame 1 *by construction* (plan §3.1) instead of relying on the authoring to
 * land p=1 of the last shot on p=0 of the first. Rendering it at (N+1-1)/FPS
 * put it a whole frame past the end, which is a different pose, not the seam.
 */
function frameTime(frame) {
  if (frame === LAST && LAST > VIDEO_LAST) return 0;
  return (frame - 1) / FPS;
}
```

with `VIDEO_LAST = Math.round(Number(timeline.total) * FPS)` and
`LAST = Math.round(args.last ?? (VIDEO_LAST + 1))` (`render.mjs:279-280`).

**Why this is correct for the pipeline.** In the production path `LAST = VIDEO_LAST+1`
and `VIDEO_LAST = 1812` (`total 60.402 × 30`), so the guard (1813) takes the first
branch and renders `t = 0`. Frame 1813 is therefore *the same frame* as frame 1, not a
pose one frame past the end. End-to-end evidence, not just reading the source:

- `--dry-run` on the committed production: `frames 1813 (1–1813), 30 fps, guard 1813`,
  `video_frames=1812, guard_frame=1813`.
- Frame 1 and frame 1813 rendered separately at 270×480:
  `bbox=None max_per_channel=((0, 0), (0, 0), (0, 0)) max=0 pixels_differing=0`.
- The same at the real 1080×1920 plate: `sha256` identical (`ad8d24dde76a…`),
  `bbox None`.
- Control: frame 1812 vs 1813 differ (`max=108`, `pixels_differing=7180`), so the
  equality is not a flat/blank frame.

**Where the guard contract leaks (deviation).** The branch keys off `LAST`, i.e. the
*requested* last frame, not the timeline. When a caller overrides `--last` to something
below `VIDEO_LAST`, no frame in the range is `> VIDEO_LAST`, so the last frame is
rendered at `(last-1)/fps` — correctly, as a normal video frame — but the manifest still
labels it `guard_frame` and `video_frames = FRAMES - 1`. Observed on the acceptance-2
render (`--first 30 --last 39`):

```
"video_frames": 9,
"guard_frame": 39,
"last": 39,
```

while `f_0039` is *not* frame 1: `frame39 vs frame1: max 106 bbox (62, 143, 190, 289)`.
So for sub-range renders the word "guard" in `manifest.json` is wrong. The pipeline
never does this (`02_render_plate.sh` always passes `--first 1 --last RENDER_FRAMES`,
and `--range` only filters the loop, leaving `LAST` at `RENDER_FRAMES`), so the seam the
film is judged on is built correctly. A caller who renders a window by hand and then
reads `guard_frame` will be misled.

## Thin-loader claim

`index.html` is the same 337-line file in all three places, checked by hash:

```
c2aa65e4…  scripts/three/index.html
c2aa65e4…  template/02-three/index.html
c2aa65e4…  production/kenapa-belakang-ac-jendela-panas-3js/02-three/index.html
```

It does what the plan says:

- reads the timeline, no hardcoded film — `index.html:95`
  `const res = await fetch("./timeline.json", { cache: "no-store" });`
- imports the per-production registry, not a shot —
  `index.html:211` `const { shots } = await import("./scene.js");`
- builds one `THREE.Scene` + `makeComposer(...)` per timeline entry in a loop over
  `tl.shots` (`index.html:226-272`), and errors by name if a shot is missing
  (`index.html:216-224`);
- exposes the three globals — `index.html:282` `window.renderAt = (t) => {`,
  `index.html:290` `window.__meta = {`, `index.html:308` `window.__ready = true;`
  (initialised `false` at `:77`), plus `window.__error` (`:76`) and `window.__shotAt`
  (`:289`).

There is no film-specific identifier in the module except the example in an error
string (`index.html:213`, `s1: <module>`). Runtime confirmation of the globals and of
the shot split, from a live page:

```
"ready": true, "error": null, "renderAt": "function",
"meta": { "total": 60.402, "fps": 30, "w": 270, "h": 480, "ss": 1, "bufW": 270,
          "bufH": 480, "antialias": 1, "three": "186", "bg": 15330286,
          "shots": [ {s1 0+10.58}, {s2 10.58+9.56}, {s3 20.14+3.88},
                     {s4 24.02+13.04}, {s5 37.06+8.94}, {s6 46+14.402} ] }
"renderAt(60.4019)" -> {"shot":"s6","local":14.401899999999998,"p":0.9999930…}
"renderAt(60.402)"  -> {"shot":"s6","local":14.402,"p":1}
```

Two negative cases, to show the failure path is a named error and not a black frame:

```
// timeline.json absent
{"ready": false, "error": "Error: cannot read ./timeline.json next to index.html: HTTP 404 …"}

// timeline names s9, scene.js registers only s1
{"ready": false, "error": "Error: scene.js has no shot module for: s9 (timeline.json: s1, s9)"}
```

The missing-`timeline.json` message is slightly redundant (it repeats the 404 twice, once
in the wrapper and once from the stack), which is cosmetic.

Sizing contract also holds: at `w=270&h=480&ss=2` the page reports
`bufW: 540, bufH: 960` with canvas `540×960` backing store in a `135px×240px` CSS box, and
`render.mjs` writes a `270,480` PNG. So `SUPERSAMPLE` is real AA, not a bigger file.

## Template

`template/02-three/` follows the `.example` pattern `run.py --new` depends on
(`run.py:414-421` renames every `*.example` except `music.json.example`):

```
template/02-three/index.html
template/02-three/scene.js
template/02-three/beats.json.example
template/02-three/shots/s1.js.example
```

`scene.js:11` imports `./shots/s1.js`, and `s1.js` exists only as `s1.js.example` until
`--new` runs — so the template is *supposed* to fail as checked out, exactly as the brief
said. Both halves confirmed:

- **As committed:** `{"ready": false, "error": "TypeError: Failed to fetch dynamically
  imported module: …/tplasis/scene.js"}` (the 404 is on `shots/s1.js`, but Chrome
  reports the importing module). Not a silent blank frame — it lands in `__error`.
- **After the `--new` rename:** a copy of `template/02-three` with every `*.example`
  renamed, plus a 2-second `timeline.json`, rendered all 10 frames:
  `→ full: 10 frame(s) at 270×480 … done 10 frames in 0.7s`, every file `270,480`.
  Rendering frame 5 twice gave `max_per_channel ((0,0),(0,0),(0,0))`, `bbox None`.

`tests.test_run_new` (13 tests) passes, including
`test_template_copied_complete_and_name_filled`, which asserts a new production gets
`02-three/{index.html,scene.js,shots/s1.js,beats.json}` and no `SCENE=`/`SPP=` in
`job.env`. So the renamed file set is the one the test and `run.py` agree on.

## Deviations found

1. **Determinism is 0, not "≤ 1".** Reported above with the control that proves the
   comparator works. Not a defect; the plan's tolerance is simply unused.
2. **`--resume` does not validate `width`/`height`/`antialias`, and accepts any non-empty
   file as a frame.** Demonstrated: a 540×960 frame spliced into a 270×480 plate with
   the manifest rewritten to `540×960`; an `antialias 0→1` change ignored; 400 bytes of
   random data treated as a finished frame. `render.mjs:336-343`, `render.mjs:151`.
   The shell's `manifest_matches()` has the same gaps (`02_render_plate.sh:172-184`).
3. **`manifest.json` calls the requested `--last` frame the "guard"** even when it is
   below `VIDEO_LAST`. Observed `guard_frame: 39` / `video_frames: 9` for a 30–39
   render, while `f_0039` differs from `f_0001` by `max 106`. `render.mjs:279-284`,
   `render.mjs:296-299`, `render.mjs:533-534`. The pipeline path is unaffected.
4. **`--resume` does not check `first`/`last`, only the frame *count*.** A 1–10 plate
   resumed as 30–39 grew to 20 PNGs with a manifest claiming `first: 30, last: 39`.
   `render.mjs:340`.
5. **No automated coverage of the resume behaviour.** `tests/test_guard_frame.py`
   asserts the *source text* of `frameTime`, and `tests/test_render_plate_sh.py` tests the
   shell, but nothing executes `render.mjs --resume`; this document is currently the only
   evidence for acceptance 3. Same for determinism — nothing in `tests/` compares two
   frames.
6. **Plan text vs code, minor:** the plan's Phase 1 file list is exactly the eight files
   present, and `stage.js`/`rig.js` export more than the loader consumes
   (`plateColor`, `BLOOM_THRESHOLD`, `fitDistance`, `project`, `vm`, `VW`/`VH`) — the
   real exported API is as read above. No file in the plan's list is missing.
7. **A note on the template's error surface:** a missing shot module in the template is
   reported by Chrome as a failure to import `scene.js`, which could send a reader to
   the wrong file. `window.__error` still names the real cause once `scene.js` loads.

## What I could not verify

- **The full 1813-frame plate at 1080×1920.** Forbidden by the brief (no full render,
  nothing into `03-plate`). I rendered single frames and a 10-frame 270×480 window, and
  one frame at full 1080×1920 twice. Per-frame cost at full res was ~1.7–1.9 s
  *including* a Chrome launch, so the documented ~7 min for 1813 frames is plausible but
  not measured here.
- **`check_loop.py` on a real plate.** Needs all N+1 frames plus the encoder path; I
  could not run it. The guard/frame-1 equality it would check is verified directly above
  at both resolutions.
- **`02_render_plate.sh` and `run.py` stage 4 end-to-end.** Not run (brief forbids
  `run.py`). Preflight, server reuse, archive/`partial` logic were read, not executed.
- **Cross-process/power-cycle reproducibility.** All renders here shared one Chrome
  build, driver and GPU session. maxdiff 0 is evidence of within-session determinism
  only.
- **The SwiftShader refusal path.** I could not make this machine fall back to a software
  renderer, so `probe.mjs`'s failure branch (`probe.mjs:81-85`) and `render.mjs:493-495`
  are read, not observed.
- **Pace, composition, feel** — not measurable here; stills were not opened, per the
  repo rule that images are read through the image-reader subagent, and Gate 2 belongs to
  the human.

## Commands run

All from `/home/malik/Projects/motion-graphics-pipeline`, scene
`production/kenapa-belakang-ac-jendela-panas-3js/02-three` abbreviated `<SCENE>`, output
root `/tmp/opencode/p1-verify/`.

```
node scripts/three/probe.mjs; echo $?
PORT=8794 node scripts/three/server.mjs &            # pid 293881 (node 293886)
node scripts/three/server.mjs --check --port 8794

# acceptance 2 — 10 frames
node scripts/three/render.mjs --scene <SCENE> --out …/a --first 30 --last 39 \
  --width 270 --height 480 --port 8794
for f in …/a/f_*.png; do ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height -of csv=p=0 "$f"; done
grep -ci "error\|__error\|PAGEERR\|CONSOLE" …/render-a.log

# determinism — same frame twice, separate out dirs
node scripts/three/render.mjs --scene <SCENE> --out …/b --first 40 --last 40 \
  --width 270 --height 480 --port 8794
node scripts/three/render.mjs --scene <SCENE> --out …/c --first 40 --last 40 \
  --width 270 --height 480 --port 8794
sha256sum …/b/f_0040.png …/c/f_0040.png
.venv/bin/python -c "from PIL import Image, ImageChops; …"   # maxdiff per channel
# plus: 10-frame pass repeated into det1/ det2/; f31 alone; f900 twice; f900 @1080x1920 twice

# guard frame
node scripts/three/render.mjs … --out …/guard-1    --first 1    --last 1
node scripts/three/render.mjs … --out …/guard-1812 --first 1812 --last 1812
node scripts/three/render.mjs … --out …/guard-1813 --first 1813 --last 1813
node scripts/three/render.mjs … --out …/g1080-1     --first 1    --last 1    --width 1080 --height 1920
node scripts/three/render.mjs … --out …/g1080-1813  --first 1813 --last 1813 --width 1080 --height 1920
node scripts/three/render.mjs … --dry-run --width 270 --height 480      # frames 1813, guard 1813

# resume
node scripts/three/render.mjs … --out …/a --first 30 --last 39 --width 270 --height 480 --resume   # nothing to do
rm …/a/f_0034.png && node … --resume                                                                # 1 frame
truncate -s 0 …/a/f_0037.png && node … --resume                                                     # 0-byte caught
head -c 400 /dev/urandom > …/a/f_0038.png && node … --resume                                        # corrupt = trusted
node … --resume --scene-sha 000…000                                                                 # exit 1
node … --resume --scene-sha … --width 540 --height 960                                              # spliced
python - <<'PY'  # doctor manifest antialias=0 / partial=true, then --resume
node … --first 30 --last 39 --resume   # over a 1–10 plate → 10 more frames
node … --range 2-3 --resume                                                                         # exit 2

# thin loader, template, page API
node --input-type=module -e '…puppeteer… window.__meta / renderAt / __shotAt…'
sha256sum scripts/three/index.html template/02-three/index.html production/*/02-three/index.html
# template copy with *.example renamed + 2 s timeline.json, served on :8795, 10 frames
node scripts/three/render.mjs --scene /tmp/opencode/p1-verify/tpl --out …/tpl-out \
  --first 1 --last 10 --width 270 --height 480 --base-url http://127.0.0.1:8795/tpl/index.html
node scripts/three/still.mjs --scene <SCENE> --at 0,30 --out …/stills --prefix s \
  --width 270 --height 480 --port 8794
.venv/bin/python -m unittest tests.test_run_new -v
.venv/bin/python -m unittest tests.test_guard_frame -v
git status --short

# cleanup
pkill -f scripts/three/server.mjs
kill 300269        # python http.server :8795
ss -ltnp | grep 879        ->  ports 879x free; no stray node/python server
```

Ports: `8787` was left alone (unrelated service). The verification server ran on `8794`
and the throwaway template server on `8795`; both are stopped and `ss` shows no listener
on `879x` afterwards.
