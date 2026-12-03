# Render Load Increase Plan

> **ARCHIVED — superseded.** This plan targets the retired Blender/EEVEE plate
> renderer (`scene.blend`, `SPP`, `qa_scene.py`, `GLARE_QUALITY`,
> `PERSISTENT_DATA`). None of it was implemented. The renderer was replaced by
> Chrome headless + Three.js WebGL2 in the Three.js migration
> (`~/.opencode/plan/threejs-plate-renderer-migration.md`), which also removed
> the modules named below. Kept for the reasoning about GPU utilisation and for
> the measurement method, not as instruction.
>
> Current numbers: `docs/benchmark-render-gpu.md`. Current rules: `AGENTS.md`.

**Status:** archived (was: draft, awaiting a human decision)
**Date:** 28 November 2026
**Number basis:** `docs/benchmark-render-gpu.md`
**Constraints:** AGENTS.md §5 — the render architecture is not overhauled, one process, local, EEVEE, GTX 1050 Ti.

---

## 0. Problem being solved

Rendering a 1,801-frame plate takes ~58 minutes. The GPU is at 99% for only ~74% of each frame; the rest of the time the GPU idles while the CPU runs the compositor and PNG. The GPU graph in GNOME Resources is jagged because VRAM is allocated then released every frame (1.3 GB ↔ 60 MB).

This is **not** a bug, and it cannot be made smooth without overhauling the architecture. What can be done: reduce the total work per frame, and re-measure so the numbers in the runbook do not mislead.

**Not the goal of this plan:** making the GPU 100% continuously. That is impossible with the compositor + PNG on the CPU and the EEVEE raster as the bottleneck.

## 1. Decisions the human needs to make

| # | Question | Proposed default |
|---|---|---|
| D1 | Lower the default `SPP` from 16 to 12 for new productions? | **Yes**, with a per-production still review |
| D2 | Lower glare `HIGH` → `MEDIUM`? | **Not yet** — need a side-by-side still comparison first |
| D3 | Enable `use_persistent_data`? | **Yes** |

D1 and D2 change the image. AI must not decide; it only prepares stills and numbers.

Rejected based on measurement (do not propose again without new data): GPU compositor (§3.3 benchmark) and PNG compression 15→6 (§3.1 benchmark — files 2.9× larger for 97 ms).

---

## 2. R-1. Add `GLARE_QUALITY` and `PERSISTENT_DATA` keys in `job.env`

**Files:** `scripts/jobcfg.py`, `scripts/scene_kit.py`, `template/job.env.example`, `docs/RUNBOOK.md`

Right now glare and persistent data are baked into `scene_kit.setup_render()` (`glare=True`, `quality='HIGH'`, `use_persistent_data` never set). A production cannot choose without editing shared code — violating "one source of numbers".

- `DEFAULTS["GLARE_QUALITY"] = "HIGH"`, `DEFAULTS["PERSISTENT_DATA"] = "1"`.
- `INT_KEYS`/string per type; validate the glare value ∈ {LOW, MEDIUM, HIGH}.
- `setup_render()` reads both from configuration, not from hardcoded parameters.
- `PLATE_GLARE`/`PLATE_PERSISTENT` as environment overrides, same pattern as `PLATE_SAMPLES`.

**Acceptance:** two productions with different `GLARE_QUALITY` produce the correct node values in `scene.blend`; `qa_scene.py --dump` can show them.

**Risk:** low. Does not change the image unless the key is changed.

## 3. R-2. Record render settings in the manifest and `qa_scene`

**Files:** `scripts/02_render_plate.sh`, `scripts/qa_scene.py`

The manifest already records `samples`, but not `glare_quality`, `persistent_data`, `compression`. `--resume` can skip frames rendered with different settings without noticing.

- Add `glare_quality`, `persistent_data`, `png_compression` to `manifest.json`.
- Include all three in the `manifest_matches()` comparison.
- `qa_scene.py` warns if the scene in `.blend` does not match `job.env`.

**Acceptance:** changing `GLARE_QUALITY` then `--resume` refuses to skip frames (or asks for confirmation), instead of silently mixing plates.

