# Production Report — "Gimana AC inverter ngatur daya?"

Status: **finished, awaiting human Gate 4** (film + assets ready; AI has not watched/listened).
Version: v1
Format: vertical 1080×1920, 30 fps, **71.30 s** (`ffprobe`), AAC 48 kHz mono,
**−16.2 LUFS** (TP −1.9 dBTP), Bahasa Indonesia.

Every number below comes from a named file/log. AI cannot hear audio or watch
video; pace, feel, composition, label timing, and the loop remain human checks.

## Deliverables

| File | Content |
|---|---|
| `06-output/film-final.mp4` | final video, 1080×1920, 30 fps, with narration + SFX; 37,202,834 bytes |
| `06-output/gimana-ac-inverter-ngatur-daya-v1.mp4` | hardlink master (no re-encode), same bytes as `film-final.mp4` |
| `06-output/gimana-ac-inverter-ngatur-daya-v1-phone.mp4` | 720×1280 phone copy, H.264 CRF 23 + AAC 128k faststart, 7,191,985 bytes |
| `06-output/gimana-ac-inverter-ngatur-daya-v1-nomusic.mp4` | not created — SFX only (no music bed) |
| `06-output/cover.jpg` | vertical cover 1080×1920, 88,644 bytes (from frame @ 1.5 s) |
| `06-output/caption.txt` | posting caption + hashtags + 3D model credits |
| `06-output/model-credits.txt` | audit copy of the 3D credit block |
| `06-output/qa/` | `qa-final.json`, `loudness.txt`, `contact-sheet.jpg`, `caption-crops.jpg`, `scan.json`, `seam.json`, `parts.json`, `qa-three.json`, Gate 2 preview stills, Gate 3 preview stills + 3-second test clips |
| `01-research/facts.md` | facts + source labels (13 labelled lines, 11 in table) |
| `01-research/narration.txt` | narration, 155 words |
| `04-audio/words.json` | per-word timestamps (approved Gate 1) |
| `history.md` | v1 row written by `06_finalize.sh` |

`06-output/film-silent.mp4` was deleted by finalization after the mux.

## Result and format

| Item | Value | Source |
|---|---|---|
| Final duration | 71.300 s (config `DUR` 71.258 s; narration audio 70.858 s + TAIL 0.4 s) | `ffprobe`; `qa/qa-final.json` (`format`) |
| Frames | 2139 (2138 video frames + 1 guard rendered in plate; HyperFrames output 2139 frames) | `qa/qa-final.json` (`format.nb_frames`, `expected_frames` 2139) |
| Video | h264 1080×1920 30/1 yuv420p bt709/bt709/bt709 | `qa/qa-final.json` |
| Audio | aac 48000 Hz 1 ch | `qa/qa-final.json` |
| File size | 37,202,834 bytes (bit rate 4,174,231 b/s) | `qa/qa-final.json` / `ffprobe` |
| Loudness | −16.2 LUFS; TP −1.9 dBTP; LRA 2.9 LU | `qa/loudness.txt` (PASS; two-pass loudnorm, 2nd attempt limiter 0.79) |
| QA status | **WARN** — 0 fail, 5 warn: duration in 60–75 s warn band; 4 `caption_crops` suspects (false positives from warm scene pixels — see Measured QA) | `qa/qa-final.json`, `06-output/logs/qa-final-20261217.log` |

## Narration (155 words, 364 syllables, 70.858 s audio / 71.30 s film)

Pace: **2.17 words/s** (155 ÷ 71.30) and **5.14 syllables/s** (364 ÷ 70.858;
5.11 if divided by film length). Source: `01-research/narration.txt`,
`04-audio/words.json`, `ffprobe`, `check_narration.py --strict` (`11 ok,
2 warn, 0 fail`: duration estimate 60.7 s is in warn band; 364 syllables =
6.0/s at planning pace, dense delivery). One inline TTS tag `[pause]`
(not counted as a word).

