# Production template

This folder is the skeleton for one video. Do not edit it directly when you
only want to make a new video — use:

```bash
python run.py --new "new video title"
```

`run.py --new` copies `template/` to `production/<slug>/`, renames the
`.example` suffix to the real file name (except `music.json.example`), then
immediately produces the contract files the pipeline uses: `CHECKPOINTS.md`,
`report.md`, `production-record.md`, `job.env`, `02-blender/author.py`,
`02-three/{index.html,scene.js,beats.json,shots/s1.js}`, `05-overlay/build.py`,
`01-research/labels.json`, `01-research/storyboard.md`, `01-research/spelling.json`,
`01-research/models.json`, and `history.md`. Fill in the narration, facts,
storyboard, caption, and model first; do not run stage 2 before Gate 0.

Blender only authors (one GLB + `parts.json`); the plate is rendered by Chrome
headless + Three.js WebGL2 from `02-three/`. Stage 3 writes the GLB; stage 4
renders the PNG frames.

The film content is written in Bahasa Indonesia (narration, labels, caption);
this manual and the code comments are in English.

If a production already exists and its contract files are missing or broken,
copy them from the template again as a **manual repair** (not the normal way
to create a production). Example from a production folder:

```bash
cp ../../template/CHECKPOINTS.md.example CHECKPOINTS.md
cp ../../template/job.env.example job.env
cp ../../template/report.md.example report.md
cp ../../template/production-record.md.example production-record.md
cp ../../template/02-blender/author.py.example 02-blender/author.py
cp ../../template/05-overlay/build.py.example 05-overlay/build.py
```

What must be filled in before running the pipeline:

| File | Content |
|---|---|
| `01-research/narration.txt` | narration, **150–158 words** (hard fail >165); inline TTS tags allowed |
| `01-research/facts.md` | facts + sources + labels |
| `01-research/storyboard.md` | beat-by-beat storyboard: SID, object, action, role; every beat must be detailed (objects, motion, illustration, moving part, camera, surroundings) |
| `01-research/models.json` | open-source 3D model + license + source |
| `01-research/spelling.json` | terms the TTS often mispronounces |
| `01-research/caption.txt` | caption + hashtags for posting |

## Production contract files (created by `run.py --new`)

| File | Content | Source |
|---|---|---|
| `CHECKPOINTS.md` | Gate 0–4 checklist for this production | `template/CHECKPOINTS.md.example` |
| `report.md` | production report | `template/report.md.example` |
| `production-record.md` | measured per-film record, filled in after the film is finished | `template/production-record.md.example` |
| `job.env` | single source of numbers: `FPS`, `TAIL`, `TARGET_DUR`, `CAPTION_*`, `BRAND_GUARD`, `SFX_DEFAULT`, `PLATE_WIDTH/HEIGHT`, `SUPERSAMPLE`, `ANTIALIAS`; `FRAMES`/`RENDER_FRAMES` are computed by `jobcfg.py` | `template/job.env.example` |
| `02-blender/author.py` | Blender authoring: geometry → one GLB + `02-three/parts.json` (no camera/light/render) | `template/02-blender/author.py.example` |
| `05-overlay/build.py` | minimal overlay content | `template/05-overlay/build.py.example` |
| `01-research/labels.json` | labels + anchor words | `template/01-research/labels.json.example` |
| `01-research/storyboard.md` | beat-by-beat storyboard | `template/01-research/storyboard.md.example` |

`SFX_DEFAULT=1` means finalization writes `05-overlay/music.json` containing a
label tick + punchline thump when that file does not exist yet. SFX assets are
copied from `template/05-overlay/assets/sfx/` (local, gitignored); the license
and sources are in the README of that folder.

`job.env` is copied from `template/job.env.example` by `python run.py --new`,
then read by `scripts/jobcfg.py`. Change the numbers in that file, not in the
stage code. `AUTHOR`/`OVERLAY` point at the per-production files; both must
exist — `run.py` stops with a clear message when they do not, there is no
fallback content.

## Scene and overlay per production (P1-2)

Film content lives in the production folder; `scripts/` only holds the engine
and the shared entry points.

