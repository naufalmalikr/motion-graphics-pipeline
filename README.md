# 3D Explainer Video Pipeline

> [!WARNING]
> **Hardware compatibility.** This pipeline was developed and measured on a
> laptop with an Intel i7-8750H, NVIDIA GTX 1050 Ti Max-Q (4 GB VRAM),
> 14 GB RAM, Ubuntu 26.04, Chrome 158, and Blender 4.5.16. The defaults
> (1080×1920, `SUPERSAMPLE=1`, `ANTIALIAS=1`) are tuned for that 4 GB dGPU.
>
> - **No NVIDIA dGPU:** Chrome/WebGL2 may fall back to SwiftShader/llvmpipe;
>   `scripts/three/probe.mjs` intentionally rejects software renderers. The
>   supported workaround is a manual cloud GPU VM (Linux + NVIDIA driver +
>   Chrome) running the same commands. There is no built-in cloud renderer.
> - **Better GPU:** try `SUPERSAMPLE=2` and measure. The plate size stays
>   1080×1920. Render time is also CPU/PNG/ffmpeg-bound, so a faster GPU is
>   not a linear speedup.
> - **Other OS:** set `CHROME` in `.env`.
>
> The film content is Bahasa Indonesia; code and docs are English. The
> 1080×1920 / 30 fps / 58–62 s / 150–158 word contract is opinionated.
> No 3D model, audio, or video assets are committed. `npx hyperframes` may
> resolve a different version; record it. Gates 1 and 4 still require a human.

Vertical explainer pipeline **1080×1920, 30 fps, Bahasa Indonesia**. Blender authors the 3D geometry (one GLB + `parts.json`), Chrome headless + Three.js WebGL2 renders the plate locally, narration comes from TTS, overlay from HyperFrames, finalized with ffmpeg. No video generator, no built-in cloud render service (a manual cloud GPU VM is a portability workaround), no auto-post.

```mermaid
flowchart TD
  S1["1 · Research & narration<br/>narration · facts · caption · spelling · labels"] --> A["storyboard.md<br/>beat plan — part of stage 1"]
  S1 --> G0{"Gate 0<br/>check_narration · check_storyboard"}
  A --> G0
  G0 --> S2["2 · TTS + alignment"]
  S2 --> G1{"Gate 1 · mandatory"}
  G1 --> S3["3 · Author 3D (Blender → GLB)"]
  G1 --> S6["6 · Build overlay"]
  G1 --> S8["8 · Mux + cover + caption"]
  A -->|reference for writing shots| S3
  S3 --> G2{"Gate 2"}
  G2 --> S4["4 · Render plate (WebGL)"]
  S4 --> S5["5 · Encode plate"]
  S5 --> S6
  S6 --> G3{"Gate 3"}
  G3 --> S7["7 · Render HyperFrames"]
  S7 --> S8
  S8 --> G4{"Gate 4 · mandatory"}
```

A gate is a human approval point; **mandatory** means AI must not skip it. `storyboard.md` is approved at Gate 0 and becomes the reference for writing the shots (`02-three/shots/*.js`) at stage 3 (it is not read automatically by the renderer); the loop seam is measured by tools (`qa_three.py`, `check_loop.py`) and its feel is judged by the human at Gate 2 (stills) and Gate 4 (film).

The scene renders **N+1 frames**: frames `1..N` go into the video, frame `N+1` is a guard that must be identical to frame 1 and is not encoded. There is no replacement still frame; the N→1 step is a normal motion step.

One video = one folder `production/<slug>/`. A new production is created from `template/`.

## Branches

| Branch | Contents |
|---|---|
| `main` | pipeline only; no personal productions, no development-history docs |
| `production` | `main` + the owner's productions |
| `development` | `main` + verification/benchmark/archive records |

`production/` is ignored on `main`. Create a local production with `run.py --new`, or switch to the `production` branch to get the owner's films.

## Getting started

Prerequisites: Blender 4.5 LTS (5.3 is also supported — authoring only), Chrome/Chromium 120+, Node 22+, Python 3.11+, FFmpeg 6+, NVIDIA dGPU 4 GB (baseline GTX 1050 Ti). Rendering uses Chrome headless WebGL2, one process.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm install                      # three + puppeteer-core, used by the plate renderer
cp .env.example .env             # TTS + machine config; .env is gitignored

