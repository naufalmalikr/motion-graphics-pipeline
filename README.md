# 3D Explainer Video Pipeline

**3D explainer video pipeline built for AI agents with human approval gates.**

AI does the research, 3D, render, and edit. You approve the film at five gates and post it yourself.

One question → one **1080×1920, 30 fps, ~60-second Bahasa Indonesia** explainer.

<a href="https://github.com/user-attachments/assets/a3c4bfb5-92f3-4a6a-a89a-3de6e33c7e11">
  <img src="assets/example-final-cover.jpg" width="320" alt="Example output: Udah pakai MCB, kenapa masih kesetrum?">
</a>

https://github.com/user-attachments/assets/a3c4bfb5-92f3-4a6a-a89a-3de6e33c7e11

▶ **Example film** · 720×1280 preview · 30 fps · Bahasa Indonesia · [1080×1920 master (22 MB)](assets/example-final-video.mp4)

## How it works

```mermaid
flowchart TD
  H["Human: topic + one question"] --> S1["1 · Research & narration"]
  S1 --> G0{"Gate 0<br/>narration · facts · storyboard"}
  G0 -->|approve| S2["2 · TTS + alignment"]
  S2 --> G1{"Gate 1 · mandatory<br/>listen to the narration"}
  G1 -->|approve| S3["3 · Author 3D<br/>Blender → one GLB + parts.json"]
  S3 --> G2{"Gate 2<br/>stills + loop seam"}
  G2 -->|approve| S4["4 · Render plate<br/>Chrome headless + Three.js WebGL2"]
  S4 --> S5["5 · Encode plate"]
  S5 --> S6["6 · Build overlay"]
  S6 --> G3{"Gate 3<br/>labels + caption"}
  G3 -->|approve| S7["7 · Render HyperFrames"]
  S7 --> S8["8 · Finalize<br/>mux · cover · caption · version"]
  S8 --> G4{"Gate 4 · mandatory<br/>watch the film"}
  G4 -->|approve| P["Human posts manually"]
```

- **AI runs stages 1–8.** The human appears only at the gates.
- **One video = one folder:** `production/<slug>/`.
- **No video generator. No auto-post.** Frames come from deterministic scene code.

## Why so many gates?

Mistakes are cheapest where they are found. A typo caught at Gate 0 costs seconds; the same typo after Gate 4 costs a full re-render of ~1,800 frames.

| Gate | After | Human checks | Catches before |
|---|---|---|---|
| **0** | Research + storyboard | narration, facts, storyboard, labels, caption, spelling | TTS, 3D, render |
| **1** | TTS + alignment | pace, spelling, pauses on a phone; `words.json` | 3D, plate render |
| **2** | 3D stills | contact sheet + 3–5 stills: composition, crop, safe area, loop seam | the full plate render |
| **3** | Overlay | label timing, caption overlap, 3-second test | HyperFrames render |
| **4** | Final film | watch twice: hook, tempo, loop, numbers, cover | publishing |

**Rule:** AI prepares the evidence; the human decides. All five gates are human approval points; Gate 1 and Gate 4 are mandatory.

## Quick start

No commands to memorize. Your AI agent runs them.

| Step | Who | What |
|---|---|---|
| 1 | You | Clone the repo and open it in an AI agent (OpenCode, Claude Code, Codex, …). |
| 2 | You | Give it a topic: *"Buat explainer 60 detik: kenapa kompas selalu menunjuk utara?"* |
| 3 | AI | Reads `AGENTS.md`, then runs research → TTS → 3D → render → edit. |
| 4 | You | Approve Gates 0–4. Listen on a phone; open the stills; watch the film. |
| 5 | You | Post it. The pipeline never touches an account. |

**You provide once:** a `.env` with the TTS engine/key, and a machine that meets the baseline.

| Requirement | Baseline |
|---|---|
| OS | Linux (Ubuntu tested) |
| GPU | NVIDIA dGPU, 4 GB VRAM (GTX 1050 Ti baseline) |
| Tools | Blender 5.3.1+, Chrome 120+, Node 22+, Python 3.11+, FFmpeg 6+ |

