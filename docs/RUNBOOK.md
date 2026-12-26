# RUNBOOK — technical reference

For the AI operator. Operating rules: `AGENTS.md`. Per-stage steps: `TUTORIAL.md`. All paths are relative to the repo root. `python` = `.venv/bin/python`.

## 1. Principles

| Principle | Consequence |
|---|---|
| **Deterministic** | Frames come from shot code + data, not a video generator. Same input → same frame; the `three`/Chrome versions are recorded in `manifest.json`. |
| **Single process** | One Chrome/WebGL2 plate render on the baseline GTX 1050 Ti 4 GB; Blender only authors. No cloud render service by default (a manual cloud GPU VM is a portability workaround), no parallel render. |
| **Audio first** | Stage 2 before 3–4. Plate duration comes from `words.json`, not a guess. |
| **Plate and overlay are separate** | Wrong caption → re-render the overlay (seconds), not the plate (minutes). |
| **Human gates** | AI measures numbers, stills, and logs. The human listens, watches, decides. |
| **Single source of numbers** | `job.env` + `words.json` via `scripts/jobcfg.py`; do not hardcode FPS/duration/frames. |
| **No auto-post** | Only the final file approved by the human gets posted. |
| **No CTA in the film** | No follow/like/subscribe in the narration/film; the posting caption may ask a question. |
| **Open-source models** | The main object comes from CC0/CC BY/Public Domain; local cache + checksum, not a cloud render. Credit goes into the caption. |

## 2. Data flow

```mermaid
flowchart LR
  J["job.env"] --> C["jobcfg.py"]
  W["words.json + script.json"] --> C
  C --> S["02-three shots"]
  C --> O["build.py"]
  W --> S
  W --> O
  A["storyboard.md"] -->|reference for writing| S
  G["scene.glb + parts.json"] --> S
  T["timeline.json"] --> S
  P["plate.mp4"] --> O
  L["labels.json"] --> O
  O --> H["index.html"]
  H --> V["film-silent.mp4"]
  N["narration-clean.wav"] --> M["06_finalize.sh"]
  V --> M
  M --> F["film-final.mp4 + version"]
```

| Stage | Input | Output | Check |
|---|---|---|---|
| 1 | approved topic | `01-research/narration.txt`, `facts.md`, `storyboard.md` (detailed beats), `caption.txt`, `spelling.json`, `labels.json` | `check_narration.py`, `check_storyboard.py` |
| 2 | narration, spelling | `narration.wav`, `narration-clean.wav` (old take kept as `*.backup-N.wav`), `words.json`, `script.json` | Gate 1 |
| 3 | `models.json` cache, `words.json` + `beats.json` | `02-three/assets/scene.glb`, `02-three/parts.json`, `02-three/timeline.json` | `check_parts.py`, `three_timeline.py`, `qa_three.py` |
| 4 | `02-three/` + `timeline.json` (render N+1) | `03-plate/f_*.png` (1..N+1; N+1 guard), `manifest.json` | `qa_frames.py`, `check_loop.py` |
| 5 | PNG frames | `plate.mp4` (N frames; guard N+1 not encoded) | `check_loop.py` |
| 6 | `words.json`, narration, plate, labels, optional music | `index.html` | `check_labels.py`, `hyperframes lint` |
| 7 | `index.html`, plate | `film-silent.mp4` | — |
| 8 | `film-silent.mp4`, audio, caption | `film-final.mp4`, versions, phone, `cover.jpg`, `caption.txt`, `history.md` | `qa_final.py` |

`film-silent.mp4` is deleted after mux (unless `KEEP_SILENT=1`). The main version is a hardlink without re-encoding; phone is 720×1280 H.264 CRF 23, AAC 128k, `+faststart`. `-nomusic.mp4` is only made when there is a music bed.

## 3. Numeric limits

