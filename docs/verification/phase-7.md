# Phase 7 — independent verification

Scope: `production/kenapa-belakang-ac-jendela-panas-3js` — the final render, Gate 4,
and `report.md`. This pass traces every numeric claim in `report.md` to a file that
exists now, and checks the report against the artifacts rather than against itself.

Read-only pass. Nothing was re-rendered, re-encoded, re-finalized, and
`qa_final.py` was not run. `ffprobe` and the GLB parser only read existing files.

**Verdict: PASS WITH NOTES.**

The film, the gate record, `qa-final.json`, and every deliverable byte size trace.
`report.md` is not a fabrication: the numbers that describe the artifact are real
and were read from the cited files. What it does contain is a handful of
**reporting-layer defects**: two sentences that contradict another sentence in the
same report, one comparison total that is mislabelled by one stage, two Blender
comparison numbers sourced to the wrong place, and a small set of figures (0.20
coverage, "14-byte", "3–4 LSB on 7 %", the SS percentages) that are asserted rather
than stored. None of them changes the artifact or the gate decision; all of them
are listed below with a quote.

---

## Every number traced

Legend: **MATCH** = I opened the cited file and read that value. **MISMATCH** =
the cited file holds a different value. **NO-SOURCE** = no file in the repo holds
the value, or the cited source does not contain it. **STALE** = was true at the
report's commit but the file has since been regenerated.

### Deliverables and size

| # | Claim (report) | Report's source | Value I read | Status |
|---:|---|---|---|---|
| 1 | `film-final.mp4` = 21,192,595 B | table "Deliverables" | `ls -l` … 21,192,595 | MATCH |
| 2 | `-v1.mp4` = 21,192,595 B, "hardlink master, no re-encode" | table | 21,192,595, same inode 30423579, link count 2 | MATCH |
| 3 | `-v1-phone.mp4` = 4,248,884 B, 720×1280 | table | 4,248,884; ffprobe 720×1280, 1812 frames | MATCH |
| 4 | `cover.jpg` = 122,954 B, "vertical cover 1080×1920" | table | 122,954; ffprobe 1080×1920 | MATCH |
| 5 | "No `-nomusic.mp4`: SFX only, no music bed" | table note | no such file; `05-overlay/music.json` has `sfx` only, no `music` key | MATCH |
| 6 | narration "154 words" | `01-research/narration.txt` | `wc -w` = 154; `words.json` = 154 | MATCH |

### Result and format

| # | Claim | Source | Value I read | Status |
|---:|---|---|---|---|
| 7 | "60.402 s" | `ffprobe` / `qa-final.json` | ffprobe `60.400000`; `qa-final.json` `duration: 60.4`; `jobenv DUR` = 60.402 | **MISMATCH (precision)** — the cited files hold 60.4 s. 60.402 is the production contract (`dur 60.002 + tail 0.4`), not the file |
| 8 | "1812 video (+ 1 guard, not encoded)" | `qa-final.json` | `nb_frames 1812`, `expected_frames 1812`; `manifest.json` video_frames 1812 / guard 1813 | MATCH |
| 9 | "h264 1080×1920 30/1 yuv420p bt709" | `qa-final.json` | ffprobe identical; `color_space/transfer/primaries` bt709 | MATCH |
| 10 | "aac 48000 Hz 1 ch" | `qa-final.json` | ffprobe aac, 48000, channels 1 | MATCH |
| 11 | "−16.2 LUFS; TP −1.9 dBTP" | `qa/loudness.txt` | `final result: I=-16.2 LUFS, TP=-1.9 dBTP` | MATCH |
| 12 | "QA status PASS (`qa_final.py --sync --colour`)" | `qa-final.json` | `"verdict": "PASS"`, `fail: []`, `warn: []` | MATCH |

### Measured numbers