| Production file | Content | Example |
|---|---|---|
| `02-blender/author.py` | Blender authoring for this film: split objects, pivots, shape keys → one GLB | `template/02-blender/author.py.example` |
| `02-three/scene.js`, `02-three/shots/*.js` | the shots: camera, lighting, animation, all a pure function of time | `template/02-three/scene.js`, `shots/s1.js.example` |
| `05-overlay/build.py` | overlay content: cues, labels, text, cards, animation | `template/05-overlay/build.py.example` |

Copy manually only if the production already exists (e.g. restoring the
example):

```bash
cp ../../template/02-blender/author.py.example 02-blender/author.py
cp ../../template/05-overlay/build.py.example 05-overlay/build.py
```

`python run.py --new "title"` already copies the template and renames the
`.example` suffix, so a new production immediately has the minimal
`02-blender/author.py`, `02-three/{scene.js,shots/*.js}`, and
`05-overlay/build.py`.

Both read `job.env` through `scripts/jobcfg.py` (`FPS`, `DUR`, `FRAMES`,
`RENDER_FRAMES`, `PLATE_WIDTH/HEIGHT`, `SUPERSAMPLE`, `ANTIALIAS`) and find the
repo root themselves (walking up until
they find `scripts/`), so they can be run from any folder inside the repo.
`FRAMES` is the number of video frames; the scene renders
`RENDER_FRAMES` = `FRAMES+1` because the last guard frame must equal frame 1
and is not encoded.

## Open-source 3D models

`01-research/models.json` already exists (empty) in a new production. Fill it
with open-source models before writing the scene; files are downloaded to
`02-blender/assets/models/<id>/` and are not committed.

```bash
python scripts/model_kit.py -p production/<slug> \
  add-polyhaven vintage_electric_kettle --id kettle
python scripts/model_kit.py -p production/<slug> prepare
```

In `02-blender/author.py`:

```python
ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
```

Accepted licenses: CC0, CC BY, Public Domain. The final caption automatically
gets a credit block. Details: `docs/MODEL3D.md`. Do not use forbidden brand
words in the narration, caption, labels, and cover; the new template uses
`BRAND_GUARD=1` to reject them.

Since **P2-7**, both share one kit:

| Kit | Content |
|---|---|
| `scripts/author_kit.py` | authoring only: materials, primitives, model import, join/cut/bevel, shape keys, `origin_to`, `export_glb`, `write_parts` (`02-three/parts.json`) |
| `scripts/three/*` | the plate runtime: loader, camera `rig`, stage/lights, `render.mjs`, `still.mjs`, `probe.mjs`, `server.mjs` |
| `scripts/overlay_kit.py` | `safe_area`, `text_card` (title + description), metallic `chip_row` (full words, no abbreviation), `stat_counter`, `progress_bar` on top of `overlay_engine` |

The overlay engine (`make_chunks`, `caption_clips`, `Timeline`, `label_clips`,
`base_css`, `html_document`) stays in `scripts/overlay_engine.py`; the kit does
not copy the karaoke caption or the timeline. The caption stays karaoke, max
**6 words / 34 characters** per block. Every production must have
`05-overlay/build.py`; if it is missing, the build fails with a clear message.


Hard limits that must not be broken: final duration **≤90 s** (58–60 s
normal, 60–75 s warn, 75–90 s long with explicit human approval) and narration
**150–158 words** (hard fail >165 words).

Per production, only sources are committed: narration, research, caption,
`words.json`, `script.json`, authoring (`02-blender/author.py`),
`02-three/{scene.js,shots/*.js,beats.json}`, overlay content
(`05-overlay/build.py`), the generated `05-overlay/index.html`,
`CHECKPOINTS.md`, the report, and the production record. Audio, frames, the GLB, `parts.json`,
`timeline.json`, video, cover, and `06-output/` are ignored because they can be
regenerated; `06-output/judge/gate<G>-r<N>.json` is still committed as a
decision artifact when it exists.

`CHECKPOINTS.md` is copied from the template and used by `run.py --pause` to
show the Gate 0–4 checklist. Sign it after the human has really checked;
never claim a gate passed without the human.

The shared pipeline scripts are in `../../scripts/`, not in this folder.
