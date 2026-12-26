# TUTORIAL — step-by-step production

For the AI operator (main agent = orchestrator) and its subagents. Hard rules: `AGENTS.md`. System design and file contracts: `ARCHITECTURE.md`. Creative contract: `DESIGN.md`. Numeric limits and pitfalls: `docs/RUNBOOK.md`. The human is still the decider at every gate; AI cannot skip Gate 1 and Gate 4.

`python` = `.venv/bin/python` from the repo root. Production folder = `production/<slug>/`. Paths below are relative to the production folder unless marked otherwise.

## 1. Pipeline model

- Deterministic: frames come from scene code + data, not a video generator. Open-source 3D models are cached locally and checksum-verified before render.
- Audio first: stage 2 before 3–4; scene/plate duration comes from `words.json`.
- Plate and overlay are separate: wrong caption → re-render the overlay only.
- One heavy job at a time on the baseline GTX 1050 Ti 4 GB: Blender authors, Chrome/WebGL2 renders the plate; no parallel render.
- Main agent orchestrates; subagents do bounded work; long renders run in the background.

```mermaid
flowchart TD
  N["narration.txt + facts.md + spelling.json"] --> T["2 · TTS + align"]
  A["storyboard.md<br/>beat plan"] --> S["3 · Author 3D"]
  T --> W["words.json + narration-clean.wav"]
  W --> S
  S --> R["4 · Render plate (WebGL)"]
  R --> E["5 · plate.mp4"]
  W --> O["6 · Overlay"]
  E --> O
  O --> H["7 · film-silent.mp4"]
  H --> F["8 · film-final.mp4"]
  W --> F
```

### 1.1 Orchestrator loop

The main agent keeps the human conversation, the plan, the gates, and the long jobs. Staff work goes to a subagent with a written brief; the main agent verifies the result with a real command.

| Step | Main agent | Evidence to keep |
|---|---|---|
| Scope | Read `job.env`, `01-research/`, `CHECKPOINTS.md`; pick one deliverable | the file list + acceptance check |
| Dispatch | Write a brief per deliverable (see 1.2); one subagent = one file scope | the brief |
| Verify | Re-run the deciding command: `git diff --stat`, `check_*`, `qa_*`, `ffprobe`, frame count | command + exit code |
| Integrate | Run stages 2–8; merge drafts into `report.md`/`history.md` | `timing.json`, `qa/`, gate record |
| Pre-gate judge | Before Gates 0, 2, 3 (not Gate 1 or Gate 4: pure human listening/watching), dispatch matching fresh `judge-gate<G>` subagent (`.opencode/agents/judge-gate<G>.md`) with `OUTPUT_FILE`; it writes `gate<G>-r<N>.json`; main agent reads/validates, triages; owner fixes; re-run check; re-judge (default max 5 rounds, more only with explicit human approval) | `06-output/judge/gate<G>-r<N>.json` (gitignored) |
| Gate | Present evidence; human approves | `CHECKPOINTS.md` row + date |

Never run two `run.py` processes at once (`06-output/timing.json` is shared). Report a subagent's claim as **claimed, not verified** until a command confirms it.

### 1.2 Subagent brief template

```text
Repo: <repo-root>
Production: production/<slug>/          # read job.env via scripts/jobcfg.py
Task: <one bounded deliverable>
Read first: AGENTS.md, TUTORIAL.md §<n>, <input files>
You may write: <exact files>            # nothing else
Do not run: run.py, blender, hyperframes render, TTS, encode, finalize
Do not change: facts/numbers, labels, caption style, fonts, colors, thresholds
Return: <format> + what you checked + open questions
```

Rules: one owner per file per wave; a subagent that is blocked returns the blocker (it does not loosen a rule to finish); the main agent re-checks every deliverable before it lands in a gate.

### 1.3 Background jobs

Anything that can take minutes runs in the harness background mode (it returns immediately), logged to `06-output/logs/` (ignored by git). Use `--yes`/`--pause none` for backgrounded `run.py`; a background job cannot answer a gate prompt.

```bash
# from the repo root; start it with the harness background mode
mkdir -p production/<slug>/06-output/logs
python run.py <slug> --only 4 --yes > production/<slug>/06-output/logs/stage4.log 2>&1
# plain shell instead of the harness: append & and record the PID
# then check once, not in a poll loop
tail -n 20 production/<slug>/06-output/logs/stage4.log
```

| Stage | Mode |
|---|---|
| 4 plate render (WebGL, ~7 min; budget 10–15 min cold) | always background; one heavy job at a time |
| 2 TTS, 3 author/stills, 7 HyperFrames | background if the harness timeout is shorter than the job |
| 5 encode, 6 overlay, 8 finalize | foreground (short) |

While stage 4 runs, the main agent can dispatch read-only work (QA triage, report draft, docs/tests) and review them. Do not start stage 5 before the render exits and `qa_frames.py` + `check_loop.py` pass.

### 1.4 Pre-gate judge loop (Gates 0, 2, 3; default max 5 rounds)

Gate 1 has no judge (the human listens to the narration on a phone) and Gate 4 has no judge (the human watches the final film). Before pausing for Gates 0, 2, and 3, the main agent runs the judge loop:

1. Run the gate's deciding checks and assemble its packet (`prompts/AI_JUDGE.md` → Pre-gate judge protocol).
2. Pick the next round `N` (starting at 1, never overwrite an earlier round). Rounds 1–5 are the default cap; `N > 5` needs explicit human approval. Ensure `06-output/judge/` exists, and dispatch the matching fresh gate judge subagent (`judge-gate0`, `judge-gate2`, or `judge-gate3`) with the packet and `OUTPUT_FILE: production/<slug>/06-output/judge/gate<G>-r<N>.json`. The judge writes only that file with the strict 6+5 rubric JSON (`konten`, `teknis`, `masalah`, `saran`, `putusan`, `keyakinan_lanjut` 0–100) and replies `Hasil sudah tertulis di <path>.`
3. Read and validate the file, then triage findings; delegate fixes to the file owner; never change facts/numbers/labels/caption style/thresholds/render architecture to satisfy the judge. `06-output/judge/` is gitignored.
4. Re-run the deciding command and re-judge. Stop early when there is no new actionable finding or no improvement; otherwise stop after round 5 and present open findings to the human. Do not run round 6 or later without explicit human approval.
5. Present the latest judge JSON, `keyakinan_lanjut`, and open findings at the gate. The human decides: approve the gate, approve the next judge round based on the latest `saran`, or direct a manual correction. The judge is advisory; the human still decides.

## 2. Prerequisites & installation

