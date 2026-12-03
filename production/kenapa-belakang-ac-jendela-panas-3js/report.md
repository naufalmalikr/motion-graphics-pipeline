# Production Report — "Kenapa belakang AC jendela panas?" (Three.js)

Status: **finished (v1) — waiting for human Gate 4 watch**
Slug: `kenapa-belakang-ac-jendela-panas-3js`
Renderer: **Chrome headless + Three.js WebGL2** (Blender authors only)
Format: vertical 1080×1920, 30 fps, **60.402 s**, AAC 48 kHz mono,
**−16.2 LUFS**, Bahasa Indonesia.

This production is the migration proof (plan `threejs-plate-renderer-migration.md`
Fase 4). It renders the **same approved narration and audio** as
`kenapa-belakang-ac-jendela-panas`, through the new platform path, with no new
TTS take.

## Deliverables

| File | Content | Size |
|---|---|---|
| `06-output/film-final.mp4` | final video, 1080×1920, with narration | 21,199,759 B |
| `06-output/kenapa-belakang-ac-jendela-panas-3js-v1.mp4` | hardlink master, no re-encode | 21,199,759 B |
| `06-output/kenapa-belakang-ac-jendela-panas-3js-v1-phone.mp4` | 720×1280 for uploading from a phone | 4,239,850 B |
| `06-output/cover.jpg` | vertical cover 1080×1920 | 122,954 B |
| `06-output/caption.txt` | caption + hashtags + model credit | — |
| `01-research/facts.md` | facts + RESMI/MEDIA/DIMODELKAN labels | — |
| `01-research/narration.txt` | narration, 154 words | — |
| `04-audio/words.json` | per-word timestamps | — |

No `-nomusic.mp4`: this film has SFX only, no music bed (same as the approved
production).

## Result and format

| Item | Value | Source |
|---|---|---|
| Final duration | 60.402 s | `ffprobe` / `qa-final.json` |
| Frames | 1812 video (+ 1 guard, not encoded) | `qa-final.json` |
| Video | h264 1080×1920 30/1 yuv420p bt709 | `qa-final.json` |
| Audio | aac 48000 Hz 1 ch | `qa-final.json` |
| Loudness | **−16.2 LUFS**; TP **−1.9 dBTP** | `qa/loudness.txt` |
| QA status | **WARN** (1 known false positive, see below) | `qa-final.json` |

## Measured numbers

| Item | Value | Source |
|---|---|---|
| Words | 154 | `04-audio/words.json` |
| Plate frames / size | 1813 × 1080×1920 PNG | `03-plate/manifest.json` |
| Plate wall time | **414 s** (6.9 min) at 4.4–6.1 fps | `06-output/logs/render-plate.log` |
| Plate disk | 659 MB | `du` |
| Encode plate | 8.1 MB `plate.mp4`, 1812 frames @ 30 fps | `03_encode_plate.sh` |
| HyperFrames render | 62.0 s wall | HyperFrames result line |
| sync | 152 words, median 0.0 s, p95 0.04 s, max 0.15 s | `qa-final.json` |
| colour | mean diff 10.68, max 48.22 (0–255) | `qa-final.json` |
| scene hash | `f3a7a4275980…` | `03-plate/manifest.json` |
| renderer / GPU | `three` r186 · Chrome 158 · GTX 1050 Ti Max-Q | `03-plate/manifest.json` |

Comparison with the retired Blender path (same film, same narration):

| Item | Blender EEVEE (approved) | Three.js (this) |
|---|---|---|
| Plate render | 1687 s | **414 s** |
| Plate disk | 2.7 GB | **659 MB** |
| Iteration (one still) | ~45 s build + ~1 s/frame | **< 1 s** |

## What was checked

| Gate | Tool | Result |
|---|---|---|
| 0 | `check_narration.py --strict` | PASS (1 warning, inherited from the approved narration) |
| 0 | `check_storyboard.py --strict` | PASS — 13 ok / 0 warn / 0 fail (visual loop + loop pose) |
| 0 | `three_timeline.py --check` | PASS — 6 shots, 60.402 s |
| 0 | `check_labels.py --strict` | PASS — 24 ok |
| 0 | `check_brand.py` | clean (no "bedah") |
| 1 | **inherited** | `narration-clean.wav` + `words.json` sha256-identical to the approved production; no new take |
| 2 | `check_parts.py` | PASS — 182 checks, 0 warn/fail |
| 2 | `qa_three.py` | PASS — 17 stills, 0 critical, contact sheet |
| 2 | `check_loop.py` | PASS — frame 1 vs guard 1813 **max 0** |
| 5 | `qa_frames.py` | PASS — 1813 frames, no near-black |
| 3 | `check_labels.py --strict` | PASS |
| 3 | `hyperframes lint` | 0 errors, 7 warnings (identical to the approved film) |
| 4 | `qa_final.py --sync --colour` | **WARN** — see below |

