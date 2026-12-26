# AGENTS.md — AI runbook

Repo: vertical explainer pipeline 1080×1920, 30 fps, Bahasa Indonesia. Local render: Blender authors the 3D (one GLB + `parts.json`), Chrome headless + Three.js WebGL2 renders the plate, HyperFrames + ffmpeg finish the film. No video generator, no built-in cloud render service (a manual cloud GPU VM is a portability workaround), no auto-post.

This document is enough to run the next production: roles, 8 stages, 6 creative stages, hard rules, Gates 0–4, and when to stop. System design and file contracts live in `ARCHITECTURE.md`; the creative contract and visual theme in `DESIGN.md`; step-by-step commands in `TUTORIAL.md`; numeric limits and pitfalls in `docs/RUNBOOK.md`.

Every `python` below = `.venv/bin/python` from the repo root. Production path = `production/<slug>/`.

## 1. Roles

| Side | Task |
|---|---|
| **AI** | Orchestrator + operator: plans the run, delegates bounded work to subagents, runs stage scripts and long jobs, measures output, verifies every claim, reports. May propose; does not decide. |
| **Human** | (1) picks the topic and approves the core question; (2) approves facts/numbers and source labels; (3) listens to the narration, watches the film, decides to publish. |

**AI cannot hear audio and cannot watch video.** What AI can check: numbers (`ffprobe`, `ebur128`, `words.json`), still frames, lint, and logs. Pace, spelling, pauses, feel, composition, label timing, and loop belong to the human. Never write "it sounds good" or "it looks good".

### 1.1 Main agent = orchestrator

The main agent owns the plan, the human dialogue, the gates, the long jobs, and final verification. It writes briefs and verifies results; it does not write every file itself.

Loop: **scope → dispatch → verify → integrate → gate.**

- **Scope** — read `job.env`, `01-research/`, `CHECKPOINTS.md`; name the next deliverable and its acceptance check.
- **Dispatch** — one subagent per bounded deliverable, with a written brief (repo, slug, files to read, write scope, forbidden commands, return format). Template in `TUTORIAL.md` §1.2.
- **Verify** — re-run the deciding command yourself (`git diff`, `check_*`, `qa_*`, `ffprobe`, frame count). A subagent report is a claim, not evidence.
- **Integrate** — only the main agent runs stages 2–8 and finalizes `report.md`, `history.md`, and the gate record. A subagent may draft in a scratch file; the main agent merges.
- **Pre-gate judge** — before Gates 0, 2, and 3 (not Gate 1 or Gate 4: pure human listening/watching), dispatch the matching fresh `judge-gate<G>` subagent (`.opencode/agents/judge-gate<G>.md`) with the gate packet and `OUTPUT_FILE: production/<slug>/06-output/judge/gate<G>-r<N>.json` (protocol: `prompts/AI_JUDGE.md`). The judge writes only that JSON file and replies briefly; the main agent reads and validates it, triages findings, delegates fixes to the file owner, re-runs the deciding command, re-judges. Default max **5 rounds** per gate; stop early when no new finding or no improvement. More than 5 rounds needs explicit human approval; when the loop stops, the human chooses approve gate, continue the next round based on the latest `saran`, or manual correction. Judge JSON files are gitignored. The JSON includes `keyakinan_lanjut` (0–100% confidence to proceed); the judge is advisory, not a gate decision.
- **Gate** — the main agent presents the evidence; the human decides. Never delegate Gate 0–4.

### 1.2 Delegation map

| Work | Delegate to | Write scope | Main agent still does |
|---|---|---|---|
| Repo/stage reconnaissance | read-only explorer | none | chooses the next step |
| Narration draft/rewrite (after the question is approved) | writing subagent | `01-research/narration.txt` | `check_narration.py --strict`; asks the human |
| Facts/source audit | research subagent | none or a scratch note | verifies every number + RESMI/MEDIA/DIMODELKAN; asks the human |
| Storyboard draft | writing subagent | `01-research/storyboard.md` | `check_storyboard.py --strict`; Gate 0 |
| `02-three` shot implementation | coding subagent | `02-three/scene.js` + `02-three/shots/*.js` | build, `check_parts.py`, `qa_three.py`, stills, Gate 2 |
| `build.py` overlay implementation | coding subagent | `05-overlay/build.py` | `check_labels.py`, build, Gate 3 |
| 3D model/license search | research subagent | a scratch note | `model_kit.py validate`; license decision with the human |
| QA/log triage | read-only analyst | none | re-runs the deciding tool |
| Pre-gate judge (Gates 0, 2, 3; not Gate 1 or Gate 4) | fresh `judge-gate<G>` subagent (`.opencode/agents/judge-gate<G>.md`, fresh context) | `06-output/judge/gate<G>-r<N>.json` (judge writes it directly; gitignored) | builds gate packet, runs deciding checks, reads/validates JSON, triages findings, dispatches fixes, presents to human |
| `report.md` draft | doc subagent | `06-output/report-draft.md` | measured numbers, merge, final report |
| Tests/docs maintenance | coding/doc subagent | assigned files only | runs the suite, reviews the diff |