| Tool | Version | Purpose |
|---|---|---|
| Blender | **5.3.1** (default; 5.3.1+) | authoring only (geometry → GLB) |
| Python | 3.11+ | orchestration |
| Node.js | 22+ | HyperFrames + the plate renderer (`three`, `puppeteer-core`) |
| Chrome/Chromium | 120+ | headless WebGL2 plate render |
| FFmpeg | 6+ | encode, mux, loudness |
| faster-whisper | latest | per-word timestamps |
| GPU | NVIDIA dGPU 4 GB (baseline GTX 1050 Ti) | WebGL2 in Chrome; driver current |

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
npm install                      # three + puppeteer-core (repo root)
blender --version && node --version && google-chrome --version && ffmpeg --version
```

`npm install` is required before stage 4: the page resolves `three` from
`node_modules/three` and `render.mjs` launches the system Chrome through
`puppeteer-core`. `node scripts/three/probe.mjs` prints the renderer string the
plate will use. On a headless/VM host Chrome may need `--no-sandbox`, which
`render.mjs` already passes.

The pipeline's default Blender is **5.3.1**. Stage 3 preflight runs
`blender --version` and rejects anything older than 5.3.1, so put that build
first on `PATH`. The Linux x64 build is at
`https://download.blender.org/release/Blender5.3/`; verify it against
`blender-5.3.1.sha256` before extracting.

Blender needs no render device any more; it only runs `author.py` in background
mode. A `.blend` is never written by the pipeline. The optional `-- --preview`
uses a viewport render for debugging and can refuse in a headless Blender; that
is not a plate frame.
`faster-whisper` downloads the `small` model (~150 MB) on first use.

TTS (`.env` at the repo root; copy `.env.example`; no TTS CLI flags):

| Engine | `.env` | Note |
|---|---|---|
| OpenRouter (default) | `TTS_ENGINE=openrouter`, `OPENROUTER_API_KEY=...`, `OPENROUTER_VOICE=248cf6d6ff744c2ba09d379de5c118ae` | Fish Audio S3 Pro `:free`, voice Toren (ID); the key is read only from `.env`. |
| Edge | `TTS_ENGINE=edge` | Free, needs internet. |
| Google Cloud | `TTS_ENGINE=google`, `GOOGLE_APPLICATION_CREDENTIALS=/path/to/key.json` | Service account; `id-ID-Wavenet-A`. |
| Piper | `TTS_ENGINE=piper`, `PIPER_MODEL=id_ID-voice.onnx` | Offline, lower quality. |

Default model `fish-audio/s3-pro:free` (winner of the 24 Dec 2026 TTS test), voice Toren (`248cf6d6ff744c2ba09d379de5c118ae`). Before the request, stage 2 applies `spelling.json` and then `zyphra-textnorm` (`id`) to the spoken text; ` - ` becomes a comma and spaces before punctuation are removed. For voice cloning, set `OPENROUTER_REFERENCE_AUDIO=assets/sample-voice.wav` (path relative to the repo root); stage 2 reads the exact transcript from the sibling `sample-voice.txt` and sends both as `input_references` instead of `OPENROUTER_VOICE`. HeyGen remains available by setting `OPENROUTER_MODEL=heygen/heygen-voice-1-turbo` (voices: `nadine`, `tabitha`, `bram`, `gareth`, `noelle`, `meredith`, `sabrina`, `lucian`, `weston`, `vincent`). On `429` → wait for the reset or switch to a paid model.

## 3. Starting a production

```bash
python run.py --new "Kenapa kompas selalu menunjuk utara?"
# fill production/<slug>/01-research/narration.txt, facts.md, storyboard.md, caption.txt, spelling.json, labels.json
python scripts/check_narration.py --production production/<slug> --strict
python scripts/check_storyboard.py --production production/<slug> --strict
python run.py <slug>
```

`run.py --new` copies `template/`, strips the `.example` suffix (except `music.json.example`), and creates `job.env`, `CHECKPOINTS.md`, `report.md`, `history.md`, `02-blender/author.py`, `02-three/{scene.js,shots/s1.js,beats.json}`, `build.py`, `labels.json`, `storyboard.md`, `models.json`.

Flags:

| Flag | Effect |
|---|---|
| `--from N` | Start at stage N; default 2. |
| `--only N` | Only stage N. |
| `--skip-tts` | Skip TTS, still realign. |
| `--skip-check-narration` | Skip Gate 0 (narration lint). |
| `--skip-check-storyboard` | Skip Gate 0 (storyboard check). |
| `--skip-qa` / `--skip-qa-three` / `--skip-check-labels` | Skip the related QA; do not use for a new production. `--skip-qa-scene` is the old spelling and still works. |
| `--strict-qa-three` | Treat a `qa_three` advisory warning as a failure (alias: `--strict-qa-scene`). |
| `--pause 2,3,6,8` | Stop at the gates; TTY default. |
| `--yes` | Non-interactive; the human gates still apply. |
| `--range A-B` | With `--only 4`. |

## 4. Production structure

| Path | Contents | Commit |
|---|---|---|
| `01-research/narration.txt` | narration, 150–158 words; inline TTS tags allowed | yes |
| `01-research/facts.md` | facts + numbers + labels + sources | yes |
| `01-research/storyboard.md` | storyboard per beat (SID, object, action, role) | yes |
| `01-research/caption.txt` | posting caption + hashtags | yes |
| `01-research/models.json` | open-source 3D model metadata + license | yes |
| `01-research/spelling.json` | TTS pronunciation corrections | yes |
| `01-research/labels.json` | labels + word anchors | yes |
| `02-blender/author.py` | Blender authoring: geometry → one GLB + `parts.json` | yes |
| `02-blender/assets/models/<id>/` | 3D model cache (downloaded) | no |
| `02-three/scene.js` | shot registry (`s1`, `s2`, …) | yes |
| `02-three/shots/sN.js` | one shot: `build(THREE, ctx)` → `{ cam }` | yes |
| `02-three/beats.json` | shot id → beat SIDs | yes |
| `02-three/index.html` | shared loader (copied from the template) | yes |
| `02-three/assets/scene.glb` | Blender export (generated) | no |
| `02-three/parts.json`, `02-three/timeline.json` | part contract + shot times (generated) | no |
| `03-plate/f_*.png` | rendered frames + `manifest.json` | no |
| `04-audio/words.json` | word timestamps + `sentences` | yes |
| `04-audio/script.json` | sentences + SIDs | yes |
| `04-audio/narration*.wav` | audio | no |
| `05-overlay/build.py` | production overlay content | yes |
| `05-overlay/index.html` | build output | yes |
| `05-overlay/hyperframes.json` | composition configuration | yes |
| `05-overlay/assets/plate.mp4` | encoded plate | no |
| `05-overlay/assets/music/*`, `assets/sfx/*` | licensed assets | no |
| `06-output/` | film, cover, caption, QA, `timing.json` | no |
| `06-output/judge/gate<G>-r<N>.json` | pre-gate judge rounds | no |
| `job.env` | production numbers | yes |
| `CHECKPOINTS.md`, `report.md`, `history.md` | contract + notes | yes |