.venv/bin/python run.py --new "Kenapa kompas selalu menunjuk utara?"
# fill production/<slug>/01-research/narration.txt, facts.md, caption.txt, spelling.json
.venv/bin/python run.py <slug>
```

`npm install` at the repo root is required: the plate page imports `three` from `node_modules/three` and `render.mjs` drives the system Chrome through `puppeteer-core`.

The plate renderer numbers live in `job.env`: `PLATE_WIDTH`/`PLATE_HEIGHT` (exact PNG size, 1080×1920), `SUPERSAMPLE` (SSAA factor, `1` by default — the PNG stays the same size), `ANTIALIAS` (`0`/`1`). `AUTHOR` points at `02-blender/author.py`. `SCENE` and `SPP` no longer exist.

`run.py` stops after stages 2, 3, 6, and 8 when running on a TTY. `--yes` skips the stop points; Gate 1 and Gate 4 still require human approval.

## Commands

| Purpose | Command |
|---|---|
| Create a production | `.venv/bin/python run.py --new "Kenapa kompas selalu menunjuk utara?"` |
| Run all stages | `.venv/bin/python run.py <slug>` |
| Start at stage N | `... <slug> --from N` |
| Only one stage | `... <slug> --only N` |
| Select a production | `... --production <slug>` |
| List productions | `... --list` |
| Narration already exists | `... <slug> --skip-tts` |
| Render part of the range | `... <slug> --only 4 --range 100-200` |
| Download 3D models | `python scripts/model_kit.py -p production/<slug> prepare` |
| Check brand words | `python scripts/check_brand.py -p production/<slug>` |
| Check storyboard | `python scripts/check_storyboard.py -p production/<slug> --strict` |
| Validate parts ↔ GLB | `python scripts/check_parts.py -p production/<slug>` |
| Build the shot timeline | `python scripts/three_timeline.py -p production/<slug>` |
| Gate 2 stills | `python scripts/qa_three.py -p production/<slug>` |
| Render the plate | `cd production/<slug> && bash ../../scripts/02_render_plate.sh --resume` |
| Check plate seam | `python scripts/check_loop.py -p production/<slug>` |
| 2-second pipeline test | `bash tests/selftest.sh` |

`...` = `.venv/bin/python run.py`. Stage 1 is manual. `--from 1` is treated the same as `--from 2`.

## Production contract

| Rule | Value |
|---|---|
| Final duration | 58–62 s; **>65 s fails** |
| Narration | 150–158 words; **>165 words fails** |
| Narration structure | sentence 1 = a known daily-life fact; sentence 2 = the one core question; last sentence = a hanging fragment completed by sentence 1 on loop |
| Tone | casual Bahasa Indonesia (`gak`, `kayak`, `bikin`, `cuma`, `pas`); no `sangat`/`sekali`/`banget` |
| Format | 1080×1920, 30 fps, H.264, AAC audio 48 kHz |
| Loudness | −16 LUFS ±1; true peak ≤ −1.5 dBTP |
| Caption | karaoke, max 6 words / 34 characters per block |
| On-screen numbers | all in `facts.md` with the label RESMI / MEDIA / DIMODELKAN |
| Storyboard | `01-research/storyboard.md`; every beat detailed (objects, motion, illustration, camera, surroundings); the hook object returns in the last beat; the last beat mentions the pose returning to the first frame; checked by `check_storyboard.py --strict` |
| Loop | the scene renders N+1 frames; frame N+1 = guard, identical to frame 1, not encoded; `plate.mp4` is exactly N frames |
| 3D model | the main object comes from a CC0/CC BY/Public Domain asset; credit in the caption |
| Brand word | "bedah" and its derivatives are forbidden in the narration, caption, labels, cover |
| CTA | no follow/like/subscribe in the narration and film |

## Open-source 3D models

The main object (product, tool, component) comes from an open-source model, not redrawn from primitives. Primitives are still used for the floor, table, planes, 3D text, and graphic elements that are not real objects.

Model metadata is in `01-research/models.json`; model files are downloaded to
`02-blender/assets/models/<id>/` (not committed). Supported formats:
GLB/glTF (preferred), OBJ, FBX, STL, USD/USDZ.

```bash
# Add a Poly Haven asset (CC0) then download it
python scripts/model_kit.py -p production/<slug> \
  add-polyhaven vintage_electric_kettle --id kettle
python scripts/model_kit.py -p production/<slug> prepare

# Validate the manifest / list models / write credit to the caption
python scripts/model_kit.py -p production/<slug> validate
python scripts/model_kit.py -p production/<slug> list
python scripts/model_kit.py -p production/<slug> credit \
  --caption production/<slug>/06-output/caption.txt