| # | Claim | Source | Value I read | Status |
|---:|---|---|---|---|
| 13 | "Words 154" | `04-audio/words.json` | 154 word entries; `dur 60.002` | MATCH |
| 14 | "Plate frames / size 1813 × 1080×1920 PNG" | `03-plate/manifest.json` | `frames: 1813`; `ls f_*.png \| wc -l` = 1813; PNG header 1080×1920 | MATCH |
| 15 | "Plate wall time 414 s (6.9 min)" | `logs/render-plate.log` | `done 1813 frames in 412.6s`; `wall time: 414 s`; 414/60 = 6.9 | MATCH |
| 16 | "4.15–6.33 fps burst rate" | `logs/render-plate.log` | min 4.15, max 6.33 across the progress lines | MATCH |
| 17 | "659 MB (659,257,520 B)" | "byte sum" | `find -printf %s \| awk` → 659,257,520 (628.7 MiB) | MATCH |
| 18 | "`du` says 633M" | `du` | `du -sm 03-plate` = 633 | MATCH |
| 19 | "8.1 MB `plate.mp4`" | `03_encode_plate.sh` (a script) | 8,446,708 B = 8.45 MB decimal / 8.06 MiB | **MATCH (approx)** only as MiB; the cited "source" is the encode **script**, not a log — no encode log exists |
| 20 | "1812 frames @ 30 fps" (plate) | `03_encode_plate.sh` | ffprobe plate.mp4: 1812 frames, 30/1 | MATCH (value); source is still the script |
| 21 | "HyperFrames 72.1 s wall" | `timing.json` stage 7 | `seconds: 72.08` | MATCH |
| 22 | "sync 152 words" | `qa-final.json` | `words_compared 152` (of `words_json 154`) | MATCH |
| 23 | "median 0.0 s" | `qa-final.json` | `median_abs 0.0` | MATCH |
| 24 | "p95 0.04 s" | `qa-final.json` | `p95_abs 0.04`, `threshold_p95 0.15` | MATCH |
| 25 | "max varies 0.15–0.46 s between ASR runs" | `qa-final.json` | `max_abs 0.46` only; no stored second run to show 0.15 | **PARTIAL** — 0.46 traces, the 0.15–0.46 range does not |
| 26 | "colour mean diff 10.68" | `qa-final.json` | `mean_abs_diff 10.68` | MATCH |
| 27 | "max 48.22" | `qa-final.json` | `max_abs_diff 48.22` | MATCH |
| 28 | "scene hash `f3a7a4275980…`" | `manifest.json` | `f3a7a4275980ddf7314068a090ecc0e91ad0a3a213bdfdb275751a5b935e5893` | MATCH |
| 29 | "three r186" | `manifest.json` | `"three": "186"` | MATCH |
| 30 | "Chrome 158" | `manifest.json` | `"Chrome/158.0.8127.107"` | MATCH |
| 31 | "GTX 1050 Ti Max-Q" | `manifest.json` | `NVIDIA GeForce GTX 1050 Ti with Max-Q Design` | MATCH |

### Time per stage

| # | Claim | Source | Value I read | Status |
|---:|---|---|---|---|
| 32 | stage 3 = 1.2 s | `timing.json` | 1.23 | MATCH |
| 33 | stage 4 = 2.6 s | `timing.json` | 2.63 | MATCH |
| 34 | stage 5 = 30.9 s | `timing.json` | 30.89 | MATCH |
| 35 | stage 6 = 0.7 s | `timing.json` | 0.71 | MATCH |
| 36 | stage 7 = 72.1 s | `timing.json` | 72.08 | MATCH |
| 37 | stage 8 = 20.2 s | `timing.json` | 20.17 | MATCH |
| 38 | "sum 127.7 s" | `timing.json` | `total_machine_seconds 127.71`; stages sum to 127.71 | MATCH |
| 39 | "`started_at` 04:15:37, `finished_at` 04:17:51" | `timing.json` | `2026-12-04T04:15:37+07:00` / `04:17:51+07:00` | MATCH |
| 40 | "timestamps are continuous (`04:01:51` → `04:04:05`)" | same `timing.json` | file says 04:15:37 → 04:17:51; 04:01:51/04:04:05 appear nowhere | **MISMATCH** — see contradiction C1 |
| 41 | "cold total 539.1 s (1.2 + 414 + 30.9 + 0.7 + 72.1 + 20.2)" | arithmetic | unrounded: 539.08 | MATCH |
| 42 | Blender plate "1687.39 s" | `git show 653f072^:…/report.md` | stage 4 row: `1687.39` | MATCH |
| 43 | Blender "same six stages at 1843.90 s total" | same old `report.md` | 1843.90 is the **seven**-stage total; it includes stage 2 (26.70 s). Stages 3–8 sum to **1817.2 s** | **MISMATCH (label)** — the total is real, the "same six stages" description is wrong; see U1 |
| 44 | "chain-to-chain 3.4× faster" | arithmetic | 1843.90 / 539.1 = 3.42; on the correct 3–8 base 1817.2 / 539.1 = **3.37** | MATCH as arithmetic, but only to one decimal and only against the mislabelled base |
| 45 | Blender "Plate disk 2.7 GB" | "`report.md` of the deleted production, `git show 653f072^`" | NOT in that report (grep for `2.7`, `GB`, `disk` finds nothing). 2.7 GB appears only in the **commit message of 653f072** ("2.9 GB: 2.7 GB plate") | **NO-SOURCE as cited** — see U2 |
| 46 | Blender "~45 s build + ~1 s/frame" | implied same old report | not in the old report; the pair exists only in `docs/benchmark-render-gpu.md:43`, where it is also unsourced | **NO-SOURCE** — see U2 |
| 47 | "Iteration (one still) 1.9 s (0.65 s marginal)" | implied measurement | `docs/benchmark-render-gpu.md:35` — "1.9 s incl. Chrome+server start; ~0.65 s each for 6 in one call" | MATCH to the doc, not to a log (no still-timing log in the repo) |