| Item | Target | Fail / note |
|---|---|---|
| Final duration | **58–60 s normal** | 60–75 s = WARN (slower explainer); 75–90 s = WARN + explicit human approval; >90 s = FAIL. |
| Narration | **150–158 words** | **>165 = FAIL**; 140–149 and 159–165 = WARN in `check_narration.py` but still outside the target. |
| Narration structure | sentence 1 = known daily fact; sentence 2 = the one core question; last sentence = a hanging fragment completed by sentence 1 | `check_narration.py` WARN, read at Gate 0; the human judges whether the fact is familiar and the loop lands. |
| Narration source | `01-research/narration.txt` is the single source; inline TTS tags (`[serious]`, `[pause]`) live in the same `S01\|` lines | Tags are lowercase English, inline only, with a space after the tag. Only tag-supporting TTS requests (HeyGen `heygen/...` and Fish Audio `fish-audio/...`) see them; `words.json`, captions, labels, and `script.json` strip them. Default OpenRouter TTS is Fish Audio S3 Pro `:free` (Toren) with `zyphra-textnorm` (`id`) normalization. |
| Karaoke caption | max **6 words / 34 characters** | Checked at build and Gate 3, not a separate numeric gate. |
| Loudness | **−16 LUFS ±1** | `qa_final.py` ±1 LU; `06_finalize.sh` tighter ±0.5 LU. |
| True peak | **≤ −1.5 dBTP** | Above the limit = FAIL; fix the source, do not raise the threshold. |
| Frame rate | **30 fps** | Anything other than 30/1 = FAIL. |
| Resolution | **1080×1920** | Anything else = FAIL. |
| Safe area | top 10% = 192 px; bottom 20% = 384 px | Critical text must not sit in the platform UI area. |
| Default caption | `CAPTION_BOTTOM=300` | The caption is still in the UI area (15.6% from the bottom). A human-approved exception, not a full safe area. |
| Audio | default: no music, label SFX + punchline (`SFX_DEFAULT=1`); music is opt-in | `music.gain_db` max **−18 dB**; assets are not committed; a missing SFX anchor = hard failure. |
| Narrator | one voice, one request | Max 2 takes without approval. |
| Audio loop gap | tail ≈**0.30 s** after the last heard word (head silence stays) → gap ≈**0.6 s**, about one sentence gap | No script; measured by hand on `film-final.mp4` (RMS 20 ms, −45 dBFS). Under ≈0.27 s the loop-out fade starts on the last word. See §6.14. |

Note: `check_narration.py` hard-fails words >165 and estimated duration >90 s; `--strict` also fails CTA/opening/numbers without a source. The structure check (fact → question → hanging loop) is a WARN, not a fail. The contract is 150–158 words and 58–60 s normal / 60–75 s warn / 75–90 s long with explicit human approval; do not use the script thresholds as permission. The normal pace is ~154 WPM (edge-tts `--rate +15%`); a slower natural pace is allowed in the warn band. Do not speed up a take that is already ≤75 s.

## 4. Gates and exit codes

| Gate | Tools | Human |
|---|---|---|
| 0 | `check_narration.py`, `check_storyboard.py`, `CHECKPOINTS.md` | Approve the topic, facts, detailed storyboard, label plan, caption, spelling. For each beat, make sure you can picture: objects, motion, illustration, the moving part, camera, and surrounding objects. Read the WARNs, not just the verdict. `check_labels.py` follows before stage 6. |
| 1 | ear + `ffprobe` + `words.json` | Listen on a phone; check pace, spelling, pauses; approve `words.json`. |
| 2 | `check_parts.py`, `qa_three.py`, `check_loop.py` | Open `06-output/qa/preview/contact-sheet.jpg` + 3–5 stills; check composition, camera, crops, safe area. Read the `seam`: frame 1 vs N+1 must be equal, velocity must be continuous. Camera travel, jumps, flash peaks and HUD children are human-only. |
| 3 | `check_labels.py --strict`, `hyperframes lint/preview` | Check labels/anchors, caption not overlapping, 3-second test render. |
| 4 | `qa_final.py`, `ebur128` | Watch twice; check hook, tempo, loop, numbers, caption, cover, loudness/format. |

