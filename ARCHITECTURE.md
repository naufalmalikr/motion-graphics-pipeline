# ARCHITECTURE — system design

How the pipeline works, what each stage owns, and which files are contracts.

- Hard rules and gates: `AGENTS.md`
- Creative contract and theme: `DESIGN.md`
- Step-by-step commands: `TUTORIAL.md`
- Numeric limits and pitfalls: `docs/RUNBOOK.md`

## 1. Design goals

| Goal | Consequence |
|---|---|
| **AI-first** | The agent runs every stage and produces the evidence. The human only approves. |
| **Human gates** | Five checkpoints catch mistakes before the next expensive step. |
| **Pre-gate judge** | Fresh `judge-gate<G>` subagents review Gates 0, 2, and 3 first (default max 5 rounds; more only with explicit human approval), write the round JSON directly, and report `keyakinan_lanjut`; Gate 1 is pure human listening, Gate 4 pure human watching; the human still decides. |
| **Deterministic** | Frames come from scene code + data, not a video generator. Same input → same frame. |
| **Audio first** | Stage 2 runs before 3–5; plate duration comes from `words.json`, not a guess. |
| **Plate/overlay split** | A wrong caption re-renders the overlay in seconds, not the plate in minutes. |
| **Local, single process** | Blender authors; Chrome/WebGL2 renders. No cloud renderer, no parallel render. |
| **No auto-post** | The human posts the approved master. The pipeline never touches an account. |

## 2. Data flow

```mermaid
flowchart LR
  J["job.env"] --> C["jobcfg.py"]
  W["words.json + script.json"] --> C
  C --> S["02-three shots"]
  C --> O["05-overlay/build.py"]
  W --> S
  W --> O
  A["storyboard.md"] -->|reference for writing| S
  G["scene.glb + parts.json"] --> S
  T["timeline.json"] --> S
  P["plate.mp4"] --> O
  L["labels.json"] --> O
  O --> H["05-overlay/index.html"]
  H --> V["film-silent.mp4"]
  N["narration-clean.wav"] --> M["06_finalize.sh"]
  V --> M
  M --> F["film-final.mp4 + versions"]
```

| Stage | Input | Output | Check |
|---|---|---|---|
| 1 | approved topic | `01-research/narration.txt` (with optional inline TTS tags), `facts.md`, `storyboard.md`, `caption.txt`, `spelling.json`, `labels.json`, `models.json` | `check_narration.py`, `check_storyboard.py` |
| 2 | narration, spelling | `narration.wav`, `narration-clean.wav`, `words.json`, `script.json` | Gate 1 |
| 3 | `models.json` cache, `words.json` + `beats.json` | `scene.glb`, `parts.json`, `timeline.json` | `check_parts.py`, `three_timeline.py`, `qa_three.py` |
| 4 | `02-three/` + `timeline.json` | `03-plate/f_*.png` (1..N+1), `manifest.json` | `qa_frames.py`, `check_loop.py` |
| 5 | PNG frames | `plate.mp4` (N frames) | `check_loop.py` |
| 6 | `words.json`, narration, plate, labels, optional music | `05-overlay/index.html` | `check_labels.py`, HyperFrames lint |
| 7 | `index.html`, plate | `film-silent.mp4` | — |
| 8 | `film-silent.mp4`, audio, caption | `film-final.mp4`, versions, phone, `cover.jpg`, `caption.txt`, `history.md` | `qa_final.py` |

`run.py` starts at stage 2; stage 1 is manual/LLM work. `--from 1` is treated as `--from 2`.

## 3. Stage contracts

### Stage 1 — research & narration

- One topic, one core question answerable in ~60 seconds.
- Narration 150–158 words, casual Bahasa Indonesia.
- Every on-screen number is in `facts.md` with a label: **RESMI / MEDIA / DIMODELKAN**.
- `storyboard.md` describes every beat: object, action, illustration, moving part, camera, surroundings.
- `models.json` names the open-source models and licenses before authoring starts.

### Stage 2 — TTS + alignment

