# Production Report — "Kenapa belakang AC jendela panas?"

Status: **finished — Gate 4 approved 2026-12-01 (MNR); one documented `caption_crops` WARN accepted**
Version: v7
Format: vertical 1080×1920, 30 fps, **60.40 s**, AAC 48 kHz mono,
**−16.2 LUFS**, Bahasa Indonesia.

v7 keeps the v6 look and cutaway — bright silver plate `#e9ebee`, bronze
`#a97142` unspoken / gold `#e8b923` spoken caption, cards with no kicker,
chips that write the whole word, one connected refrigerant circuit. The
narration changed: S01 uses **maka** instead of **dan**, and S15 now ends
**“yang jika kamu”**, so the next playback starts with S01 and completes it:
“...yang jika kamu pegang bagian belakang AC di jendela, maka tanganmu akan
terasa panas.” That adds 3 words (151 → 154) and moves every sentence
boundary; the plate was rebuilt in full with the new `words.json` timing.

The v4 cutaway had five visible defects: the four pipe legs ended in mid-air
instead of on a component, one blue arc had no destination at all, a 1.18 m
lid slab crossed the compressor for the first 1.6 s, the camera panned to the
next part while the narration was still on the previous one, and the S05
explanatory card lingered 0.35 s past the camera cut so its text sat on top of
the new diagram. v5/v6 replace them with one connected circuit (each leg starts
and ends inside a real header or body), smooth spline tubing, obsidian
arrowheads on straight sections, a per-part held camera, no lifting lid — the
cutaway now starts on a hard camera cut — and a card that clears the frame
before the cut. It also fixed a pre-existing bug in v4: frames 1412–1423
(47.0–47.4 s) rendered an empty silver stage because the cutaway set was
hidden at the last spoken word but the room camera did not cut in until
0.36 s later.

Every number in this report must come from a named file/log. Do not write an
estimate as a result. If it has not been measured, write **not measured**.
If a stage was not run, write **not run**, not 0.

## Deliverables

| File | Content |
|---|---|
| `06-output/film-final.mp4` | final video, 1080×1920, with narration |
| `06-output/kenapa-belakang-ac-jendela-panas-v7.mp4` | hardlink master, no re-encode |
| `06-output/kenapa-belakang-ac-jendela-panas-v7-phone.mp4` | 720×1280 for uploading from a phone |
| `06-output/cover.jpg` | vertical cover 1080×1920 |
| `06-output/kenapa-belakang-ac-jendela-panas-v1*.mp4` … `-v6*.mp4` | superseded, kept for comparison (not deleted) |
| `06-output/caption.txt` | caption + hashtags ready to post |
| `01-research/facts.md` | facts + source labels |
| `01-research/narration.txt` | narration, 154 words |
| `04-audio/words.json` | per-word timestamps |

## Result and format

| Item | Value | Source |
|---|---|---|
| Final duration | 60.40 s | `ffprobe` / `qa-final.json` |
| Frames | 1812 | `qa-final.json` |
| Video | h264 1080×1920 30/1 yuv420p bt709 | `qa-final.json` |
| Audio | aac 48000 Hz **1 ch** | `qa-final.json` |
| File size | 17.119.719 bytes (17 MiB) | `ffprobe` / `qa-final.json` |
| Loudness | **−16.2 LUFS**, TP **−1.9 dBTP** | `qa/loudness.txt` |
| QA status | **WARN** — format, loudness, sync, colour PASS; 1 `caption_crops` suspect (last block mid-fade at 59.97 s) | `qa/qa-final.json` |

## Narration (154 words)

Pace: **2,57 words/s** over the measured audio (`154 / 60.00`), 2.57 words/s
in the estimate. Source: `01-research/narration.txt`, `04-audio/words.json`,
`ffprobe` (60.000 s), `check_narration.py`.
Voice: OpenRouter `heygen/heygen-voice-1-turbo`, `bram`; raw take 64.73 s,
atempo 1.079× to 60.00 s. The human approved the new take at Gate 1.

> Pegang bagian belakang AC di jendela, maka tanganmu akan terasa panas.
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
> tetap panas. Bukan mesin pembuat dingin, tapi pompa panas di jendela
> rumahmu, yang jika kamu

`S15` ends mid-clause on purpose: the next playback starts with S01 and
completes it. The human approved the seam at Gate 1
(`06-output/qa/loop-seam-v7.wav`).

## Structure & timing

Timing from `04-audio/words.json` (sentence starts).

