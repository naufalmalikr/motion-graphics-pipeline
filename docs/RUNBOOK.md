# RUNBOOK — technical reference

For the AI operator. Operating rules: `AGENTS.md`. Per-stage steps: `TUTORIAL.md`. All paths are relative to the repo root. `python` = `.venv/bin/python`.

## 1. Principles

| Principle | Consequence |
|---|---|
| **Deterministic** | Frames come from scene code + data, not a video generator. Same input → same frame; the Blender/HyperFrames versions are still recorded. |
| **Single process** | One Blender/EEVEE render on a GTX 1050 Ti 4 GB. No Cycles, GPU rental, or parallel render. |
| **Audio first** | Stage 2 before 3–4. Scene/plate duration comes from `words.json`, not a guess. |
| **Plate and overlay are separate** | Wrong caption → re-render the overlay (seconds), not Blender (hours). |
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
  C --> S["scene.py"]
  C --> O["build.py"]
  W --> S
  W --> O
  A["storyboard.md"] -->|reference for writing| S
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
| 2 | narration, spelling | `narration.wav`, `narration-clean.wav`, `words.json`, `script.json` | Gate 1 |
| 3 | `words.json`, audio | `scene.blend` (frame_end = N+1), `preview.png` | `qa_scene.py`, `preview_cues.py` |
| 4 | `scene.blend` (render N+1) | `03-plate/f_*.png` (1..N+1; N+1 guard), `manifest.json` | `qa_frames.py`, `check_loop.py` |
| 5 | PNG frames | `plate.mp4` (N frames; guard N+1 not encoded) | `check_loop.py` |
| 6 | `words.json`, narration, plate, labels, optional music | `index.html` | `check_labels.py`, `hyperframes lint` |
| 7 | `index.html`, plate | `film-silent.mp4` | — |
| 8 | `film-silent.mp4`, audio, caption | `film-final.mp4`, versions, phone, `cover.jpg`, `caption.txt`, `history.md` | `qa_final.py` |

`film-silent.mp4` is deleted after mux (unless `KEEP_SILENT=1`). The main version is a hardlink without re-encoding; phone is 720×1280 H.264 CRF 23, AAC 128k, `+faststart`. `-nomusic.mp4` is only made when there is a music bed.

## 3. Numeric limits

| Item | Target | Fail / note |
|---|---|---|
| Final duration | **58–62 s** | **>65 s = FAIL**. 62–65 = WARN, not PASS. |
| Narration | **150–158 words** | **>165 = FAIL**; 140–149 and 159–165 = WARN in `check_narration.py` but still outside the target. |
| Narration structure | sentence 1 = known daily fact; sentence 2 = the one core question; last sentence = a hanging fragment completed by sentence 1 | `check_narration.py` WARN, read at Gate 0; the human judges whether the fact is familiar and the loop lands. |
| Karaoke caption | max **6 words / 34 characters** | Checked at build and Gate 3, not a separate numeric gate. |
| Loudness | **−16 LUFS ±1** | `qa_final.py` ±1 LU; `06_finalize.sh` tighter ±0.5 LU. |
| True peak | **≤ −1.5 dBTP** | Above the limit = FAIL; fix the source, do not raise the threshold. |
| Frame rate | **30 fps** | Anything other than 30/1 = FAIL. |
| Resolution | **1080×1920** | Anything else = FAIL. |
| Safe area | top 10% = 192 px; bottom 20% = 384 px | Critical text must not sit in the platform UI area. |
| Default caption | `CAPTION_BOTTOM=300` | The caption is still in the UI area (15.6% from the bottom). A human-approved exception, not a full safe area. |
| Audio | default: no music, label SFX + punchline (`SFX_DEFAULT=1`); music is opt-in | `music.gain_db` max **−18 dB**; assets are not committed; a missing SFX anchor = hard failure. |
| Narrator | one voice, one request | Max 2 takes without approval. |