- One narrator, one TTS request. Max two takes without human approval.
- TTS settings come only from `.env`; there are no TTS CLI flags.
- `narration.txt` is the single narration source and may carry inline tags such as `[serious]`/`[pause]`. Tags are sent to tag-supporting OpenRouter models (HeyGen `heygen/...`, Fish Audio `fish-audio/...`); `words.json`, captions, labels, and `script.json` use the tag-stripped text. There is no separate `narration-tts.txt`.
- Default OpenRouter TTS is Fish Audio S3 Pro `:free` with voice Toren (`OPENROUTER_VOICE=248cf6d6ff744c2ba09d379de5c118ae`). Stage 2 applies `spelling.json` then `zyphra-textnorm` (locale `id`) to the spoken text before the request; inline tags stay untouched.
- Set `OPENROUTER_REFERENCE_AUDIO` to a reference clip path (relative to the repo root) for stateless voice cloning. Its exact transcript is read from `<audio>.txt` and sent as OpenRouter `input_references`; `OPENROUTER_VOICE` is then not sent.
- `words.json` holds per-word timestamps and sentence metadata. `script.json` holds the sentence/beat map.
- Do not hand-edit `words.json`; re-run TTS/alignment instead.

### Stage 3 — author 3D

- Blender runs `02-blender/author.py` in background mode. It authors geometry, materials, pivots, and shape keys. It does **not** render.
- Output is exactly one `02-three/assets/scene.glb` plus `02-three/parts.json`.
- `parts.json` records every mesh name, role (`hide`, `ghost`, `static`, `morph`), pivot, bbox, anchors, and shape-key names.
- `scripts/check_parts.py` compares the GLB container with `parts.json`; a missing pivot or orphan mesh stops the run.
- `scripts/three_timeline.py` merges `beats.json` + `words.json` into `timeline.json`. The shot list is never hardcoded.

### Stage 4 — render plate

- `scripts/02_render_plate.sh` starts a static server and drives Chrome headless through `puppeteer-core`; Three.js draws with **WebGL2**.
- The renderer is single-process and rejects software WebGL (SwiftShader/llvmpipe). A manual cloud GPU VM is the only supported workaround.
- The scene renders **N+1 frames**: `1..N` become the video, frame `N+1` is a **guard** identical to frame 1. The guard is not encoded.
- The shot must be cyclic in value **and** velocity. There is no still-frame mode and no `LOOP_MODE`.
- `PLATE_WIDTH` / `PLATE_HEIGHT` are the exact PNG size (1080×1920). `SUPERSAMPLE` is the SSAA factor; the PNG stays the same size. `ANTIALIAS` is `0`/`1`.
- `--resume` checks scene hash, frame count, size, fps, and PNG integrity; `qa_frames.py` checks content.

### Stage 5 — encode plate

- `scripts/03_encode_plate.sh` encodes exactly `N` frames into `05-overlay/assets/plate.mp4`.
- The guard frame `N+1` is never encoded. `check_loop.py` reads frame 1 vs the guard before encoding.

### Stage 6 — build overlay

- `05-overlay/build.py` writes `05-overlay/index.html` with the karaoke caption, labels, cards, and animation timeline.
- Caption blocks never cross a sentence; max 6 words / 34 characters.
- Labels appear only when their anchor word is spoken. A chip writes the whole word; never an invented abbreviation.
- `check_labels.py --strict` must pass after `words.json` exists and before the build.

### Stage 7 — render HyperFrames

- Render from `05-overlay/`, not the repo root, so `assets/plate.mp4` and `assets/vendor/gsap.min.js` resolve.
- Output is `06-output/film-silent.mp4` (no audio).
- HyperFrames lint errors are fixed; advisory warnings are reviewed.

### Stage 8 — finalize

- `06_finalize.sh` muxes narration + SFX, applies two-pass loudness normalization, and writes the master.
- Deliverables: `film-final.mp4`, `<slug>-vN.mp4` (hardlink, no re-encode), `<slug>-vN-phone.mp4` (720×1280), optional `-nomusic.mp4`, `cover.jpg`, `caption.txt`, and a `history.md` row.
- `film-silent.mp4` is deleted after mux unless `KEEP_SILENT=1`.
- `qa_final.py --sync --colour` is the Gate 4 tool. Without both flags the verdict is `PASS (partial)`.

