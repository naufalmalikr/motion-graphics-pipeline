# Benchmark — GPU Load of Plate Rendering

> **Historical — Blender/EEVEE.** Everything below §1–§6 measures the **retired**
> Blender EEVEE plate path on a rice-cooker production. It is kept for reference
> (the per-phase decomposition is still a useful explanation of a GPU/CPU render
> loop). The renderer has since been replaced by Chrome headless + Three.js
> WebGL2; the current numbers are in §0.

**Date:** 28 November 2026
**Machine:** Intel i7-8750H (12 threads), GTX 1050 Ti Max-Q 4 GB, 14 GB RAM, Blender 4.5.16 LTS, driver 580.178.04
**Scene:** `production/kenapa-rice-cooker-tahu-nasi-sudah-matang/02-blender/scene.blend`
**Trigger:** a human question about the jagged GPU graph in GNOME Resources during render.

All numbers below were measured on this machine. The benchmark scripts are in `/tmp/opencode/` (not in the repo): `png_probe.py`, `glare_factorial.py`, `comp_ab.py`, `anim_ab.py`, `timeline.py`, `determinism.py`. The production folder was not touched.

---

## 0. Current renderer — Chrome headless + Three.js WebGL2

Measured on the migration proof production
`production/kenapa-belakang-ac-jendela-panas-3js` (same approved narration and
audio as the Blender film). Source: `06-output/logs/render-plate.log`,
`03-plate/manifest.json`, `du`.

| Item | Value |
|---|---|
| Frames | **1,813** (1,812 video + 1 guard), 1080×1920 PNG |
| Wall time | **414 s** (6.9 min), **4.4–6.1 fps** |
| Disk | **659 MB** |
| Supersample / AA | `SUPERSAMPLE=1`, `ANTIALIAS=1` (production default) |
| Determinism | guard frame vs frame 1: **max 0** (byte-identical) |
| Renderer string | `three` r186 · Chrome 158.0.8127.107 |
| GPU | GTX 1050 Ti Max-Q, driver 580.196.07 |
| Platform | Node 26.13.1, Blender 4.5.16 (authoring only), 12 cores |
| One still (`still.mjs`, 1080×1920) | **1.9 s** incl. Chrome+server start; ~0.65 s each for 6 in one call |

Same film, same narration, retired Blender path:

| Item | Blender EEVEE (approved) | Three.js (current) |
|---|---|---|
| Plate render | 1687 s | **414 s** |
| Plate disk | 2.7 GB | **659 MB** |
| Iteration (one still) | ~45 s build + ~1 s/frame | **1.9 s** (0.65 s marginal) |

Reproduce (do not run during another heavy job):

```bash
# 60 frames, wall time
cd production/<slug>
time bash ../../scripts/02_render_plate.sh --range 1-60
# or plan only, no Chrome
bash ../../scripts/02_render_plate.sh --dry-run
```

`SUPERSAMPLE=2` was measured against SS=1 through `render.mjs` on two frames of
the proof film at the real 1080×1920 size: frame 30 differs on **4.61 %** of
pixels by more than 2 (max channel diff 70, mean 0.37), frame 600 on **2.63 %**
(max 145, mean 0.21). The PNG size does not change — the drawing buffer is
`W*SS × H*SS` inside a `W/SS` CSS box. SS=1 is the production default, so SSAA
is available when wanted but is not relied on.

`PCFSoftShadowMap` was removed in three r186; the loader (`scripts/three/index.html`) selects `PCFShadowMap` on r186+ and `PCFSoftShadowMap` on older revisions. A software renderer (SwiftShader/llvmpipe) is refused by `scripts/three/probe.mjs`.

---

## 1. Short answer

The jagged graph is **not** a separate per-frame process and **not** a bug. One frame consists of three sequential phases, and the GPU is used only in the first phase:

| Phase | Time | GPU | VRAM |
|---|---|---|---|
| EEVEE Next raster (16 samples) | **1,436 ms** (73.9%) | 99% | 1.3 GB |
| Glare compositor `FOG_GLOW` `HIGH` | **284 ms** (14.6%) | 0% | ~60 MB |
| PNG encode (zlib) + disk write | **222 ms** (11.4%) | 0% | ~60 MB |
| **Total** | **1,942 ms** | duty 60–74% | — |

How the raster number was obtained: `glare_high` (1,942 ms) minus the PNG cost (222 ms, from §3.1) and the glare cost (284 ms, from the `glare_high` − `comp_off` difference). This is a decomposition, not a single measurement — the exact numbers depend on each other.

