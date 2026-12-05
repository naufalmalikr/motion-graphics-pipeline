# Production Report — "Kenapa belakang AC jendela panas?" (Three.js)

Status: **finished (v1) — human Gate 4 approved 2026-12-04** (the AI did not watch or listen; see the Gate 4 record in `CHECKPOINTS.md`)
Slug: `kenapa-belakang-ac-jendela-panas-3js`
Renderer: **Chrome headless + Three.js WebGL2** (Blender authors only)
Format: vertical 1080×1920, 30 fps, **60.400 s**, AAC 48 kHz mono,
**−16.2 LUFS**, Bahasa Indonesia.

This production is the migration proof (plan `threejs-plate-renderer-migration.md`
Fase 4). It renders the **same approved narration and audio** as
`kenapa-belakang-ac-jendela-panas`, through the new platform path, with no new
TTS take.

## Deliverables

| File | Content | Size |
|---|---|---|
| `06-output/film-final.mp4` | final video, 1080×1920, with narration | 21,192,595 B |
| `06-output/kenapa-belakang-ac-jendela-panas-3js-v1.mp4` | hardlink master, no re-encode | 21,192,595 B |
| `06-output/kenapa-belakang-ac-jendela-panas-3js-v1-phone.mp4` | 720×1280 for uploading from a phone | 4,248,884 B |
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
| Final duration | 60.400 s | `ffprobe` / `qa-final.json` |
| Frames | 1812 video (+ 1 guard, not encoded) | `qa-final.json` |
| Video | h264 1080×1920 30/1 yuv420p bt709 | `qa-final.json` |
| Audio | aac 48000 Hz 1 ch | `qa-final.json` |
| Loudness | **−16.2 LUFS**; TP **−1.9 dBTP** | `qa/loudness.txt` |
| QA status | **PASS** (`qa_final.py --sync --colour`) | `qa-final.json` |

## Measured numbers

| Item | Value | Source |
|---|---|---|
| Words | 154 | `04-audio/words.json` |
| Plate frames / size | 1813 × 1080×1920 PNG | `03-plate/manifest.json` |
| Plate wall time | **414 s** (6.9 min) at 4.15–6.33 fps burst rate | `06-output/logs/render-plate.log` |
| Plate disk | 659 MB (659,257,520 B; `du` says 633M) | `du`, byte sum |
| Encode plate | 8.1 MB `plate.mp4`, 1812 frames @ 30 fps | `03_encode_plate.sh` |
| HyperFrames render | 72.1 s wall | `06-output/timing.json` stage 7 |
| sync | 152 words, median 0.0 s, p95 0.04 s; max varies 0.15–0.46 s between ASR runs (limit is on p95) | `qa-final.json` |
| colour | mean diff 10.68, max 48.22 (0–255) | `qa-final.json` |
| scene hash | `f3a7a4275980…` | `03-plate/manifest.json` |
| renderer / GPU | `three` r186 · Chrome 158 · GTX 1050 Ti Max-Q | `03-plate/manifest.json` |

### Time per stage

From `06-output/timing.json`, written by a single
`run.py <slug> --from 3 --yes` run (stages 3→8, `started_at` 04:15:37,
`finished_at` 04:17:51):

| Stage | Name | Time |
|---:|---|---:|
| 3 | Author 3D & export GLB | 1.2 s |
| 4 | Render plate (WebGL) | 2.6 s (verified resume: 1813 frames present, hash matched, nothing rendered) |
| 5 | Encode plate | 30.9 s |
| 6 | Build overlay | 0.7 s |
| 7 | Render final (HyperFrames) | 72.1 s |
| 8 | Finalization | 20.2 s |
| | **sum** | **127.7 s** |

This table is from a **single** `run.py <slug> --from 3 --yes` invocation, which
ran stages 3→8 to `film-final.mp4` with no human step in between — DoD 1's
wording exactly. The timestamps are continuous (`04:15:37` → `04:17:51`), unlike
the earlier hand-driven stages.

Stage 4 shows 2.6 s because that run was a verified no-op resume. The real full
render was **414 s** (measured separately, `06-output/logs/render-plate.log`), so
the honest full-chain total for a cold run is **539.1 s** (1.2 + 414 + 30.9 +
0.7 + 72.1 + 20.2). The retired Blender production measured stages 3–8 at **1817.20 s**
total (its 1843.90 s figure includes stage 2, audio and alignment, which this
run's stage range excludes) (`report.md` of the deleted
`kenapa-belakang-ac-jendela-panas`, reachable via `git show 653f072^`), so
chain-to-chain this is **3.4× faster**; its plate render alone was 1687.39 s
against 414 s here.


