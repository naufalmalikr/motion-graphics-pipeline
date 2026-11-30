# Production Report — "Kenapa belakang AC jendela panas?"

Status: **finished**
Version: v2
Format: vertical 1080×1920, 30 fps, **60.40 s**, AAC 48 kHz mono,
**−16.2 LUFS**, Bahasa Indonesia.

Every number in this report must come from a named file/log. Do not write an
estimate as a result. If it has not been measured, write **not measured**.
If a stage was not run, write **not run**, not 0.

## Deliverables

| File | Content |
|---|---|
| `06-output/film-final.mp4` | final video, 1080×1920, with narration |
| `06-output/kenapa-belakang-ac-jendela-panas-v2.mp4` | hardlink master, no re-encode |
| `06-output/kenapa-belakang-ac-jendela-panas-v2-phone.mp4` | 720×1280 for uploading from a phone |
| `06-output/cover.jpg` | vertical cover 1080×1920 |
| `06-output/kenapa-belakang-ac-jendela-panas-v1*.mp4` | superseded v1, kept for comparison (not deleted) |
| `06-output/caption.txt` | caption + hashtags ready to post |
| `01-research/facts.md` | facts + source labels |
| `01-research/narration.txt` | narration, 151 words |
| `04-audio/words.json` | per-word timestamps |

## Result and format

| Item | Value | Source |
|---|---|---|
| Final duration | 60.40 s | `ffprobe` / `qa-final.json` |
| Frames | 1812 | `qa-final.json` |
| Video | h264 1080×1920 30/1 yuv420p bt709 | `qa-final.json` |
| Audio | aac 48000 Hz **1 ch** | `qa-final.json` |
| File size | 20.031.070 bytes (19 MiB) | `ls -l` |
| Loudness | **−16.2 LUFS**, TP **−1.9 dBTP** | `qa/loudness.txt` |
| QA status | **PASS** (format, loudness, caption_crops, sync, colour) | `qa/qa-final.json` |

## Narration (151 words)

Pace: **2,50 words/s** over the measured audio (`151 / 60.00`), 2.57 words/s
in the estimate. Source: `01-research/narration.txt`, `04-audio/words.json`,
`ffprobe` (60.000 s), `check_narration.py`.

> Pegang bagian belakang AC di jendela, dan tanganmu akan terasa panas.
> Padahal dinginnya keluar dari sisi yang sama sekali berbeda.
> Kok bisa alat yang mendinginkan kamar justru mengeluarkan panas?
> AC window dipasang menembus jendela, jadi sisinya ada di dua ruang berbeda.
> Sebab AC tidak pernah membuat dingin. Ia memindahkan panas dari dalam kamar
> ke luar jendela. Di dalamnya ada refrigeran yang mengalir dalam lingkaran
> tertutup. Evaporator, kisi di depan, menyerap panas udara kamar sampai
> refrigeran mendidih jadi gas. Gas itu disedot kompresor, lalu diperas sampai
> tekanannya naik. Suhunya ikut naik, jadi lebih panas daripada udara di luar.
> Di kondensor, kisi di belakang, refrigeran melepas kalornya dan mengembun
> jadi cairan. Katup ekspansi menurunkan tekanannya, sehingga cairan itu
> kembali dingin. Dingin yang kamu rasakan bukan tambahan. Ia hanya panas yang
> sudah pergi. Itu sebabnya kamar terasa dingin, sementara belakang AC selalu
> tetap panas. Bukan mesin pembuat dingin, tapi pompa panas di jendela rumahmu.

## Structure & timing

Timing from `04-audio/words.json` (sentence starts).

| Second | Chapter | Main visual |
|---|---|---|
| 0.00 | Hook | kisi kipas luar, garis panas naik |
| 4.44 | Hook | orbit ke sisi dalam, panah dingin |
| 7.88 | Hook | unit terbelah dua sisi |
| 11.22 | Sebab | kedua sisi + label DALAM/LUAR |
| 15.44 | Sebab | ventilasi dalam, jeda |
| 17.70 | Sebab | panah panas keluar, dingin masuk |
| 20.48 | Mekanisme | cutaway terbuka, pipa refrigeran |
| 24.50 | Mekanisme | evaporator menyala |
| 30.32 | Mekanisme | kompresor |
| 34.36 | Mekanisme | pipa keluar kompresor |
| 37.74 | Mekanisme | kondensor |
| 43.22 | Mekanisme | katup ekspansi |
| 47.42 | Akibat | dari dalam kamar |
| 51.06 | Akibat | kembali ke kisi luar |
| 56.12 | Loop | kamera kembali ke frame pertama |

## Facts & sources (summary)