About 26% of the frame time is pure CPU work after the GPU finishes. Because VRAM is allocated during raster and released during readback, the Resources graph shows a 1.3 GB ↔ 60 MB sawtooth every frame. That is **normal and not a leak** — the 1.37 GB shown = 1.3 GiB, ~32% of 4 GB.

## 2. Methodology

The initial numbers from sampling `nvidia-smi` during a running production render (PID 46937) only gave the duty cycle. To separate the phases, configs were rotated inside **one** Blender process: each frame was rendered with a different config in turn, repeated over several rounds, then the median was taken. This prevents thermal drift from sticking to one config.

What was misleading and got corrected:

- The first benchmark passed `true`/`false` as Python literals → silent `NameError`, the config was never applied. Cancelled, replaced with direct Python attributes.
- The first glare test used frames 1300/1310/1320 which **happened to have no saturated pixels** (max = 234), so all configs looked byte-identical. Repeated on frames 600/720/840, which have highlights (up to 85,022 pixels ≥ 250).
- Determinism: rendering the same frame 3× produced 1–2 pixels differing by 1 LSB (GPU rounding), not byte-identical. So pixel comparisons use a tolerance, not a hash.

## 3. Results per experiment

### 3.1 PNG write cost (`png_probe.py`, 9 samples/config)

| Config | Median | File size | Notes |
|---|---|---|---|
| `compression=15` to ext4 | 1,867 ms | 2.05 MB | current setting |
| `compression=6` | 1,770 ms | 5.94 MB | |
| `compression=1` | 1,766 ms | 5.94 MB | |
| `compression=0` | 1,775 ms | 5.94 MB | |
| `compression=15` to **tmpfs** (`/dev/shm`) | 1,858 ms | — | **does not help** |
| no write (`write_still=False`) | 1,640 ms | — | lower bound |

**Conclusion:** the PNG cost is ~227 ms/frame (median `compression=15` 1,867 ms − no write 1,640 ms) and it is **CPU zlib**, not disk. Writing to RAM does not speed it up. Blender jumps from the maximum zlib level to near-stored between 15 and 6: saves ~97 ms but the file is 2.9× larger (2.05 → 5.94 MB, +7 GB for 1,801 frames). **Not worth it.**

### 3.2 Glare cost (`glare_factorial.py`, bright frame, 9 samples/config)

| Config | Median | Difference vs comp_off |
|---|---|---|
| `comp_off` | 1,658 ms | — |
| `glare LOW` | 1,750 ms | +92 ms |
| `glare MEDIUM` | 1,806 ms | +148 ms |
| `glare HIGH` | 1,942 ms | **+284 ms** |

Pixel comparison vs `HIGH`:

| Config | Max difference | Pixels different | Mean abs |
|---|---|---|---|
| `MEDIUM` | 15 | 74k–142k out of 2.07 M | 0.026–0.053 |
| `LOW` | 34 | 113k–197k | 0.054–0.108 |
| `comp_off` | 41 | 296k–577k | 0.31–0.55 |

**Conclusion:** glare HIGH does change the image (it is not a no-op), but the difference is small and only in emissive areas. `MEDIUM` saves 136 ms/frame (7%) with a maximum deviation of 15/255. This is a **visual** decision, not a numbers decision — a human must look.

### 3.3 Compositor CPU vs GPU (`comp_ab.py`, 18 samples/config, 6 rounds)

| Device | Median | Mean | Min |
|---|---|---|---|
| CPU | 1,936 ms | 1,943 ms | 1,821 ms |
| GPU | 1,949 ms | 1,920 ms | 1,779 ms |

The median difference is 0.7% — **within noise**. Pixels: identical up to 1 LSB.

**Conclusion:** moving the compositor to the GPU does **not** speed things up on this machine. My initial hypothesis ("glare on the CPU is the main cause") was wrong: glare is expensive, but moving it to the GPU does not remove the cost because the 1050 Ti is already the bottleneck in the raster phase. The GPU compositor also adds 98 MB VRAM.

### 3.4 `use_persistent_data` (`anim_ab.py`, 16 frames, `animation=True`)

| Config | s/frame | GPU busy | VRAM hi/lo | VRAM drops >500 MB |
|---|---|---|---|---|
| off | 1.997 | 59.7% | 1,349 / 3 MB | 16 of 16 frames |
| on | 1.918 | 60.5% | 1,349 / 51 MB | 16 of 16 frames |

**Conclusion:** saves ~4% (80 ms/frame), but does **not** stop the VRAM fill-empty cycle. The cause is not rebuilding data between frames, but the per-frame allocation/release cycle of render buffers.