### Gates (`What was checked`)

| # | Claim | Source | Value I read | Status |
|---:|---|---|---|---|
| 48 | `check_narration --strict` "PASS (1 warning, inherited)" | re-run | 10 ok, 1 warn, 0 fail; the warn is the narration-structure one; `narration.txt` byte-identical to the deleted production | MATCH |
| 49 | `check_storyboard --strict` "13 ok / 0 warn / 0 fail" | re-run | 13 ok, 0 warn, 0 fail; visual loop + loop pose ok | MATCH |
| 50 | `three_timeline --check` "6 shots, 60.402 s" | re-run | `total 60.402s @ 30fps, 6 shot(s)`, verdict PASS | MATCH |
| 51 | `check_labels --strict` "24 ok" | re-run | 24 ok, 0 warn, 0 fail | MATCH |
| 52 | `check_brand` "clean (no bedah)" | re-run | `Clean: no forbidden brand word` | MATCH |
| 53 | `check_parts` "182 checks, 0 warn/fail" | `qa/parts.json` | current run: **216** pass / 0 / 0. `check_parts.py` gained 147 lines in `9d79607` (04:32), after the report commit; 182 was true at `7112baf` | **STALE** — was true when written, no longer reproduces; see U4 |
| 54 | `qa_three.py` "17 stills, 0 critical, contact sheet" | `qa-three.json` | 17 stills, `critical: []`; **5 colour advisories** not mentioned in the report (they are in CHECKPOINTS) | MATCH on the claim; omission noted |
| 55 | `check_loop.py` "frame 1 vs guard 1813 max 0" | `qa/seam.json` | `identity.max: 0`, `mean 0.0`, `p999 0.0` | MATCH |
| 56 | `qa_frames.py` "1813 frames, no near-black" | `qa/scan.json` | `frame_count 1813`, `critical_count 0`, `suspect_count 0` | MATCH |
| 57 | `hyperframes lint` "0 errors, 7 warnings (identical to the approved film)" | render log | `Lint: 0 error(s), 7 warning(s)` | count MATCH; "identical to the approved film" is **NO-SOURCE** — the deleted production's lint output was never stored |
| 58 | `qa_final --sync --colour` PASS | `qa-final.json` | `verdict PASS`, no warn, no fail | MATCH |

### The WARN section (detector bug)

| # | Claim | Source | Value I read | Status |
|---:|---|---|---|---|
| 59 | "`(59.54 + 60.40) / 2 = 59.97 s`" | arithmetic / old code | (59.54+60.40)/2 = 59.97; `git show 8a635f7^` used `(tail+duration)/2` with `spoken[-1]` = 59.54 | MATCH |
| 60 | "last caption fades out from 59.88 s over 0.18 s" | `05-overlay/index.html` | `tl.to("#cap39",{opacity:0,…,duration:0.18}, 59.88)` | MATCH |
| 61 | "probe now lands at 60.26 s" | `qa-final.json` | `caption_crops` … `"frame":"silence","t":60.26, "has_caption":false` | MATCH |
| 62 | "forcing speech end to 20 s … probe to 40.35 s" | `qa_final.py` + arithmetic | CAPTION_FADE 0.30, HALF_SPAN 2/30, dur 60.402 → ((20+0.30+0.0667)+(60.402−0.0667))/2 = **40.351** | MATCH (re-derived, not a stored run) |
| 63 | "5-frame window (probe ± 2 frames), else the control is skipped" | `qa_final.py` | `HALF_SPAN = 2.0/FPS`, window check `hi-lo>0.05`, `blank_at=None` when absent | MATCH |