Before presenting Gates 0, 2, and 3, the main agent runs the pre-gate judge
loop (`judge-gate0`, `judge-gate2`, or `judge-gate3` subagent; protocol
`prompts/AI_JUDGE.md`, default max 5 rounds, more only with explicit human
approval): fresh judge subagent writes the round JSON directly → main agent
reads/validates and triages → owner fix → re-run deciding check → re-judge.
Rounds are written to `06-output/judge/gate<G>-r<N>.json` (gitignored); every
judge JSON includes `keyakinan_lanjut` (0–100% confidence to proceed on the
evidence given). When the loop stops, the human decides: approve the gate,
continue the next round based on the latest `saran`, or make a manual
correction. The judge is advisory; Gate 1 (human listening) and Gate 4 (human
watching) have no judge, there is no final AI score, and the human still
decides every gate.

| Tool | Exit 0 | Exit 1 | Exit 2 |
|---|---|---|---|
| `check_narration.py` | PASS (WARN keeps 0) | there is a FAIL | — |
| `check_storyboard.py` | PASS (WARN keeps 0) | there is a FAIL | — |
| `check_parts.py` | every part/pivot/anchor valid | a contract FAIL | — |
| `qa_three.py` | pass | critical still (or advisory with `--strict`) | still.mjs/Chrome could not run |
| `check_labels.py` | pass | there is a FAIL | — |
| `qa_frames.py` | finished; suspects may exist, critical blocks encoding | input frames missing | — |
| `check_loop.py` | frame 1 vs guard N+1 within tolerance | guard differs/missing (or warning with `--strict`) | jobcfg failure |
| `qa_final.py` | PASS, PASS (partial), or WARN | FAIL | — |

`qa_final.py` does not run `--sync`/`--colour` by default. Without both, the verdict is `PASS (partial)`; write "not checked", not "pass".

## 5. Quick verification

```bash
# Gate 0
python scripts/check_narration.py --production production/<slug> --strict
python scripts/check_storyboard.py --production production/<slug> --strict

# Labels (after words.json, before stage 6)
python scripts/check_labels.py --production production/<slug> --strict

# Gate 2
python scripts/check_parts.py --production production/<slug>
python scripts/qa_three.py --production production/<slug> --strict
python scripts/check_loop.py --production production/<slug> --range 1-B   # must include frame 1

# Before encoding
python scripts/qa_frames.py --production production/<slug>
python scripts/check_loop.py --production production/<slug>

# Music (optional; check the schema without assets)
python scripts/music.py validate --production production/<slug> --allow-missing

# Full Gate 4
python scripts/qa_final.py --production production/<slug> --sync --colour

# Other
bash tests/selftest.sh
bash scripts/check_secrets.sh
python scripts/jobcfg.py --production production/<slug> --key DUR
python scripts/jobcfg.py --production production/<slug> --key FRAMES
```

## 6. Pitfalls

### 6.1 `words.json` schema

- `words.json` is always an object `{dur, offset, tail, sentences, words}`; every word has a `sid`.
- `align_captions.load_words()` returns `(words, meta)`; `transcript_tokens()` needs a **word list**, not an object.
- `cues.Cues` uses `sentences` from `words.json` or `script.json`; a missing anchor is a hard failure.
- Do not hand-edit `words.json`; rerun TTS/alignment.

### 6.2 HyperFrames

- Render from `05-overlay/`, not the root, so `assets/plate.mp4` and `assets/vendor/gsap.min.js` resolve.
- `run.py` uses the `hyperframes` binary on PATH; if it is missing, `npx hyperframes`.
- `npx` may download a different version; record the version in the report.
- Lint warnings `nested_structure_needs_subcomposition`/`timeline_track_too_dense` are advisory; errors are still fixed.
- Totally black render: check `tl.seek(0)` and `paused: true`.

### 6.3 `loudnorm` falling back to Dynamic

- `06_finalize.sh`: two-pass loudnorm + `alimiter`; target I −16, TP −1.5, LRA 11; tolerance ±0.5 LU.
- Source TP above the target → loudnorm is not linear and uses **Dynamic** mode.
- Retry: limiter 0.84, then 0.79 + volume correction. Still failing = exit 1; do not loosen the threshold.
- The mode and result are recorded in `qa/loudness.txt`.

### 6.4 Scene hash changed → `--force`