### 3.5 SPP cost (`spp_probe.py`, bright frame, 12 samples/config)

Raster is 74% of the frame budget, so `taa_render_samples` is the biggest lever.

| SPP | Median | Savings vs 16 | PSNR vs SPP=16 |
|---|---|---|---|
| 16 | 1,930 ms | — | — |
| 12 | 1,603 ms | **−327 ms (−17%)** | 45.8–50.5 dB |
| 8 | 1,264 ms | **−666 ms (−34%)** | 42.2–47.1 dB |

PSNR 45+ dB means the difference is practically invisible; that is equivalent to high-end lossy compression. The maximum pixel difference is 51–77/255, only at geometry edges (TAA aliasing). This is a measurement, not a guarantee: human eyes are still needed.

**Conclusion:** this is the biggest lever available without touching the architecture. But SPP also touches **visual quality**, so it remains a human decision — and on a production that has already been rendered, changing it means a full re-render.

### 3.6 Per-frame timeline (`timeline.py`, 3 VRAM samples per phase)

```
frame 1250: total 2.18s | GPU done 1.74s (80%) | CPU tail 0.44s (20%)
frame 1251: total 1.72s | GPU done 1.26s (73%) | CPU tail 0.46s (27%)
frame 1252: total 1.75s | GPU done 1.32s (75%) | CPU tail 0.43s (25%)
frames 1253..1256: same pattern, 72–75% GPU
```

Inside the 0.44 s tail, VRAM is already at 61 MB and the GPU at 0%. This confirms that the tail = compositor + PNG, entirely CPU.

## 4. What cannot be fixed from the pipeline side

The hard limit is the **EEVEE raster itself**: at 16 samples, raster takes 1,436 ms for 1080×1920 on a GTX 1050 Ti. Raster scales almost linearly with SPP (16 → 12 saves 327 ms; 12 → 8 saves 339 ms), so it really is the bottleneck, not overhead that can be removed.

- GPU duty cycle **maximum ~74%** at SPP 16, not 100%.
- The jagged graph will **always** be visible as long as the compositor and PNG are on the CPU.
- "Flattening the GPU load" until the graph is smooth is impossible without changing the render architecture (render to EXR then composite separately, or another engine). That is outside AGENTS.md §5 "do not overhaul the render architecture".

## 5. Recommendations, ordered by impact

| # | Change | Savings | Plate size | Risk | Decision |
|---|---|---|---|---|---|
| 1 | `SPP 16 → 12` | ~327 ms (17%) | same | **visual**; PSNR 46–50 dB | **human review required** |
| 2 | Glare `HIGH` → `MEDIUM` | ~136 ms (7%) | same | **visual**; max diff 15/255 in emissive areas | **human review required** |
| 3 | `use_persistent_data = True` | ~80 ms (4%) | same | low | may be proposed |
| 4 | GPU compositor | 0% | same | +98 MB VRAM | **no** — no evidence of benefit |
| 5 | `compression` 15 → 6 | ~97 ms (5%) | **2.9×** (2.05 → 5.94 MB) | +7 GB disk | **no** — small saving, large cost |
| 6 | PNG → another format (EXR/JPEG) | ~200 ms | changes | changes the encode pipeline | out of scope |

Combination 1+2+3: ~543 ms/frame → 1.40 s/frame → 1,801 frames ≈ **42 minutes** (from 58 minutes). About 28% faster.

**Warning about adding things up:** the numbers above were measured separately and are **not fully additive**. Lowering SPP also shrinks the glare input, so the glare saving may shrink too. The numbers are an optimistic upper bound; re-measure on a real scene with the full combination before trusting this estimate.

Change 3 is mechanical and can be used directly in the next production. Changes 1 and 2 alter **the image**, so they must pass a human still review before use. Changes 4 and 5 are measurably not worth it.

**Important note:** all numbers above come from **one** production and **one** machine. Other scenes with more emissive/transparency may have different proportions. Re-measure 10 frames before a full render.

## 6. What is not claimed

- AI cannot judge whether `glare MEDIUM` still looks "good enough" visually. A 15/255 deviation is a number, not taste.
- The benchmark did not test scenes with volumetrics, motion blur, or ray tracing enabled (this production had `raytracing=False`).
- Timing numbers come from `/tmp` and `nvidia-smi`; background load (Chrome, etc.) was not strictly controlled. Medians over many rounds were used to dampen it.
- No claim that these results apply to other GPUs.
- §1–§6 measure the retired Blender EEVEE path, not the current WebGL renderer. The WebGL numbers in §0 are one production, one machine; re-measure 30 frames (`--range 1-30`) before a full render on different hardware.