### 3D asset

| # | Claim | Source | Value I read | Status |
|---:|---|---|---|---|
| 64 | GLB "34 named meshes" | `02-three/assets/scene.glb` (parsed) | 34 meshes, 34 nodes, all mesh names unique | MATCH |
| 65 | "10,812 triangles" | GLB (parsed) | Σ index count / 3 = 10,812 | MATCH |
| 66 | "18 materials" | GLB (parsed) | 18 | MATCH |
| 67 | "no animation" | GLB (parsed) | `animations: 0`, `skins: 0` | MATCH |
| 68 | "Air Conditioner / J-Toastie / CC BY 3.0 / poly.pizza/m/zvwMPbf7tN" | `models.json` + `caption.txt` | identical in both | MATCH |

### Lessons / Deviations

| # | Claim | Source | Value I read | Status |
|---:|---|---|---|---|
| 69 | plate md5 `63042b855ced621c397f67ba2cc2bdd1` | `md5sum` | matches the current `plate.mp4` | MATCH for "now"; "both times" is unverifiable (no first-run log) |
| 70 | "differs by at most 3–4 LSB on 7 % of pixels" | none | no stored comparison | **NO-SOURCE** — see U3 |
| 71 | "mean 10.67 / max 48.21" | `qa_final` tolerance (implied) | `qa-final.json`: 10.68 / 48.22 | **MISMATCH** — see contradiction C2 |
| 72 | "a 14-byte error was visible" | none | nothing in the repo records a 14-byte colour error | **NO-SOURCE** — see U3 |
| 73 | `TONE_EXPOSURE = 1.4` / inverse-ACES pre-compensation | `docs/RUNBOOK.md`, `TUTORIAL.md` | both docs state 1.4 and `plateColor()` | MATCH (docs, not a measurement) |
| 74 | SS=2 vs SS=1 "4.61 % at frame 30, 2.63 % at frame 600" | none (report says "measured") | only in `docs/benchmark-render-gpu.md:55-58` and the report; no log, no script, no output | **NO-SOURCE / unreproducible** — see U3 |
| 75 | "SS=2 was measured byte-identical to SS=1" under the plan's formula | none | no artifact | **NO-SOURCE** |
| 76 | "guard frame 1 vs guard `max 36`" (the bug, before the fix) | none | the *current* seam is `max 0`; 36 is a past claim with no log | **NO-SOURCE** (historical) |
| 77 | S13 "numeric subject coverage … lowest at 0.20" | none | no `coverage` key or metric exists in `qa-three.json` or any script | **NO-SOURCE** — see U5 |

**Tally of the 77 rows: 63 MATCH (some with a caveat noted), 4 MISMATCH, 1 STALE,
1 PARTIAL, 8 NO-SOURCE.**

---

## Untraceable or unreproducible numbers

**U1 — "the same six stages at 1843.90 s".** The number 1843.90 is correct *as the
seven-stage total* of the retired production (`git show 653f072^…`). It includes
stage 2 (26.70 s), which this production does not run. The six stages 3–8 of the
old production sum to **1817.2 s**. The comparison "1843.90 vs 539.1" therefore
compares 7 stages against 6. The effect on the headline is small (3.42× vs the
correct 3.37×, both "3.4×"), but the sentence is wrong about what it measured.

**U2 — the two Blender comparison rows come from two different places, and the
report names only one.** "1687.39" and "1843.90" are in the deleted production's
`report.md` (`git show 653f072^`), as the report says. "2.7 GB" is **not** there —
it exists only in the commit message of `653f072` ("2.9 GB: 2.7 GB plate"). "~45 s
build + ~1 s/frame" is in neither; it appears only in `docs/benchmark-render-gpu.md`
line 43, itself unsourced. One citation cannot cover all three.