Rules:

- One owner per file per wave. Parallel subagents may read anything, but never write the same file.
- Subagents never run `run.py`, Blender authoring, the WebGL plate render, HyperFrames render, TTS, encode, or finalization. They may run text/JSON checks and tests that do not launch those tools.
- A blocked subagent returns the blocker. It does not change facts, thresholds, labels, caption style, or the render architecture to get unblocked.
- The judge subagent writes only its own gate JSON file and never decides a gate; that file includes `keyakinan_lanjut` (0–100). Default max 5 judge rounds per gate; more only with explicit human approval.
- Do not delegate gate decisions, fact/number approval, license/attribution decisions, the font/color/caption contract, secrets, or publishing.

### 1.3 Slow jobs run in the background

Long commands must not hold the main agent. Run them with the harness background mode; if there is none, redirect to a log and record the PID.

| Stage | Typical (baseline GTX 1050 Ti 4 GB) | Mode |
|---|---|---|
| 2 TTS + align | 3–5 min | foreground; background if the harness timeout is shorter |
| 3 author 3D + GLB | seconds–minutes | foreground; background when it also renders stills |
| 4 plate render (WebGL) | **~7 min** (414 s measured; budget 10–15 min cold) | **always background** |
| 5 encode plate | ~1 min | foreground |
| 6 build overlay | <10 s | foreground |
| 7 HyperFrames render | 2–4 min | background if the harness timeout is shorter |
| 8 finalize | <1 min | foreground, after stage 7 is confirmed |

- A background job is non-TTY: `--pause` fails. Use `--yes` or `--pause none`; never background a command that waits for a human.
- Log to `production/<slug>/06-output/logs/` (ignored by git). Do not sleep-poll; use the completion notification, or check once at a decision point.
- Only one heavy job at a time: the WebGL plate render (Chrome), Blender authoring, HyperFrames render, ffmpeg encode/finalize, faster-whisper. Light writing and text/JSON checks may run in parallel.
- Never run two `run.py` processes: `timing.json` is shared and one stage record can overwrite the other. A direct light script is fine while a background `run.py` owns a render; another stage via `run.py` is not.
- Verify before the next stage: exit code 0, `timing.json` status, expected frame count/manifest, then `qa_frames.py` + `check_loop.py` after the render (not during).

## 2. Reading order

1. `AGENTS.md` (this file).
2. `ARCHITECTURE.md` — system design, stages, data flow, file contracts, outputs.
3. `DESIGN.md` — creative contract, visual system, theme changes.
4. `production/<slug>/job.env` — single source of numbers; read it via `scripts/jobcfg.py`.
5. `production/<slug>/01-research/` — narration, facts, caption, spelling, labels.
6. `TUTORIAL.md` — how each stage works.
7. `docs/RUNBOOK.md` — numeric limits, gates, pitfalls, troubleshooting.
8. `docs/MODEL3D.md` — `models.json` schema, licenses, model import, caption credit.
9. `docs/verification/` — independent per-phase verification records for the
   Three.js migration (`phase-0.md` … `phase-7.md`). Each states its verdict,
   what was checked, and what could not be verified. Read these before trusting
   a claim about the renderer's contract.

## 3. Map of the 8 stages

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

A gate is a human approval point; **mandatory** means AI must not skip it.