| Second | Chapter | Main visual |
|---|---|---|
| 0.00 | Hook | kisi kipas luar, garis panas naik |
| 4.04 | Hook | orbit ke sisi dalam, panah dingin |
| 7.34 | Hook | unit terbelah dua sisi |
| 10.58 | Sebab | kedua sisi + label DALAM/LUAR |
| 15.16 | Sebab | ventilasi dalam, jeda |
| 17.26 | Sebab | panah panas keluar, dingin masuk |
| 20.14 | Mekanisme | cutaway terbuka, pipa refrigeran |
| 24.02 | Mekanisme | evaporator menyala |
| 29.12 | Mekanisme | kompresor |
| 33.54 | Mekanisme | pipa keluar kompresor |
| 37.06 | Mekanisme | kondensor |
| 42.18 | Mekanisme | katup ekspansi |
| 46.00 | Akibat | dari dalam kamar |
| 50.06 | Akibat | kembali ke kisi luar |
| 54.68 | Loop | kamera kembali ke frame pertama |

`S15` starts 54.68 s and its last word ends 59.82 s; the film ends 60.40 s,
leaving a 0.58 s tail before the loop.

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
| Word sync (`--sync`) | 152 words checked, median 0.00 s, p95 0.04 s, max 0.15 s | PASS | `qa-final.json` |
| Frame scan | 1813 frames, 0 near-black, 0 neighbour outliers | PASS | `qa/scan.json` |
| Seam | frame 1 vs guard: max 0, mean 0.0, p99.9 0.0; steps 1→2 0.0358, N→1 0.0362 | PASS | `qa/seam.json` |
| Scene QA | 104 objects, 5 cameras, 0 jumps, 0 flashes, seam 104/104 objects + 5/5 cameras | PASS | `06-output/qa/qa-scene.json` |
| Refrigerant circuit | 4 legs, each starts and ends inside a header or body; 0 dangling pipe ends | PASS | `02-blender/scene.py`, Gate 2 stills f604 / f1265 |
| Flow arrows | 4 obsidian arrowheads, coaxial, on straight sections, pointing downstream | PASS | Gate 2 still f604, overlay stills |
| Empty-frame scan | 0 of 1813 frames below 15% of median std; min std 11.26 vs median 35.98 (v4 had 11 at 47.0–47.4 s) | PASS | `03-plate/f_*.png` |
| Plate background | target (233, 235, 238) = `#e9ebee`; measured 233–235 / 235–237 / 238–240 at frames 1, 300, 900, 1500 | PASS | `03-plate/f_0001.png`, `f_0300.png`, `f_0900.png`, `f_1500.png` |
| Caption blocks | 40 blocks, 154/154 words, max 6 words / 34 chars, 0 sentence crossings | PASS | `overlay_engine.make_chunks`, `05-overlay/index.html` |
| Caption direction | unspoken `#a97142`, spoken `#e8b923`; gold word on "Pegang" at 0.2 s, last block still gold at 59.9 s | PASS | `05-overlay/index.html`, stills at 0.2 / 59.9 s |
| Labels | 7 labels, all anchors exact, no overlap, 4 chips write the full word | PASS | `check_labels.py --strict` (24 ok) |
| Caption crops | 5/5 positive probes found a caption; 1 negative-control suspect at 59.97 s (last block mid-fade) | **WARN** | `qa-final.json` |
| Final colour vs plate (`--colour`) | mean 13.74 / max 71.48 (0–255) | PASS | `qa-final.json` |

`caption_crops` is the only WARN. The negative-control probe is at 59.97 s:
0.15 s after the last word and 0.09 s into the last block's 0.18 s fade. The
block is gone by 60.06 s, 0.34 s before the film ends. This is the
`duration−2.8 s` heuristic false positive documented in `docs/RUNBOOK.md`;
the threshold was not changed. The human confirmed the fade at Gate 4 and
accepted the WARN.

## Machine time vs human time

Source: `06-output/timing.json`. Filled after stage 8.

| Stage | Machine (s) | Human (s) | Notes |
|---|---:|---:|---|
| 1. Research & narration | not run by `run.py` | — | manual/LLM + human approval |
| 2. Audio + alignment | 26.70 | — | new TTS take for 154 words; 64.73 → 60.00 s, atempo 1.079×; Gate 1 approved |
| 3. 3D model | 11.10 | — | scene rebuilt with the new `words.json` timing |
| 4. Render plate | 1687.39 | — | full re-render, 1813 frames in one background job; old plate archived |
| 5. Encode plate | 37.82 | — | 1812 frames |
| 6. Overlay build | 0.75 | — | 40 caption blocks, 7 labels, card clears the S07 cut |
| 7. Final render | 62.90 | — | HyperFrames 0.9.107, 1812 frames |
| 8. Finalization | 17.24 | — | v7 mux, cover, phone copy, caption, history |
| **Total** | **1843.90** | — | `06-output/timing.json` |

## Quality gate

### Human gate