`06-output/judge/*.json` is gitignored like the rest of `06-output/`. Do not commit audio/frames/video.

## 5. Stage 1 — research & narration

Every number must be in `facts.md` with a label:

| Label | Meaning |
|---|---|
| **RESMI** | Specification/number from the manufacturer, manual, or official document. |
| **MEDIA** | Third-party review/measurement; name the source. |
| **DIMODELKAN** | Our own computed result; shown on screen only together with its formula. |

Minimum facts table: `| Fact | Number / value | Label | Source |`.

Narration:

- 150–158 words; hard fail >165. Inline TTS tags are not counted as words.
- One sentence per line, prefix `S01|`, `S02|`, …; `#` comments are ignored. Without a prefix, SIDs are generated automatically from `. ? !`.
- Optional inline TTS tags (`[serious]`, `[pause]`, …) live in the same `narration.txt` lines. This is the single source; there is no separate `narration-tts.txt`. Tags are lowercase English, have no closing form (`[/serious]` is invalid), and need a space after the tag. `check_narration.py --strict` validates them at Gate 0.
- Structure: sentence 1 = a daily-life fact the audience already knows; sentence 2 = the one core question; middle = cause + mechanism + answer; effect; last sentence = a deliberately hanging fragment that sentence 1 completes on loop.
- Casual tone: `gak`, `kayak`, `bikin`, `cuma`, `pas`, `biar`, `ngatur`, `nurunin`. No `sangat`, `sekali`, `banget`.
- Short sentences, one technical term per sentence. The hanging last sentence is the exception: it is a fragment.
- No greetings, filler, empty superlatives, CTA.
- Posting caption: fact → question → explanation → coda → hashtag.

`spelling.json` maps written text → what is spoken:

```json
{"magic com": "mejikom", "timer": "taimer", "103 °C": "seratus tiga derajat", "CVT": "ce-fe-te"}
```

`labels.json`: `text`, `anchor` (`S02`, `S02 komponen`, a phrase, or `END`), optional `anchor_end`/`duration`, `offset` (|offset| ≤ 0.3), `style` (`chip/headline`), optional `area`. A number in a label must be in `facts.md`.

`storyboard.md`: a table of visual beats. Required columns `SID`, `Object`, `Action`, `Role`; extra columns such as `Camera`, `Background`, `Illustration`, `Motion` also count as shot description. SIDs may be ranges (`S02–S06`). The first beat is `Hook` (it visualizes the known fact and the question), the last is `Loop`/`Closing` (or `Penutup`), and the object in the first beat must appear again in the last beat — that is what forces a visual loop, not just a sentence loop.

Beats must be detailed, not placeholders. For each beat write: what object appears, how it moves, what the illustration looks like, which part moves, where the camera is and where it moves, and what objects surround it. The standard: a human at Gate 0 can already picture the frame without asking. `check_storyboard.py --strict` checks SIDs against the narration, coverage of all SIDs, beat order, the hook object coming back, and flags beats whose description is under 8 words or does not mention the camera. `loop_pose` (warning) requires the last beat to mention the camera/pose returning to the first frame — the same object alone is not enough for the seam. Those thresholds are rough markers, not a quality guarantee. This plan is the director's intent, not code: the shots in `02-three/shots/*.js` still translate it.

Gate 0: the human approves the topic, facts, storyboard, labels, caption, spelling. Tools: `check_narration.py --strict` + `check_storyboard.py --strict`; the label plan is reviewed by the human, and `check_labels.py --strict` runs later before stage 6. Run the pre-gate judge loop (§1.4) before Gate 0; without `words.json`, tempo/word-sync/visual are not scored.

Orchestration at stage 1: after the human approves the question, a writing subagent may draft the narration, facts audit, storyboard, or caption. The main agent re-runs the checks and merges; the subagent never approves a number and never invents a source. If a number has no source, stop and ask — do not let a subagent fill the gap.

## 6. Stage 2 — TTS + alignment

```bash
# from the repo root; TTS settings come from .env
cd production/<slug>
../../.venv/bin/python ../../scripts/04_tts_align.py
# or via the orchestrator:
../../.venv/bin/python ../../run.py <slug> --only 2
```

Output:

| File | Contents |
|---|---|
| `narration.wav` | raw TTS audio. |
| `narration-clean.wav` | 48 kHz mono, pauses trimmed, loudnorm prep. |
| `narration.backup-N.wav`, `narration-clean.backup-N.wav` | previous take, renamed before the new one is written. |
| `words.json` | `{dur, offset, tail, sentences, words}`; every word has a `sid`. |
| `script.json` | sentences + SIDs; written by stage 2 by default. |

`01-research/narration.txt` is the single narration source. Inline tags (`[serious]`, `[calm]`, `[pause]`) sit on the same `S01|` lines as the spoken text. Stage 2 sends the tagged text only to tag-supporting OpenRouter models (`heygen/...` and `fish-audio/...`); `words.json`, captions, labels, and the sentence text in `script.json` use the same text with the tags removed. Tags are inline (no `[/tag]`), lowercase English, and need a space after the tag. Other engines/models strip them with a warning. A malformed tag stops stage 2 before the TTS request.

The OpenRouter request sends only `model`, `input`, `response_format` (`mp3` for Fish, `pcm` for HeyGen), and either `voice` or `input_references` (reference audio + sibling `.txt` transcript when `OPENROUTER_REFERENCE_AUDIO` is set), plus `provider.options.heygen.language` for HeyGen. `pitch_shift`, `pitch_variance`, `expressiveness_boost`, and `seed` are not exposed; adding them is a pipeline change and needs a human decision.

Before a new take is written, the previous `narration.wav` / `narration-clean.wav` are renamed to `*.backup-N.wav`. N is one higher than the highest existing backup, so the raw/clean pair of one take shares the same suffix; an existing backup is never overwritten. `--skip-tts` with `AUDIO_PREP=1` also backs up `narration-clean.wav`, because loudnorm rewrites it.

`AUDIO_PREP=1` (default): trim pauses 0.12/0.30 s, atempo max 1.10× only when the clean audio is above 75 s, one-pass loudnorm to −16 LUFS. Set `0` to disable prep. If it is still >90 s after prep, the script stops; trim the narration, do not force the tempo. Audio in the 60–75 s band keeps its natural pace.

Check:

```bash
ffprobe -v error -show_entries format=duration -of csv=p=0 04-audio/narration-clean.wav
../../.venv/bin/python ../../scripts/jobcfg.py --production . --key DUR
```

A difference between the last word's `end` and the audio duration >0.3 s = alignment problem; do not continue. Do not hand-edit `words.json`; rerun TTS/alignment. One narrator, one request; max 2 takes without approval.

Main agent: run stage 2 and the checks above. A subagent may audit `words.json` structure or word count, but never re-run TTS or edit `words.json`. Gate 1 belongs to the human.