| # | Action | Output |
|---|---|---|
| **1** | Research & narration (manual/LLM, not automated) | `01-research/narration.txt`, `facts.md`, `storyboard.md` (beat detail: objects, motion, illustration, camera, surroundings), `caption.txt`, `spelling.json`, `labels.json`, `models.json` |
| **2** | TTS + alignment | `04-audio/narration.wav`, `narration-clean.wav`, `words.json`, `script.json` |
| **3** | Author 3D: Blender builds geometry and pivots, exports one GLB + `parts.json`; `three_timeline.py` turns `words.json` + `beats.json` into the shot list; duration follows the narration | `02-three/assets/scene.glb`, `02-three/parts.json`, `02-three/timeline.json` |
| **4** | Render plate (Chrome headless + Three.js WebGL2), N+1 frames | `03-plate/f_0001.png` … `f_N+1.png` (N video + 1 guard), 1080×1920, `manifest.json` |
| **5** | Encode plate (N frames; the guard is not encoded) | `05-overlay/assets/plate.mp4` |
| **6** | Build overlay | `05-overlay/index.html` |
| **7** | Render HyperFrames | `06-output/film-silent.mp4` (no audio) |
| **8** | Mux + cover + caption + version | `film-final.mp4`, `<slug>-vN.mp4`, `-phone.mp4`, `-nomusic.mp4` (optional), `cover.jpg`, `caption.txt`, a `history.md` row; default SFX (label tick + punchline thump) for production |

`run.py` starts at stage 2; stage 1 is manual. `--from 1` = `--from 2`.
Audio deliberately comes before the 3D render: plate duration = `words.json` + audio, so there is no freeze at the end.
`film-silent.mp4` is deleted after mux (unless `KEEP_SILENT=1`). What gets posted: the final master (`film-final.mp4`/its hardlink version), not `film-silent.mp4`.

## 4. The six creative stages

The narration contract is in `prompts/NARRATION.md`. The narration is a contract, not a suggestion.

| # | Stage | Content |
|---|---|---|
| 1 | **Known fact + one question** | Sentence 1 is a daily-life fact the audience already knows; sentence 2 is the one core question that can be answered fully in ~60 seconds. The human approves both before writing. |
| 2 | **Fact + question hook** | The first 3 seconds state the familiar fact, then ask the question. Concrete, casual, maybe compare the object to something familiar. Not a title, greeting, or logo. |
| 3 | **Cause** | Why it happens. One technical term per sentence, explained in that same sentence. |
| 4 | **Mechanism/numbers** | How the parts work; real numbers and real part names. Every number must be in `facts.md`. |
| 5 | **Effect/punchline** | The end result, one sentence. This is what the viewer remembers. |
| 6 | **Hanging loop + caption** | The last sentence is deliberately incomplete and is completed by sentence 1 when the film loops. Visual loop: the hook object returns in the last beat (`01-research/storyboard.md`). Karaoke caption follows `words.json`; posting caption: fact → question → explanation → coda → hashtag. |

Casual tone: "gak", "kayak", "bikin", "cuma", "pas", "biar", "ngatur", "nurunin". No "hai guys", "jadi gini", "oke", "nah"; no "sangat", "sekali", "banget"; short sentences; no CTA in the narration/film.

## 5. Hard rules