> **No NVIDIA dGPU?** Chrome may fall back to software WebGL; the pipeline rejects software renderers. The supported workaround is a manual cloud GPU VM. **Better GPU?** Try `SUPERSAMPLE=2` and measure.

Prefer the terminal? Every stage is scripted; `TUTORIAL.md` has the commands.

## Production contract

| Rule | Value |
|---|---|
| Duration | **58–62 s**; hard fail >65 s |
| Narration | **150–158 words**; hard fail >165 |
| Format | 1080×1920, 30 fps, H.264/AAC 48 kHz |
| Loudness | **−16 LUFS ±1**; true peak **≤ −1.5 dBTP** |
| Caption | karaoke, max **6 words / 34 characters** per block |
| 3D model | CC0 / CC BY / Public Domain; credit in the caption |
| Posting | no CTA in the film; no auto-post |

## Under the hood

| Part | Contract |
|---|---|
| 3D source | Blender authors one `scene.glb` + `parts.json`; `check_parts.py` validates pivots, bboxes, and anchors. |
| Plate | Chrome headless + Three.js WebGL2 via `02_render_plate.sh`; `PLATE_WIDTH`/`PLATE_HEIGHT` stay 1080×1920, `SUPERSAMPLE` is the SSAA factor. |
| Timing | `words.json` + `script.json` drive the shot list; no hardcoded seconds. |
| Loop | `N+1` frames: `N` video frames + one **guard** frame identical to frame 1; `check_loop.py` measures the seam. The guard is not encoded. |

Open-source models are part of stage 3: the agent fills `01-research/models.json`, downloads the asset, and the caption gets a credit block. Details: `docs/MODEL3D.md`.

System design: `ARCHITECTURE.md`. Creative rules: `DESIGN.md`.

## FAQ

<details>
<summary><strong>Can I change the metallic theme?</strong></summary>

Yes. Theme is code, not a settings menu. Ask the agent:

> *"Refactor the visual theme from metallic to &lt;your theme&gt;. Keep the contract and render architecture."*

The agent will touch the look in `02-blender/author.py`, the shot materials/lights, `scripts/three/stage.js`, and the overlay CSS in `scripts/overlay_engine.py` / `overlay_kit.py`. New productions use the new theme; an existing plate must be re-rendered if its look changes.

Details: `DESIGN.md` § Theme changes.

</details>

<details>
<summary><strong>My AI agent struggles with Blender or Three.js. What now?</strong></summary>

Install a skill pack that gives the agent current API patterns. Example: **[cloudai-x/threejs-skills](https://github.com/cloudai-x/threejs-skills)**.

Then tell the agent to read `ARCHITECTURE.md`, `TUTORIAL.md`, and one existing shot before writing code. The repo's own kit (`scripts/author_kit.py`, `scripts/three/`) is the allowed API; do not let it invent a new render path.

</details>

<details>
<summary><strong>Do I need to touch the code?</strong></summary>

No. You approve topic, facts, narration, stills, labels, and the final film. The agent writes code, runs the tools, and shows you the evidence.

</details>

## Documentation

| Doc | Read it for |
|---|---|
| `AGENTS.md` | AI runbook: roles, delegation, gates, hard rules, when to stop |
| `ARCHITECTURE.md` | system design, stages, data flow, file contracts, outputs |
| `DESIGN.md` | creative contract, visual system, theme changes |
| `TUTORIAL.md` | step-by-step commands for the AI operator |
| `docs/RUNBOOK.md` | numeric limits, QA exit codes, pitfalls |
| `docs/MODEL3D.md` | model manifest, licenses, import, caption credit |
| `THIRD_PARTY.md` | third-party licenses |

## License

Code: **MIT** (see `LICENSE`). The example film is © the repository owner and is included as a demo; third-party assets inside it keep their own licenses. Production models, audio, frames, and videos are never committed — the example is the only exception. See `THIRD_PARTY.md`.