Gate 1: the human listens on a phone and approves `words.json`. No pre-gate judge — pure human listening.

## 7. Stage 3 — Author 3D

Blender no longer renders. Stage 3 builds geometry and materials, exports **one**
GLB, and writes the machine-readable part contract; the camera, lights, motion,
and pixels belong to stage 4.

```
02-blender/author.py ──(blender -b --python)──> 02-three/assets/scene.glb
                                              + 02-three/parts.json
04-audio/words.json + 02-three/beats.json ──(three_timeline.py)──> 02-three/timeline.json
```

`02-blender/author.py` contains only film content; helpers live in `scripts/author_kit.py`.

The main object comes from an open-source model, not primitives. The flow:

```bash
# 1. Add a model (Poly Haven example, CC0) to 01-research/models.json
python scripts/model_kit.py -p production/<slug> \
  add-polyhaven vintage_electric_kettle --id kettle

# 2. Download + verify into 02-blender/assets/models/kettle/
python scripts/model_kit.py -p production/<slug> prepare

# 3. Import it in author.py
#    ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
#    kit.origin_to(part, kit.bbox_center(part))   # pivot for a rotating part
```

`run.py` runs `prepare` automatically before stage 3. GLB/glTF is preferred; `includes` is required for Poly Haven glTF (`.bin` + textures). Accepted licenses are only CC0, CC BY, and Public Domain. Schema details, sources, and pitfalls: `docs/MODEL3D.md`.

```python
import sys
from pathlib import Path

FILE = Path(__file__).resolve()
for parent in [FILE.parent, *FILE.parent.parents]:
    if (parent / "scripts" / "author_kit.py").is_file():
        sys.path.insert(0, str(parent / "scripts"))
        break
from author_kit import run

def build(kit, ctx):
    kit.world((0.85, 0.87, 0.90), 1.0)          # preview background only
    floor = kit.cube((6, 6, 0.1), (0, 0, -0.05),
                     kit.material("Floor", (0.92, 0.93, 0.95), 0.65))
    floor.name = "Floor"
    floor.data.name = "Floor"

    ref = kit.model("kettle", location=(0, 0, 0), size=0.9)
    body = kit.join(kit.model_objects(ref), "Kettle_Body")   # split/join by material
    kit.origin_to(body, kit.bbox_center(body))               # → Three.js pivot
    kit.require("Kettle_Body")

if __name__ == "__main__":
    run(build, __file__)
```

The kit provides `world`, `material`, `emission`, `cube`, `plane`, `cylinder`, `torus`, `sphere`, `text`, `empty`, `model`, `has_model`, `list_models`, `join`, `cut`, `bevel`, `origin_to`, `bbox_center`, `bake_modifiers`, `shape_key`, `require`, `role`, `anchor`, `export_glb`, `write_parts`, `dump_snapshot`. There is no camera, lamp, marker, visibility, or render helper: those would write things the renderer ignores. `FPS` and `DUR` come from `job.env` via `jobcfg.py`; authoring never needs `words.json` and never renders a frame.

Modes (arguments after `--`):

| Mode | Effect |
|---|---|
| `build` (default) | Build, validate, export `02-three/assets/scene.glb` + `parts.json`. |
| `none` | Build and validate in memory only; write nothing. |
| `--preview` | Also render a 360 px viewport still to `02-blender/preview.png` (debug only). |
| `--dump PATH` | Write a JSON snapshot (names/bbox/pivots) for debugging. |
| `--required A,B` | Names the shots depend on; same as `kit.require(...)`. |

```bash
# from the repo root
cd production/<slug>
blender -b --python 02-blender/author.py
blender -b --python 02-blender/author.py -- none --dump /tmp/author.json
blender -b --python 02-blender/author.py -- --required Kettle_Body,Floor
```

### 7.1 The contract: one GLB + `parts.json`

The GLB is the only thing Blender hands to the renderer. Everything the shots
address must therefore be stable and checkable without Blender or Chrome.

| Item | Contract |
|---|---|
| Files | one `02-three/assets/scene.glb`; one `02-three/parts.json`; no animation, no cameras, no lights in the GLB. |
| Units | metres, Y-up, `front: "+Z"` (the exporter converts Blender Z-up once, in `author_kit.gltf_point`). |
| Names | every mesh matches `^[A-Z][A-Za-z0-9_]*$` and does not depend on import order. |
| Role | `hide`, `ghost`, `static`, or `morph`. `morph` requires at least one shape key. |
| Pivot | `pivot` is the object origin in glTF space and must be **inside** the bbox (±1 mm). This is what the runtime rotates and scales around. |
| Anchors | named points inside the object bbox, e.g. `Unit_Body.indoor`, `Vent_Frame.front`, that a shot can rely on without guessing coordinates. |
| Morph | `shape_keys` and `morph_targets` share the same names, so a shot can drive a shape key by name. |

`parts.json` is produced by `author_kit.write_parts` (`schema: 1`, `glb`,
`units`, `up`, `front`, `required`, `objects{name: role/pivot/bbox/anchors/morph_targets/shape_keys}`).
`kit.run()` validates the whole document in memory *before* writing, so a missing
required name, an outside pivot, or a `morph` role with no target fails before a
GLB the renderer would mis-read exists.

```bash
python scripts/check_parts.py --production production/<slug>
```

`check_parts.py` reads the GLB container directly (stdlib only) and compares it
with `parts.json`: names exist and are unique, `required` names are meshes, no
orphan mesh in either direction, bbox min ≤ max, pivot and anchors finite and
inside the bbox, morph targets present with matching names. Exit 1 on any FAIL;
the report goes to `06-output/qa/parts.json`. **A missing or renamed pivot is
exactly the silent failure this catches** — the shot would render without that
part and nothing else would notice.

`kit.bake_modifiers(obj)` must run before `kit.shape_key(obj, ...)`: the glTF
exporter cannot apply a modifier to a mesh that already has shape keys, and it
exports the unmodified shape without warning.

### 7.2 Timeline: `beats.json` + `words.json`

`02-three/beats.json` maps a shot id to the beat SIDs it covers:

```json
{"schema": 1,
 "beats": [{"shot": "s1", "sids": ["S01", "S02"]},
           {"shot": "s2", "sids": ["S03"]}]}
```

`scripts/three_timeline.py` merges that with `04-audio/words.json` (through
`scripts/cues.py`, the single source of sentence timing) into
`02-three/timeline.json`:

```bash
python scripts/three_timeline.py --production production/<slug>          # write
python scripts/three_timeline.py --production production/<slug> --check  # validate
python scripts/three_timeline.py --production production/<slug> --json
```

Rules, all reported together: every SID in `words.json` is covered exactly once
and in order, beats are contiguous, shot ids match `^s[0-9]+$` and are unique,
and the shot durations sum to `DUR` within one frame. `timeline.json` holds
`schema`, `total`, `fps`, `words_sha256`, `beats_sha256`, and `shots[]` with
`shot`/`start`/`dur`, and per-SID `start`/`end`/`offset`. The shot list itself is
never hardcoded: a narration edit changes it without editing `scene.js`.

