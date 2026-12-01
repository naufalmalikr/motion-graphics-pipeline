# TUTORIAL — step-by-step production

For the AI operator (main agent = orchestrator) and its subagents. Hard rules: `AGENTS.md`. Numeric limits and pitfalls: `docs/RUNBOOK.md`. The human is still the decider at every gate; AI cannot skip Gate 1 and Gate 4.

`python` = `.venv/bin/python` from the repo root. Production folder = `production/<slug>/`. Paths below are relative to the production folder unless marked otherwise.

## 1. Pipeline model

- Deterministic: frames come from scene code + data, not a video generator. Open-source 3D models are cached locally and checksum-verified before render.
- Audio first: stage 2 before 3–4; scene/plate duration comes from `words.json`.
- Plate and overlay are separate: wrong caption → re-render the overlay only.
- One render process on a GTX 1050 Ti; EEVEE, not Cycles.
- Main agent orchestrates; subagents do bounded work; long renders run in the background.

```mermaid
flowchart TD
  N["narration.txt + facts.md + spelling.json"] --> T["2 · TTS + align"]
  A["storyboard.md<br/>beat plan"] --> S["3 · Scene"]
  T --> W["words.json + narration-clean.wav"]
  W --> S
  S --> R["4 · Render plate"]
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
| Gate | Present evidence; human approves | `CHECKPOINTS.md` row + date |

Never run two `run.py` processes at once (`06-output/timing.json` is shared). Report a subagent's claim as **claimed, not verified** until a command confirms it.

### 1.2 Subagent brief template

```text
Repo: /home/malik/Projects/motion-graphics-pipeline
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
| 4 plate render (60–90 min) | always background; one Blender process only |
| 2 TTS, 3 scene, 7 HyperFrames | background if the harness timeout is shorter than the job |
| 5 encode, 6 overlay, 8 finalize | foreground (short) |

While stage 4 runs, the main agent can dispatch read-only work (QA triage, report draft, docs/tests) and review them. Do not start stage 5 before the render exits and `qa_frames.py` + `check_loop.py` pass.

## 2. Prerequisites & installation