- `--resume` matches `scene_sha256`, frame count, fps, samples, width, height, antialias, first, last, `renderer: "three"`, and `partial=false`.
- A frame only counts as present if it is a complete PNG ending in IEND whose IHDR matches the plate size; a truncated frame or a frame from another size/anti-aliasing setting is re-rendered and named in the log.
- The hash covers every `.js/.mjs/.html/.json` under `02-three` plus the GLB named by `parts.json`. Editing a shot, the timeline, or the GLB changes it.
- TTY asks for confirmation; non-TTY stops. Previous frames are archived to `03-plate.old/<utc>/`.
- `--clean-old --force` is the only way to delete.

### 6.5 `--resume` checks frame integrity, not frame content

- `--resume` rejects a frame that is truncated, or whose width/height is not the plate's: it is re-rendered with a log line naming it. This is the resume case, so it repairs rather than aborts.
- It still does not judge what the frame *shows*. A frame that is a valid PNG of the right size but black or wrong is metadata-invisible; that is `qa_frames.py`'s job.
- `qa_frames.py` checks every near-black frame (`dark_ratio ≥ 0.98`, `mean ≤ 16`) = critical; neighbour differences = advisory.
- Fix the range with `02_render_plate.sh --range A-B`. If the manifest matches this scene, the plate stays encodable (only the window is new) — re-run `check_loop.py` then encode. It is marked `partial=true` only when it would mix scenes; then a full render is required.

### 6.6 Temporary files and `.venv`

- `06_finalize.sh` writes `.film-final.tmp.mp4` and `.loudnorm-*.log`; `trap` removes them.
- `render.mjs` writes `03-plate/.manifest.json.tmp.<pid>` then renames it, so a crash never leaves a half manifest; `qa_frames.py` uses `03-plate/.qa-cache.json`.
- In a worktree, the `.venv` symlink shows as `?? .venv`; do not `git add`.
- `RuntimeWarning: Unexpected value in sys.prefix` when calling `../../.venv/bin/python` on Python 3.14 = a path warning, not a failure.
- Check `git status --short --ignored` before committing; do not commit `.DS_Store`.

### 6.7 `--production` meaning is not uniform

- `check_parts.py`/`three_timeline.py`/`qa_three.py`/`check_loop.py`: use `prodpaths.production_root()`; a non-absolute `--production` is tried against the repo root, then cwd. `--production production/<slug>` from the root or `--production .` from the production folder both work.
- `qa_frames.py`: relative to **cwd** (`--production .` from the production folder).
- `check_labels.py`/`qa_final.py`: via `prodpaths.production_root()`; a non-absolute value is tried against the repo root then cwd.
- `overlay_engine.py`: a non-absolute value is only tried against the **repo root**; do not use `--production .` from the production folder.
- Safe: run from the production folder without `--production`, or from the root with `--production production/<slug>`.

### 6.8 Labels and caption

- Labels come from `01-research/labels.json` + word anchors; not hardcoded seconds.
- A missing anchor = FAIL; `check_labels.py --strict` before stage 6.
- Caption from `words.json` + `overlay_engine.make_chunks` (6 words/34 characters). Blocks never cross a sentence and never end on a conjunction/preposition. `qa_final.py` checks position/presence in the band, not the word count.
- `overlay_engine.report_safe_area()` is info only, not a gate.

### 6.8.1 House style: silver plate, gold spoken word, full-word chips

Changed after the first film (v2 window). A production created before this
change must be updated before stage 6; the failures are deliberate, not bugs.