One honest caveat: the loader passes `shot`, `duration`, `total`, but **not**
`timeline`, so a shot cannot read beat times at runtime. The proof production
copies a beat's fraction into the shot as a named constant with a comment
(`const BEAT_S05 = 4.58 / 9.56;`). That constant is a copy of `timeline.json`,
so re-running `three_timeline.py` after a narration edit means re-checking it
(`qa_three` stills at the SID starts make the mismatch visible).

`run.py` runs both checks as hard contracts after stage 3 (and again before a
stage-4-only run): `parts.json` ↔ GLB, then the timeline. Either failure stops
the pipeline.

### 7.3 Shots: `scene.js` + `shots/sN.js`

`02-three/index.html` is the same file as `scripts/three/index.html` (the loader is
shared; `run.py --new` copies it in). It knows nothing about a film: it reads
`timeline.json`, imports `scene.js`, builds one `THREE.Scene` + composer per
shot, and exposes `window.renderAt(t)`.

`02-three/scene.js` registers the shots; the key must equal `timeline.json`'s
`shots[].shot`:

```js
import s1 from "./shots/s1.js";
import s2 from "./shots/s2.js";
export const shots = { s1, s2 };
```

Each `02-three/shots/sN.js` exports `default { build(THREE, ctx) }` and returns
`{ cam }` (optionally `bloom`, `bloomRadius`, `bloomThreshold`). A missing key or
a missing `cam` is a hard init error naming the shot, not a black frame.

The `ctx` the loader passes:

| Key | Meaning |
|---|---|
| `scene` | the `THREE.Scene` for this shot. |
| `anim` | `anim.onUpdate((tLocal, p) => …)`; `tLocal` = seconds into this shot, `p` = 0→1 across it. |
| `stage` | `scripts/three/stage.js`: `COL_BG`, `apply(scene, opts)`, cached PMREM environment, `makeComposer`. |
| `assets` | `root` (the loaded GLB), `parts` (parsed `parts.json`), `envTex`, `pmrem`. |
| `THREE` | the imported namespace. |
| `renderer` | the `THREE.WebGLRenderer` (read-only; the loader owns size/pixel ratio). |
| `W`, `H`, `SS`, `fps`, `aspect` | plate numbers; `aspect = W/H`. |
| `shot`, `duration`, `total` | this shot's id and duration, and the film total in seconds. |

Five rules for every shot:

1. **Pure function of time.** No `requestAnimationFrame`, `Math.random()`, `Date`,
   or state carried between frames — frame 900 must render without frames 1–899.
2. **Cyclic in value *and* velocity.** A push-in then pull-out returns to the same
   value with reversed velocity and feels stopped. Use something like
   `Math.sin(TAU * p)` or `6.1 + 0.3 * Math.sin(2*Math.PI*t)`, driven by `p` or
   by absolute time over the whole film.
3. **No text in the canvas.** Every word is HyperFrames (stage 6). 3D text is only
   embossing on a product, never a label or caption.
4. **Camera from `rig.js`.** `rig(ctx, {fov, height, fill, az, el, target, offsetY, offsetX})`
   returns `{cam, target, set(...)}`; `set()` takes absolute values, never deltas.
   QA stills stay correct because the rig reads the live viewport from `ctx`.
5. **Lighting via `stage.apply(scene, opts)`.** One shared studio: silver plate
   `#e9ebee`, warm key + cool rim + fill + hemisphere, RoomEnvironment IBL. Do
   not build a private light rig per shot.

Frame size: the plate is 9:16, so **width is the tight dimension**. `fill` is a
fraction of the frame *height*; the visible width is only `fill * 0.5625`. A
turning 0.55 m wide block needs `fill ≈ 0.46`, not 0.55, or it leaves the frame
at the sides.

Visual:

| Rule | Value |
|---|---|
| Camera | Perspective (`rig.js`, 26° default), not orthographic. |
| Background | Bright silver `#e9ebee` (`stage.COL_BG`), pre-compensated through the inverse ACES curve at `TONE_EXPOSURE = 1.4`. The floor is a `ShadowMaterial` plane so contact shadow does not tint the plate. |
| Light | `stage.apply`: warm key (only shadow caster), cool rim, low fill, hemisphere, `RoomEnvironment` IBL. |
| Cutaway | Author a boolean cut in Blender (`kit.cut`), then expose the cut part as its own named mesh. |
| Colour | Consistent across films; use the codes below. |
| Motion | Calm camera; one slow move. |
| Loop | Cyclic in value **and** velocity over the film, so the guard frame (rendered at `t=0`) is identical to frame 1. |

| Color | Value 0–1 | Meaning |
|---|---|---|
| Red | `(0.82, 0.18, 0.16)` | heat / electricity |
| Blue | `(0.10, 0.35, 0.90)` | magnetism |
| Yellow | `(0.95, 0.85, 0.25)` | this part, right now |
| Green | `(0.15, 0.60, 0.30)` | safe / warm |
| Orange | `(0.95, 0.55, 0.15)` | hotter than it should be |

Word-based timing comes from the timeline, not invented seconds: the shot is
timed by `ctx.total`/`ctx.duration` and by beat fractions it derives from
`timeline.json` (the proof production stores e.g. `4.58 / 9.56` as a constant
with a comment naming the SID). No shot may read the clock or invent a duration
that `three_timeline.py` did not produce. A label/cue anchor that is not found is
a hard failure in `check_labels.py`; a SID not covered by `beats.json` is a hard
failure in `three_timeline.py`. Beat constants are a copy — after a narration
edit, re-check them against the regenerated `timeline.json`.

Orchestration at stage 3: a coding subagent may write `02-blender/author.py` and
`02-three/{scene.js,shots/*.js}` from the approved storyboard. Give it the SIDs,
the shot list, the camera rules, and the exact file scope. The main agent runs
Blender, `check_parts.py`, `three_timeline.py`, `qa_three.py`, and reviews the
contact sheet before Gate 2. A build failure and its log go back to the subagent
with the error — the subagent does not loosen the rules (no orthographic camera,
no text in the canvas, no hardcoded FPS/duration) to make it build.

Gate 2: `check_parts.py` proves the GLB contract; `qa_three.py` renders stills
through the real renderer (frame 1, the last video frame, the guard, and every SID
start — 17 on the proof production), builds `06-output/qa/preview/contact-sheet.jpg`
+ a 3×4 colour grid, and flags near-black stills (same thresholds as
`qa_frames.py`) as critical; `check_loop.py` reads the seam (`--range A-B` on a
sample before the full render). Camera travel, camera
jumps, flash peaks, and any HUD/child object are **checked by a human** here —
no tool covers them. The human opens the contact sheet and 3–5 stills. Before
Gate 2, run the pre-gate judge loop (§1.4) with `judge-gate2`; the visual score comes only from
the contact sheet/stills.