| Rule | Value |
|---|---|
| Final duration | **Normal 58–60 s; warn 60–75 s; long 75–90 s (explicit human approval); >90 s = fail**. |
| Narration | **150–158 words**. **>165 words = fail**. |
| Narration structure | Sentence 1 = a daily-life fact the audience already knows; sentence 2 = the one core question; middle = cause + mechanism + answer; effect; last sentence = a hanging fragment completed by sentence 1 on loop. Casual tone (`gak`, `kayak`, `bikin`), but no `sangat`/`sekali`/`banget`. Checked by `check_narration.py` (warning) and the human at Gate 0. |
| Narration source | **`01-research/narration.txt` is the single source.** Inline TTS tags (`[serious]`, `[pause]`, …) live in the same `S01\|` lines; there is no `narration-tts.txt`. Tags are lowercase English, inline (no `[/tag]`), with a space after the tag. Only tag-supporting TTS requests (HeyGen `heygen/...` and Fish Audio `fish-audio/...`) see them; checks, `words.json`, captions, labels, and `script.json` use the tag-stripped text. Default OpenRouter TTS is Fish Audio S3 Pro `:free` with voice Toren; set `OPENROUTER_REFERENCE_AUDIO` (with sibling `.txt`) for voice cloning, replacing `voice` with `input_references`. The spoken text is normalized with `zyphra-textnorm` (`id`) before the request. |
| Brand word | **The word "bedah" and its derivatives are forbidden** in the narration, caption, overlay labels, cover, and 3D text for productions (`BRAND_GUARD=1`). Use neutral words: dibongkar, dibuka, dijelaskan. |
| 3D model | The main object must come from an open-source model (CC0/CC BY/Public Domain) when available; primitives only for sets, text, and graphics. Metadata in `01-research/models.json`; credit is added to the caption automatically. |
| Blender | **5.3.1** is the authoring default; stage 3 preflight requires **5.3.1+** and rejects older builds. Blender authors the GLB only, never the plate. |
| Karaoke caption | Max **6 words / 34 characters per block**. Do not change the style (`cards`/`phrases` are forbidden). A block never crosses a sentence. Unspoken word bronze `#a97142`, spoken word gold `#e8b923`, 6 px obsidian outline. |
| Narrator | **One narrator, one TTS request**. Max **2 takes** without human approval. |
| CTA | No follow/like/subscribe in the narration and film; no logo card at the end. |
| On-screen numbers | All are in `facts.md` with the label **RESMI / MEDIA / DIMODELKAN**. DIMODELKAN only as a computed result with a visible formula. |
| On-screen labels | Appear only when the anchor word is spoken; not earlier or later. A chip writes the whole word (`EVAPORATOR`), never an invented abbreviation (`EV`, `KO`). Cards are title + description only, no kicker. |
| Storyboard | `01-research/storyboard.md` is mandatory: one row per beat (SID, object, action, role). Beats must be detailed — objects, motion, illustration, moving part, camera, and surrounding objects — so Gate 0 can picture the frame. The hook object must appear again in the last beat; the last beat must also mention the camera/pose returning to the first frame. Checked by `check_storyboard.py --strict`. |
| Loudness | **−16 LUFS ±1**; true peak **≤ −1.5 dBTP**. |
| Safe area | Top 10% and bottom 20% are not places for critical text. |
| Audio | Production default: **no music, with SFX** label tick + punchline thump (`SFX_DEFAULT=1`). Audio assets are **not committed**; the local kit is in `template/05-overlay/assets/sfx/` (gitignored) with provenance/license in its README. The README demo film in `assets/` is the only committed media exception. Do not add assets without a clear license and a human decision. |
| Frame rate | **30 fps**. Do not change to 24 fps. |
| Loop | The scene renders **N+1 frames**; frame N+1 = guard, must be identical to frame 1, and is not encoded. `plate.mp4` is exactly N frames. No still frame, no `LOOP_MODE`. The scene must be cyclic in value **and** velocity. |
| Secrets | API keys/passwords must not appear in prompts, commits, or tracked files. `.env` is ignored and is the only TTS config source; there are no TTS CLI flags. |
| Posting | **No auto-post.** The human posts. |
| Render | Local, **single process**: Chrome headless + Three.js WebGL2 for the plate, Blender only for authoring, baseline GTX 1050 Ti 4 GB. No cloud render service by default; a manual cloud GPU VM is a portability workaround, not a built-in renderer. No parallel render, no Blender engine for the plate. |
| Plate keys | `job.env`: `AUTHOR`, `PLATE_WIDTH`, `PLATE_HEIGHT`, `SUPERSAMPLE`, `ANTIALIAS`. `SCENE` and `SPP` are retired; `SUPERSAMPLE` is the SSAA factor, the PNG stays `PLATE_WIDTH × PLATE_HEIGHT`. |
| Architecture | Do not overhaul the render flow that has already been proven. |

The default `CAPTION_BOTTOM=300` is a human-approved exception; do not change it without approval and a still review. The template only shows a progress bar at the top.

Production narration is **150–158 words**. The normal pace is ~154 WPM (edge-tts `--rate +15%`; measured 150 words = 58.3 s), but a slower natural pace is allowed: 60–75 s is the warn band, 75–90 s needs explicit human approval. Comprehension wins; do not speed up a take that is already ≤75 s. `check_narration.py` uses the same thresholds as the contract; it is not the only gate.

## 6. Human gates

AI prepares the material and measurements; the human approves. AI must not skip Gate 1 and Gate 4.