Note: `check_narration.py` hard-fails words >165 and estimated duration >65 s; `--strict` also fails CTA/opening/numbers without a source. The structure check (fact → question → hanging loop) is a WARN, not a fail. The contract stays 150–158 words and 58–62 s; do not use the script thresholds as permission. Target pace ~154 WPM (edge-tts `--rate +15%`).

## 4. Gates and exit codes

| Gate | Tools | Human |
|---|---|---|
| 0 | `check_narration.py`, `check_storyboard.py`, `CHECKPOINTS.md` | Approve the topic, facts, detailed storyboard, label plan, caption, spelling. For each beat, make sure you can picture: objects, motion, illustration, the moving part, camera, and surrounding objects. Read the WARNs, not just the verdict. `check_labels.py` follows before stage 6. |
| 1 | ear + `ffprobe` + `words.json` | Listen on a phone; check pace, spelling, pauses; approve `words.json`. |
| 2 | `qa_scene.py`, `preview_cues.py`, `preview_frames.py` | Open `preview.png` + 3–5 stills; check composition, camera, crops, safe area. Read the `seam`: frame 1 vs N+1 must be equal, velocity must be continuous. |
| 3 | `check_labels.py --strict`, `hyperframes lint/preview` | Check labels/anchors, caption not overlapping, 3-second test render. |
| 4 | `qa_final.py`, `ebur128` | Watch twice; check hook, tempo, loop, numbers, caption, cover, loudness/format. |

| Tool | Exit 0 | Exit 1 | Exit 2 |
|---|---|---|---|
| `check_narration.py` | PASS (WARN keeps 0) | there is a FAIL | — |
| `check_storyboard.py` | PASS (WARN keeps 0) | there is a FAIL | — |
| `qa_scene.py` | pass | critical defect (or WARN with `--strict`) | Blender/dump failure |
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
python scripts/qa_scene.py --production production/<slug> --strict
python scripts/preview_cues.py --production production/<slug>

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

- `--resume` matches `scene_sha256`, frame count, fps, samples, and `partial=false`.
- Re-saving `scene.blend` can change the hash even with identical content.
- TTY asks for confirmation; non-TTY stops. Previous frames are archived to `03-plate.old/`.
- `--clean-old --force` is the only way to delete.

### 6.5 `--resume` does not inspect frame content

- The manifest is metadata only; a broken frame still counts as present.
- `qa_frames.py` checks every near-black frame (`dark_ratio ≥ 0.98`, `mean ≤ 16`) = critical; neighbour differences = advisory.
- Fix the range with `rerender_plate.sh --range A-B`; exit 2 means the scene changed outside the range.

### 6.6 Temporary files and `.venv`

- `06_finalize.sh` writes `.film-final.tmp.mp4` and `.loudnorm-*.log`; `trap` removes them.
- `02_render_plate.sh` writes `manifest.json.tmp.$$`; `qa_frames.py` uses `03-plate/.qa-cache.json`.
- In a worktree, the `.venv` symlink shows as `?? .venv`; do not `git add`.
- `RuntimeWarning: Unexpected value in sys.prefix` when calling `../../.venv/bin/python` on Python 3.14 = a path warning, not a failure.
- Check `git status --short --ignored` before committing; do not commit `.DS_Store`.

### 6.7 `--production` meaning is not uniform

- `qa_scene.py`/`qa_frames.py`/`check_loop.py`: relative to **cwd**; `--production .` from the production folder is correct.
- `check_labels.py`/`qa_final.py`: via `prodpaths.production_root()`; a non-absolute value is tried against the repo root then cwd.
- `overlay_engine.py`: a non-absolute value is only tried against the **repo root**; do not use `--production .` from the production folder.
- Safe: run from the production folder without `--production`, or from the root with `--production production/<slug>`.

### 6.8 Labels and caption