## 8. Stage 4 — Render plate (WebGL)

Chrome headless drives the plate page through `puppeteer-core`; Three.js draws
with WebGL2. `scripts/02_render_plate.sh` owns the operational parts (GPU
preflight, static server, archive decision, readable log) and calls
`scripts/three/render.mjs`, which takes one screenshot per frame.

```bash
# from the repo root, in background mode (non-TTY → --yes)
python run.py <slug> --only 4 --yes
# or from the production folder:
bash ../../scripts/02_render_plate.sh --resume
```

**Always run the full render in the background.** It is ~7 minutes measured
(414 s on the proof production) but budget 10–15 minutes on a cold start or a
slower GPU — the main agent uses the wait to dispatch read-only work (QA triage,
report draft, docs/tests). Do not poll in a sleep loop: wait for the completion
notification, or check the log once at a decision point. Only one heavy job at a
time.

Preflight: `node scripts/three/probe.mjs` prints the Chrome WebGL renderer string
and exits 1 when WebGL2 is missing or the renderer is software (SwiftShader /
llvmpipe). `02_render_plate.sh` refuses to start a render in that case, because a
software fallback renders 10–50× slower.

`scripts/three/server.mjs` serves the **repository root**, so the page's absolute
importmap paths (`/node_modules/three/...`, `/scripts/three/...`) resolve from any
production depth. Port 8787 may be taken; the script falls back 8787 → 8797 and
only reuses a server that answers with this repo's loader.

The page is `02-three/index.html` → `02-three/scene.js` → `02-three/shots/s1..sN.js`.
`--width/--height/--supersample/--antialias` come from `job.env`
(`PLATE_WIDTH`, `PLATE_HEIGHT`, `SUPERSAMPLE`, `ANTIALIAS`). `SUPERSAMPLE` draws
`PLATE_WIDTH × SS` pixels into a `PLATE_WIDTH / SS` CSS box, so the PNG stays
exactly `PLATE_WIDTH × PLATE_HEIGHT`; measured through `render.mjs` at
1080×1920, SS=2 vs SS=1 differs on 4.61 % of pixels (>2) at frame 30 and
2.63 % at frame 600, and `SUPERSAMPLE=1` is the production default.

The plate renders **N+1 frames**: `1..N` go into the video, frame `N+1` is a guard
that must equal frame 1 and is not encoded. `FRAMES` (from `jobcfg.py`) stays
N = duration × fps; `RENDER_FRAMES` = N+1. The guard is rendered at **`t=0`**, not
at `(N+1−1)/fps` — that was a real bug (frame 1 vs guard `max 36`) and is now
covered by `tests/test_guard_frame.py`.

`03-plate/manifest.json` records `renderer: "three"`, `three`, `chrome`, `gpu`,
`samples` (the supersample factor), `antialias`, `scene_sha256`, `frames`,
`video_frames`, `guard_frame`, `fps`, `first`, `last`, `mode`, `partial`,
`ranges`, `started_at`, `finished_at`, `width`, `height`. The manifest names a
`guard_frame` only when the range starts at 1 and ends at the video frame + 1.
`--resume` only skips
frames when the hash + frame count + fps + samples match, `partial` is false, and
`renderer` is `three`. Scene changed → TTY asks for confirmation, non-TTY stops;
`--force` answers that confirmation without a prompt, and the previous frames are
archived to `03-plate.old/<utc>/` (not delete). `--clean-old --force` is the only
way to delete.

```bash
bash ../../scripts/02_render_plate.sh --range 420-480   # re-render a window
bash ../../scripts/02_render_plate.sh --dry-run         # plan only, no Chrome
```

There is no separate re-render script any more: a window is a `--range` flag on
the same script, and it archives the frames it replaces.

A range render is `partial=true` **only when it would mix two different
scenes** — that is, when the existing manifest does not match this scene's hash,
frame count, fps and samples. Repairing a few frames of the same scene (the
normal case: one bad frame) keeps the plate encodable, because the rest of the
frames still belong to the scene that produced them. When it *is* partial,
`run.py` refuses to encode and a full render is required.
`check_loop.py --range 1-B` reads the guard identity of that sample before the
full render (the sample must include frame 1: the guard is rendered at `t=0`).

Frame QA before encoding:

```bash
python scripts/qa_frames.py --production production/<slug>
```

Near-black (`dark_ratio ≥ 0.98` and `mean ≤ 16`) = critical and blocks encoding;
neighbour differences = advisory. Result in `06-output/qa/scan.json`, crops
`frame-suspect-*.jpg`. Exit 0 even with a suspect; the decision is the human's.

Time budget: baseline GTX 1050 Ti Max-Q 4 GB, 1080×1920, ss=1, aa=1, measured 414 s for 1,813
frames (4.4–6.1 fps) and 659 MB of PNG. One still via `still.mjs` is 1.9 s
including Chrome and server start (0.65 s each for six in one call), so look
development happens on stills, not on a full render.

## 9. Stage 5 — encode plate

```bash
# from the production folder
bash ../../scripts/03_encode_plate.sh
```

Produces `05-overlay/assets/plate.mp4` (H.264, CRF 18, yuv420p, exactly N frames). Encoding verifies the guard `f_<N+1>.png` exists, the frame count ≥ N+1, and manifest `last == N+1`; otherwise encoding stops. Do not use `crf 0`; the file is large and Chrome decodes it slowly.

## 10. Stage 6 — overlay

`05-overlay/build.py` is content only; the engine is `scripts/overlay_engine.py`, primitives are in `scripts/overlay_kit.py`.

| Module | Contents |
|---|---|
| `overlay_engine.py` | karaoke caption (sentence-safe chunker, bronze unspoken / gold spoken), labels from `labels.json`, GSAP Timeline, metallic CSS (silver/obsidian/gold/bronze), `html_document`, CLI. |
| `overlay_kit.py` | `safe_area`, `text_card` (title + description only), metallic `chip_row` (full words), `stat_counter`, `progress_bar`. |

Do not copy the caption/timeline into the kit; the caption stays `make_chunks`/`caption_clips`/`caption_html`, labels stay `label_clips`.

HTML contract:

| Attribute | Meaning |
|---|---|
| `data-composition-id="main"` | Composition ID at the root. |
| `data-start` | Start in seconds. |
| `data-duration` | Element duration. |
| `data-track-index` | Layer; a larger number is on top. |
| `data-width`/`data-height` | 1080/1920. |

```javascript
const tl = gsap.timeline({ paused: true });
tl.fromTo("#caption", { opacity: 0, y: 20 },
  { opacity: 1, y: 0, duration: 0.24, ease: "power2.out" }, 0.1);
window.__timelines["main"] = tl;
tl.seek(0);   // required
```