Before Gates 0, 2, and 3, run the pre-gate judge loop (`prompts/AI_JUDGE.md`): fresh `judge-gate<G>` subagent (`judge-gate0`, `judge-gate2`, or `judge-gate3`, matching the gate) writes `06-output/judge/gate<G>-r<N>.json` directly and replies briefly → main agent reads/validates and triages → owner fix → re-run deciding check → re-judge, default max **5 rounds** per gate (more only with explicit human approval). Stop early when there is no new finding or no improvement; otherwise stop after round 5 and present the open findings. When the loop stops, the human decides: approve the gate, approve the next round based on the latest `saran`, or make a manual correction. Judge JSON files are gitignored. Every judge JSON includes `keyakinan_lanjut` (0–100% confidence to proceed on the evidence given). Gate 1 has no pre-gate judge (pure human listening on a phone) and Gate 4 has no pre-gate judge (pure human watching the final film). There is no final AI score. The judge is advisory and never replaces the human gate.

| Gate | When | What the human checks | Tools |
|---|---|---|---|
| **0** | Before stage 2 | Narration 150–158 words; facts/numbers; detailed storyboard (objects, motion, illustration, camera, surroundings; hook object returns in the last beat); label plan + anchors; caption; spelling; no CTA. | `check_narration.py`, `check_storyboard.py`, `CHECKPOINTS.md` |
| **1** | After stage 2 | Listen to the narration on a phone: pace, spelling, pauses; `words.json` word count vs the narration. Approve `words.json`. | human ear |
| **2** | After stage 3 | The contact sheet `06-output/qa/preview/contact-sheet.jpg` + 3–5 stills: composition, camera, cropped parts, safe area. Read the `seam`: frame 1 vs N+1 equal, velocity continuous. | `check_parts.py`, `qa_three.py`, `check_loop.py`, human eyes |
| **3** | After stage 6 | Labels appear at the anchor, caption is safe/does not overlap, 3-second test render. | `check_labels.py --strict`, `hyperframes lint/preview` |
| **4** | After stage 8 | Watch twice: hook, tempo, loop, numbers, caption, cover; check loudness/format. | `qa_final.py`, `ebur128` |

`check_labels.py --strict` can only run after `words.json` exists; run it before stage 6, not at Gate 0.

`run.py --pause 2,3,6,8` (TTY default) stops after those stages. `--pause none` turns it off; `--yes` skips all. On a non-TTY, an explicit `--pause` fails — use `--yes`. `--yes` only disables the stop points, not the human obligation.

## 7. Main commands

| Command | Function |
|---|---|
| `python run.py --new "Kenapa kompas selalu menunjuk utara?"` | Create `production/<slug>/` from the template. |
| `python run.py <slug>` | Run stages 2–8. |
| `python run.py <slug> --from N` / `--only N` | Start from / only stage N. |
| `python run.py <slug> --skip-tts` | Narration exists; realign anyway. |
| `python run.py <slug> --only 4 --range A-B` | Render part of the frame range. |
| `cd production/<slug> && bash ../../scripts/02_render_plate.sh --resume` | Render the plate directly (Chrome + WebGL2; `--range A-B`, `--dry-run`, `--force`). |
| `python run.py <slug> --pause 2,3,6,8` (or `--pause none`, `--yes`) | Set the checkpoints. |
| `python run.py --list` | List productions, last version, output. |
| `python scripts/check_narration.py --production production/<slug> --strict` | Gate 0. |
| `python scripts/check_storyboard.py --production production/<slug> --strict` | Gate 0: storyboard + visual loop + loop pose. |
| `python scripts/check_parts.py --production production/<slug>` | Validate `parts.json` ↔ GLB (names, pivots, bbox, anchors). |
| `python scripts/three_timeline.py --production production/<slug>` | Build `02-three/timeline.json` from `words.json` + `beats.json` (`--check` = validate only). |
| `python scripts/qa_three.py --production production/<slug> [--strict]` | Gate 2: WebGL stills, contact sheet, colour grid. |
| `blender -b --python production/<slug>/02-blender/author.py` | Author geometry → `02-three/assets/scene.glb` + `parts.json` (`scripts/author_kit.py`). |
| `python scripts/check_labels.py --production production/<slug> --strict` | Check labels + anchors. |
| `python scripts/qa_frames.py --production production/<slug>` | Scan frames before encoding. |
| `python scripts/check_loop.py --production production/<slug> [--strict] [--range A-B]` | Seam: frame 1 vs guard N+1, step N→1. |
| `python scripts/qa_final.py --production production/<slug> --sync --colour` | Full Gate 4. |
| `python scripts/jobcfg.py --production production/<slug> --key DUR` / `--key FRAMES` / `--key RENDER_FRAMES` | Production contract numbers. |
| `python scripts/model_kit.py -p production/<slug> prepare` | Download 3D models + verify checksums. |
| `python scripts/model_kit.py -p production/<slug> credit --caption 06-output/caption.txt` | Write model credit to the caption. |
| `python scripts/check_brand.py -p production/<slug>` | Check for forbidden brand words. |
| `python scripts/music.py validate --production production/<slug> [--allow-missing]` | Validate `music.json`. |
| `python scripts/sfx_default.py --production production/<slug>` | Write default SFX cues (label tick + punchline thump) when `music.json` does not exist yet. |
| `cd production/<slug> && VERSION=N bash ../../scripts/06_finalize.sh` | Finalize a specific version (idempotent). |
| `bash scripts/check_secrets.sh` | Scan for API keys/tokens. |
| `bash tests/selftest.sh` | 2-second end-to-end pipeline. |