**U3 — five numbers are asserted with no stored measurement.** None of the
following has a log, JSON, PNG diff, or script output anywhere in the repo:
- SS=2 vs SS=1 "4.61 % / 2.63 %" (also the "byte-identical under the plan's
  formula" claim). Only prose in `docs/benchmark-render-gpu.md` and the report,
  both written from the same one-off session. Not reproducible without re-rendering,
  which this pass may not do.
- "differs by at most 3–4 LSB on 7 % of pixels" after re-finalization.
- "a 14-byte error" in the plate colour.
- guard `max 36` before the fix.
- "max varies 0.15–0.46" — only 0.46 is in `qa-final.json`.

**U4 — `check_parts.py` "182 checks" is stale.** The report's Gate 2 row says
"182 checks, 0 warn/fail". `scripts/check_parts.py` was extended by `9d79607`
(04:32, +147 lines, bbox-vs-geometry check), after the report commit (04:19). A
current run reports **216** pass. 182 was correct when written — 216 − 182 = 34,
exactly one new check per GLB node — but it is not reproducible from the checked-out
tree. Cause: the report was pinned to a tool version that has since moved.

**U5 — S13 "subject coverage 0.20".** No tool in the repo computes "subject
coverage". `qa_three.json` has `mean`, `dark_ratio`, `mean_rgb`, `mean_saturation`,
luminance — no coverage/occupancy field. The figure cannot be traced to any file.
It sits in the "what the AI cannot check" section, so it reads as an observation,
but it is presented as a number, and a number needs a source.

**U6 — a provenance fact the report does not state.** The plate on disk is not the
output of one uninterrupted render. `03-plate/f_0900.png` and `f_0905.png` carry
mtimes of 03:51 and 04:10, while the full render ran 02:26→02:33
(`render-plate.log`, `manifest.json`). Those two frames were re-rendered later by
`--range` repairs (the very fixes discussed in deviations 5 and in commit
`8656bcd`/`4acbe6e`). Consequences: (a) the "414 s" wall time describes 1811 of the
1813 frames, which is fine but unstated; (b) "verified resume: 1813 frames present,
hash matched, nothing rendered" is true of the 04:15 run but does not say the plate
already contained two repaired frames. `qa_frames.py` and `check_loop.py` were run
after the repairs (04:15), so the QA is valid; the provenance sentence is incomplete.

**U7 — 6.3 s unaccounted in the "single invocation".** `timing.json` brackets
04:15:37→04:17:51 = 134.0 s, but the six stage entries sum to 127.71 s and stage 4
starts 6 s after stage 3 ends (04:15:38 → 04:15:44). The report calls this a clean
continuous run and does not reconcile the 6.3 s. Minor, but a reader cannot tell
whether the chain paused.

---

## Internal contradictions

**C1 — two different timestamp pairs for the same run, in the same section.**

> "written by a single `run.py <slug> --from 3 --yes` run (stages 3→8, `started_at`
> 04:15:37, `finished_at` 04:17:51)" — lines 59–60

> "The timestamps are continuous (`04:01:51` → `04:04:05`), unlike the earlier
> hand-driven stages." — line 74

Both describe the same table. `timing.json` holds only 04:15:37→04:17:51. The
second pair is stale text from an earlier incarnation of the paragraph (it is
present verbatim in commit `176835f`); the resync commit `7112baf` updated the
header pair but not this sentence. **The file is right; the prose is wrong.**

**C2 — two different colour results for the same `qa_final` run.**

> "colour | mean diff 10.68, max 48.22 (0–255)" — line 52 (table, cited to `qa-final.json`)

> "well below the `qa_final` colour tolerance (mean 10.67 / max 48.21 against the
> plate)" — line 218 (Lessons)

`qa-final.json` says 10.68 / 48.22. 10.67/48.21 is the **pre-re-finalize** run
(that pair is repeated in `CHECKPOINTS.md:180`, also stale). So the report quotes
the old number in Lessons and the current one in the table. A reader sees two
measurements of one thing.

