# Production Report — "Udah pakai MCB, kenapa masih kesetrum?"

Status: **finished — pending Gate 4 human review (v3)**
Version: v3
Format: vertical 1080×1920, 30 fps, **64.900 s**, AAC 48 kHz mono,
**−16.1 LUFS**, Bahasa Indonesia.

Every number below comes from a named file/log. The Gate 4 tool verdict is
**WARN**, not PASS; the reason is the approved duration exception, listed under
*Measured QA* and *Deviations*.

## Deliverables

| File | Content |
|---|---|
| `06-output/film-final.mp4` | final video 1080×1920, with narration + SFX |
| `06-output/udah-pakai-mcb-kenapa-masih-kesetrum-v3.mp4` | hardlink master, no re-encode |
| `06-output/udah-pakai-mcb-kenapa-masih-kesetrum-v3-phone.mp4` | 720×1280 for uploading from a phone |
| `06-output/udah-pakai-mcb-kenapa-masih-kesetrum-v3-nomusic.mp4` | not created — the film has no music bed |
| `06-output/udah-pakai-mcb-kenapa-masih-kesetrum-v2.mp4` | previous approved master, preserved |
| `06-output/cover.jpg` | vertical cover 1080×1920 |
| `06-output/caption.txt` | caption + hashtags + 16 model credits |
| `01-research/facts.md` | facts + RESMI/MEDIA/DIMODELKAN labels |
| `01-research/narration.txt` | narration, 157 words, 16 sentences |
| `04-audio/words.json` | per-word timestamps, 157 words |

## Result and format

| Item | Value | Source |
|---|---|---|
| Final duration | **64.900 s** (contract `words.dur` = 64.901 s) | `ffprobe` / `qa-final.json` |
| Frames | **1947** video frames + 1 guard rendered, not encoded | `qa-final.json`, `03-plate/manifest.json` |
| Video | h264 1080×1920 30/1 yuv420p bt709/bt709/bt709 | `qa-final.json` |
| Audio | aac 48000 Hz 1 ch | `qa-final.json` |
| File size | 22,821,832 bytes | `ffprobe` / `ls -l` |
| Loudness | **−16.1 LUFS**; TP **−1.5 dBTP** | `qa-final.json`, `ebur128` |
| QA status | **WARN** (duration only) | `06-output/qa/qa-final.json` |

## Narration (157 words, 315 syllables, 64.900 s)

Pace: **2.419 words/s** (**145.1 WPM**) and **4.853 syllables/s**
(157 ÷ 64.900; 315 ÷ 64.900). The `check_narration.py` estimate was 61.4 s;
the real TTS render is 64.900 s, so the estimate is not used as a result.

Source: `01-research/narration.txt`, `04-audio/words.json`, `ffprobe`,
`check_narration.py --json`.

> S01|Listrik rumah jepret kalo kita nyalain banyak elektronik sekaligus.
> S02|Tapi kenapa gak jepret pas kita kesetrum lagi ganti bohlam lampu?
> S03|Sebenarnya yang bikin jepret itu MCB, Miniature Circuit Breaker.
> S04|MCB cuma mengukur besar arus, lalu memutus kalau kelewat besar.
> S05|Pas korsleting, arusnya melonjak jauh di atas batas MCB, jadi langsung jepret.
> S06|Beda dengan kesetrum, arus ke tubuh jauh di bawah batas MCB.
> S07|Bagi MCB, arus cuma puluhan miliampere itu masih normal.
> S08|Makanya MCB diam aja gak jepret, padahal otot kita udah kaku.
> S09|Kita butuh alat lain buat atasi kesetrum: GFCI, ELCB, atau RCBO.
> S10|Alat ini mendeteksi arus bocor, penyebab sensasi kesetrum.
> S11|Caranya membandingkan arus masuk dengan arus balik.
> S12|Kalau ada selisih, berarti ada arus bocor ke tanah.
> S13|Begitu selisihnya nyentuh 30 miliampere, ELCB atau RCBO langsung jepret.
> S14|MCB cuma melindungi kabel, GFCI, ELCB, dan RCBO melindungi nyawa.
> S15|RCBO paling praktis, gabungan MCB dan pelindung arus bocor.
> S16|Jadi, pasang MCB aja belum cukup biar aman dari kesetrum, padahal...

## Structure & timing