| Tool | Version | Purpose |
|---|---|---|
| Blender | 4.5 LTS (5.3 tested) | scene + EEVEE render |
| Python | 3.11+ | orchestration |
| Node.js | 22+ | HyperFrames |
| FFmpeg | 6+ | encode, mux, loudness |
| faster-whisper | latest | per-word timestamps |
| GPU | 4 GB VRAM | EEVEE; CUDA/OptiX enabled |

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
blender --version && node --version && ffmpeg --version
```

Blender: `Edit → Preferences → System → Backends` → CUDA (GTX) or OptiX (RTX). `faster-whisper` downloads the `small` model (~150 MB) on first use.

Blender 5.3 uses the `BLENDER_EEVEE` engine (the kit detects it automatically); a `.blend` saved in 5.3 cannot be opened in 4.5.

TTS:

| Engine | Command | Note |
|---|---|---|
| OpenRouter (default) | `--tts-engine openrouter --openrouter-voice bram` | HeyGen; key in `tts/openrouter/api-key` or `OPENROUTER_API_KEY`. |
| Edge | `--tts-engine edge` | Free, needs internet. |
| Google Cloud | `--tts-engine google` | Service account; `id-ID-Wavenet-A`. |
| Piper | `--tts-engine piper` | Offline, lower quality. |

OpenRouter voices: `nadine`, `tabitha`, `bram`, `gareth`, `noelle`, `meredith`, `sabrina`, `lucian`, `weston`, `vincent`. Default model `heygen/heygen-voice-1-turbo`; on `429` → wait for the reset or switch to a paid model.

## 3. Starting a production

```bash
python run.py --new "Kenapa kompas selalu menunjuk utara?"
# fill production/<slug>/01-research/narration.txt, facts.md, storyboard.md, caption.txt, spelling.json, labels.json
python scripts/check_narration.py --production production/<slug> --strict
python scripts/check_storyboard.py --production production/<slug> --strict
python run.py <slug>
```

`run.py --new` copies `template/`, strips the `.example` suffix (except `music.json.example`), and creates `job.env`, `CHECKPOINTS.md`, `report.md`, `history.md`, `scene.py`, `build.py`, `labels.json`, `storyboard.md`, `models.json`.

Flags:

| Flag | Effect |
|---|---|
| `--from N` | Start at stage N; default 2. |
| `--only N` | Only stage N. |
| `--skip-tts` | Skip TTS, still realign. |
| `--skip-check-narration` | Skip Gate 0 (narration lint). |
| `--skip-check-storyboard` | Skip Gate 0 (storyboard check). |
| `--skip-qa` / `--skip-qa-scene` / `--skip-check-labels` | Skip the related QA; do not use for a new production. |
| `--strict-qa-scene` | Treat a `qa_scene` warning as a failure. |
| `--pause 2,3,6,8` | Stop at the gates; TTY default. |
| `--yes` | Non-interactive; the human gates still apply. |
| `--range A-B` | With `--only 4`. |

## 4. Production structure

| Path | Contents | Commit |
|---|---|---|
| `01-research/narration.txt` | narration, 150–158 words | yes |
| `01-research/facts.md` | facts + numbers + labels + sources | yes |
| `01-research/storyboard.md` | storyboard per beat (SID, object, action, role) | yes |
| `01-research/caption.txt` | posting caption + hashtags | yes |
| `01-research/models.json` | open-source 3D model metadata + license | yes |
| `01-research/spelling.json` | TTS pronunciation corrections | yes |
| `01-research/labels.json` | labels + word anchors | yes |
| `02-blender/scene.py` | production scene content | yes |
| `02-blender/assets/models/<id>/` | 3D model cache (downloaded) | no |
| `02-blender/scene.blend` | build output | no |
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
| `06-output/judge/*.json` | scoring results | yes |
| `job.env` | production numbers | yes |
| `CHECKPOINTS.md`, `report.md`, `history.md` | contract + notes | yes |

`06-output/judge/*.json` stays committed (excluded from the ignore). Do not commit audio/frames/video.

## 5. Stage 1 — research & narration

Every number must be in `facts.md` with a label:

| Label | Meaning |
|---|---|
| **RESMI** | Specification/number from the manufacturer, manual, or official document. |
| **MEDIA** | Third-party review/measurement; name the source. |
| **DIMODELKAN** | Our own computed result; shown on screen only together with its formula. |

Minimum facts table: `| Fact | Number / value | Label | Source |`.

Narration:

- 150–158 words; hard fail >165.
- One sentence per line, prefix `S01|`, `S02|`, …; `#` comments are ignored. Without a prefix, SIDs are generated automatically from `. ? !`.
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

Beats must be detailed, not placeholders. For each beat write: what object appears, how it moves, what the illustration looks like, which part moves, where the camera is and where it moves, and what objects surround it. The standard: a human at Gate 0 can already picture the frame without asking. `check_storyboard.py --strict` checks SIDs against the narration, coverage of all SIDs, beat order, the hook object coming back, and flags beats whose description is under 8 words or does not mention the camera. `loop_pose` (warning) requires the last beat to mention the camera/pose returning to the first frame — the same object alone is not enough for the seam. Those thresholds are rough markers, not a quality guarantee. This plan is the director's intent, not code: `scene.py` still translates it.

Gate 0: the human approves the topic, facts, storyboard, labels, caption, spelling. Tools: `check_narration.py --strict` + `check_storyboard.py --strict`; the label plan is reviewed by the human, and `check_labels.py --strict` runs later before stage 6.

Orchestration at stage 1: after the human approves the question, a writing subagent may draft the narration, facts audit, storyboard, or caption. The main agent re-runs the checks and merges; the subagent never approves a number and never invents a source. If a number has no source, stop and ask — do not let a subagent fill the gap.

## 6. Stage 2 — TTS + alignment

```bash
# from the repo root
cd production/<slug>
../../.venv/bin/python ../../scripts/04_tts_align.py --engine openrouter --openrouter-voice bram
# or via the orchestrator:
../../.venv/bin/python ../../run.py <slug> --only 2 --tts-engine openrouter
```

Output:

| File | Contents |
|---|---|
| `narration.wav` | raw TTS audio. |
| `narration-clean.wav` | 48 kHz mono, pauses trimmed, loudnorm prep. |
| `words.json` | `{dur, offset, tail, sentences, words}`; every word has a `sid`. |
| `script.json` | sentences + SIDs; written by stage 2 by default. |

`AUDIO_PREP=1` (default): trim pauses 0.12/0.30 s, atempo max 1.10×, one-pass loudnorm to −16 LUFS. Set `0` to disable prep. If it is still >65 s after prep, the script stops; trim the narration, do not force the tempo.

Check:

```bash
ffprobe -v error -show_entries format=duration -of csv=p=0 04-audio/narration-clean.wav
../../.venv/bin/python ../../scripts/jobcfg.py --production . --key DUR
```

A difference between the last word's `end` and the audio duration >0.3 s = alignment problem; do not continue. Do not hand-edit `words.json`; rerun TTS/alignment. One narrator, one request; max 2 takes without approval.

Main agent: run stage 2 and the checks above. A subagent may audit `words.json` structure or word count, but never re-run TTS or edit `words.json`. Gate 1 belongs to the human.

Gate 1: the human listens on a phone and approves `words.json`.

## 7. Stage 3 — Blender scene

`02-blender/scene.py` contains only content; helpers live in `scripts/scene_kit.py`.

The main object comes from an open-source model, not primitives. The flow:

```bash
# 1. Add a model (Poly Haven example, CC0) to 01-research/models.json
python scripts/model_kit.py -p production/<slug> \
  add-polyhaven vintage_electric_kettle --id kettle

# 2. Download + verify into 02-blender/assets/models/kettle/
python scripts/model_kit.py -p production/<slug> prepare

# 3. Use it in scene.py
#    ref = kit.model("kettle", location=(0, 0, 0), size=2.0)
```

`run.py` runs `prepare` automatically before stage 3. GLB/glTF is preferred; `includes` is required for Poly Haven glTF (`.bin` + textures). Accepted licenses are only CC0, CC BY, and Public Domain. Schema details, sources, and pitfalls: `docs/MODEL3D.md`.

```python
import sys
from pathlib import Path

FILE = Path(__file__).resolve()
for parent in [FILE.parent, *FILE.parent.parents]:
    if (parent / "scripts" / "scene_kit.py").is_file():
        sys.path.insert(0, str(parent / "scripts"))
        break
from scene_kit import COL_BG, run

def build(kit, ktx):
    kit.world(COL_BG, 1.0)
    kit.plane(20, (0, 0, 0),
              kit.material("floor", (0.947, 0.965, 0.982), 0.60, metallic=0.0))
    cam, target = kit.camera("cam_utama", (4.5, -5.5, 3.8), (0, 0, 0.8), 6.0)
    kit.lamp((3.0, -4.0, 6.0), 70, 5.0, (1, 1, 1), target)
    ktx.scene.camera = cam
    kit.setup_render(ktx.frame_end)

if __name__ == "__main__":
    run(build, __file__)  # need_cues=True if you use cues
```

The kit provides `world`, `material`, `emission`, `cube`, `plane`, `cylinder`, `torus`, `sphere`, `text`, `empty`, `model`, `has_model`, `list_models`, `camera`, `lamp`, `marker`, `visibility`, `scale_key`, `fade`, `pop`, `shift_repeated`, `setup_render`, `write_dump`, `save_blend`, `render_frame`. Duration, FPS, SPP come from `job.env` via `jobcfg.py`; do not hardcode 60/30/16.

Modes (arguments after `--`):

| Mode | Effect |
|---|---|
| `build` (default) | Build, render `preview.png`, save `scene.blend`. |
| `none` | Build without rendering. |
| `blend` | Save `.blend` only. |
| `still --time 12.5` | Render one frame. |
| `list --frames 1,20,40` | Render a list of frames. |
| `anim --range 1-300` | Render a range into `03-plate/`. |

```bash
# from the repo root
cd production/<slug>
blender -b --python 02-blender/scene.py
blender -b --python 02-blender/scene.py -- none --dump /tmp/scene.json
blender -b --python 02-blender/scene.py -- list --frames 1,100 --out-dir /tmp/stills
```

Visual:

| Rule | Value |
|---|---|
| Camera | Orthographic (`ORTHO`), not perspective. |
| Light | 3 areas: strong key, cool fill, warm rim. |
| Background | Bright silver `#e9ebee` = linear `(0.8148, 0.8308, 0.8549)` via `scene_kit.COL_BG`, world strength `1.0`; `view_transform='Standard'`, not AgX/Filmic. The floor is one shade lighter (`(0.947, 0.965, 0.982)`, 70 W key) so it does not clip to white. |
| Cutaway | Boolean `DIFFERENCE`, solver `EXACT`, cut 1/4 near the camera. |
| Color | Consistent across films; use the codes below. |
| Motion | Calm camera; one slow move. |
| Loop | The scene must be cyclic in value **and** velocity, not a push-in then pull-out that reverses at the seam. Example: `6.1 + 0.3*sin(2*pi*t)` for ortho scale, with `t` from 0→1 across the film. |

| Color | Value 0–1 | Meaning |
|---|---|---|
| Red | `(0.82, 0.18, 0.16)` | heat / electricity |
| Blue | `(0.10, 0.35, 0.90)` | magnetism |
| Yellow | `(0.95, 0.85, 0.25)` | this part, right now |
| Green | `(0.15, 0.60, 0.30)` | safe / warm |
| Orange | `(0.95, 0.55, 0.15)` | hotter than it should be |

Word-based cues, not absolute seconds:

```python
import sys; sys.path.insert(0, "../../scripts")
from cues import Cues

C = Cues(words_path="04-audio/words.json", script_path="04-audio/script.json")
C.sentence("S02")                  # start of sentence
C.sentence("S02", end=True)        # end of sentence
C.T("S02", "komponen")             # start of word
C.T("S02", "komponen", end=True)   # end of word
C.phrase("Buka panel")             # phrase across SIDs
```

An anchor that is not found = hard failure. The scene uses cues for shot boundaries, markers, visibility.

Orchestration at stage 3: a coding subagent may write `02-blender/scene.py` from the approved storyboard and the kit API. Give it the SIDs, the cue list, the camera path, the visual rules, and the exact file scope. The main agent builds (`blender -b --python 02-blender/scene.py`), runs `qa_scene.py`/`preview_cues.py`, and reviews the stills before Gate 2. A build failure and its log go back to the subagent with the error — the subagent does not loosen the rules (no AgX, no perspective camera, no hardcoded FPS/duration) to make it build.

Gate 2: `qa_scene.py` checks camera jumps, camera-child HUD, unregistered flashes, and the loop seam (`frame_end` = N+1 must equal frame 1; reversed velocity = warning); `preview_cues.py` makes a contact sheet/motion strip. The human opens `preview.png` + 3–5 stills.

## 8. Stage 4 — render plate

Settings from `scene_kit.setup_render`: EEVEE (`BLENDER_EEVEE_NEXT` or `BLENDER_EEVEE`), 1080×1920, 30 fps, PNG, 16 samples, `Standard`. Not Cycles.

```bash
# from the repo root, in background mode (non-TTY → --yes)
python run.py <slug> --only 4 --yes
# or from the production folder:
bash ../../scripts/02_render_plate.sh --resume
```

**Always run the full render in the background.** It takes 60–90 minutes; the main agent uses the wait to dispatch read-only work (QA triage, report draft, docs/tests). Do not poll in a sleep loop: wait for the completion notification, or check the log once at a decision point. Only one Blender process at a time.

The scene renders **N+1 frames**: `1..N` go into the video, frame `N+1` is a guard that must equal frame 1 and is not encoded. `FRAMES` (from `jobcfg.py`) stays N = duration × fps; `RENDER_FRAMES` = N+1. Do not change `scene.frame_end` to N — if the guard is missing, encoding refuses.

`03-plate/manifest.json` records `scene_sha256`, `frames`, `video_frames`, `guard_frame`, `fps`, `samples`, `first`, `last`, `partial`, `ranges`. `--resume` only skips frames when hash + count + fps + samples match and it is not `partial`. Scene changed → TTY asks for confirmation, non-TTY stops; `--force` allows a full render and archives the previous frames to `03-plate.old/<timestamp>/` (not delete). `--clean-old --force` is the only way to delete.

```bash
bash ../../scripts/02_render_plate.sh --range 420-480
bash ../../scripts/rerender_plate.sh --range 420-480  # + control frame A-1/B+1
bash ../../scripts/02_render_plate.sh --dry-run
```

`rerender_plate.sh` exits 2 when the control mean diff >6: the scene changed outside the range; do not encode before deciding.

Frame QA before encoding:

```bash
python scripts/qa_frames.py --production production/<slug>
```

Near-black (`dark_ratio ≥ 0.98` and `mean ≤ 16`) = critical and blocks encoding; neighbour differences = advisory. Result in `06-output/qa/scan.json`, crops `frame-suspect-*.jpg`. Exit 0 even with a suspect; the decision is the human's.

Benchmark: GTX 1050 Ti 4 GB, 1080×1920, 16 samples ≈ 2–3 s/frame; 1,801 frames (1,800 video + 1 guard) ≈ 60–90 minutes. First frame ~46 s (shaders). Measure the first 10 frames on another machine.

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

Gate 3: the human watches the preview, checks labels/anchors, caption not overlapping, 3-second test.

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

Without `--sync`/`--colour`, the verdict is `PASS (partial)` — write "not checked", not pass. The human watches twice and approves. Optional judge: `prompts/AI_JUDGE.md` (6+5 rubric), save the result in `06-output/judge/judge-vN.json`.

## 13. Gates & QA

| Gate | Tools | Exit / meaning |
|---|---|---|
| 0 | `check_narration.py`, `check_brand.py`, `model_kit.py validate` | 0 PASS/WARN; 1 FAIL. |
| 1 | human ear | Approval of `words.json`. |
| 2 | `qa_scene.py` | 0 pass; 1 critical defect (including camera/object seam); 2 Blender/dump failure. |
| 3 | `hyperframes lint/preview`, `check_labels.py` | Manual + lint. |
| 4 | `qa_final.py`, `ebur128` | 0 PASS/partial/WARN; 1 FAIL. |

`qa_frames.py`: 0 finished (suspects may exist; `run.py` blocks critical); 1 input frames missing. `check_loop.py` (run by `run.py` after `qa_frames.py`, before encoding): compares frame 1 vs guard N+1 (tolerance max 4, mean 0.10, p99.9 2.0 because EEVEE is not byte-identical) and reports the steps 1→2, N→1, N−1→N; a different guard = exit 1, an odd step = warning (`--strict` fails). `check_narration.py`: hard fail on words >165 and estimated duration >65 s; `--strict` also fails CTA/opening/numbers without a source. The contract stays 58–62 s and 150–158 words. `qa_final.py` uses the final limits: 58–62, hard fail >65.

AI cannot judge pace, feel, spelling, composition, label timing, or loop. Contact sheets/crops are stills, not playback.

## 14. Troubleshooting

| Symptom | Check |
|---|---|
| Boolean cuts too much | Cutter in the wrong position/size; render 1 frame first. |
| Washed-out colors | `view_transform` must be `Standard`, not AgX/Filmic. |
| `BLENDER_EEVEE_NEXT not found` | Blender 5.x; the kit falls back to `BLENDER_EEVEE` automatically. |
| Slow render | GPU not active; check CUDA/OptiX. |
| VRAM exhausted | Lower `SPP` to 8 or the resolution to 720×1280. |
| Totally black render | `tl.seek(0)`, `paused: true`, `hyperframes lint`. |
| Assets do not show | Run from `05-overlay/`; paths are relative to `index.html`. |
| Caption late/early | `words.json`, `script.json`/`sentences`, `labels.json` anchors; `check_labels.py --strict`. |
| Caption cropped | `qa-final.json` → `caption_crops`; `CAPTION_BOTTOM`; human still review. |
| 3D model missing/pink texture | `model_kit.py prepare`; check glTF `includes`; checksums in `models.json`. |
| Model giant/tilted | `kit.model(size=...)`; `rotation` in radians; check the bounding box in the preview. |
| Model credit missing | `models.json` empty/`credit: false`; check `06-output/model-credits.txt`. |
| Brand guard rejects | Replace the word `bedah` with dibongkar/dibuka/dijelaskan; run `check_brand.py --json`. |
| Loudness fails | `qa/loudness.txt`: source TP, mode, limiter. Do not loosen the target. |
| Black/suspect frame | `qa_frames.py`, `scan.json`, crops; then `rerender_plate.sh --range`. |
| Guard N+1 missing/not equal to frame 1 | `check_loop.py` + `qa_scene.py` (`seam`); make sure `scene.frame_end` = N+1 and every curve is cyclic (value + velocity) at frames 1/N+1. |
| Loop feels like it stops at the seam | `check_loop.py` step N→1 vs 1→2; `qa_scene.py` warning `loop_kecepatan_kamera`/`loop_zoom_kamera`; do not patch it with a still frame — fix the curve. |
| `--resume` refuses | Scene hash changed; check the stills then `--force` (archive) or `--range`. |
| `--resume` skips a broken frame | The manifest only checks existence; `qa_frames.py` + re-render the range. |
| Film has no sound | Open `film-final.mp4`, not `film-silent.mp4`. |
| Word sync fails | `qa_final.py --sync`; `words.json` schema; do not pass a dict to `transcript_tokens`. |
| Version output overwritten | `VERSION` in `job.env`/env; `history.md`. |
| `?? .venv` | Worktree symlink; do not commit. |
| `check_secrets.sh` finding | Remove the key from tracked files; move it to `tts/openrouter/api-key`/env. |

## 15. Cost & time

| Item | Cost |
|---|---|
| Blender, HyperFrames, FFmpeg, faster-whisper | free |
| Edge TTS | free |
| Google Cloud TTS | ~$16/1 million characters; a 60 s film ~800–900 characters |
| LLM | ~$0.05–0.20 per film |

| Stage (60 s film, GTX 1050 Ti) | Time |
|---|---|
| Research & narration | 10–20 minutes |
| TTS + alignment | 3–5 minutes |
| Scene | 2–10 minutes |
| Render plate (1,801 frames: 1,800 video + guard) | 60–90 minutes |
| Encode plate | ~1 minute |
| Build overlay | <10 seconds |
| Render HyperFrames | 2–4 minutes |
| Finalization | <1 minute |
| **Total pipeline** | **≈80–130 minutes** |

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

Supporting tools: `scripts/ref_teardown.py` + `prompts/REFERENCES.md`, `scripts/performance.py` (metrics), `docs/production-record.md.example` (per-film notes).