| Surface | Rule | If an old production still has the old value |
|---|---|---|
| Plate | Bright silver `#e9ebee` (`stage.COL_BG`, pre-compensated through the inverse ACES curve at `TONE_EXPOSURE = 1.4`); floor is a `ShadowMaterial` plane. | Re-render the plate (stage 3–5). The overlay alone cannot change it. |
| Plate with custom exposure | `TONE_EXPOSURE` in `scripts/three/stage.js` is the only exposure knob; `plateColor()` solves the linear value that ACES maps back to `#e9ebee`. A diffuse wall can still clip on the lit side; measure a still, not the recipe. | Recalibrate `stage.apply`/material with a still before the full render. |
| Caption colour | Unspoken word bronze `#a97142`, spoken word gold `#e8b923`, 6 px obsidian stroke. | Overlay only (stage 6–7), no re-render. |
| Caption blocks | Never cross a sentence, never end on a conjunction/preposition. | Overlay only; rebuild `index.html`. |
| Card | `ok.text_card(...)` is title + description. `kicker=`/`kicker_style=` raise `TypeError`. | Delete the `kicker=` argument and, if useful, move the words into `title`/`description`. |
| Chip | Whole word in `text`; `oe.chip(text, color, ink, size=None)` auto-sizes. `letter`, `chip-wrap`, `chip-lg` are gone. | `check_labels.py` now FAILs any chip carrying `letter` (exit 1 even without `--strict`). Delete the field, keep `text`, make `name` equal `text` or drop it. |


### 6.9 Music and SFX

- A new production (`SFX_DEFAULT=1`) has no music, but has default SFX:
  a tick at every label + a thump on the last sentence. Cues are written to
  `05-overlay/music.json` by `scripts/sfx_default.py` when that file does not
  exist yet; edit the file to change/disable the cues.
- `SFX_DEFAULT=0` prevents default cues from being created. Delete `music.json` (and set
  `SFX_DEFAULT=0`) for narration only; `-nomusic` is not created.
- Assets in `assets/music/` and `assets/sfx/` are not committed (license). The local
  kit is in `template/05-overlay/assets/sfx/` (gitignored); its provenance is
  in that folder's README. Do not copy the kit into a public repo: the Mixkit
  license forbids redistribution as a template/stock.
- `sfx[].anchor` accepts `"SID"` (start of sentence) or `"SID word"`; via
  `scripts/cues.py`; a missing anchor = hard failure.
- Loudness is measured on the mix; `-nomusic` is measured separately. If it is identical to the master, finalization ERRORs.

### 6.10 3D models and licenses

- Metadata is required in `01-research/models.json`; the cache in `02-blender/assets/models/<id>/` is not committed.
- Accepted licenses: CC0, CC BY 4.0/3.0/2.5, Public Domain. NC/ND/SA are rejected.
- Poly Haven glTF needs `includes` (`.bin` + textures); otherwise textures are missing/pink.
- `kit.model()` normalizes the scale and base to z=0. `size` = the longest side, not a raw scale.
- A checksum (`sha256`/`md5`) is recommended; a changed file = `prepare` fails.
- Finalization writes `06-output/model-credits.txt` and a credit block in the caption before the hashtags. Do not remove it.

### 6.11 Brand words

- The word `bedah` and its derivatives are forbidden in the narration, caption, labels, cover, and 3D text.
- Every production has `BRAND_GUARD=1`; `run.py` and `06_finalize.sh` reject that word.
- `check_brand.py -p production/<slug>` can be run manually; `report.md`/`history.md` are not scanned because they are historical.

### 6.12 Scene loop: render N+1, encode N

There is no other loop mode. Every production uses a cyclic scene:

- `FRAMES` = N = duration × fps (the frames that are watched). `RENDER_FRAMES` = N+1.
- `render.mjs` renders frames `1..N+1` by default (`--last` defaults to
  `round(total × fps) + 1`). Do not shorten it to N: the guard disappears and
  encoding refuses.
- Frames `1..N` are encoded with `-frames:v N`; frame `N+1` is the guard and
  never enters the video. The N→1 step is therefore the same as N→N+1.
- The guard is rendered at **`t = 0`**, so it is identical to frame 1 by
  construction. `tests/test_guard_frame.py` pins that mapping; rendering it at
  `(N+1−1)/fps` put it a frame past the end (frame 1 vs guard `max 36` on a real
  film).
- `check_loop.py` compares frame 1 vs N+1 with tolerance max 4, mean 0.10,
  p99.9 2.0. WebGL output is not guaranteed byte-identical across GPUs/drivers
  (the proof production measured `max 0`); do not switch to a hash. `--range A-B`
  reads a sample before the full render.