Without `paused: true` and `tl.seek(0)`, the render is black/garbled.

Caption:

- Karaoke, max 6 words / 34 characters per block; do not change the style.
- Time source `words.json`; split with `oe.make_chunks(words, 6, 34)`.
- **Blocks never cross a sentence.** A sentence is split on its own; a block never ends on a conjunction or preposition, so the caption cannot read as "...belakang AC di" or "panas. Padahal dinginnya keluar". Inside a sentence the split is balanced by character count and prefers a real pause in `words.json` (or a comma).
- **Colour contract:** a word that has not been spoken is bronze `#a97142`; once spoken it turns gold `#e8b923` (the word lights up as it is read). The outline is a 6 px obsidian stroke, `paint-order: stroke fill`, no background box.
- Default revamp CSS: metallic palette (silver ground `#e9ebee`, obsidian text `#17181c`, bronze unspoken `#a97142`, gold spoken `#e8b923`, bronze progress `#a97142`), caption `bottom: 300px` without a background with an obsidian outline, and only a progress bar at the top. `CAPTION_BOTTOM=300` is still in the bottom 20% (needs ≥384 px); this is a human-approved exception, not a full safe area. Do not change it without approval + a still review.
- 3-second test render at Gate 3.

Cards and chips:

- `text_card` is **title + description only**. There is no kicker: a mono eyebrow above the title added noise without meaning. Description is 32 px.
- A chip shows the **whole word** (`EVAPORATOR`), never an invented abbreviation (`EV`, `KO`, `KN`, `KE`). `oe.chip()` auto-sizes the type from the word length; the row wraps rather than shrinking past legibility. `check_labels.py` fails a chip that carries the old `letter` field or a `name` that differs from `text`.

Labels: `check_labels.py --strict` before the build; a missing anchor = FAIL, not a silently dropped label.

Orchestration at stage 6: a coding subagent may write `05-overlay/build.py` (timeline, labels, cards) against `scripts/overlay_engine.py` + `overlay_kit.py`. Do not let it copy the caption/timeline into the kit or change the metallic CSS/`CAPTION_BOTTOM`. The main agent runs `check_labels.py`, the build, and lint; a wrong label time goes back to the subagent with the anchor evidence, not patched at build time.

Production default: **no music, with SFX** (`SFX_DEFAULT=1` in `job.env`). `06_finalize.sh` calls `scripts/sfx_default.py` when `music.json` does not exist yet; that script writes a soft tick at every label and a low thump on the last sentence. Cues can be edited/removed in `music.json`. Set `SFX_DEFAULT=0` to prevent default cues from being created; delete `music.json` if you want narration only. Assets are not committed; the local kit + license are in `template/05-overlay/assets/sfx/README.md`, and the license used must be recorded in `report.md`.

```json
{
  "music": {"file": "assets/music/bed.mp3", "gain_db": -18, "ducking_db": -8,
            "fade_in": 0.5, "fade_out": 1.0, "loop": true},
  "sfx": [{"file": "assets/sfx/klik.wav", "at": 0.4, "gain_db": -6},
          {"file": "assets/sfx/nging.wav", "anchor": "S01 komponen", "gain_db": -8}]
}
```

| Key | Rule |
|---|---|
| `music.gain_db` | Max −18 dB; the narration is dominant. |
| `music.ducking_db` | ≤0; drop while the narration speaks (default −8). |
| `music.fade_in/out` | Seconds; `fade_out` from the end of the film. |
| `music.loop` | `true` = repeat then cut to the film duration. |
| `sfx.at` | Absolute seconds. |
| `sfx.anchor` | `"SID"` (start of sentence) or `"SID word"`, resolved by `cues.py`; missing = hard failure. |
| `sfx.offset` | Offset from the anchor/at. |
| `sfx.gain_db` | Default −6; must not be positive. |

Each SFX uses exactly one of `at`/`anchor`; unknown keys are rejected. Ducking uses deterministic volume automation from the sentence intervals, not `sidechaincompress`. `06_finalize.sh` measures loudness on the mix, not just the narration. `-nomusic` (narration + SFX) is only made when there is a music bed; if it is identical to the master, finalization ERRORs.

```bash
# from the production folder
cd 05-overlay
npx hyperframes lint .
npx hyperframes preview
```

Gate 3: the human watches the preview, checks labels/anchors, caption not overlapping, 3-second test. Run the pre-gate judge loop (§1.4) with `judge-gate3` before Gate 3.

## 11. Stage 7 — render HyperFrames

```bash
cd production/<slug>/05-overlay
npx hyperframes lint .
npx hyperframes render -o ../06-output/film-silent.mp4
```

Render from the `05-overlay/` folder, not the root, so `assets/plate.mp4` and `assets/vendor/gsap.min.js` resolve. Record the HyperFrames version in the report; `npx` may use a different version. Lint warnings are advisory; errors are still fixed.

This render takes 2–4 minutes: run it in the background when the harness timeout is shorter, and wait for the completion notification before finalization. A coding subagent may write `build.py`; only the main agent renders.

Output `06-output/film-silent.mp4` without audio; deleted after mux (unless `KEEP_SILENT=1`).

## 12. Stage 8 — finalization

```bash
# from the repo root
cd production/<slug>
VERSION=3 bash ../../scripts/06_finalize.sh
```

Output:

| File | Contents |
|---|---|
| `06-output/film-final.mp4` | master + audio, 1080×1920, 30 fps. |
| `<slug>-vN.mp4` | master hardlink, no re-encode. |
| `<slug>-vN-phone.mp4` | 720×1280, CRF 23, AAC 128k, faststart. |
| `<slug>-vN-nomusic.mp4` | Only when there is a music bed; narration + SFX. |
| `cover.jpg` | 1080×1920; generic frame at 1.5 s, then `07_cover.sh` if present. |
| `caption.txt` | Caption draft + hashtags + 3D model credit; edit before posting. |
| `model-credits.txt` | Audit copy of the 3D model credit block (if there are models). |
| `qa/loudness.txt` | Target, pass 1, mode, result. |
| `history.md` | New version row. |

Loudness: two-pass loudnorm + `alimiter`; target **−16 LUFS**, TP **≤ −1.5 dBTP**. If the source TP is too high, loudnorm falls back to Dynamic mode and the script tries a tighter limiter (0.84 then 0.79 + volume correction). Still failing = exit 1; do not loosen the threshold.

The 3D model credit is written automatically from `01-research/models.json` before the hashtags. CC BY must name the author, license, source, and changes; CC0 is included too. Do not remove the credit block from the final caption.

Versions:

- `VERSION=N` in `job.env`/the environment pins the version; re-finalizing overwrites that version and updates the history row (idempotent).
- Without `VERSION`, version = last in `history.md` + 1 (starting at 1).
- `RIWAYAT_CATATAN="..."` fills the changes column (default `finalize`).