- Labels come from `01-research/labels.json` + word anchors; not hardcoded seconds.
- A missing anchor = FAIL; `check_labels.py --strict` before stage 6.
- Caption from `words.json` + `overlay_engine.make_chunks` (6 words/34 characters). Blocks never cross a sentence and never end on a conjunction/preposition. `qa_final.py` checks position/presence in the band, not the word count.
- `overlay_engine.report_safe_area()` is info only, not a gate.

### 6.8.1 House style: silver plate, gold spoken word, full-word chips

Changed after the first film (v2 AC window). A production created before this
change must be updated before stage 6; the failures are deliberate, not bugs.

| Surface | Rule | If an old production still has the old value |
|---|---|---|
| Plate | Bright silver `#e9ebee` (`scene_kit.COL_BG`, linear `(0.8148, 0.8308, 0.8549)`, world strength 1.0 at exposure 0). Floor `(0.947, 0.965, 0.982)`, key light 70 W. | Re-render the plate (stage 3–5). The overlay alone cannot change it. |
| Plate with custom exposure | World strength = `1 / 2**exposure` (e.g. exposure −0.72 → 1.647), then measure a pixel. A diffuse wall can clip on the lit side; use the measured value, not the recipe. | Recalibrate `kit.world`/wall with a still before the full render. |
| Caption colour | Unspoken word bronze `#a97142`, spoken word gold `#e8b923`, 6 px obsidian stroke. | Overlay only (stage 6–7), no Blender. |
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
- `scene_kit.run()` writes `frame_end = N+1` to the scene and the dump. Do not
  lower `frame_end` to N: the guard disappears and encoding refuses.
- Frames `1..N` are encoded with `-frames:v N`; frame `N+1` is the guard and
  never enters the video. The N→1 step is therefore the same as N→N+1.
- `check_loop.py` compares frame 1 vs N+1 with tolerance max 4, mean 0.10,
  p99.9 2.0. EEVEE/GPU is not byte-identical (1–2 LSB, see
  `docs/benchmark-render-gpu.md`); do not switch to a hash.
- `qa_scene.py` checks the scene, not the pixels: camera position/rotation/ortho and
  object/light matrices at frame 1 vs N+1 must match (critical defect), and the
  transformation delta at the seam must point in the same direction as/about the frame 1→2 delta (warning).
- The scene must be cyclic in value **and** velocity. A push-in then pull-out
  returns to the initial value but reverses the velocity → it feels stopped.
  Use a curve like `6.1 + 0.3*sin(2*pi*t)`, `t` 0→1 across the film.
- The overlay no longer has a still-frame loop; `loop_out()` only clears
  content (fade + reset progress) before the last video frame. Plate encoding
  removes old still assets if they are still in `05-overlay/assets/`.
- Old productions do not need migration; a full re-render produces the guard.

## 7. Symptom → check