- [x] Watched all the way through, twice (Gate 4)
- [x] Every on-screen number matches `facts.md`
- [x] Loudness −16 LUFS ±1 and true peak ≤ −1.5 dBTP (machine PASS; read in `qa/loudness.txt`)
- [x] Caption has been edited (hook + explanation + question + hashtags)
- [x] Cover has been checked at small size
- [x] The human has heard the revised narration at Gate 1 and the full playback at Gate 4

Gate 4 approved 2026-12-01 (MNR). The one `caption_crops` WARN was
explained and accepted; the threshold was not changed.

## Deviations from the plan

| Plan | What happened | Why | Approved |
|---|---|---|---|
| Cutaway = lifted shell (storyboard S07) | Open primitive tray + lid that lifts and leaves frame | Boolean DIFFERENCE on the imported mesh inverted (its normals face inward), producing a 9 m cutter box in one attempt and an unchanged shell in another | Gate 2, 2026-11-30 |
| Parts at their real positions | Evaporator / compressor / condenser / valve in one row | In 9:16 the real layout overlaps; a row lets one camera pan the cycle | Gate 2, 2026-11-30 |
| Fan spins | Fan static | Separating the blade faces moved their pivot off-centre and the blades flew off; motion is carried by the heat/cold illustration | Gate 2, 2026-11-30 |
| Room beat with furniture silhouettes | No furniture, only the unit + a floor shadow line | Box props read as debris in the frame | Gate 2, 2026-11-30 |
| Side orbit S02–S04 at 108°→72° azimuth | Re-rendered at 138°→120° azimuth, scale 1.42→1.85 | An edge-on orthographic camera collapsed the unit into a 0.35 m sliver for 10.88 s (18 % of the film); the frames were technically valid, so only the still review caught it | post-Gate 2 fix, 2026-11-30 |
| v2 look: cream plate, initials chips, kicker cards, 34 caption blocks | v3 house style: silver plate `#e9ebee`, full-word chips, title+description cards, 40 sentence-safe blocks, bronze spoken words + 6 px outline | Design refactor after the first film; the old chunker merged sentences (`panas. Padahal`) and the old chips invented EV/KO/KN/KE | human request, 2026-12-01 |
| v3 caption: gold unspoken / bronze spoken | v4 caption: bronze unspoken / gold spoken | The human watched v3 and asked for the direction to be swapped; the word should light up as it is read, not fade | human request, 2026-12-01 |
| v4 cutaway: four pipe legs, lifting lid, camera pans during narration | v5–v7: one connected circuit, no lid (hard cut), per-part held camera | The human reported the refrigerant loop looked messy from ~21 s: pipe ends stopped in mid-air, one arc had no destination, a slab crossed the compressor, and the camera left the part while the narration was still on it | human request, 2026-12-01 |
| v6 narration (151 words) | v7: S01 `dan`→`maka`; S15 ends `yang jika kamu` | The human asked the loop to close grammatically: S15's dangling clause is completed by S01 on the next playback (“...yang jika kamu pegang bagian belakang AC di jendela, maka tanganmu akan terasa panas.”) | human request, 2026-12-01 |
| v6 plate and timing | v7 rebuilt with the new `words.json`; full 1813-frame render | The revised TTS was 64.73 s raw and atempo 1.079× to 60.00 s, moving every sentence boundary (S07 20.48→20.14, S13 47.42→46.00); a partial render would leave the visuals on the old timing | human request, 2026-12-01 |
| S05 card held to S07 + 0.35 s | Card ends at S07 − 0.10 s | It overlapped the cutaway for 0.35 s and its text sat on the discharge pipe, adding to the "messy" read at ~21 s | bug fix during the v6 review |
| S12 ends the cutaway (visibility to `stop["S12"]`) | Cutaway runs to `start["S13"]` | 12 frames (47.0–47.4 s) showed an empty silver stage: the last spoken word and the room camera cut are 0.36 s apart. Pre-existing since v1, missed by every QA run because each frame is a valid bright image | bug fix, found during the v5 refactor |
| Diffuse silver wall | Emissive silver wall (strength 1.566) | The diffuse wall clipped to 255 in the indoor close-up while the world was 233; the emissive wall holds `#e9ebee` from every camera | measured before the full render, 2026-12-01 |

## What AI cannot check

- [x] Pace, spelling, and pauses — heard on a phone at Gate 1; the revised take was approved.
- [x] Hook, tempo, label timing, and the narration-to-picture loop — watched twice at Gate 4.
- [x] On-screen numbers — checked by the human against `facts.md` at Gate 4.
- [x] Cover and posting caption — checked by the human at small size at Gate 4.