> S01 AC inverter lebih hemat listrik dibanding AC biasa yang kompresornya nyala-mati.
> S02 Karena AC inverter bisa naik-turunin daya sesuai kebutuhan, [pause] tapi gimana caranya?
> S03 Jawabannya ada di papan unit luar.
> S04 Kompresor AC biasa, digerakkan relai, saklar listrik, dan kapasitor.
> S05 AC inverter menambahkan modul inverter. Papan yang mengatur listrik kompresor.
> S06 Arus dari PLN disearahkan jadi arus searah oleh penyearah.
> S07 Arus searah itu ditampung kapasitor, jadi tegangannya stabil.
> S08 Di dalamnya ada IPM, saklar elektronik yang memotong arus searah jadi pulsa cepat.
> S09 Pulsa itu disusun jadi tiga gelombang dengan frekuensi yang bisa diatur.
> S10 Frekuensi, jumlah gelombang per detik, menentukan cepat atau lambatnya kompresor.
> S11 Kompresornya juga beda, pakai motor BLDC, motor tanpa sikat dengan magnet permanen.
> S12 Termistor, sensor suhu di unit dalam, terus mengirim kabar ke papan kontrol.
> S13 Pas ruangan panas, frekuensi dinaikkan, kompresor berputar cepat, gas pendingin mengalir banyak.
> S14 Pas suhu mendekati target, frekuensi diturunkan, kompresor melambat, daya listrik ikut turun.
> S15 Jadi daya tidak dinyalakan-matikan, tapi disesuaikan terus-menerus. Itulah kenapa...

Take 4 at atempo 1.05x was approved at Gate 1 (`04-audio/narration-clean.wav`
70.858 s). Narration is frozen; no TTS re-run after Gate 1.

## Structure & timing

Shot ranges from `02-three/timeline.json`; sentence times from
`04-audio/words.json`; labels from `check-labels-gate3-r2-20261217.log`.

| Second | Chapter (SID, sentence span) | Main visual | On-screen label (anchor start) |
|---|---|---|---|
| 0.0–9.2 | S01–S02 (0.00–3.96, 4.64–8.78) | Hook: bedroom cutaway at night, white wall AC unit, warm lamp; camera pushes toward indoor unit | — |
| 9.2–11.2 | S03 (9.20–10.84) | Outdoor unit enters from right, red outdoor LED pulses, warm window at left | — |
| 11.2–20.88 | S04–S05 (11.20–15.62, 16.02–20.54) | Service world: ordinary AC board with relay/capacitor; pan right to lit inverter board (capacitor bank, heatsink) | `AC BIASA` 11.90 (headline); `MODUL INVERTER` 17.42 (chip) |
| 20.88–28.08 | S06–S07 (20.88–24.56, 24.80–28.08) | Macro power path: AC trace → 4 rectifier diodes → blue DC bus → capacitor bank | `PENYEARAH` 24.00; `KAPASITOR` 26.12 |
| 28.08–48.2 | S08–S11 (28.08–33.42, 33.82–37.16, 37.62–42.32, 42.62–47.92) | IPM heatsink and 6 IGBT dies; BLDC compressor cutaway, 3 phase waves, rotor/magnets/stator | `IPM` 29.18; `FREKUENSI` 37.62; `MOTOR BLDC` 44.58 |
| 48.2–59.56 | S12–59.06 (S12–S13 48.20–52.78, 52.78–59.06) | Match cut to indoor panel box, green signal rings; pull-back to wide cutaway; orange power ring | `TERMISTOR` 48.20 |
| 59.56–65.54 | S14 (59.56–65.36) | Same wide section; outdoor unit ghosted, BLDC compressor rotor slows, ring dims | — |
| 65.54–71.30 | S15 (65.54–70.50, S15 ends 70.50; film 71.30) | Camera returns to opening bedroom/AC pose (loop/closing); outdoor unit leaves frame | — |

Source of visual order: `01-research/storyboard.md`; beats checked by
`check_storyboard.py --strict` (13 ok, 0 warn, 0 fail). Labels: 8 labels in
`01-research/labels.json`, all offset +0.00 from anchor words; `check_labels.py
--strict` 27 ok / 0 warn / 0 fail; no label overlap. No on-screen numbers and
no logo/CTA card. Captions: 45 karaoke blocks (max 6 words / 34 chars, engine
sentence split); caption bottom 300 px is the human-approved exception.

## Facts & sources (summary)

No numbers appear in the narration or on screen. `facts.md` has 13 labelled
rows (all RESMI in the table); the narration claims match `facts.md`.