- The shot code's job is the same contract the old scene had: cyclic in value
  **and** velocity, so `p=0` and `p=1` agree in both. A push-in then pull-out
  returns to the initial value but reverses the velocity → it feels stopped.
  Use a curve like `sin(2*pi*p)`.
- `qa_three.py` checks the pixels the renderer actually produced (stills), not a
  scene file: near-black, size, colour grid. Camera travel/jumps/flash are human.
- The overlay no longer has a still-frame loop; `loop_out()` only clears
  content (fade + reset progress) before the last video frame. Plate encoding
  removes old still assets if they are still in `05-overlay/assets/`.
- Old productions do not need migration; a full re-render produces the guard.

### 6.13 WebGL plate pitfalls

- **Port 8787 taken.** `02_render_plate.sh` and `qa_three.py` try 8787 → 8797 and
  only reuse a server that answers `/scripts/three/index.html` with this repo's
  loader. A foreign service on the port is skipped, not shared.
- **Chrome version / sandbox.** `render.mjs` launches the system Chrome
  (`$CHROME`, default `/usr/bin/google-chrome`) with `--no-sandbox` and
  `--use-angle=gl-egl`. On a host where the sandbox is the problem, that flag is
  already set; if Chrome is missing, `run.py` stops at the prerequisite check.
- **GPU preflight false on llvmpipe.** `probe.mjs` exits 1 when WebGL2 is missing
  or the renderer string matches `swiftshader|llvmpipe|software`. A software
  fallback renders 10–50× slower; fix the driver/ANGLE flags, do not bypass the
  check.
- **`node_modules` missing.** The page resolves `three` from
  `node_modules/three`; `render.mjs` imports `puppeteer-core`. Run `npm install`
  at the repo root. `run.py` names both when stage 4 is selected.
- **A scene outside the repo cannot be served.** `server.mjs` is rooted at the
  repository and `render.mjs` refuses a `--scene` with `..` in its relative path.
  Keep `02-three/` inside `production/<slug>/`.
- **`--resume` invalidated by a scene hash change.** Editing a shot, the
  timeline, `parts.json`, or the GLB changes `scene_sha256`; the shell archives
  the old frames and re-renders (TTY asks first).
- **Blank screenshot.** Headless Chrome can capture a cleared WebGL buffer;
  the loader re-renders the same `t` every animation frame and `still.mjs`
  renders each still twice. `preserveDrawingBuffer: true` is set for the same
  reason. Do not remove either.
- **`window.__error`.** A missing `timeline.json`, a missing shot module, or a
  `build()` that does not return `{ cam }` lands there, and `render.mjs` prints
  it before failing. Check that first, not the PNG.

### 6.14 Audio loop gap: the seam the picture does not show

`check_loop.py` only proves the *picture* is cyclic. The **audio** seam is
measured separately, and it is what the ear hears when the film loops:

    audio gap (loop) = head silence + tail silence
    tail silence     = natural tail of narration-clean.wav (after the last
                       heard word) + TAIL + one frame of rounding

Measured on the two finished films (RMS 20 ms, −45 dBFS, on `film-final.mp4`,
not on `words.json`):

| Film | head | tail | **loop gap** | frames |
|---|---:|---:|---:|---:|
| Film A | 0.30 s | 0.59 s | **0.89 s** | 27 |
| Film B | 0.28 s | 0.51 s | **0.79 s** | 24 |

Both are ~2.5× the median gap between two sentences inside the same film
(0.29 s Film A, 0.34 s Film B), and both last sentences are a hanging fragment completed
by sentence 1, so the seam should read as one sentence, not as a pause. Where the
time comes from (Film A example, total 60.40 s): 0.30 s head + ~0.20 s natural tail
of the WAV + 0.40 s `TAIL` + frame rounding. Film B: 0.28 s head + ~0.11 s natural
tail at −45 dBFS + 0.40 s `TAIL` + rounding — "ketika…" fades slowly, so at
−35 dBFS the same tail reads ~0.31 s and the gap ~0.99 s.

Reading `words.json` alone understates the gap: `first.start` is `0.000` while
the voice starts at 0.28–0.30 s, and `last.end` is Whisper's word end, not the
end of audible speech. Measure the file.