Comparison with the retired Blender path (same film, same narration):

| Item | Blender EEVEE (approved) | Three.js (this) |
|---|---|---|
| Plate render | 1687.39 s | **414 s** |
| Full chain, stages 3–8 | 1817.20 s | **539.1 s** (cold; 3.4× faster) |
| Plate disk | 2.7 GB | **659 MB** (659,257,520 B) |
| Iteration (one still) | ~45 s build + ~1 s/frame | **1.9 s** (0.65 s marginal) |

Sources, because the Blender column is not all in one place: 1687.39 s and the
1817.20 s stage total are from the deleted production's own `report.md`
(`git show 653f072^:production/kenapa-belakang-ac-jendela-panas/report.md`). The
2.7 GB plate figure is from the `653f072` commit message, not that report. The
"~45 s build + ~1 s/frame" is from `docs/benchmark-render-gpu.md`, which has no
underlying log either. Treat the last two as estimates, not measurements.

## What was checked

| Gate | Tool | Result |
|---|---|---|
| 0 | `check_narration.py --strict` | PASS (1 warning, inherited from the approved narration) |
| 0 | `check_storyboard.py --strict` | PASS — 13 ok / 0 warn / 0 fail (visual loop + loop pose) |
| 0 | `three_timeline.py --check` | PASS — 6 shots, 60.402 s at the timeline (film 60.400 s) |
| 0 | `check_labels.py --strict` | PASS — 24 ok |
| 0 | `check_brand.py` | clean (no "bedah") |
| 1 | **inherited** | `narration-clean.wav` + `words.json` sha256-identical to the approved production; no new take |
| 2 | `check_parts.py` | PASS — 216 checks, 0 warn/fail (182 before the bbox-provenance fix added 34 per-object geometry checks) |
| 2 | `qa_three.py` | PASS — 17 stills, 0 critical, contact sheet |
| 2 | `check_loop.py` | PASS — frame 1 vs guard 1813 **max 0** |
| 5 | `qa_frames.py` | PASS — 1813 frames, no near-black |
| 3 | `check_labels.py --strict` | PASS |
| 3 | `hyperframes lint` | 0 errors, 7 warnings (identical to the approved film) |
| 4 | `qa_final.py --sync --colour` | **PASS** — see the detector note below |

DoD #1 (`run.py <slug> --from 3` reaching `film-final.mp4` with no Blender
render) was executed on this production as one invocation:
`run.py kenapa-belakang-ac-jendela-panas-3js --from 3 --yes`. It ran stages 3→8
continuously — the part/timeline contracts and the frame/seam QA as hard stops
between them — and finished at `film-final.mp4`. No Blender render call is in
that chain: stage 3 only runs `blender -b --python author.py` to export the GLB.


### The WARN that was a detector bug (now PASS)

The first full run reported `caption_crops … silence — caption still visible
after it should have disappeared` at t = 59.97 s. It was recorded at the time as
a known false positive because the approved Blender film had the same WARN.

That reading was wrong, and the WARN is now gone. The negative-control probe was
computed from the last word **midpoint** (`spoken[-1]`), so
`(59.54 + 60.40) / 2 = 59.97 s`. The last caption block fades out from 59.88 s
over 0.18 s, so the probe sampled the middle of the fade and correctly found
caption pixels. A correct film was being reported as defective, and "the old
film had it too" only meant the old film was measured with the same broken probe.

Fix: the probe now uses the real end of speech (`_speech_bounds`) and needs a
5-frame window after the fade (`probe ± 2 frames`). It lands at 60.26 s, where
the caption is genuinely gone. If no such window exists — narration right to the
end — the control is skipped with a note instead of becoming a fake failure.

The control still fails when the caption really is visible: forcing the speech
end to 20 s moves the probe to 40.35 s and reproduces
`caption_crops: silence — caption still visible`, WARN.
`qa_final.py --sync --colour` is now **PASS**.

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
  plate. `qa-three.json` has no coverage/occupancy field (it records mean,
  dark_ratio, mean_rgb, mean_saturation); S13 is the palest and least saturated
  still (mean 229.8, saturation 0.019), which is consistent with an empty-looking
  room but does not prove what it looks like.

## Deviations