Do not write "gate passes automatically" when the checking script does not exist. Write "not available yet; checked by a human".

Long-running commands (`--only 4`, a full `run.py`, HyperFrames render) run in the harness background mode with a log in `06-output/logs/`; a backgrounded `run.py` needs `--yes` because it cannot answer a gate prompt. See §1.3. Delegation and write scope: §1.2.

## 8. Stop and ask

Stop, write a clear question, and wait for the human when:

- The topic changes or the core question shifts.
- Facts/numbers change without a source, or the source is unclear.
- A full re-render is needed because the narration, duration, or scene changed.
- The duration is outside 58–60 s without a recorded warning, is above 75 s without explicit human approval, or exceeds 90 s.
- An on-screen number is not in `facts.md`, or the source label does not match.
- The 3D model license is unclear, NC/ND/SA, or attribution is incomplete.
- A caption style, font, color, or render architecture change is needed.
- An output that was already approved must be deleted/overwritten.
- Posting or touching an account/platform is needed.
- A third TTS take, a different narrator, or a change to the approved `spelling.json` is needed.
- Loudness/true peak fails after a reasonable fix.
- A background stage exits non-zero, or its log shows an error that would need a rule/threshold change.

One good question is cheaper than a full plate of ~1,800 wrong frames.

## 9. Final report format

`report.md` must contain:

1. **Result** — finished files, duration, resolution, fps, status.
2. **Measured numbers** — duration, words, frames, loudness, true peak, time per stage from `06-output/timing.json`.
3. **What was checked** — gates, tools, results, pre-gate judge rounds and `keyakinan_lanjut`.
4. **3D and audio assets** — model, author, license, source, and changes; match the credit block in the caption. For audio: the SFX/music files used, source, license (Mixkit/CC0), and a note that the assets are not committed.
5. **What AI cannot check** — pace, feel, spelling, composition, label timing, loop; state that the human has listened/watched.
6. **Deviations** — differences from the plan and why.
7. **Lessons** — what must change in the next pipeline run.

Write the numbers as they are. A QA `WARN` is not `PASS`; do not round or loosen thresholds.

## 10. What AI must not do

- Pick a topic without human approval.
- Change facts, numbers, or source labels.
- Use a 3D model with an unclear license or remove the model credit from the caption.
- Use the word "bedah" in the narration, caption, labels, cover, or 3D text.
- Post to any platform.
- Delete/overwrite approved output without permission.
- Change caption style, font, color, or the karaoke mechanism.
- Add music/SFX assets without a clear license and human approval.
- Overhaul the render architecture or add new tools/GPUs/credits.
- Put API keys/passwords in prompts, commits, or tracked files.
- Claim to have listened/watched, or claim a gate passed without the tool.
- Delegate a gate decision, a fact/number, a license decision, or a secret.
- Let a subagent change a rule/threshold to unblock itself, or accept a subagent report without re-running the deciding command.
- Run more than 5 pre-gate judge rounds per gate without explicit human approval, let the judge subagent edit anything other than its own gate JSON, or change facts/numbers/labels/caption style/thresholds/render architecture to satisfy the judge.
- Run two heavy jobs (WebGL plate render, Blender authoring, HyperFrames render, ffmpeg, TTS) at once, or two `run.py` processes.

## 11. License

The GPL-3.0-or-later reference repo is used only for patterns and ideas; rewrite the implementation; do not copy GPL code. Third-party assets (NVIDIA SimReady, Google Scanned Objects, Poly Haven, ambientCG) must be attributed in `report.md`.