| Claim in the film | Number | Label | Source |
|---|---|---|---|
| AC non-inverter uses a single-speed compressor that runs fully then stops when temperature is reached | — | RESMI | ENERGY STAR, "Room Air Conditioners"; U.S. Federal Register 2021 test procedure |
| AC inverter continuously adjusts compressor speed to follow cooling load | — | RESMI | Daikin "Inverter Technology"; Toshiba "Air conditioning technology" |
| AC inverter can reduce energy vs on/off (manufacturer claim; not on screen) | up to 30% | RESMI | Daikin "Inverter Technology" leaflet |
| Inverter circuit = rectifier (AC→DC), DC bus (energy buffer), inverter (new 3-phase AC at adjustable frequency) | 3 parts | RESMI | Daikin "ProInverter" leaflet |
| IPM contains 3 complementary IGBTs; PWM switches DC bus to stator windings, producing rotating field | 3 IGBT | RESMI | Gree "DC Inverter Multi VRF System II Service Manual" §4.2 |
| Inverter compressor motor uses permanent magnets; speed is controlled by inverter frequency | — | RESMI | Toshiba "Air conditioning technology"; Daikin "The Daikin Difference" |
| Target frequency comes from room thermistor vs setpoint plus protection/outdoor limits | — | RESMI | Gree Service Manual (JF00305975) §1.2 |
| Example operating frequency range (not on screen) | 30–130 Hz | RESMI | Daikin "The Daikin Difference" training guide |
| IPM protection lowers frequency at high IPM temperature, stops unit if too hot (not on screen) | 87 °C / 95 °C | RESMI | Breez "Perfetto DC Inverter Service Manual" §6.1.10.4 |

**DIMODELKAN** numbers: none. Accuracy notes and caveats are in
`01-research/facts.md`. `check_narration.py --strict`: 11 ok / 2 warn / 0 fail;
`check_brand.py`: clean ("bedah" absent).

## 3D assets

Credit block is in `06-output/caption.txt` and `06-output/model-credits.txt`
(matches `01-research/models.json`). All 8 models are credited; only
`Curtains` is CC BY (attribution with author, license, source, changes).

| Model | Author | License | Source | Changes |
|---|---|---|---|---|
| Wall Air Conditioner | Mint | CC0 1.0 | https://mint.gg/free-3d-models/wall-air-conditioner | Scaled to 1.0 m width, white plastic material, wall-mounted; display and LED added |
| Exterior Aircon Unit | Monsta3D | CC0 1.0 | https://polyhaven.com/a/exterior_aircon_unit | Rusted variant and drain hose removed, scaled, own bracket fixed to exterior wall |
| Bed King | Quaternius | CC0 1.0 | https://poly.pizza/m/3kiLmRcb1o | Scaled and placed as bedroom bed; original materials |
| Curtains | Poly by Google | CC BY 3.0 | https://poly.pizza/m/4pJvwcFDbNc | Scaled and mounted inside bedroom window; rod and panels kept |
| Lamp With Shade | CreativeTrio | CC0 1.0 | https://poly.pizza/m/1nKtMmYxLT | Scaled, placed on nightstand; warm shade material |
| Night Stand | Quaternius | CC0 1.0 | https://poly.pizza/m/7cobkfclNv | Scaled and placed beside bed |
| Potted Plant | Kenney | CC0 1.0 | https://poly.pizza/m/23Dx9CC95C | Scaled and placed in room corner |
| Rug | Quaternius | CC0 1.0 | https://poly.pizza/m/7H5qKjuxVY | Scaled and placed on bedroom floor |

Geometry authored with Blender 5.3.1 (`author-v24.log`, `author-v25.log`;
`02-three/assets/scene.glb`, 169 mesh objects; `check_parts.py` v25 PASS, 90
required parts). Assets are downloaded under `02-blender/assets/` and not
committed.

## Audio assets

No music bed; SFX default only (`SFX_DEFAULT=1`; `05-overlay/music.json` has
9 cues). Audio assets are **not committed**; provenance is in
`template/05-overlay/assets/sfx/README.md` + `manifest.json`.

| File | Source | License | Used in |
|---|---|---|---|
| `assets/sfx/tick-label.wav` | Mixkit — *Interface device click* | Mixkit SFX Free License | 8 label ticks (`gain_db` −16): anchors S04 biasa, S05 modul, S06 penyearah, S07 kapasitor, S08 IPM, S10 Frekuensi, S11 BLDC, S12 Termistor |
| `assets/sfx/thump-punch.wav` | Mixkit — *Wood hard hit* | Mixkit SFX Free License | Punchline thump at S15 +0.02 s (`gain_db` −14) |
| `04-audio/narration-clean.wav` | edge-tts take 4, atempo 1.05x, loudnorm prep | production audio | narration (70.858 s, approved Gate 1) |

Mix: narration + SFX only (no music); final loudness measured on the mix
(−16.2 LUFS, TP −1.9 dBTP). `-nomusic` is not applicable (no music bed).

## Measured QA