### Gates and pre-gate judge

- Gates 0–4 are human decision points; AI never skips Gate 1 or Gate 4.
- Gate 1 is pure human listening and Gate 4 is pure human watching the final film; neither has a pre-gate judge. Before Gates 0, 2, and 3, the main agent assembles the gate packet (`prompts/AI_JUDGE.md`) and dispatches the matching fresh judge subagent: `judge-gate0` (`.opencode/agents/judge-gate0.md`), `judge-gate2` (`.opencode/agents/judge-gate2.md`), or `judge-gate3` (`.opencode/agents/judge-gate3.md`). Each judge may write only its own gate JSON file under `06-output/judge/` and replies briefly; the JSON has `konten`, `teknis`, `masalah`, `saran`, `putusan`, and `keyakinan_lanjut` (integer 0–100: confidence to proceed on the evidence given).
- The main agent reads and validates the judge JSON, triages findings, delegates fixes to the file owner, re-runs the deciding check, then re-judges. Default max **5 rounds** per gate (more only with explicit human approval), stopping early when there is no new finding or no improvement. When the loop stops, the human decides: approve the gate, continue the next round based on the latest `saran`, or make a manual correction.
- Each round is written by the judge to `06-output/judge/gate<G>-r<N>.json` (gitignored). There is no final AI score. The judge is advisory and never replaces the human decision.

## 4. Repository layout

| Path | Contents |
|---|---|
| `README.md` | what it is, why gates, quick start, FAQ |
| `AGENTS.md` | AI runbook: roles, delegation, gates, hard rules |
| `ARCHITECTURE.md` | this document: system design and file contracts |
| `DESIGN.md` | creative contract, visual system, theme changes |
| `TUTORIAL.md` | step-by-step production commands |
| `run.py` | 8-stage orchestrator |
| `template/` | new production skeleton |
| `production/<slug>/` | one film: research, 3D, shots, overlay, output |
| `scripts/` | shared pipeline engine (`three/`, QA, timeline, models) |
| `.opencode/agents/` | gate judge subagents (`judge-gate0`, `judge-gate2`, `judge-gate3`); each writes only its gate JSON |
| `prompts/` | narration, style, judge protocol/index, references |
| `docs/` | `RUNBOOK.md`, `MODEL3D.md`, `TRANSLATION-NOTES.md` |
| `tests/` | unit tests + 2-second selftest |
| `assets/` | README demo film + cover (not production assets) |

A production is created from `template/`:

```bash
python run.py --new "Kenapa kompas selalu menunjuk utara?"
```

## 5. Production folder: source vs generated

| Source (edit this) | Generated + committed | Generated + ignored |
|---|---|---|
| `01-research/` — narration, facts, storyboard, caption, spelling, labels, `models.json` | `04-audio/words.json`, `script.json` (stage 2) | `04-audio/narration*.wav` (stage 2) |
| `02-blender/author.py` — geometry, materials, pivots | `05-overlay/index.html` (stage 6) | `02-blender/assets/models/` cache |
| `02-three/scene.js`, `02-three/shots/*.js` — shots | | `02-three/assets/scene.glb`, `parts.json`, `timeline.json`; `06-output/judge/gate<G>-r<N>.json` (pre-gate rounds) |
| `02-three/beats.json` — shot → SID map | | `03-plate/f_*.png` + `manifest.json` |
| `05-overlay/build.py`, `05-overlay/hyperframes.json` | | `05-overlay/assets/plate.mp4`, music/SFX |
| `job.env`, `CHECKPOINTS.md`, `report.md`, `history.md` | | `06-output/` film, cover, caption, timing, QA |

`05-overlay/index.html` is generated and committed; edit `build.py`, not the HTML.
`words.json` and `script.json` are generated data; re-run stage 2 instead of hand-editing.

## 6. File contracts