**Risk:** low. A manifest without the new keys will be re-rendered once; give a clear message, do not `--force` automatically.

## 4. R-3. Benchmark 10 frames before a full render

**Files:** `scripts/bench_plate.py` (new), `run.py`, `docs/RUNBOOK.md`

The runbook says "measure the first 10 frames on another machine" but there is no tool for it. The 2–3 s/frame number in TUTORIAL.md comes from 16 samples on this machine and will mislead if SPP changes.

- Render 10 spread-out frames (not the first 10: frame 1 includes shader compilation, ~46 s).
- Report median s/frame, GPU duty, peak VRAM, and the total estimate.
- Compare with the budget in the runbook; if >1.5× the budget, stop and ask the human.
- Without GPU sampling: the median time between PNG files is enough.

**Acceptance:** `python scripts/bench_plate.py --production <slug>` finishes in <60 s and prints a total estimate that matches the real render within ±10%.

**Risk:** low. New tool, does not touch production.

## 5. R-4. Update the budget numbers in the docs

**Files:** `TUTORIAL.md` (§ benchmark), `docs/RUNBOOK.md` (§ time budget)

Numbers: "2–3 s/frame; 1,804 frames ≈ 60–90 minutes; first frame ~46 s". Measured: **1.94 s/frame** for this scene at 16 samples, 58 minutes for 1,801 frames.

- Write the phase decomposition (raster / glare / PNG) so the operator knows where the time goes.
- Write that a GPU duty of ~60–74% is normal.
- Write that the jagged graph in the GPU monitor is not an indication of a problem.

**Acceptance:** a new operator can explain why the GPU is not at 100% without asking.

**Risk:** zero.

## 6. R-5. (Optional, needs approval) Still review of glare MEDIUM and SPP 12

**Files:** no code changes; artifacts in `06-output/qa/`

- Render 5 bright frames (e.g. 600, 720, 840, 960, 1080) with four combinations: `SPP16+HIGH` (baseline), `SPP12+HIGH`, `SPP16+MEDIUM`, `SPP12+MEDIUM`.
- Make side-by-sides and magnified diffs on emissive areas and geometry edges.
- The human decides which combination is still acceptable. If agreed, change `SPP` and `GLARE_QUALITY` in `job.env`.

**Acceptance:** the decision is written in the next production's `report.md`.

**Risk:** the image changes. Do not do this on a production that has already been approved.

---

## 7. What is deliberately not done

| Proposal | Reason rejected |
|---|---|
| GPU compositor | Measurably 0% benefit, +98 MB VRAM. |
| Render to tmpfs | Measurably slower (1,858 vs 1,867 ms) — does not help. |
| PNG `compression` 15 → 6 | Saves 97 ms but files are 2.9× larger (2.05 → 5.94 MB), +7 GB total. |
| Parallel render / 2 processes | Forbidden by AGENTS.md §5. |
| Switch to Cycles / GPU rental | Forbidden. |
| Render EXR then composite separately | Overhauls the architecture. Can be considered as a separate plan, not part of this one. |
| Reduce resolution | Violates the 1080×1920 contract. |

## 8. Order of work

1. R-4 (docs) — zero risk, can be done immediately.
2. R-2 (manifest) — prevents mixed plates.
3. R-1 (keys in `job.env`) — after R-2, so new keys are recorded immediately.
4. R-3 (benchmark tool) — uses the keys from R-1.
5. R-5 — only if the human wants to chase the extra 7%.

R-1 through R-4 do not change the image at all. R-5 is the only one that changes the visuals. Lowering the default `SPP` (D1) also changes the visuals, and must not be done before R-5 proves the result is acceptable.

## 9. Definition of Done

- `job.env` has `GLARE_QUALITY` and `PERSISTENT_DATA`; `scene.blend` follows them.
- `manifest.json` records all five settings; `--resume` refuses mixed plates.
- `bench_plate.py` prints a total estimate; difference vs the real render ≤10%.
- TUTORIAL/RUNBOOK contain the phase decomposition and the GPU duty explanation.
- `tests/selftest.sh` still passes.
- No visual change on productions that have already been approved.