| Check | Value | Status | Source |
|---|---|---|---|
| Format | h264 1080×1920 30/1 yuv420p bt709/bt709/bt709; AAC 48 kHz mono; 71.3 s; 2139 frames (expected 2139) | WARN — duration 71.3 s in 60–75 s warn band (human pace check); no format fail | `06-output/qa/qa-final.json` |
| Loudness | −16.2 LUFS (target −16 ±1; finalize target ±0.5) | PASS | `qa-final.json`, `qa/loudness.txt` |
| True peak | −1.9 dBTP (max −1.5) | PASS | `qa-final.json`, `qa/loudness.txt` |
| Word sync (`--sync`) | 153 words, median 0.0 s, p95 0.06 s, max 0.15 s | PASS | `qa-final.json` |
| Frame scan (`qa_frames.py`) | 2139 frames, 0 suspects / 0 critical / 0 advisory | info (not a gate) | `06-output/qa/scan.json`, `logs/qa-frames-stage4-after-repair.log` |
| Seam (`check_loop.py --strict`) | frame 1 vs guard 2139 max 0, mean 0.0, p99.9 0.0; steps 1→2 0.0, N→1 0.103, N−1→N 0.0 | PASS 0 warning | `06-output/qa/seam.json`, `logs/check-loop-strict-stage4-after-repair.log` |
| Scene QA (`qa_three.py --strict`) | 17/17 stills, 0 critical, 0 advisory; median RGB [140.4, 140.1, 141.7] | PASS (v25b rerun; one v25 run had transient black guard f2139) | `logs/qa-three-v25b.log`, `qa/qa-three.json` |
| Parts contract (`check_parts.py`) | 169 mesh objects, 90 required | PASS | `logs/check-parts-v25.log`, `qa/parts.json` |
| Storyboard (`check_storyboard.py --strict`) | 13 ok / 0 warn / 0 fail | PASS | `logs/check-storyboard-v24.log` |
| Labels (`check_labels.py --strict`) | 8 labels, 27 ok / 0 warn / 0 fail; all offset +0.00; no overlap | PASS | `logs/check-labels-gate3-r2-20261217.log` |
| Overlay lint (`hyperframes lint`) | 0 errors, 8 advisory warnings (7× nested label-chip div, 1× 8 timed elements) | advisory (same pattern as earlier productions) | `logs/hyperframes-lint-gate3-20261217c.log` |
| Caption crops | band [60,1440,1020,1760]; 4 suspects: hook 1.04 s, random-1 31.91 s, random-2 3.46 s, silence 71.05 s | WARN — false positives: detector counts warm/dark scene pixels (nightstand, rug, floor, orange part) touching band edges; visual inspection of the crops shows caption text centered inside the band and no caption at 71.05 s (last caption faded by 70.74 s; `loop_out` 71.00–71.22 s). Thresholds not changed | `qa-final.json`, `qa/caption-crops.jpg`, `qa/caption-suspect-*.jpg` |
| Final colour vs plate (`--colour`) | mean diff 1.24 / max 1.75 (0–255) | PASS | `qa-final.json` |
| `-nomusic` loudness | — | not created (no music bed) | — |
| Narration (`check_narration.py --strict`) | 155 words, 364 syllables; 11 ok / 2 warn / 0 fail (estimate 60.7 s warn band; planning density 6.0/s) | PASS with warnings | `logs/check-narration-v21.log` |
| Brand guard (`check_brand.py`) | clean | PASS | stage 8 log |
| Caption crops were checked visually in `caption-crops.jpg`: the four warnings do not correspond to clipped/overdue captions, but the WARN stands and is not reported as PASS. | | | |

## What was checked (gates & pre-gate judges)

### Human gates

- **Gate 0** — approved 2026-12-14 (narration/storyboard/facts/labels/caption/spelling; `check_narration --strict` PASS w/ warnings, `check_storyboard --strict` 13 ok).
- **Gate 1** — approved 2026-12-14: take 4 at 1.05x (`narration-clean.wav` 70.858 s, 155 words, 15 sentences), `words.json` approved.
- **Gate 2** — approved 2026-12-17 in chat on v25 / r7 evidence (judge-gate2 r7 PUBLISH 88; `qa_three --strict` v25b PASS 0 critical / 0 advisory; manual corrections applied). Optional r7 polish notes at 17.5 s (S05 top empty/heatsink crop) and 48.2 s (faint pale-blue dot) were not applied.
- **Gate 3** — approved 2026-12-17 in chat ("Approved.") on r2 evidence (judge-gate3 PUBLISH 90); human reviewed preview stills and the two 3-second test clips and accepted default SFX cues.
- **Gate 4** — **pending human**: watch `film-final.mp4` twice (hook/tempo; loop/numbers/caption/cover), listen to SFX, check loudness/format numbers, verify caption/cover at small size. No auto-post.