### The only WARN, stated plainly

`qa_final.py` reports `caption_crops … silence — caption still visible after it
should have disappeared` at t = 59.97 s.

This is **the same WARN the approved Blender film has**, on the same frame and
the same heuristic (`duration − 2.8 s`): the narration runs to the end, so the
last caption block is legitimately still visible when the narration stops.
`docs/RUNBOOK.md` §7 documents this as a known false positive: *"Do not change
the threshold; explain it in the report."* The other five probe frames are
`suspect: false`.

It is not a regression and it is not fixed by changing the renderer.

## 3D and audio assets

| Asset | Detail |
|---|---|
| Model | "Air Conditioner" — J-Toastie |
| License | **CC BY 3.0** (attributed in `06-output/caption.txt`) |
| Source | https://poly.pizza/m/zvwMPbf7tN |
| Changes | Rotated so the fan grille faces the outdoor side, scaled, split by material into `Unit_Body`/`Unit_Fan`/`Unit_Cage`/`Unit_Inner`; vent, coils, compressor, valve, pipes and arrows authored in Blender |
| GLB | one file, 34 named meshes, 10,812 triangles, 18 materials, no animation |
| Audio | narration reused from `kenapa-belakang-ac-jendela-panas` (no new TTS) |
| SFX | default kit (`tick-label`, `thump-punch`) from `template/05-overlay/assets/sfx/`; audio files are **not committed** |

## What AI cannot check

**The AI did not watch the film and did not listen to the audio.** The
following are the human's Gate 4 checks, not claims:

- pace and feel of the narration;
- whether the six shots read as one film and the hook/loop works;
- composition, camera framing, whether anything is cropped;
- label timing against the spoken word;
- whether the cutaway bench reads as an AC mechanism;
- whether the indoor beat (S13) reads as a cool room rather than an almost-empty
  plate (the numeric subject coverage there is the lowest at 0.20).

## Deviations

1. **`SUPERSAMPLE` semantics changed** from the plan's literal formula. The
   plan's sizing (`setSize(W,H)` + CSS `W/SS` + `deviceScaleFactor SS`) is a 1:1
   map, so SS=2 was measured **byte-identical** to SS=1. The runtime now draws at
   `W*SS` in a `W/SS` CSS box; the PNG stays exactly W×H and SS=2 changes ~2.9 %
   of pixels. Everything else in plan §4.2 is unchanged.
2. **Guard frame rendered at `t=0`.** `render.mjs` originally used
   `t=(frame-1)/FPS` for every frame, which put guard N+1 at `p≈1` of the last
   shot (frame 1 vs guard `max 36`, a Gate 4 failure). Fixed to the plan's §3.1
   contract; guard is now byte-identical to frame 1 (`max 0`).
3. **s2 cuts the near wall stub.** A 3.3 m stub 1.5 m from a perspective camera
   fills the frame, which the old orthographic camera did not. The far stub,
   head, sill and trim still draw the wall and its opening.
4. **Wall material is not emissive.** The old scene painted the wall emissive to
   force a flat silver read under EEVEE; that trick does not survive a lit PBR
   stage, so the wall is a plain light-grey material close to the plate.
5. **`jobcfg.load()` still returns a legacy `SPP` value** for the retired
   `scene_kit.py` until Fase 5 deletes it. It is not a `job.env` key and is never
   exported to a stage script.

## Lessons

1. **A render migration is a contract migration.** The frame-number → time
   mapping (guard at `t=0`) was the one thing that silently broke; it is now a
   unit test (`tests/test_guard_frame.py`).
2. **The plate colour is a caption contract, not a look.** `#e9ebee` had to be
   pre-compensated through the inverse ACES curve; a 14-byte error was visible
   only because it was measured.
3. **Port the geometry, rewrite the camera.** The old `scene.py` was the right
   source for shapes and the wrong source for framing; every orthographic
   assumption had to be re-derived for a perspective camera.
4. **`check_parts.py` earned its place.** Splitting a single-node model by
   material is exactly the operation that silently loses a name; the validator
   caught pivot/bbox mistakes before any render.