| File | Contract |
|---|---|
| `job.env` | Single source of numbers: `NAME`, `FPS`, `OFFSET`, `TAIL`, `TARGET_DUR`, `AUTHOR`, `OVERLAY`, `PLATE_WIDTH`, `PLATE_HEIGHT`, `SUPERSAMPLE`, `ANTIALIAS`, `CAPTION_*`, `BRAND_GUARD`, `SFX_DEFAULT`. `FRAMES` / `RENDER_FRAMES` are computed by `scripts/jobcfg.py`. `SCENE` and `SPP` are retired. |
| `scene.glb` | One file, metres, Y-up, `front: "+Z"`, no animation, no cameras, no lights. |
| `parts.json` | `schema`, `glb`, `units`, `up`, `front`, `required`, `objects{name: role/pivot/bbox/anchors/morph_targets/shape_keys}`. |
| `timeline.json` | `schema`, `total`, `fps`, `words_sha256`, `beats_sha256`, `shots[]` with `shot`/`start`/`dur`, per-SID `start`/`end`/`offset`. |
| `words.json` | `{dur, offset, tail, sentences, words}`; every word has a `sid`. |
| `script.json` | sentence text + SID map used by cues and the timeline. |
| `labels.json` | label text + anchor word; a missing anchor is a hard failure. |
| `music.json` | optional cues; default production uses SFX only. A missing SFX anchor is a hard failure. |

## 7. Rendering stack

| Layer | Tool | Role |
|---|---|---|
| 3D authoring | Blender 5.3.1 (default) | Geometry, materials, pivots, shape keys → GLB. No render. |
| Plate | Chrome headless + Three.js + `puppeteer-core` | One screenshot per frame via WebGL2. |
| Overlay | HyperFrames + GSAP | Karaoke caption, labels, cards, animation. |
| Finish | FFmpeg | Encode, mux, loudness, cover, versions. |
| Orchestration | Python `run.py` | Stages, checks, timing, gates. |

Baseline: Intel i7-8750H, NVIDIA GTX 1050 Ti Max-Q 4 GB, 14 GB RAM, Ubuntu. Better GPUs may use `SUPERSAMPLE=2`, but render time is also CPU/PNG/ffmpeg-bound.

## 8. Asset policy

| Asset | Rule |
|---|---|
| 3D models | Main object from **CC0 / CC BY / Public Domain**. NC/ND/SA rejected. Cache is not committed. Credit goes into `caption.txt`. |
| Audio | Default: no music, SFX only (`SFX_DEFAULT=1`). Assets are not committed. License recorded in `report.md`. |
| TTS | One narrator, one request. `.env` is the only config source. |
| Demo film | `assets/example-final-video.mp4` + cover are the only committed media; they are a portfolio demo, not production assets. |
| Brand words | `bedah` and derivatives are rejected in narration, caption, labels, cover, and 3D text (`BRAND_GUARD=1`). |

## 9. Outputs

| File | Detail |
|---|---|
| `film-final.mp4` | 1080×1920, 30 fps, H.264/AAC, −16 LUFS ±1 |
| `<slug>-vN.mp4` | versioned master hardlink, no re-encode |
| `<slug>-vN-phone.mp4` | 720×1280, smaller upload copy |
| `<slug>-vN-nomusic.mp4` | only when a music bed exists |
| `cover.jpg` | 1080×1920 portrait cover |
| `caption.txt` | posting caption + hashtags + model credit |
| `report.md` | measured numbers, assets, deviations, lessons |
| `history.md` | version rows |
| `06-output/timing.json` | per-stage timings and status |
| `06-output/qa/` | Gate 2/4 evidence, frames, loudness |

## 10. Where to change things

| Change | File |
|---|---|
| Duration, fps, plate size, supersampling | `production/<slug>/job.env` |
| Topic, facts, narration, storyboard, labels | `production/<slug>/01-research/` |
| 3D geometry and materials | `production/<slug>/02-blender/author.py` |
| Shot camera, lighting, motion | `production/<slug>/02-three/shots/*.js` |
| Overlay content and cues | `production/<slug>/05-overlay/build.py` |
| Visual theme, palette, typography | `DESIGN.md` + `scripts/three/stage.js` + overlay CSS |
| Gates, roles, stop conditions | `AGENTS.md` |
| Judge gate prompts / pre-gate protocol | `.opencode/agents/judge-gate*.md` + `prompts/AI_JUDGE.md` |
| Shared engine and QA | `scripts/` |

Do not change the render architecture to make one shot easier. Fix the shot.