### Pre-gate judge rounds (Gate 2)

Rubric: `prompts/AI_JUDGE.md`; a fresh read-only `judge-gate2` per round.
Scores are advisory; `narator` and `tempo` were marked "tidak dinilai" (no
audio/playback evidence) and excluded from the averages; `akurasi` was not
scored in r1–r5 and scored 8 in r6–r7.

| Round | File | Putusan | keyakinan_lanjut | Content avg | Technical avg | Triage |
|---|---|---|---:|---:|---:|---|
| 1 | `06-output/judge/gate2-r1.json` | FIX | 55 | 7.8 | 8.0 | Hook wall empty, thermistor probe, S08 glare, S14 bracket/LED, S12 probe framing; fixed in s1/s5/s6/s7/s8 |
| 2 | `06-output/judge/gate2-r2.json` | FIX | 72 | 7.6 | 7.67 | Hook reframed; S08 light strip hidden; S12 wire added; S14 LED tucked; S04 density reserved to human |
| 3 | `06-output/judge/gate2-r3.json` | PUBLISH | 78 | 8.0 | 8.0 | S04–S05 pan starts 15.65 s; S12 reframed; S14 ghost accessories hidden |
| 4 | `06-output/judge/gate2-r4.json` | PUBLISH | 82 | 8.0 | 8.0 | No new scene defect; remaining suggestions Gate 3/4 checks and human palette/S04 decisions |
| 5 | `06-output/judge/gate2-r5.json` | PUBLISH | 85 | 8.0 | 8.0 | S14 white hotspot fixed (ring emissive/opacity lowered, `comp_shell` matted in s7); no new actionable scene defect |
| 6 | `06-output/judge/gate2-r6.json` | PUBLISH | 86 | 8.0 | 8.0 | Explicit human request after v16 manual corrections; new actionable finding: disconnected-looking copper/insulation pipes below outdoor cabinet in S15 |
| 7 | `06-output/judge/gate2-r7.json` | PUBLISH | 88 | 8.0 | 8.0 | Explicit human request on v25 (r6 fixes + manual v22–v25 corrections: hidden outdoor pipes/wall sleeve in s2, removed `Unit_Outdoor_Seam`, removed `Indoor_LED`/display glow, flush `Unit_Outdoor_LED`). `kepadatan` 7 (S04 deviation); no blocking scene defect; optional polish notes at 17.5 s and 48.2 s |

Stopped after round 5 (default max rounds); rounds 6 and 7 were run only at
explicit human approval. Judge JSON files are gitignored; judge is advisory.

Between Gate 2 rounds the human requested manual scene corrections, all
re-authored with Blender 5.3.1 (`author-v24.log`, `author-v25.log`, GLB 169
mesh objects, 90 required): hidden `Indoor_Pipe_Cover`; hidden external
`Thermistor_*` with S12 green signal rings from the indoor panel box;
`Wall_Cut_Edge` thickened to 0.10 m; manual outdoor wall plate/drip tray/
bracket gear removed, outdoor unit flush to exterior wall on its own model
bracket; BLDC compressor inside ghosted cabinet; hidden outdoor pipes/wall
sleeve in s2 (`OUTDOOR_HIDE_EXACT`); S05 framing tightened on inverter board
(board 35.4% frame height vs 12.7%); per-shot exposure multipliers (hook 0.49,
s2 1.00, s3 1.75, s4 1.20, s5 1.85, s6 0.55→0.95, s7/s8 1.12→0.49) give 0
colour advisories without loosening thresholds; removed `Unit_Outdoor_Seam`
(the "hanging copper pipe" in f0277/f1968), removed `Indoor_LED` and display
glow (dark panel only), moved `Unit_Outdoor_LED` flush to front face.

### Pre-gate judge rounds (Gate 3)

Fresh read-only `judge-gate3` per round. `narator` was marked "tidak dinilai"
(no audio) and excluded from the averages; `tempo` was scored from `words.json`
timing.