| Second | Shot | Chapter | Main visual |
|---|---|---|---|
| 0.00–6.94 | s1 | Hook + question | Living room with real sofa/TV/AC/rice cooker; camera pans one way to the bedroom; the hand on the pendant flashes yellow; panel stays closed |
| 6.94–20.08 | s2 | Cause | Panel door opens 96°, three C16 MCBs, busbar, panel ammeter; short-circuit spike and trip |
| 20.08–30.68 | s3 | Body current | Higher hanging lamp, hand on the metal shade; hand-only yellow pulse + SFX, no drawn path; MCB stays still while the body current is far below its limit |
| 30.68–42.46 | s4 | Leakage tools | GFCI, ELCB, RCBO on the DIN rail; arus bocor explanation |
| 42.46–50.30 | s5 | RCBO mechanism | Toroid cutaway, phase/neutral conductors, solenoid, trip flag; 30 mA difference |
| 50.30–55.46 | s6 | Verdict | MCB protects the cable; GFCI/ELCB/RCBO protect life; RCBO is the practical combined device |
| 55.46–64.90 | s7 | Hanging loop | Static RCBO close-up; hard cut to the panel, real door closes, camera pans to the living room and settles on the hook pose; last sentence hangs |

Source: `02-three/timeline.json` (7 shots, total 64.901 s) and
`01-research/storyboard.md`. The timeline is built from `words.json`; no shot
second is hardcoded.

## Facts & sources (summary)

| Claim in the film | Number | Label | Source |
|---|---|---|---|
| Example device: MCB 2P C16, curve C | 16 A | RESMI | Innerscene generic MCB 2P C16 model page; IEC 60898-1 |
| Leakage threshold for ELCB/RCBO shown in the film | 30 mA | RESMI | Schneider Electric, "Earth Fault Protection" (IEC 61009-1) |
| Maximum trip time at 30 mA | 0.3 s (300 ms) | RESMI | Schneider Electric, "Earth Fault Protection" (IEC 61009-1) |

Every on-screen number is in `01-research/facts.md`. The 16 A rating is the
generic model's printed rating, not a certification claim; `facts.md` marks it
as such. No other number is asserted on screen.

## 3D assets

| Model | Author | License | Source | Changes |
|---|---|---|---|---|
| DIN-rail MCB 2P C16 | Innerscene | CC0-1.0 | https://www.innerscene.com/tools/library/3d-parts/din-rail-miniature-circuit-breaker-mcb-2p-c16-6c5e06a6 | Scaled for macro shots; toggle split as a pivoted part; materials kept |
| DIN-rail RCBO C16 30 mA | Innerscene | CC0-1.0 | https://www.innerscene.com/tools/library/3d-parts/din-rail-rcbo-c16-30-ma-a0b87b20 | Scaled; pivoted toggle; front cover opened as a window for the mechanism shot; S15 close-up keeps the body closed, no coil below it |
| Human Hand Model | Mint | CC0-1.0 | https://mint.gg/free-3d-models/human-hand-model | Cut at the wrist, scaled to 21 cm, sleeved with a cuff over the joint |
| Side Table 01 | James Ray Cock | CC0-1.0 | https://polyhaven.com/a/side_table_01 | Reused at real scale as the bedroom side table and the TV-side table in the living room |
| Modern Ceiling Lamp 01 | James Ray Cock | CC0-1.0 | https://polyhaven.com/a/modern_ceiling_lamp_01 | Raised 35 cm; black cable/canopy removed; metal shade kept; thin white stem added; globe lit |
| Single bed with bedding | Innerscene | CC0-1.0 | https://www.innerscene.com/tools/library/3d-parts/single-bed-with-bedding-original-interior-furnishing-6cc48cf8 | Placed at real scale 1.08 × 2.06 m; original materials/bedding kept |
| 6-way TPN distribution board | Innerscene | CC0-1.0 | https://www.innerscene.com/tools/library/3d-parts/6-way-tpn-distribution-board-with-incomer-isolator-and-mcbs--69a0a62e | Shifted 9 cm toward the bed; real door used as a 96° cover; glands removed; three C16 MCBs, busbar, internal wiring and a 0–25 A panel meter added; meter recessed 28 mm; TAMU/KAMAR/MANDI labels added |
| Analogue panel ammeter 0–50 A | Innerscene | CC0-1.0 | https://www.innerscene.com/tools/library/3d-parts/analogue-panel-ammeter-0-50-a-3a9e2ef9 | Panel and product meter; needle split and animated; white alpha-0.20 glass removed; black needle; source 0–50 A dial repainted to 0–25 A (step 5, red mark at 20 A); recessed 28 mm |
| DIN-rail RCD 2P 40 A 30 mA | Innerscene | CC0-1.0 | https://www.innerscene.com/tools/library/3d-parts/din-rail-rcd-2p-40-a-30-ma-137d1c96 | ELCB/RCD 2P in the product row; pivoted toggle |
| Modern Gray Sofa | Mint | CC0-1.0 | https://mint.gg/free-3d-models/modern-gray-sofa | Scaled to 1.72 m wide, faces the TV; fabric albedo darkened for the room key |
| Wooden Coffee Table | Mint | CC0-1.0 | https://mint.gg/free-3d-models/wooden-coffee-table | Scaled to 0.86 × 0.52 m; wood grain/shelf kept; albedo darkened |
| Open Laptop Computer | Mint | CC0-1.0 | https://mint.gg/free-3d-models/open-laptop-computer | Scaled to 0.34 m wide, centred on the coffee table; blue emissive lid panel 0.320 × 0.2162 m with equal top/bottom/side bezels; green power LED |
| Flat Screen TV | Mint | CC0-1.0 | https://mint.gg/free-3d-models/flat-screen-tv | Scaled to 0.98 m; body depth slimmed to 0.30 (~6 cm); blue emissive screen 0.95 × 0.80 of the body at the real screen surface; TV stand faces the room |
| TV Stand Cabinet | Mint | CC0-1.0 | https://mint.gg/free-3d-models/tv-stand-cabinet | Scaled to 1.10 m wide; wood albedo darkened |
| Wall Air Conditioner | Mint | CC0-1.0 | https://mint.gg/free-3d-models/wall-air-conditioner | Scaled to 0.88 m, mounted above the TV; green LED added |
| Rice Cooker | Mint | CC0-1.0 | https://mint.gg/free-3d-models/rice-cooker | Scaled to 0.28 m on the side table beside the TV; red LED added |