| Symptom | Check first |
|---|---|
| Duration differs from `job.env` | `jobcfg --key DUR/FRAMES`; `words.json` (`dur/offset/tail`); frame count; `ffprobe`. |
| Narration passes the word count but the duration looks odd | `check_narration.py --json`; pace is only an estimate; the final duration is from `ffprobe`. |
| Hook object does not return at the end | `check_storyboard.py --strict`; the last beat in `storyboard.md` must mention the camera/pose returning to the first frame (`loop_pose`); a still around `total − 0.5 s`. Guard N+1 is not encoded, so the last video frame is N, not a still. |
| A beat feels different from the Gate 0 picture | `check_storyboard.py --strict`; re-detail that beat in `storyboard.md` (objects, motion, illustration, moving part, camera, surroundings); ask for human approval before rendering. |
| Caption late/early | `words.json`, `script.json`/`sentences`, `labels.json` anchors, `check_labels.py --strict`. |
| Caption cropped | `qa-final.json` → `caption_crops`; `CAPTION_BOTTOM`; human still review. |
| `caption_crops` WARN `after-disappear` | Check the last word in `words.json`; the `duration−2.8 s` heuristic can be a false positive when the narration runs to the end. Do not change the threshold; explain it in the report. |
| Loudness fails | `qa/loudness.txt`: source TP, mode, limiter, result. |
| True peak > −1.5 dBTP | Limiter retry in the log; fix the source, not the threshold. |
| Black/suspect frame | `qa_frames.py`, `scan.json`, crops; then `rerender_plate.sh --range`. |
| Guard N+1 missing / encoding refuses | `jobcfg --key RENDER_FRAMES`; `02_render_plate.sh` (frame_end = N+1); manifest `last`; `check_loop.py`. |
| Loop feels like it stops at the seam | `check_loop.py` compares the N→1 step vs 1→2; `qa_scene.py` warning `loop_kecepatan_kamera`/`loop_zoom_kamera`; fix the curve, do not patch with a still. |
| 3D model missing/pink texture | `model_kit.py prepare`; check glTF `includes`; `sha256`/`md5`. |
| Model giant/tilted | `kit.model(size=...)`; `rotation` in radians; check the bounding box. |
| Caption has no model credit | `models.json` empty, `credit: false`, or the block already exists; check `model-credits.txt`. |
| Brand guard rejects | Replace the word `bedah` with dibongkar/dibuka/dijelaskan; check `check_brand.py --json`. |
| `--resume` skips a broken frame | The manifest only checks existence; scan + re-render. |
| `--resume` refuses | Hash changed; check the stills, then `--force`/`--range`. |
| Overlay totally black | `tl.seek(0)`, `paused: true`, `hyperframes lint`. |
| HyperFrames not found | `node --version`, `npx --no-install hyperframes --version`, PATH. |
| Film has no sound | Open `film-final.mp4`, not `film-silent.mp4`. |
| Word sync fails | `qa_final.py --sync`; `words.json` schema; do not pass a dict to `transcript_tokens`. |
| Label does not appear | `check_labels.py --strict`; SID/word anchor; `labels.json`. |
| Version overwritten | `VERSION` in `job.env`/env; `history.md`. |
| Phone version not made | `06_finalize.sh` log; ffmpeg `scale=720:1280`; disk space. |
| `?? .venv` | Worktree symlink; do not commit. |
| `check_secrets.sh` finding | Remove the key from tracked files; move it to `tts/openrouter/api-key`/env. |
| Production folder not found | Wrong cwd or a relative `--production`; run from the production folder or the root. |
| Music/SFX not audible | `music.json`, `SFX_DEFAULT`, asset files in `assets/sfx/`, SFX anchors, `qa/loudness-nomusic.txt`. |

## 8. Time budget

Context: GTX 1050 Ti 4 GB, Blender 4.5.16, EEVEE 16 samples, 1080×1920, 30 fps.

| Item | Budget |
|---|---|
| Render plate | ~2–3 s/frame; 1,801 frames (1,800 video + 1 guard) ≈ 60–90 minutes |
| First frame | ~46 s (shader compilation) |
| Render HyperFrames 60 s | ~2–4 minutes |
| Encode plate | ~1 minute |
| Scene build | seconds–minutes |

Measure the first 10 frames on another machine before a full render. Do not mix frame/duration scales.

## 9. What is not claimed

- AI cannot hear audio and cannot watch video; pace, spelling, pauses, composition, label timing, feel, and loop are human judgments.
- Contact sheets and crops are stills, not playback. `qa_final.py` measures the container, loudness, caption position, and (with `--sync`) the ASR word difference.
- `colour` is regression detection, not a visual judgment; color remains the human's call.
- `timing.json` only records stages run through `run.py`; an unrecorded stage does not mean zero work.
- The judge score is an assessment from text/stills, not truth; the human decides to publish.
- GPL references are used only as patterns; code and text are rewritten.