| Claim in the film | Number | Label | Source |
|---|---|---|---|
| AC memindahkan panas, bukan membuat dingin | — | RESMI | U.S. DOE Energy Saver |
| Empat komponen siklus | 4 | RESMI | Danfoss, "Refrigeration – an introduction to the basics" |
| Panas buang = panas serap + kerja kompresor | — | RESMI | Danfoss §3.4 |
| Katup ekspansi menurunkan tekanan + suhu | — | RESMI | ASHRAE Handbook—Refrigeration ch. 5; Danfoss §3.5 |
| 1 PK = 9.000 BTU/h; daya 775–822 W; R32 | 9.000 / 775 / 822 | RESMI | Ariston Kios; REIWA CW-0901RA |
| 2.640 W + 822 W ≈ 3.460 W | 3.460 W | DIMODELKAN | hitungan sendiri; tidak tampil di layar |

No number is spoken in the narration and no number appears in an overlay
label, so no DIMODELKAN figure reaches the screen.

## 3D assets

| Model | Author | License | Source | Changes |
|---|---|---|---|---|
| Air Conditioner | J-Toastie | CC BY 3.0 | https://poly.pizza/m/zvwMPbf7tN | Diputar, diskalakan, ditempatkan menembus dinding; panel ventilasi dalam, kompresor, koil, dan pipa ditambahkan sebagai primitif |

Source: `01-research/models.json` (SHA-256 verified) and
`06-output/model-credits.txt`. The credit block must be in the final caption.

## Audio assets

| File | Source | License | Used in |
|---|---|---|---|
| `assets/sfx/tick-label.wav` | Mixkit — Interface device click | Mixkit SFX Free License | default label tick |
| `assets/sfx/thump-punch.wav` | Mixkit — Wood hard hit | Mixkit SFX Free License | punchline |

Assets are not committed; provenance in
`template/05-overlay/assets/sfx/README.md` + `manifest.json`.

## Measured QA

| Check | Value | Status | Source |
|---|---|---|---|
| Format | h264 1080×1920 30/1 yuv420p bt709, aac 48 kHz mono, 1812 frames | PASS | `qa-final.json` |
| Loudness | −16.2 LUFS (target −16 ±1) | PASS | `qa/loudness.txt` |
| True peak | −1.9 dBTP (max −1.5) | PASS | `qa/loudness.txt` |
| Word sync (`--sync`) | median 0.00 s, p95 0.02 s, max 0.44 s | PASS | `qa-final.json` |
| Frame scan | 1813 frames, 0 near-black, 0 neighbour outliers | PASS | `qa/scan.json` |
| Seam | frame 1 vs guard: max 0, mean 0.0, p99.9 0.0 | PASS | `qa/seam.json` |
| Scene QA | 109 objects, 5 cameras, 0 jumps, 0 flashes, seam 109/109 | PASS | `06-output/qa/qa-scene.json` |
| Labels | 7 labels, all anchors exact, no overlap | PASS | `check_labels.py --strict` |
| Caption crops | 5/5 caption probes found a caption, 1 negative control correctly empty, 0 suspect | PASS | `qa-final.json` |
| Final colour vs plate (`--colour`) | mean 13.59 / max 69.1 (0–255) | PASS | `qa-final.json` |

## Machine time vs human time

Source: `06-output/timing.json`. Filled after stage 8.

| Stage | Machine (s) | Human (s) | Notes |
|---|---:|---:|---|
| 1. Research & narration | not run by `run.py` | — | manual/LLM + human approval |
| 2. Audio + alignment | 39.72 | — | Gate 1 |
| 3. 3D model | not run by `run.py` (manual iteration) | — | Gate 2 |
| 4. Render plate | 1858.93 + 781.2 (two 328-frame partial re-renders) | — | background, 1813 frames + 2×328 frames; the two small top-ups (f461–470, f461–462) ran in the foreground and were not logged |
| 5. Encode plate | 45.54 | — | 1812 frames |
| 6. Overlay build | 0.61 | — | Gate 3 |
| 7. Final render | 68.9 + 58.0 + 73.4 | — | three passes: first (discarded, SID leak), after caption fix, v2 after orbit fix; HyperFrames 0.9.107, from the render logs |
| 8. Finalization | 18.53 (v1) + 18.5 (v2) | — | Gate 4; v2 mux keeps the mono contract, no re-mux needed |

## Quality gate

### Human gate

- [ ] Watched all the way through, twice
- [ ] Every on-screen number matches `facts.md`
- [ ] Loudness −16 LUFS ±1 and true peak ≤ −1.5 dBTP
- [ ] Caption has been edited (hook + explanation + question + hashtags)
- [ ] Cover has been checked at small size
- [ ] The human has heard the narration and watched playback, not only stills