Source: `01-research/models.json`; credit generated in
`06-output/model-credits.txt` and appended to `06-output/caption.txt` (16
credits). GFCI is modeled from a real MCB body plus a test button — there is no
separate GFCI model; this is stated in `models.json` and was approved at Gate 2.

## Audio assets

| File | Source | License | Used in |
|---|---|---|---|
| `tick-label.wav` | Mixkit — *Interface device click* | Mixkit SFX Free License | 7 label ticks: 8.22, 15.52, 32.94, 34.06, 35.16, 37.26, 46.50 s |
| `thump-punch.wav` | Mixkit — *Wood hard hit* | Mixkit SFX Free License | 1 punchline thump at 59.98 s |
| `zap-shock.wav` | generated in-repo (synthetic electric zap) | CC0 1.0 (generated) | 2 hand-shock cues at 5.04 s and 20.48 s (`S02 kesetrum`, `S06 kesetrum`) |

No music. Cues come from `05-overlay/music.json`. v3 levels: ticks **−8 dB**,
thump **−8 dB**, zaps **−6 dB**; the source files peak at −6 dBFS, so the
pre-master peaks are about −14 dBFS for ticks/thump and −12 dBFS for zaps.
The v2→v3 audio difference is localised at the cue windows (largest at
20.50 s), confirming the raised gains reached the final mix. Audibility is a
human check. The audio assets are not committed (local kit only); provenance:
`template/05-overlay/assets/sfx/README.md` and `manifest.json`.

## Measured QA