Decision for the next production (human, 4 Dec 2026):

- **Keep the head silence.** It frames the hook; do not trim the start of the
  narration.
- **Trim the tail**: remove the trailing silence of `narration-clean.wav` after
  the last heard word (keep ~0.05 s), and lower `TAIL` to ≈0.25. That alone takes
  the Film A example from 0.89 s to ≈0.60 s (head 0.30 + tail ≈0.30), inside the
  normal duration band.
- **The tail has a floor of ≈0.30 s.** Two things compete for it. Per block,
  `caption_clips()` keeps a caption alive until `last word end + 0.24`;
  `loop_out()` then fades `.caption, .card, …` over 0.22 s ending 0.05 s before
  the end, i.e. it starts at `total − 0.27`. So under ≈0.30 s the last caption
  is faded 0.03 s after its word instead of lingering 0.24 s, and below 0.24 s it
  is cut while the last word is still on screen. Going lower is a
  caption-contract change (shorten the fade, review a still at Gate 3), not a
  `TAIL` tweak. Realistic target: ≈0.30 s tail on top of the 0.28–0.30 s head —
  loop gap ≈0.60 s, down from 0.79–0.89 s. Anything below 0.27 s needs a separate
  `loop_out(fade=…)` decision.
- `silenceremove` in `04_tts_align.py` uses `stop_periods` only, so it never
  touches the start or the end of the file; this is a new step, not a flag.
- Any duration change re-aligns `words.json` and re-renders the whole plate
  (1812 frames + guard). Do not patch a finished film's audio only: the overlay,
  the caption blocks and the SFX anchors all follow `words.json`.
- Keep the punchline thump legal: it starts with the last sentence (S15), not at
  `total`, so a shorter tail does not truncate it. Re-check if a future cue is
  anchored to `END`.

## 7. Symptom → check

