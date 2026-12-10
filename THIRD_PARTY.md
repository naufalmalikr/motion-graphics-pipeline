# Third-party notices

The pipeline code in this repository is MIT-licensed (see `LICENSE`). The
following third-party material keeps its own license and is **not** relicensed
as MIT.

## GSAP

- File: `template/05-overlay/assets/vendor/gsap.min.js` (GSAP 3.15.0).
- License: GreenSock Standard License, not MIT.
- Terms: <https://gsap.com/standard-license>
- The file is bundled only so a new production can render offline. Replace it
  with your own licensed copy if your use is outside those terms.

## OpenRouter documentation

- Files: `tts/openrouter/README.md`, `tts/openrouter/TTS.md`,
  `tts/openrouter/OpenAPI.yaml`.
- Source: <https://openrouter.ai/docs>.
- Terms: <https://openrouter.ai/terms>.
- These are fetched third-party docs kept for reference; the pipeline code does
  not read them. Their redistribution terms are OpenRouter's, not this
  repository's MIT license. Remove them if you do not want to redistribute
  them.

## Node dependencies

See `package-lock.json` and `package.json`. Direct dependencies:

- `three` — MIT.
- `puppeteer-core` — Apache-2.0.

Transitive packages keep their own licenses as resolved in the lock file.

## Python dependencies

See `requirements.txt`. Packages such as `faster-whisper`, `edge-tts`,
`soundfile`, `numpy`, `av`, `pillow`, and the optional `google-cloud-texttospeech`
and `piper-tts` keep their own licenses; installs are not vendored in this
repository.

## Models, audio, and production video

Production 3D models, audio, music, SFX, frames, and videos are not committed.
Each production records the source and license of the assets it downloads in
`01-research/models.json`, `report.md`, and the posting caption. Accepted model
licenses are CC0, CC BY, and Public Domain (see `docs/MODEL3D.md`).

## Example film

- Files: `assets/example-final-video.mp4`, `assets/example-final-cover.jpg`.
- Source: the repository owner's production *"Udah pakai MCB, kenapa masih
  kesetrum?"* (v3, 64.9 s, approved duration exception).
- Purpose: a README demo of the pipeline output. It is not an input asset.
- Copyright: © the repository owner. The film is **not** MIT-licensed; the MIT
  license covers the pipeline code.
- Third-party material inside the film keeps its own license: CC0 3D models
  (see that production's `models.json`) and Mixkit/Kenney SFX. The film is not
  a redistribution of those source assets.
