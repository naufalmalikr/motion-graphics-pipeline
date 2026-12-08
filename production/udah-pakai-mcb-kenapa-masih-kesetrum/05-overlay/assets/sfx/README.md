# Local SFX kit

Audio files in this folder are **not committed** (see `template/.gitignore`).
Only this README is committed. Every new production copies this folder via
`run.py --new`.

Default for a new production: no music, with label + punchline SFX. The SFX is
created by `scripts/sfx_default.py` after `words.json` exists; cues can be
edited in `05-overlay/music.json`. Set `SFX_DEFAULT=0` in `job.env` to turn it
off.

All files: WAV 48 kHz mono, 16-bit, peak **−6 dBFS**, already trimmed and
faded 1–30 ms. File names are deliberately descriptive, not the original
names. SHA-256 hash, duration, original title, and source URL are in
`manifest.json`.

| File | Duration | Use | Source | License |
|---|---:|---|---|---|
| `tick-label.wav` | 0.14 s | overlay label tick | Mixkit — *Interface device click* | Mixkit SFX Free License |
| `thump-punch.wav` | 0.30 s | punchline / low impact | Mixkit — *Wood hard hit* | Mixkit SFX Free License |
| `pop-hook.wav` | 0.18 s | hook / reveal | Mixkit — *Explainer video pops whoosh light pop* | Mixkit SFX Free License |
| `whoosh-short.wav` | 0.32 s | short transition | Mixkit — *Fast transition swoosh* | Mixkit SFX Free License |
| `sweep-transition.wav` | 0.68 s | longer transition | Mixkit — *Fast small sweep transition* | Mixkit SFX Free License |
| `servo-move.wav` | 1.42 s | mechanism motion | Mixkit — *Mechanical technology movements* | Mixkit SFX Free License |
| `metal-lock.wav` | 0.38 s | lock / metal click | Mixkit — *Gear metallic lock sound* | Mixkit SFX Free License |
| `type-tick.wav` | 0.16 s | text / number reveal | Mixkit — *Typewriter single mechanical hit* | Mixkit SFX Free License |
| `switch-select.wav` | 0.50 s | select / toggle | Mixkit — *Modern technology select* | Mixkit SFX Free License |
| `click-soft.wav` | 0.10 s | soft UI click | Kenney — *Interface Sounds / click_001* | CC0 1.0 |
| `impact-wood.wav` | 0.26 s | wood impact | Kenney — *Impact Sounds / impactWood_light_001* | CC0 1.0 |
| `impact-metal.wav` | 0.25 s | metal impact | Kenney — *Impact Sounds / impactMetal_light_001* | CC0 1.0 |
| `zap-shock.wav` | 0.38 s | hand-shock accent | generated in-repo (synthetic) | CC0 1.0 (generated) |

Sources:

- Mixkit: <https://mixkit.co/free-sound-effects/> — license
  <https://mixkit.co/license/#sfxFree>. Usable in commercial videos, without
  attribution. **Not** allowed to be redistributed as stock, a template, or
  source files. That is why these files are not committed and must not be put
  into a public package/repo.
- Kenney: <https://kenney.nl/assets/interface-sounds> and
  <https://kenney.nl/assets/impact-sounds> — CC0 1.0,
  <https://creativecommons.org/publicdomain/zero/1.0/>.

If a file is missing (e.g. a fresh clone), fetch it again from the sources
above and trim it as in the table. Do not rename files without updating
`scripts/sfx_default.py` and the docs.

`zap-shock.wav` is the exception: it is synthesized in-repo (50 Hz buzz +
high-passed crackle + micro-impulses, 48 kHz mono, peak −6 dBFS) and carries
CC0 1.0 as generated work. It is not committed, like every other WAV here.