| Check | Value | Status | Source |
|---|---|---|---|
| Format | h264 1080×1920 30/1 yuv420p bt709; aac 48 kHz mono; 64.900 s; 1947 frames | **WARN** — duration outside 58–62 s, still under 65 s | `06-output/qa/qa-final.json` |
| Loudness | −16.1 LUFS (target −16 ±1) | PASS | `qa-final.json`, `ebur128` |
| True peak | −1.5 dBTP (max −1.5) | PASS (at the limit) | `qa-final.json`, `ebur128` |
| Word sync (`--sync`) | median 0.0 s, p95 0.06 s, max 0.26 s; 154 compared / 157 words_json / 158 ASR | PASS | `qa-final.json` |
| Frame scan | 1948 frames, guard present, 0 suspects, 0 critical, 0 advisory | PASS | `06-output/qa/scan.json` |
| Scene QA (Gate 2) | 115 mesh objects; 18/18 stills; 0 critical; 5 advisories (1 flat colour + 4 colour outliers, deliberate) | PASS with advisories; `--strict` exits 1 on the advisories | `06-output/qa/qa-three.json` |
| Caption crops | 16 frames; 0 suspects | PASS | `qa-final.json`, `qa/caption-crops.jpg` |
| Final colour vs plate (`--colour`) | mean diff 0.93 / max 1.11 (0–255) | PASS | `qa-final.json` |
| `-nomusic` loudness | not created — no music bed | not applicable | `06-output/` |

`qa_final.py` verdict is **WARN**, not PASS, because the duration is outside
58–62 s (still under the approved 65 s ceiling). Caption crops are clean in v3
(0 suspects); the two suspects in v1 were tool false positives on the dark bed.
No threshold was changed.

The caption has 37 blocks, maximum **6 words / 33 characters**, 0 over-limit,
0 sentence crossings; `check_labels.py --strict` = **25 ok / 0 warn / 0 fail**.
`hyperframes lint` = **0 errors / 8 warnings** (7 nested-chip + 1 dense track) —
not claimed as clean. `check_brand.py` = clean.

## Machine time vs human time

Number source: `06-output/timing.json` for stages 5–8, and
`03-plate/manifest.json` for the v3 plate render. Human time is 0 recorded
because stages 7–8 were run with `--yes`; the human gates were reviewed outside
`run.py`. Stage 4 was run directly with `02_render_plate.sh`, so it is not in
`timing.json`.

| Stage | Machine (s) | Human (s) | Notes |
|---|---:|---:|---|
| 1. Research & narration | not run by `run.py` | — | manual/LLM + topic approval |
| 2. Audio + alignment | 22.23 | — | realignment only (`--skip-tts`); Gate 1; unchanged in v3 |
| 3. 3D model | not measured | — | Blender authoring was run directly; `check_parts.py` 702 pass / 0 fail |
| 4. Render plate | 966.0 | — | WebGL, 1948 frames (v3; 1.7 GB) |
| 5. Encode plate | 41.79 | — | 1947 packets, 64.900 s |
| 6. Overlay build | 0.74 | — | Gate 3; 37 caption blocks |
| 7. Final render | 72.33 | — | HyperFrames, 1947 frames |
| 8. Finalization | 20.80 | — | mux, cover, caption, v3 |
| **Total for v3 stages 4–8** | **1101.7** (18.4 min) | 0 recorded | 966.0 + 41.79 + 0.74 + 72.33 + 20.80 |

## Quality gate

### Human gate — Gate 4 (pending)

- [ ] Watched all the way through, twice
- [ ] Every on-screen number matches `facts.md`
- [ ] Loudness −16 LUFS ±1 and true peak ≤ −1.5 dBTP
- [ ] Caption has been edited (hook + explanation + question + hashtags)
- [ ] Cover has been checked at small size
- [ ] The human has heard the narration and watched playback, not only stills
- [ ] The yellow flash is on the hand only; no full-screen flash or strobe
- [ ] TV bezel is thin and the laptop blue screen has equal top/bottom/side bezels
- [ ] S08 meter reads 10 A; S15 RCBO has no copper coil below the body
- [ ] SFX ticks/zaps/thump are audible but do not cover the narration

Measurements are ready; the checkboxes are the human's. Gate 4 is **not**
approved by this report.

### Judge score (6+5 rubric)

Not run — there is no `06-output/judge/judge-v3.json`.

## Deviations from the plan