**C3 — "no human step in between" vs the Gates section.** Line 73 says the chain
"ran stages 3→8 to `film-final.mp4` with no human step in between — DoD 1's wording
exactly." True of the *invocation* (`--yes`), but Gate 3's 3-second test render is
recorded as a human step that was not done, and Gate 2's contact sheet still needs
a human. Not a false statement about the command; potentially misleading about the
gates. Worth a clause.

No contradiction between the status line ("human Gate 4 approved 2026-12-04") and
the gate record — see below.

---

## Gate 4 status vs CHECKPOINTS

Consistent. `report.md` line 3: "finished (v1) — human Gate 4 approved 2026-12-04".
`CHECKPOINTS.md` Gate 4 last row: "2026-12-04 | (human, via session) | Gate 4
**approved**: the human answered 'Yes — Gate 4 passes'…". The supporting numbers in
that row (−16.2 / −1.9, 152 words, 0.0 / 0.04, 10.67 / 48.21) match the report's
audio/sync figures; the colour pair is the stale one from C2.

Two caveats on evidence quality, not on truth:
- The Gate 4 human row was **transcribed by the AI** from the session and its
  initials are still blank ("initials are the human's to add"). The approval is
  recorded, not signed.
- Gate 0/1/2/3 human checkboxes remain partly open in the same file: Gate 1's human
  confirmation is `[ ]`, Gate 2 says "**Human still needs to open it**", Gate 3 says
  the 3-second test render is "**human step, not done by AI**". The report's status
  line is about Gate 4 only and does not overclaim — but "finished" sits next to
  three unfinished human boxes.

---

## DoD 8

Requirement (plan §9.8): *"`report.md` reflects real numbers: time per stage, GPU,
Chrome, three version, and states that the AI did not watch/listen."*

**Met.**

- Time per stage — table at lines 62–70, all seven values + sum traced to
  `timing.json` (rows 32–38). ✓
- GPU — "GTX 1050 Ti Max-Q" (line 54), traced to `manifest.json` (row 31). ✓
- Chrome — "Chrome 158" (line 54), traced to `manifest.json` (row 30). ✓
- three version — "`three` r186" (line 54), traced to `manifest.json` (row 29). ✓
- AI did not watch/listen — stated twice, unambiguously:
  > "(the AI did not watch or listen; see the Gate 4 record in `CHECKPOINTS.md`)" — line 3
  > "**The AI did not watch the film and did not listen to the audio.** The following
  > are the human's Gate 4 checks, not claims:" — lines 159–160 ✓

The only DoD-8 caveat is that the per-stage table's *narrative* around it contains
C1 (wrong timestamps in prose) and U1 (mislabelled comparison base). The numbers
themselves are right.

---

## `history.md` / `qa-final.json` freshness

**`history.md` — clean.** Exactly one version row; it is v1; date 2026-12-04;
duration 60.40 s; words 154; `I=-16.2 LUFS, TP=-1.9 dBTP`; "music: no; phone
720x1280". Every field matches the film (`ffprobe` 60.400, 1812 frames) and
`qa-final.json` (−16.2 / −1.9). Judge column empty and `06-output/judge/` does not
exist — consistent with the header note ("empty if not scored yet"). The output
list matches the three files actually present.

**`qa-final.json` — not stale.** `size_bytes` = 21,192,595, identical to the current
`film-final.mp4` (21,192,595 B, mtime 04:17:39). `generated_at 2026-12-03T21:19:02Z`
= 04:19:02 +07, i.e. **after** the film was written — it was regenerated for the
final film, not inherited from the earlier 21,198,884 B encode. `verdict PASS`,
`fail: []`, `warn: []`. The report's "PASS" claim is not contradicted by the JSON.

**Does the report claim a WARN it can no longer reproduce?** No — the opposite. It
explains that the old `caption_crops` WARN was a detector bug and is now gone, and
that is exactly what the JSON shows (`caption_crops.status: ok`, silence probe
t=60.26, `has_caption: false`). The arithmetic behind that story checks out
(rows 59–63). The only residual is that `CHECKPOINTS.md:180` still quotes the old
colour pair 10.67/48.21 — a stale duplicate, not a false WARN.

---

## What I could not verify

1. **Whether the AI literally re-ran `qa_final.py` for the PASS.** The JSON is
   internally consistent and post-dates the film, and `caption-crops.jpg`/
   `contact-sheet.jpg` have mtimes 04:18, so a run did happen. I did not re-run it
   (forbidden — it extracts frames).