| Round | File | Putusan | keyakinan_lanjut | Content avg | Technical avg | Triage |
|---|---|---|---:|---:|---:|---|
| 1 | `06-output/judge/gate3-r1.json` | PUBLISH | 86 | 8.6 | 8.4 | No blocking defect on production overlay (`check_labels --strict` 27 ok, lint 0 errors / 8 advisory warnings). Optional: `AC BIASA` headline `top=200` px only 8 px below 192 px top safe line; remaining notes are accepted exceptions/human checks |
| 2 | `06-output/judge/gate3-r2.json` | PUBLISH | **90** | 8.6 | 8.6 | Run at explicit human request ("loop subagent gate3 sampai minimal confidence 90"). Fixes since r1: `AC BIASA` `top` 200→236 px; `MODUL INVERTER` chip `size` 32 px (auto 26 px below 28 px reading floor); texts/anchors/timings unchanged; stage 6 rebuilt, `check_labels --strict` 27 ok, lint 0 errors / 8 advisory warnings, 21 preview stills incl. 8 pre-anchor frames. Judge verified fixes; visual 9; no blocking defect; target ≥90 reached, loop stopped after r2 |

Stage 6 overlay work: the template `build.py` example ("EXAMPLE METAL",
GOLD/BRONZE/SILVER/STEEL chips, card-example) was replaced with the production
overlay before Gate 3: progress bar at top only; 8 labels from
`01-research/labels.json` (data-driven anchor timing: `AC BIASA` headline +
7 chips MODUL INVERTER, PENYEARAH, KAPASITOR, IPM, FREKUENSI, MOTOR BLDC,
TERMISTOR); karaoke caption from `words.json`; no cards, no on-screen numbers,
no logo/CTA, no example UI. Preview stills (21) in
`06-output/qa/gate3-preview/` incl. 8 pre-anchor frames (11.83, 17.35, 23.93,
26.05, 29.11, 37.55, 44.51, 48.13 s — label absent) and post-anchor frames
(labels present); 3-second test clips `06-output/qa/gate3-test-start.mp4`
(0–3 s) and `06-output/qa/gate3-test-termistor.mp4` (47.9–50.9 s), 1080×1920,
30 fps, 90 frames each. Human watched them at Gate 3; AI cannot watch video.

### Stage 4–8 checks

- Stage 4 full WebGL plate: 573.51 s, 2139 frames (2138 video + guard), 1080×1920, 30 fps, manifest `partial=false` (`06-output/logs/stage4-plate-20261217.log`). `qa_frames.py` first scan found 1 critical frame `f_0104.png` near-black (mean 0.0, dark_ratio 1.00 — same transient black-frame flake seen on v25 guard f2139); `f_0104` was re-rendered with `02_render_plate.sh --range 104-104` (old frame archived to `03-plate.old/20261217T062516Z/`; new mean 139.671; manifest same scene, `partial=false`). Re-scan: 0 suspects / 0 critical / 0 advisory (`logs/qa-frames-stage4-after-repair.log`).
- Formal `check_loop.py --strict`: frame 1 vs guard 2139 max 0, mean 0.0, p99.9 0.0; steps 1→2 0.0, N→1 0.103, N−1→N 0.0; PASS 0 warning (`logs/check-loop-strict-stage4-after-repair.log`, `06-output/qa/seam.json`). Stage-3 stills v25 (270×480) had mean 0.1008/255 max 8 (0 px >8, 18 px >4).
- Stage 5 encode: `05-overlay/assets/plate.mp4` 2138 frames, 1080×1920, 30 fps, 48.89 s (`logs/stage5-encode-20261217.log`).
- Stage 6 build: `logs/stage6-overlay-build-20261217c.log`; labels PASS; brand clean.
- Stage 7 HyperFrames render: `logs/stage7-render-20261217.log`; 101.4 s; `film-silent.mp4` 33.9 MB, 1080×1920, 30 fps (deleted after finalize).
- Stage 8 finalize: `logs/stage8-finalize-20261217.log`; 38.72 s; v1 outputs, cover, caption + model credit, hardlink master, phone copy, history row.
- `qa_final.py --sync --colour`: `logs/qa-final-20261217.log`; verdict WARN (0 fail, 5 warn: duration warn band + 4 caption-crops suspects explained above); sync PASS, colour PASS, loudness PASS, contact sheet 16 frames OK.

## Machine time vs human time

Number source: `06-output/timing.json` (`total_machine_seconds` 803.91,
`total_human_seconds` 0, `checkpoints` [] because stages were run non-interactively
with `--yes`; human approvals happened in chat and were not timed).