| Symptom | Check first |
|---|---|
| Duration differs from `job.env` | `jobcfg --key DUR/FRAMES`; `words.json` (`dur/offset/tail`); frame count; `ffprobe`. |
| Narration passes the word count but the duration looks odd | `check_narration.py --json`; pace is only an estimate; the final duration is from `ffprobe`. |
| Hook object does not return at the end | `check_storyboard.py --strict`; the last beat in `storyboard.md` must mention the camera/pose returning to the first frame (`loop_pose`); a still around `total − 0.5 s`. Guard N+1 is not encoded, so the last video frame is N, not a still. |
| A beat feels different from the Gate 0 picture | `check_storyboard.py --strict`; re-detail that beat in `storyboard.md` (objects, motion, illustration, moving part, camera, surroundings); ask for human approval before rendering. |
| Caption late/early | `words.json`, `script.json`/`sentences`, `labels.json` anchors, `check_labels.py --strict`. |
| Caption cropped | `qa-final.json` → `caption_crops`; `CAPTION_BOTTOM`; human still review. |
| `caption_crops` WARN `after-disappear` | The `silence` probe must sit after the last caption's fade. It used to be computed from the last word *midpoint*, which landed inside the fade and produced a false positive on a correct film (fixed: the probe now uses the real end of speech and requires a 5-frame window, otherwise the control is skipped with a note). If it still fires, the caption really is visible after the narration — check the last block in `05-overlay/index.html`. Do not change the band or the threshold. |
| Loudness fails | `qa/loudness.txt`: source TP, mode, limiter, result. |
| True peak > −1.5 dBTP | Limiter retry in the log; fix the source, not the threshold. |
| Black/suspect frame | `qa_frames.py`, `scan.json`, crops; then `02_render_plate.sh --range A-B`. |
| Guard N+1 missing / encoding refuses | `jobcfg --key RENDER_FRAMES`; `render.mjs --dry-run` (last = total×fps + 1); manifest `last`; `check_loop.py`. |
| Loop feels like it stops at the seam | `check_loop.py` compares the N→1 step vs 1→2; fix the curve in the shot (`sin(2*pi*p)`, cyclic value + velocity), do not patch with a still. |
| Loop pauses too long between the last word and the first | Measure `film-final.mp4` (RMS 20 ms, −45 dBFS): head + tail silence = the audio loop gap. `check_loop.py` does not test audio. See §6.14; the fix is the tail (`narration-clean.wav` trailing silence + `TAIL`), not a cut of the head. |
| Composition/camera wrong | `qa_three.py` stills + `06-output/qa/preview/contact-sheet.jpg`; the human checks travel/jumps/crops. |
| Plate renders blank/black | `node scripts/three/probe.mjs` (GPU preflight); `06-output/logs/server.log`; `window.__error` in the render log; `parts.json`/`timeline.json` 404. |
| Blender too old / stage 3 preflight fails | Install the default Blender 5.3.1 and put it first on `PATH` (`blender --version`); the preflight rejects older builds. |
| 3D model missing/pink texture | `model_kit.py prepare`; check glTF `includes`; `sha256`/`md5`. |
| Model giant/tilted | `kit.model(size=...)`; `rotation` in radians; check the bounding box. |
| Caption has no model credit | `models.json` empty, `credit: false`, or the block already exists; check `model-credits.txt`. |
| Brand guard rejects | Replace the word `bedah` with dibongkar/dibuka/dijelaskan; check `check_brand.py --json`. |
| `--resume` leaves a broken frame | A truncated/wrong-size PNG is now re-rendered; a valid-but-black frame is not, so scan with `qa_frames.py` and `--range`. |
| `--resume` refuses | Hash, size, fps, antialias or frame range changed; check the stills, then `--force`/`--range`. |
| Overlay totally black | `tl.seek(0)`, `paused: true`, `hyperframes lint`. |
| HyperFrames not found | `node --version`, `npx --no-install hyperframes --version`, PATH. |
| Film has no sound | Open `film-final.mp4`, not `film-silent.mp4`. |
| Word sync fails | `qa_final.py --sync`; `words.json` schema; do not pass a dict to `transcript_tokens`. |
| Label does not appear | `check_labels.py --strict`; SID/word anchor; `labels.json`. |
| Version overwritten | `VERSION` in `job.env`/env; `history.md`. |
| Phone version not made | `06_finalize.sh` log; ffmpeg `scale=720:1280`; disk space. |
| `?? .venv` | Worktree symlink; do not commit. |
| `check_secrets.sh` finding | Remove the key from tracked files; move it to `.env` (gitignored). |
| Production folder not found | Wrong cwd or a relative `--production`; run from the production folder or the root. |
| Music/SFX not audible | `music.json`, `SFX_DEFAULT`, asset files in `assets/sfx/`, SFX anchors, `qa/loudness-nomusic.txt`. |

## 8. Time budget

Context: baseline GTX 1050 Ti Max-Q 4 GB, Chrome headless + Three.js WebGL2, 1080×1920, 30 fps, ss=1, aa=1.

| Item | Budget |
|---|---|
| Render plate | **414 s measured** for 1,813 frames (4.4–6.1 fps); budget 10–15 minutes on a cold start or a slower GPU |
| One still (`still.mjs`, 1080×1920) | 1.9 s incl. startup; 0.65 s marginal |
| Render HyperFrames 60 s | ~2–4 minutes |
| Encode plate | ~1 minute |
| Author 3D (Blender → GLB) | seconds–minutes |
| Disk | 659 MB PNG for 1,813 frames (2.7 GB on the retired Blender path) |

Measure the first 30 frames (`--range 1-30`, `time`) on another machine before a full render. Do not mix frame/duration scales.

## 9. What is not claimed

- AI cannot hear audio and cannot watch video; pace, spelling, pauses, composition, label timing, feel, and loop are human judgments.
- Contact sheets and crops are stills, not playback. `qa_final.py` measures the container, loudness, caption position, and (with `--sync`) the ASR word difference.
- `colour` is regression detection, not a visual judgment; color remains the human's call.
- `timing.json` only records stages run through `run.py`; an unrecorded stage does not mean zero work.
- Pre-gate judge scores and confidence (`keyakinan_lanjut`) are assessments from text/stills, not truth; the judge is advisory and the human decides to publish.
- GPL references are used only as patterns; code and text are rewritten.