The human watched the full v7 film twice and approved Gate 4 (MNR,
2026-12-01). The AI did not watch or listen; it only measured.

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
   dark neutral slab (rgba(18,18,20,.94)); the approved house style is
   coloured glyphs with an obsidian outline and no box, so every caption read as
   "not detected". Three separate false alarms: the style mask, a column
   threshold tuned for a solid slab (a glyph stroke is only a few pixels per
   column), and probe times that landed in the 0.2–0.4 s gap between caption
   blocks. Fixed in `scripts/qa_final.py` — the detector now accepts bronze
   and gold, scales the column threshold to the text height, snaps probes to spoken
   words, and samples ±2 frames. The gate was made **correct**, not looser:
   a dark band with no caption is rejected (a dark film must not pass on its
   background alone) and the negative control still runs. Four unit tests in
   `tests/test_qa_final.py` pin both styles and both empty cases.
9. **`qa_scene._quat_angle()` did not normalise its quaternions.** Float32
   dump values gave dot ≈ 1 − 1e-7, `acos` amplified that to 4e-4 rad, and a
   pixel-identical seam failed QA. Fixed by normalising both quaternions; the
   threshold was not loosened. The selftest caught this, which is why the
   selftest must run after touching `scene_kit.py`.
10. **The plate colour is a render value, not an overlay value.** The AC scene
    uses exposure −0.72, so `COL_BG` needs world strength `1 / 2**-0.72 =
    1.647`, not 1.0. A diffuse wall still clipped to 255 in the indoor
    close-up; an emissive wall at strength 1.566 held (233, 235, 238) from
    every camera. Measure the actual frame before rendering 1.813 frames.
11. **A caption block must never merge two sentences.** The old chunker
    produced 34 blocks and joined `panas. Padahal`; the new one splits per
    sentence first (40 blocks, 0 crossings, 0 dangling conjunctions). The
    first block also changed from `... AC di` to `... AC`.
12. **A chip must write the whole word.** `EV` + a smaller `EVAPORATOR` was
    an invented abbreviation; `check_labels.py` now fails any chip that still
    carries `letter`, and `oe.chip()` auto-sizes the full word instead.
13. **The caption direction must live in one place.** It was split between
    the `.caption` CSS (`var(--gold)`) and the `spoken_color` default; swapping
    only one of them produces a film with no colour change. v4 introduces
    `CAPTION_UNSPOKEN` / `CAPTION_SPOKEN`, maps them to CSS variables, and
    pins both in `tests/test_overlay_metallic.py`.
14. **A diagram pipe must start and end on a part.** Hand-placed polylines
    looked plausible per leg but every end floated a few centimetres off its
    component, and one leg had no destination at all. Anchor every endpoint to
    a real header/stub coordinate and check it in a still at the beat's
    second — the defect was invisible in the contact sheet.
15. **Arrowheads cannot be the same colour as the pipe.** A same-colour cone
    merged into the tube and the direction vanished; a white cone vanished
    into the silver bench. Obsidian `#17181c` reads on both the blue and the
    orange leg. Also place them on a straight section: on a bend the wide base
    reads as a funnel coupling.
16. **Do not lift a lid you can cut away.** The lifting shell needed 1.6 s to
    clear frame, and for most of that time a 1.18 m slab hung across the shot.
    A hard camera cut to the open bench reads cleaner and costs no frames.
17. **Move the camera between sentences, not during them.** Panning while the
    narration names a part carries that part out of frame. Key the hold at
    sentence start and the move in the gap, and keep a small drift so the shot
    is not dead.
18. **`qa_frames.py` cannot see a bright empty frame.** It only flags
    near-black frames (`dark_ratio` high, `mean` low). The 47.0 s gap was
    bright silver (mean 235, std 2), so it passed every run since v1. A
    "flat frame" check (std far below both neighbours) is the missing rule;
    it is proposed, not yet implemented — that is a threshold change and
    needs a human decision.
19. **An overlay card must clear before the camera cut.** The S05 card was
    keyed to `s07 + 0.35` and therefore still on screen after the cutaway
    started, sitting on the discharge pipe. Tie a card to the sentence it
    explains, not to the next sentence's start, and leave a margin before
    the cut.
20. **A loop can be grammatical, not just thematic.** S15 ending on "yang
    jika kamu" only works because S01 starts with "Pegang"; check the joined
    text and the pause (0.58 s here). Three added words made the raw take
    64.73 s, atempo 1.079×; the final pace is 154 WPM, but the human must
    hear the seam.
21. **A three-word narration edit is a full plate re-render.** Changing S01
    and S15 re-timed every sentence (S13 moved 1.42 s earlier, S07 0.34 s).
    The scene and all 1813 frames had to be rebuilt; budget the full render,
    not a patch.
22. **The final caption can trip the negative control.** The last block's
    0.24 s hold + 0.18 s fade overlaps `caption_crops`'s silence probe at
    59.97 s; it is gone by 60.06 s, 0.34 s before the end. This is the
    `duration−2.8 s` false positive documented in `docs/RUNBOOK.md`. Do not
    shorten the last block's hold or loosen the probe without a human
    decision.