| Stage | Machine (s) | Human (s) | Notes |
|---|---:|---:|---|
| 1. Research & narration | not run by `run.py` | not recorded | manual/LLM + topic approval; Gate 0/Gate 1 decisions in chat |
| 2. Audio + alignment | 40.48 | not recorded | Gate 1 (take 4, 1.05x) |
| 3. 3D model | not in `timing.json` | not recorded | Blender 5.3.1 authoring run directly (`author-v24.log`, `author-v25.log`); Gate 2 |
| 4. Render plate | 573.51 | not recorded | 2139 frames; +1 frame repair (`--range 104-104`, ~2 s) not in timing.json |
| 5. Encode plate | 48.89 | not recorded | 2138 frames |
| 6. Overlay build | 0.91 | not recorded | last rebuild with `labels.json` fixes; Gate 3 |
| 7. Final render | 101.40 | not recorded | HyperFrames 0.10.46 |
| 8. Finalization | 38.72 | not recorded | Gate 4 pending |
| **Total** | 803.91 | 0 (not recorded) | `timing.json`; stage 3 and human wait not measured |

## Deviations from the plan

| Plan | What happened | Why | Approved |
|---|---|---|---|
| Natural pace in the 60–75 s band | Take 4: 74.39 s natural, 70.858 s at atempo 1.05x | Human asked to try 1.05x; pitch-preserving ffmpeg; `words.json` re-aligned | 2026-12-14 / requested in chat |
| Final duration 58–60 s normal band | Audio 70.858 s; config `DUR` 71.258 s; film-final 71.300 s (**warn band 60–75 s**); warning recorded, not hidden | Requested 1.05x take 4; 155 words; natural take was 74.394 s | 2026-12-14 / requested in chat; reconfirmed Gate 2 |
| `qa_three.py --strict` green | Gate 2 stills v25: PASS 17/17, 0 critical, dark ratio ≤0.001, **0 colour advisories** (median RGB [140.4, 140.1, 141.7]; thresholds not loosened); per-shot exposure multipliers keep the two-act warm/cool palette inside the deviation rule | r6 suggestion: service shots neutralized/brightened, hook darkened | approved at Gate 2, 2026-12-17 |
| `check_loop.py --strict` at Gate 2 | Formal seam check ran after stage 4: PASS 0 warning, frame 1 vs guard 2139 max 0 mean 0.0, steps N→1 0.103; `qa_frames.py` 0 critical after repairing transient black f_0104 via range render | Guard N+1 rendered at t=0 by construction; transient Chrome black-frame flake | measured 2026-12-17 after stage 4 |
| Narration one technical term per sentence | S04 keeps three listed terms in one sentence ("relai, saklar listrik, dan kapasitor."); judge rounds scored `kepadatan` 7 | Narration + take 4 approved at Gate 1; changing it needs new TTS take and Gate 0/1/2 rerun | kept per Gate 1 (recorded deviation) |
| Storyboard: pipe trunking, external thermistor probe, thin wall edge, high-mounted outdoor unit; r6 palette/S05/S15 findings | Manual correction at Gate 2: `Indoor_Pipe_Cover` hidden in room shots; external `Thermistor_*` hidden and S12 shows green signal rings from indoor panel box; `Wall_Cut_Edge` thickened 0.10 m; manual wall plate/drip tray/bracket gear removed, outdoor unit flush to exterior wall on its own model bracket; BLDC compressor/power ring inside ghosted cabinet; `Unit_Outdoor_Seam` removed, `Indoor_LED` removed / `Indoor_Display` glow dropped, `Unit_Outdoor_LED` flush to front face; `Outdoor_Pipe_A/B/Insulation` + `Wall_Pipe_Hole` hidden in s2; `Outdoor_Pipe_A/B/Insulation` hidden in s8; S05/S3 tightened on inverter board; per-shot exposure multipliers | Human feedback on f0001/f1447/f1788/f1968/f0277 and r6 suggestions | approved at Gate 2, 2026-12-17 |
| Gate 2 optional polish notes (17.5 s S05 framing top empty/heatsink right edge; 48.2 s faint pale-blue dot right of green signal rings) | Not applied; kept as-is | r7 noted optional; human approved Gate 2 as-is | accepted at Gate 2, 2026-12-17 |
| Label plan geometry from Gate 0 (`AC BIASA` top 200 px; chip auto size for MODUL INVERTER 26 px) | Gate 3 judge loop: `AC BIASA` headline `top` raised to 236 px (safer margin below the 192 px top line); `MODUL INVERTER` chip `size` set to 32 px (above 28 px reading floor). Label texts, anchors, offsets, durations, areas and colours unchanged; `check_labels --strict` 27 ok / 0 warn / 0 fail | judge-gate3 r1 finding; human asked to loop judge until keyakinan_lanjut ≥90 | applied before Gate 3 r2 and approved at Gate 3, 2026-12-17 |
| Gate 3 SFX | Default SFX cues (`music.json`): 8 label ticks + 1 punchline thump; no music bed, no `-nomusic` file | Production default `SFX_DEFAULT=1`; human accepted cues at Gate 3 | approved at Gate 3, 2026-12-17 |
| Pre-gate judge max 5 rounds | Gate 2 ran 7 rounds (r6, r7 at explicit human approval); Gate 3 ran 2 rounds (r2 at explicit human request to loop until ≥90) | Human explicitly requested rounds 6, 7 and the Gate 3 confidence loop | 2026-12-17 (chat) |
| `qa_final.py` WARN caption_crops | 4 caption-crops suspects are false positives from warm/dark scene pixels in the bedroom band (visual inspection shows captions centered inside band; no caption at 71.05 s); format WARN is the accepted 71.3 s warn-band duration | Detector uses warm/dark masks over the whole band; thresholds/tool not changed | reported as WARN, human Gate 4 reviews |