## Deviations from the plan

| Plan | What happened | Why | Approved |
|---|---|---|---|
| Cutaway = lifted shell (storyboard S07) | Open primitive tray + lid that lifts and leaves frame | Boolean DIFFERENCE on the imported mesh inverted (its normals face inward), producing a 9 m cutter box in one attempt and an unchanged shell in another | Gate 2, 2026-11-30 |
| Parts at their real positions | Evaporator / compressor / condenser / valve in one row | In 9:16 the real layout overlaps; a row lets one camera pan the cycle | Gate 2, 2026-11-30 |
| Fan spins | Fan static | Separating the blade faces moved their pivot off-centre and the blades flew off; motion is carried by the heat/cold illustration | Gate 2, 2026-11-30 |
| Room beat with furniture silhouettes | No furniture, only the unit + a floor shadow line | Box props read as debris in the frame | Gate 2, 2026-11-30 |
| Side orbit S02–S04 at 108°→72° azimuth | Re-rendered at 138°→120° azimuth, scale 1.42→1.85 | An edge-on orthographic camera collapsed the unit into a 0.35 m sliver for 10.88 s (18 % of the film); the frames were technically valid, so only the still review caught it | post-Gate 2 fix, 2026-11-30 |

## What AI cannot check

- [ ] Pace, spelling, and pauses — heard by the human.
- [ ] Hook, tempo, composition, label timing, and loop — watched by the human.
- [ ] On-screen numbers — checked by the human against `facts.md`.
- [ ] Cover and posting caption — checked by the human at small size.

## Lessons

1. **Do not boolean an imported glTF shell.** Its normals are inverted; a
   DIFFERENCE cuts the outside instead of the inside. Build the cutaway from
   primitives, or recalculate normals first.
2. **A flat background needs a measured world strength.** A world colour of
   (0.925, 0.905, 0.855) at strength 0.9 rendered ~30 levels darker than the
   lit wall in this scene, which read as a horizon band. Measure a pixel and
   set the strength; do not eyeball it.
3. **`write_dump` rounded camera quaternions to 6 decimals**, so an identical
   pose read as 0.0014 rad and qa_scene reported a loop defect. Fixed in
   `scripts/scene_kit.py`; the threshold was not loosened.
4. **Rig objects must be pinned at both seam edges** (frames 1, 2, N, N+1),
   not just N+1; a single guard key leaves the last 13 s drifting.
5. Orthographic `ortho_scale` is the visible **height** in this portrait
   frame — use the `ortho_for(width)` helper, or every close-up is too tight.
6. **An orthographic orbit must never pass through the edge-on angle.**
   At 90° azimuth a window unit is 0.35 m thick, so the shot is (almost)
   empty even though `qa_scene` passes it — QA measures camera motion and the
   seam, not whether the subject fills the frame. Keep orbiting shots in the
   60–135° band and check the **first and last** frame of each shot. Two
   corrections were needed: 74° and then 96° both still narrowed the unit at
   the end of S04; 120° with scale 1.85 holds it.
7. **`narration.txt` line prefixes leaked into the caption.** `align_captions.
   narration_tokens()` split the raw file, so `S01|Pegang` became one caption
   word and every sentence showed its SID. Fixed in `narration_tokens()`
   (strip `S01|` / `#` before tokenising). The first HyperFrames render was
   discarded; check the first caption block before rendering.
8. **`qa_final`'s caption detector only knew the boxed style.** It looked for a
   dark neutral slab (rgba(18,18,20,.94)); the approved house style is gold
   glyphs with an obsidian outline and no box, so every caption read as
   "not detected". Three separate false alarms: the style mask, a column
   threshold tuned for a solid slab (a glyph stroke is only a few pixels per
   column), and probe times that landed in the 0.2–0.4 s gap between caption
   blocks. Fixed in `scripts/qa_final.py` — the detector now accepts gold,
   scales the column threshold to the text height, snaps probes to spoken
   words, and samples ±2 frames. The gate was made **correct**, not looser:
   a dark band with no caption is rejected (a dark film must not pass on its
   background alone) and the negative control still runs. Four unit tests in
   `tests/test_qa_final.py` pin both styles and both empty cases.
9. **`qa_scene._quat_angle()` did not normalise its quaternions.** Float32
   dump values gave dot ≈ 1 − 1e-7, `acos` amplified that to 4e-4 rad, and a
   pixel-identical seam failed QA. Fixed by normalising both quaternions; the
   threshold was not loosened. The selftest caught this, which is why the
   selftest must run after touching `scene_kit.py`.