```

In the scene (Blender authoring, `02-blender/author.py`):

```python
ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
# split by material / set pivot before export when a shot rotates a part:
kit.origin_to(part, kit.bbox_center(part))
```

The imported model becomes part of the one exported GLB; `parts.json` records its mesh names, pivots and bboxes for the shots.

Accepted licenses: **CC0 1.0**, **CC BY 4.0/3.0/2.5**, and **Public
Domain**. NC/ND/SA are rejected because the channel can be monetized and models are modified (scale, material, cut). Common sources: Poly Haven (CC0), ambientCG (CC0), Kenney (CC0), Quaternius (CC0), Poly Pizza (CC0/CC BY), Smithsonian Open Access (CC0), NASA 3D Resources (public domain), Google Scanned Objects (CC BY 4.0). Still check the license on the asset page before using it.

Finalization automatically adds a **3D model credit** block to
`06-output/caption.txt` before the hashtags. CC0 does not require attribution, but the pipeline still includes it; CC BY must name the author, license, source, and changes. If the metadata is incomplete or the license is not allowed, `model_kit.py` stops and finalization does not run.

Every production uses `BRAND_GUARD=1` in `job.env`: the word **bedah** and its derivatives are rejected in the narration, caption, labels, cover, and 3D text.

## Audio

Production default: **no music, with SFX** (`SFX_DEFAULT=1`). If
`05-overlay/music.json` does not exist yet, `06_finalize.sh` calls
`scripts/sfx_default.py` to write a soft tick at every label and a low thump on the last sentence. Edit `music.json` to change the cues. Set
`SFX_DEFAULT=0` to prevent default cues from being created; delete `music.json` if you want narration only. Audio assets are not committed; the local kit and its provenance are in `template/05-overlay/assets/sfx/README.md`.

## Structure

| Path | Contents |
|---|---|
| `README.md`, `AGENTS.md`, `TUTORIAL.md` | overview, AI runbook, technical steps |
| `run.py` | 8-stage orchestrator |
| `template/` | new production skeleton |
| `production/<slug>/` | narration, 3D authoring + shots, overlay, output for one film |
| `scripts/` | shared pipeline engine |
| `prompts/` | `NARRATION.md`, `NARRATION_STYLE.md`, `AI_JUDGE.md`, `REFERENCES.md` |
| `docs/` | `RUNBOOK.md`, `MODEL3D.md`, `TRANSLATION-NOTES.md`, `production-record.md.example` |
| `tests/` | unit tests + selftest |

Inside `production/<slug>/`:

| Path | Contents | Generated? |
|---|---|---|
| `02-blender/author.py` | geometry, materials, pivots, shape keys → one GLB | source |
| `02-three/scene.js` | shot registry (`s1`, `s2`, …) | source |
| `02-three/shots/*.js` | one shot each: camera, lighting, motion | source |
| `02-three/beats.json` | shot id → beat SIDs | source |
| `02-three/index.html` | shared thin loader | source (from the template) |
| `02-three/assets/scene.glb` | the one export | **generated** (stage 3) |
| `02-three/parts.json` | name → role/pivot/bbox/anchors | **generated** (stage 3) |
| `02-three/timeline.json` | shot start/dur + SID offsets | **generated** (stage 3) |

## What is committed

| Branch | Committed |
|---|---|
| `main` | pipeline, `template/`, `scripts/`, current docs, tests, package files |
| `production` | `main` + the production sources below |
| `development` | `main` + the verification, benchmark, and archive records |

On the `production` branch, inside `production/<slug>/`:

| In git | Not in git |
|---|---|
| `01-research/` (narration, facts, storyboard, caption, spelling, labels, `models.json`) | `02-blender/assets/models/`, `02-three/assets/scene.glb` |
| `02-blender/author.py`, `02-three/scene.js`, `02-three/shots/*.js`, `02-three/beats.json`, `05-overlay/build.py` | `02-three/index.html` is shared; `02-three/parts.json` and `02-three/timeline.json` are generated |
| `04-audio/words.json`, `script.json` | `03-plate/` (frames + `manifest.json`) |
| `05-overlay/index.html`, `hyperframes.json` | `04-audio/narration*.wav` |
| `job.env`, `CHECKPOINTS.md`, `report.md`, `history.md`, `07_cover.sh` | `05-overlay/assets/plate.mp4`, music/SFX assets |
| | `06-output/` (film, cover, caption, `timing.json`, `qa/`) |

`06-output/judge/*.json` is the exception: scoring results are committed too.

Generated outputs stay ignored on every branch. Audio, video, and 3D model
caches are never committed.

## TTS

Copy `.env.example` to `.env` (gitignored) and set `TTS_ENGINE`: `openrouter` (default, HeyGen Voice Turbo), `edge` (free fallback), `google`, or `piper`. For OpenRouter, set `OPENROUTER_API_KEY` in `.env`. TTS settings are read only from `.env`; there are no TTS CLI flags.

## Agent documentation

Operating rules: `AGENTS.md` (main agent = orchestrator, delegation map, background jobs). Technical steps: `TUTORIAL.md`. Numeric limits and pitfalls: `docs/RUNBOOK.md`.

## License

The pipeline code is MIT-licensed (see `LICENSE`). Third-party assets and
fetched docs keep their own licenses; see `THIRD_PARTY.md`. GPL-licensed
references are used as patterns, not copied. Third-party assets (3D models,
audio, textures) must include the license and attribution in the caption and
`report.md`.