Deviations that change facts/numbers, a duration in the 75–90 s long band
without approval, or >90 s, the caption style, or the render architecture must
be stopped and raised with the human.

## What AI cannot check

- [ ] Pace, spelling, pronunciation, pauses, and SFX balance — heard by the human at Gates 1/3/4. (`narator` and audio/SFX were marked "tidak dinilai" by the judges.)
- [ ] Playback: hook feel, tempo feel, label motion, ring/rotor motion, seam continuity as a moving image, and the 71.26→0 s loop — watched by the human (Gate 3 test clips; Gate 4 film twice).
- [ ] On-screen numbers — no numbers appear on screen; claims checked against `facts.md` by AI; human confirms at Gate 4.
- [ ] Cover and posting caption at small size — human checks at Gate 4.
- [ ] Loudness/true peak were measured by tools (−16.2 LUFS / −1.9 dBTP); human confirms by ear at Gate 4.

AI can only check files, numbers, stills/contact sheets, and logs. A contact
sheet is not playback; an AI judge is not the truth. No auto-post.

## Lessons

1. Chrome/WebGL occasionally emits a single black frame (seen twice: f2139 in `qa_three` v25, f0104 in the stage-4 plate render): always run `qa_frames.py` after every plate render, keep `qa_three --strict` rerun ready, and repair single frames with `02_render_plate.sh --range A-B` (archives the old frame, manifest stays `partial=false`) before encode.
2. `05-overlay/build.py` copied from the template is an example ("EXAMPLE METAL", GOLD/BRONZE/SILVER/STEEL chips, card-example). Replace it with the production overlay (progress bar + `labels.json` + karaoke caption) before treating stage 6 output as Gate 3 evidence; run `hyperframes lint` and snapshot frames.
3. Pre-gate judge subagents can hit their step limit before writing the JSON; when that happens, send a follow-up to the same session to write the already-computed JSON rather than starting a new judge, and keep the evidence packet compact (paths + key numbers) so the judge spends steps reading fewer files.
4. Safe-area/readability polish matters for confidence: a headline at `top=200` leaves only an 8 px margin under the 192 px top safe line, and an auto-sized long chip ("MODUL INVERTER", 14 chars) shrank to 26 px, below the 28 px reading floor. Check label geometry visually and raise `top`/`size` in `labels.json`, then rebuild and re-snapshot.
5. `qa_final.py` caption-crop detection counts warm/dark scene pixels across the whole band as "caption"; in a warm bedroom scene (nightstand, rug, floor) it produced 4 false-positive WARN suspects. Do not loosen the detector; inspect `caption-crops.jpg` / `caption-suspect-*.jpg` manually and record the false positive honestly.
6. TTS/narration: do not add `spelling.json` overrides for terms already pronounced correctly; the S04 pause is fixed with a comma after "biasa", not an `AC → a-ce` override. Narration is frozen at Gate 1; fixes to S04 wording require a new TTS take and Gate 0/1/2 rerun.
7. Pre-gate judge rounds are advisory: Gate 2 needed explicit human approval for rounds 6–7, and Gate 3 needed r2 at explicit request (confidence 86 → final 90). Stop when the target is reached; keep judge JSON files out of git.

Every finished film: update `docs/RUNBOOK.md` if a new pitfall is proven.
