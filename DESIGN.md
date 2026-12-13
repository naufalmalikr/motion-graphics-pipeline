# DESIGN — creative contract & visual system

What the film should feel like, and where to change it.

- Hard rules and gates: `AGENTS.md`
- System design: `ARCHITECTURE.md`
- Numeric limits and pitfalls: `docs/RUNBOOK.md`
- Narration prompt: `prompts/NARRATION.md`

## 1. The short-explainer shape

| # | Beat | Job |
|---|---|---|
| 1 | **Known fact** | Sentence 1: a daily-life fact the audience already knows. This is the loop target. |
| 2 | **One question** | Sentence 2: the single core question. Exactly one question mark in the film. |
| 3 | **Cause** | Why it happens. One technical term per sentence, explained in that sentence. |
| 4 | **Mechanism** | How the parts work. Real part names; numbers only when they explain scale. |
| 5 | **Effect** | One sentence the viewer remembers. |
| 6 | **Hanging loop** | Last sentence is deliberately incomplete; sentence 1 completes it on replay. |

The visual loop mirrors the script: the hook object returns in the last beat, and the camera/pose returns to the first frame.

## 2. Narration

| Rule | Value |
|---|---|
| Words | **150–158 words**; hard fail >165 |
| Duration | **58–60 s normal; 60–75 s warn; 75–90 s long (explicit human approval); >90 s fail** |
| Tone | Casual Bahasa Indonesia: `gak`, `kayak`, `bikin`, `cuma`, `pas`, `biar`, `ngatur`, `nurunin` |
| Avoid | `sangat`, `sekali`, `banget`; `hai guys`, `jadi gini`, `oke`, `nah` |
| Structure | fact → question → cause → mechanism → effect → hanging fragment |
| Terms | One technical term per sentence, explained in the same sentence |
| Numbers | Only if they explain scale; every on-screen number is in `facts.md` |
| CTA | No follow/like/subscribe in the narration or film |
| Brand word | `bedah` and derivatives are forbidden (`BRAND_GUARD=1`) |

The narration is a contract, not a suggestion. The human approves the topic, facts, and script at Gate 0.

## 3. Storyboard

`01-research/storyboard.md` is mandatory. One row per beat:

| Field | Must answer |
|---|---|
| SID | Which sentence(s) this beat covers |
| Object | What is on screen |
| Action | What moves, opens, lights up, or changes |
| Role | Why the beat exists in the argument |
| Illustration | The diagram/effect that makes the mechanism readable |
| Camera | Shot size, angle, and one slow move |
| Surroundings | What else is in the frame and where |

Rules:

- The hook object must appear again in the last beat.
- The last beat must mention the camera/pose returning to the first frame.
- `check_storyboard.py --strict` is the Gate 0 tool.
- The storyboard is a writing reference for `02-three/shots/*.js`; the renderer does not read it automatically.

## 4. Visual system — default “metallic studio”

| Surface | Default |
|---|---|
| Plate | Bright silver `#e9ebee` (`COL_BG`, pre-compensated through ACES at `TONE_EXPOSURE = 1.4`); floor is a `ShadowMaterial` plane |
| Caption | Unspoken word bronze `#a97142`, spoken word gold `#e8b923`, 6 px obsidian outline |
| Text | Obsidian `#17181c`; cards are title + description only, no kicker |
| Chips | Metallic, whole word only (`EVAPORATOR`, never `EV`) |
| Camera | Perspective 26° default; one calm move; width is the tight dimension |
| Lighting | Warm key (only shadow caster), cool rim, low fill, hemisphere, `RoomEnvironment` IBL |
| Motion | Cyclic in value **and** velocity; the guard frame must equal frame 1 |
| Safe area | Top 10% and bottom 20% are not for critical text |
| Caption position | `CAPTION_BOTTOM=300` is a human-approved exception; do not change without a still review |

### Colour language

| Colour | Value 0–1 | Meaning |
|---|---|---|
| Red | `(0.82, 0.18, 0.16)` | heat / electricity |
| Blue | `(0.10, 0.35, 0.90)` | magnetism |
| Yellow | `(0.95, 0.85, 0.25)` | this part, right now |
| Green | `(0.15, 0.60, 0.30)` | safe / warm |
| Orange | `(0.95, 0.55, 0.15)` | hotter than it should be |

## 5. Labels & captions

- A label appears only when its anchor word is spoken; not earlier, not later.
- A chip writes the whole word. Never invent an abbreviation.
- Karaoke caption: max **6 words / 34 characters** per block.
- A block never crosses a sentence and never ends on a conjunction/preposition.
- Caption follows `words.json`, not hardcoded seconds.
- `check_labels.py --strict` runs after `words.json` exists and before stage 6.

## 6. Theme changes

The metallic look is **code, not a settings menu**. It lives in three places:

| Layer | File | What changes |
|---|---|---|
| Plate + light | `scripts/three/stage.js` | `COL_BG`, `TONE_EXPOSURE`, key/rim/fill, IBL |
| 3D materials | `production/<slug>/02-blender/author.py`, `02-three/shots/*.js` | metalness, roughness, palette, bloom |
| Overlay | `scripts/overlay_engine.py`, `scripts/overlay_kit.py` | CSS palette, caption, cards, chips |

To change it, ask the agent:

> *“Refactor the visual theme from metallic to &lt;your theme&gt;. Keep the 1080×1920 / 30 fps contract, the karaoke caption, the gates, and the render architecture.”*

Rules for a theme refactor:

1. Change the look, not the pipeline. No new renderer: the plate stays Chrome headless + Three.js WebGL2.
2. Keep the caption mechanism (karaoke, 6 words / 34 characters) and the anchor-driven labels.
3. Keep safe areas. Re-check `CAPTION_BOTTOM` if typography changes.
4. A plate change means re-render stages 3–5; an overlay-only change can rebuild stage 6–7.
5. Measure a still before the full render. Do not hand-tune `COL_BG` without checking the ACES result.
6. Gate 2 and Gate 3 still apply. A theme change does not skip human review.

Good theme directions: paper/cardboard, clay/stop-motion, neon night, blue blueprint, warm wood workshop, flat vector. Pick one and keep it consistent across the film.

## 7. Visual gate checklist

| Gate | Human look |
|---|---|
| **0** | Can you picture every beat? Objects, motion, camera, surroundings, loop? |
| **2** | Contact sheet + 3–5 stills: composition, crop, safe area, seam, colour |
| **3** | Labels at the right word; caption readable and not overlapping |
| **4** | Hook, tempo, loop, numbers, caption, cover — watch twice |

Tools measure numbers and stills. The human judges feel, pace, composition, and whether the loop lands.