2. **The human's actual watching.** Recorded, not witnessed. I can confirm the
   record exists and is coherent; I cannot confirm a human watched.
3. **The SS=2 percentages, the 3–4 LSB figure, the 14-byte figure, `max 36`,
   `max varies 0.15`** — no artifacts. Reproducing them needs renders.
4. **The 414 s wall time against the plate as it sits on disk** — two frames were
   re-rendered afterwards (U6); the log covers the original full render.
5. **The retired production's 2.7 GB / ~45 s** — the folder is deleted; only the
   commit message and a benchmark doc mention them, and they disagree with the
   report about where they came from.
6. **`check_parts.py` at 182** — the script has since changed; I could only confirm
   the current 216 and the +34 arithmetic.
7. **Visual/audio qualities** (pace, composition, label timing, loop feel) — not
   checkable by tooling by design.

**Process disclosure.** Running the read-only checkers had one side effect:
`scripts/check_parts.py` rewrites `06-output/qa/parts.json`, so that file (gitignored,
regenerable) was overwritten by this pass — twice, by two invocations. No tracked
file, `report.md`, `history.md`, or `CHECKPOINTS.md` was modified by this pass. Note:
the repo had concurrent work in other files while this pass ran — `git status`
differed between reads (`scripts/three/render.mjs`, later `scripts/check_parts.py`,
plus untracked `docs/verification/phase-1.md` and `tests/test_render_resume.py`).
None of that is mine; I did not write to `check_parts.py`.

---

## Commands run

Read-only or `ffprobe` only. No Blender, no HyperFrames, no ffmpeg, no TTS, no
re-render, no `qa_final.py`.

```
# files and sizes
ls -l 06-output/*.mp4 06-output/cover.jpg 06-output/caption.txt
stat -c '%i %h %s %n' 06-output/film-final.mp4 06-output/kenapa-…-v1.mp4
ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries \
  stream=codec_name,width,height,r_frame_rate,pix_fmt,color_space,nb_frames,sample_rate,channels \
  -of json 06-output/film-final.mp4           # + phone, plate.mp4
ffprobe -v error -show_entries stream=width,height -of csv=p=0 06-output/cover.jpg

# plate
ls 03-plate/f_*.png | wc -l
du -sh 03-plate ; du -sm 03-plate
find 03-plate -name 'f_*.png' -printf '%s\n' | awk '{s+=$1} END{…}'   # 659,257,520
ls -l --time-style=+%H:%M:%S 03-plate/f_*.png   # mtime scan → f_0900/f_0905 newer
cat 06-output/logs/render-plate.log

# json / text
cat 06-output/qa/qa-final.json 06-output/timing.json 03-plate/manifest.json \
    06-output/qa/loudness.txt 06-output/qa/seam.json 06-output/qa/scan.json \
    06-output/qa/qa-three.json 06-output/qa/parts.json 06-output/caption.txt \
    history.md 01-research/models.json 05-overlay/music.json

# GLB parse (stdlib struct + json, no Blender)
python - <<'EOF'  # meshes, nodes, materials, animations, triangle sum
EOF

# retirement evidence
git show 653f072^:production/kenapa-belakang-ac-jendela-panas/report.md
git show 653f072 --format='%B' -s
git log --oneline -- production/…/report.md
git diff af89406 7112baf -- production/…/report.md

# reproduction checks (read-only; print only, except check_parts which rewrites parts.json)
.venv/bin/python scripts/check_narration.py  --production … --strict
.venv/bin/python scripts/check_storyboard.py --production … --strict
.venv/bin/python scripts/check_labels.py     --production … --strict
.venv/bin/python scripts/check_brand.py      --production …
.venv/bin/python scripts/three_timeline.py   --production … --check
.venv/bin/python scripts/check_parts.py      --production …     # ← rewrites qa/parts.json
.venv/bin/python scripts/jobcfg.py           --production … --key DUR / FRAMES / RENDER_FRAMES
```

Numbers re-derived by hand: stage sum 127.71; cold chain 539.08; old 3–8 1817.2 vs
old 7-stage 1843.90; ratios 3.42 / 3.37; silence probe 60.26 and forced probe 40.351;
old midpoint probe 59.97.