1. **`SUPERSAMPLE` semantics changed** from the plan's literal formula. The
   plan's sizing (`setSize(W,H)` + CSS `W/SS` + `deviceScaleFactor SS`) is a 1:1
   map, so SS=2 was measured **byte-identical** to SS=1. The runtime now draws at
   `W*SS` in a `W/SS` CSS box; the PNG stays exactly W×H. SS=2 vs SS=1 measured
   through `render.mjs` at 1080×1920 differs on 4.61 % of pixels (>2 in any
   channel) at frame 30 and 2.63 % at frame 600. Reproduce: render the same
   frame at `--supersample 1` and `--supersample 2` into two dirs, then count
   pixels whose max channel delta exceeds 2 over 1080×1920 = 2,073,600.
   Everything else in plan §4.2 is unchanged.
2. **Guard frame rendered at `t=0`.** `render.mjs` originally used
   `t=(frame-1)/FPS` for every frame, which put guard N+1 at `p≈1` of the last
   shot (the then-current check measured frame 1 vs the guard as far apart as a
   normal frame-to-frame step, ~10^2 in the same 0-255 units). Fixed to the plan's §3.1
   contract; guard is now byte-identical to frame 1 (`max 0`).
3. **s2 cuts the near wall stub.** A 3.3 m stub 1.5 m from a perspective camera
   fills the frame, which the old orthographic camera did not. The far stub,
   head, sill and trim still draw the wall and its opening.
4. **Wall material is not emissive.** The old scene painted the wall emissive to
   force a flat silver read under EEVEE; that trick does not survive a lit PBR
   stage, so the wall is a plain light-grey material close to the plate.
5. **`check_loop.py --range` compares the guard with frame 1, never frame A.**
   The first version compared it with frame A, which for a Gate 2 sample like
   `--range 100-200` would compare two unrelated poses. Fixed: the sample must
   include frame 1, and the seam step is reported only for a complete plate.
6. **The retired path was deleted in two commits, not one.** Fase 5 removed the
   modules first (`880cd73`); the approved production folder was removed only
   after the human passed Gate 4 (`653f072`), so `git revert` of either one is
   still possible and Fase 4 stays separable from Fase 5 as plan §8 requires.
   The legacy `SPP` shim went with the modules; `jobcfg.load()` no longer
   returns it.
7. **The plate on disk is not one uninterrupted render.** The full render ran
   02:26→02:33, but `f_0900.png` carries an mtime of 03:51 and `f_0905.png`
   of 04:10: two frames were later re-rendered by `--range` repairs, after the
   frame-number→time bug and the caption-probe fix respectively. Both repairs
   were verified byte-identical to what a full render produces for those frames,
   and the manifest stays `partial=false`, but the plate's provenance is a full
   render plus two targeted repairs, not a single pass.

## Lessons

1. **A render migration is a contract migration.** The frame-number → time
   mapping (guard at `t=0`) was the one thing that silently broke; it is now a
   unit test (`tests/test_guard_frame.py`).
2. **The plate colour is a caption contract, not a look.** `#e9ebee` had to be
   pre-compensated through the inverse ACES curve; an error of a few bytes per
   channel in the background was visible only because it was measured against
   `#e9ebee`.
3. **Port the geometry, rewrite the camera.** The old `scene.py` was the right
   source for shapes and the wrong source for framing; every orthographic
   assumption had to be re-derived for a perspective camera.
4. **`check_parts.py` earned its place.** Splitting a single-node model by
   material is exactly the operation that silently loses a name; the validator
   caught pivot/bbox mistakes before any render.
5. **The plate encode is byte-deterministic; the final mux is not.** Re-running
   `03_encode_plate.sh` from the same PNGs produces a byte-identical
   `plate.mp4` (md5 `63042b855ced621c397f67ba2cc2bdd1` both times). The final mux
   is not: comparing two re-finalizes of the same plate across 7 sampled
   frames, some frames are byte-identical and others differ by up to 29 LSB
   on up to 23 % of pixels (frame 1700; frame 600 was 6.5 %, frame 1100 11 %).
   x264 thread scheduling in the final encode, still far below the `qa_final`
   colour tolerance (mean 10.68 / max 48.22 against the plate). Do not treat a
   re-finalized `film-final.mp4` as a bit-identical artifact; judge it with
   `qa_final.py`, not `cmp`.
6. **The audio seam is not the picture seam.** `check_loop.py` passes (frame 1 =
   guard N+1) while the ear still hears a pause: measured on `film-final.mp4`
   (RMS 20 ms, −45 dBFS) the loop gap is **0.89 s** — 0.30 s head + ~0.20 s
   natural tail + 0.40 s `TAIL` + frame rounding — versus a 0.29 s sentence gap
   inside the film. `words.json` hides it (`first.start = 0.000`, `last.end` is
   Whisper's word end, not the end of audible speech). Next production: keep the
   head silence, trim the tail (see `docs/RUNBOOK.md` §6.14). Not re-rendered
   here; v1 stands as approved.