Custom cover: `07_cover.sh`; if it fails, the generic cover is still used. Do not overwrite `cover.jpg` by hand after finalization.

Gate 4:

```bash
python scripts/qa_final.py --production production/<slug> --sync --colour
```

Without `--sync`/`--colour`, the verdict is `PASS (partial)` — write "not checked", not pass. Gate 4 has no pre-gate judge and no final AI score: the human watches twice and approves.

## 13. Gates & QA

| Gate | Tools | Exit / meaning |
|---|---|---|
| 0 | `check_narration.py`, `check_brand.py`, `model_kit.py validate` | 0 PASS/WARN; 1 FAIL. |
| 1 | human ear | Approval of `words.json`. |
| 2 | `check_parts.py`, `qa_three.py`, `check_loop.py` | `check_parts` 0 pass / 1 contract FAIL; `qa_three` 0 pass; 1 critical still; 2 cannot evaluate (still.mjs/Chrome failed). |
| 3 | `hyperframes lint/preview`, `check_labels.py` | Manual + lint. |
| 4 | `qa_final.py`, `ebur128` | 0 PASS/partial/WARN; 1 FAIL. |

`qa_frames.py`: 0 finished (suspects may exist; `run.py` blocks critical); 1 input frames missing. `check_loop.py` (run by `run.py` after `qa_frames.py`, before encoding): compares frame 1 vs guard N+1 (tolerance max 4, mean 0.10, p99.9 2.0) and reports the steps 1→2, N→1, N−1→N; a different guard = exit 1, an odd step = warning (`--strict` fails). The tolerance stays because WebGL output is not guaranteed byte-identical across GPUs/drivers; on the proof production it measured `max 0`. `--range A-B` reads a sample before the full render. `check_narration.py`: hard fail on words >165 and estimated duration >90 s; `--strict` also fails CTA/opening/numbers without a source. The contract is 58–60 s normal, 60–75 s warn, 75–90 s long with explicit human approval, and 150–158 words. `qa_final.py` uses the same bands.

AI cannot judge pace, feel, spelling, composition, label timing, or loop. Contact sheets/crops are stills, not playback.

## 14. Troubleshooting

| Symptom | Check |
|---|---|
| Boolean cuts too much | Cutter in the wrong position/size; `kit.cut` applies immediately, so re-export the GLB. |
| Plate looks washed out | The plate colour is pre-compensated through ACES (`stage.TONE_EXPOSURE`); do not hand-tune `COL_BG` without a still. |
| `PLATE INIT FAILED` / black page | `window.__error` in the render log; `timeline.json`/`parts.json`/`scene.js` 404; `node_modules` missing. |
| Slow render | `node scripts/three/probe.mjs`; a software renderer (llvmpipe/SwiftShader) renders 10–50× slower and is refused. |
| GPU memory / context loss | Lower `PLATE_WIDTH/HEIGHT` for a test still, or `SUPERSAMPLE=1`; the plate stays one process. |
| `scene.js has no shot module for: sN` | `timeline.json` and `scene.js` disagree; rerun `three_timeline.py` or register the shot. |
| Totally black render | `tl.seek(0)`, `paused: true`, `hyperframes lint`. |
| Assets do not show | Run from `05-overlay/`; paths are relative to `index.html`. |
| Caption late/early | `words.json`, `script.json`/`sentences`, `labels.json` anchors; `check_labels.py --strict`. |
| Caption cropped | `qa-final.json` → `caption_crops`; `CAPTION_BOTTOM`; human still review. |
| 3D model missing/pink texture | `model_kit.py prepare`; check glTF `includes`; checksums in `models.json`. |
| Model giant/tilted | `kit.model(size=...)`; `rotation` in radians; check the bounding box in the preview. |
| Model credit missing | `models.json` empty/`credit: false`; check `06-output/model-credits.txt`. |
| Brand guard rejects | Replace the word `bedah` with dibongkar/dibuka/dijelaskan; run `check_brand.py --json`. |
| Loudness fails | `qa/loudness.txt`: source TP, mode, limiter. Do not loosen the target. |
| Black/suspect frame | `qa_frames.py`, `scan.json`, crops; then `02_render_plate.sh --range A-B`. |
| Guard N+1 missing/not equal to frame 1 | `check_loop.py`; the guard is rendered at `t=0` by `render.mjs`, so check `timeline.total` and every shot's curve is cyclic (value + velocity) at `p=0`/`p=1`. |
| Loop feels like it stops at the seam | `check_loop.py` step N→1 vs 1→2; do not patch it with a still frame — fix the curve in the shot. |
| `--resume` refuses | Scene hash, size, fps, antialias or frame range changed; check the stills then `--force` (archive) or `--range`. |
| `--resume` leaves a broken frame | Truncated/wrong-size PNGs are re-rendered automatically; a valid-but-black frame needs `qa_frames.py` + `--range`. |
| Film has no sound | Open `film-final.mp4`, not `film-silent.mp4`. |
| Word sync fails | `qa_final.py --sync`; `words.json` schema; do not pass a dict to `transcript_tokens`. |
| Version output overwritten | `VERSION` in `job.env`/env; `history.md`. |
| `?? .venv` | Worktree symlink; do not commit. |
| `check_secrets.sh` finding | Remove the key from tracked files; move it to `.env` (gitignored). |

## 15. Cost & time

| Item | Cost |
|---|---|
| Blender, HyperFrames, FFmpeg, faster-whisper | free |
| Edge TTS | free |
| Google Cloud TTS | ~$16/1 million characters; a 60 s film ~800–900 characters |
| LLM | ~$0.05–0.20 per film |

| Stage (60 s film, baseline GTX 1050 Ti 4 GB) | Time |
|---|---|
| Research & narration | 10–20 minutes |
| TTS + alignment | 3–5 minutes |
| Scene | 2–10 minutes |
| Render plate (1,813 frames: 1,812 video + guard) | **~7 minutes measured** (414 s); budget 10–15 minutes cold |
| Encode plate | ~1 minute |
| Build overlay | <10 seconds |
| Render HyperFrames | 2–4 minutes |
| Finalization | <1 minute |
| **Total pipeline** | **≈25–55 minutes** (sum of the rows above) |

Creative time (new scene, overlay, narration iteration) can add several hours. "The pipeline runs" is not "the film is ready to publish".

## 16. Output standard

1. Fact + question hook in the first 3 seconds: a daily-life fact, then the core question; not a title/logo.
2. One question, answered fully; drop side stories.
3. The last sentence hangs and is completed by the first sentence on loop.
4. Images follow the words; labels appear exactly when the name is spoken.
5. Real numbers + sources.
6. Calm camera; one slow move.
7. Consistent color across all films.

No excessive transitions, particles, motion blur, or dramatic music.

Supporting tools: `scripts/ref_teardown.py` + `prompts/REFERENCES.md`, `scripts/performance.py` (metrics), `template/production-record.md.example` (per-film notes).