| Plan | What happened | Why | Approved |
|---|---|---|---|
| 58–62 s target | 64.900 s | Real TTS pace after `--rate +15%`; within the human-approved 65 s exception | Yes, human (Gate 0/1); Gate 4 reports WARN |
| TV body as supplied | Body depth scaled to **0.30** (~6 cm); screen **0.95 × 0.80** of the body at the real screen surface | The 20.8 cm Mint body read as a thick top/side bezel from the 3/4 hook; the screen plane was floating or hidden | Human review, v3 |
| Laptop lid display | Blue panel **0.320 × 0.2162 m**, equal 4–5 px top/bottom/side bezels; first pass 0.240 m overflowed the lid, second pass left the bottom 2 px thin | The lid front is 0.3358 × 0.2369 m; the bottom hinge makes an equal margin read thinner | Human review, v3 |
| S08 ammeter | Needle uses the shared `meterAngle(10)`, reads **10 A** like S04 | The old S08 state was not tied to the 10 A reading | Human review, v3 |
| S15 RCBO close-up | Body kept closed; copper coil/mechanism hidden below the body | The cutaway internals were visible in the static close-up | Human review, v3 |
| SFX levels | Ticks/thump **−8 dB**, zaps **−6 dB**; 2 zaps, 7 ticks, 1 thump in the mix | v2 SFX were missing or too quiet under the narration | Human review, v3 |
| Panel at the original wall position | Panel shifted **+9 cm** toward the bed (`x 0.100–0.470`), hinge `0.101`; 7 cm from the partition, 1 cm from the bed | The real door could not open 96° without hitting the partition | Yes, Gate 2 revision 4 |
| Ammeter as supplied | White alpha-0.20 glass removed; black needle; S04/S05 camera at height 0.17 | The glass made the dial unreadable at 12.5–15.8 s | Yes, Gate 2 revision 4 |
| GFCI from its own model | GFCI = real MCB body + test button | No separate CC0 GFCI model with suitable detail; the film explains the family, not a brand | Yes, Gate 2 |
| Music bed | No music; SFX only (7 ticks + 2 synthetic zaps + 1 thump) | Production default (`SFX_DEFAULT=1`); human asked for SFX | Human refactor brief |
| Hand shock effect | Only the hand mesh pulses yellow; no full-screen flash, no wall glow | Human safety note: a full-screen flash can affect viewers with photosensitivity | Human, 2026-12-07 |
| Living-room primitives | Replaced with real CC0 sofa, coffee table, laptop, TV, TV cabinet, AC, rice cooker | The brief asked for non-primitive objects and a visible heavy load | Human refactor brief |
| S15 RCBO camera | Static close-up at frame height 0.15 m | The wide hold left the top half empty; the brief asks for no camera move | Human refactor brief |
| Stage 4 background run | First attempt was killed by the shell's 120 s timeout at frame 194; restarted from frame 1 with a 30 min limit | The harness timeout applied to the background job; no partial manifest was written | Process note |

## What AI cannot check

- [ ] Pace, spelling, and pauses — heard by the human.
- [ ] Hook, tempo, composition, label timing, and loop — watched by the human.
- [ ] On-screen numbers — checked by the human against `facts.md`.
- [ ] Cover and posting caption — checked by the human at small size.
- [ ] SFX balance (7 ticks + 2 hand-zap cues + thump) — heard by the human.
- [ ] TV bezel and laptop screen at playback size — seen by the human.

AI checked files, numbers, stills/contact sheets, and logs. A contact sheet is
not playback.

## Lessons

1. **Approve the living-room still before the plate render.** The TV and laptop
   took five still revisions; each was one frame, not 1948. Keep this loop.
2. **Match the screen panel to the visible lid, not the lid bbox.** The laptop
   lid front is 0.3358 × 0.2369 m; a panel that uses the bbox or a guessed
   height overflows the bottom or hides the hinge. The equal-bezel pass needed
   a pixel comparison against the native lid.
3. **A background render needs an explicit long timeout.** The first v3 render
   was killed at frame 194 by a 120 s limit; restarting cost 194 frames. Use
   ≥30 min for a 1948-frame plate.
4. **SFX gain changes need an A/B audio check.** The final mix has no new
   narration; compare v2/v3 waveforms at the cue times to prove the raised
   gains reached the master, then let the human judge audibility.
5. **Stage 6 must prove the overlay is production content.** The copied
   template `build.py` once shipped an EXAMPLE headline and cards; keep the
   example-string check and the expected label count.
6. **Use the real TTS duration, not the estimate.** `check_narration.py`
   estimated 61.4 s; the render is 64.900 s (145 WPM, not 154). Budget the next
   narration from the actual audio.
7. **Record stage 3 timing.** Blender authoring was run directly, so
   `timing.json` has no stage 3 number; run it through `run.py` or log the
   duration next time.
8. **Never use a full-screen flash for a shock beat by default.** The v3 effect
   is a local yellow pulse on the hand mesh only, with a small local halo and
   SFX. Keep it that way.
