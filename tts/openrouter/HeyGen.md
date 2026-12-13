# HeyGen Voice via OpenRouter

Technical reference for `POST https://openrouter.ai/api/v1/audio/speech` with
HeyGen models. It covers voices, language, pitch, expressiveness, seed, inline
tags, timestamps, audio formats, pricing, limits, and the usual traps.

- **Last verified:** 2026-12-13
- **Scope:** `heygen/heygen-voice-1`, `heygen/heygen-voice-1-turbo`, and the
  `:free` variant mentioned in OpenRouter's docs.
- **Rule of precedence:** if this document conflicts with the official
  OpenRouter or HeyGen docs, the official docs win. Update the **Sources**
  section and the verification date after re-checking.

The prose is English. Examples use generic Indonesian sentences to
demonstrate `language: "id"`; they are not from a specific video.

---

## 1. Quick summary

| Item | Value |
|---|---|
| Endpoint | `POST https://openrouter.ai/api/v1/audio/speech` |
| Turbo model | `heygen/heygen-voice-1-turbo` |
| Standard model | `heygen/heygen-voice-1` |
| Format via OpenRouter | `pcm` only, 44.1 kHz mono, PCM16 little-endian |
| Speed via OpenRouter | Not available; `speed != 1` can return `400` |
| Pitch/seed/boost | Via `provider.options.heygen` (pass-through; see caveats) |
| Inline tags | Yes, English tags such as `[serious]`, `[pause]` |
| Turbo price | US$4 per 1M characters (OpenRouter, 2026-12-13) |
| Standard price | US$15 per 1M characters (OpenRouter, 2026-12-13) |
| Input limit | 10,000 characters per request |
| Public voices | 24 aliases on OpenRouter |
| Languages | 39, including `id` |

---

## 2. Models and endpoints

### 2.1 Available models

| OpenRouter model | Voices | Notes |
|---|---|---|
| `heygen/heygen-voice-1-turbo` | Public + instant clone | Faster; US$4/1M characters |
| `heygen/heygen-voice-1` | Public + instant + professional clone | US$15/1M characters; supports professional voices |
| `heygen/heygen-voice-1-turbo:free` | Public + instant | Mentioned in OpenRouter docs, but **not listed** by `GET /api/v1/audio/speech/models` on 2026-12-13 (direct lookup returned 404). Do not assume it exists; re-check. |

Notes:

- On the HeyGen direct API, `heygen-voice-1-turbo-free` is a free model with
  **3 generations per workspace**. That is not the same thing as the `:free`
  OpenRouter variant. Do not conflate them.
- `heygen-voice-1-turbo` does not support professional clones. Use
  `heygen/heygen-voice-1` if you need a professional voice.
- On 2026-12-13, OpenRouter did not offer EU in-region routing for HeyGen.

### 2.2 OpenRouter endpoint

```http
POST https://openrouter.ai/api/v1/audio/speech
Authorization: Bearer $OPENROUTER_API_KEY
Content-Type: application/json
```

A successful response is **raw audio bytes**, not JSON, unless you use
`output_delivery: "url"` or `timestamp_granularities`. Errors are always JSON.
Check the HTTP status before writing the body to a file.

---

## 3. Minimal request

```json
{
  "model": "heygen/heygen-voice-1-turbo",
  "input": "Ini contoh kalimat untuk menguji suara Bahasa Indonesia.",
  "voice": "bram",
  "response_format": "pcm",
  "provider": {
    "options": {
      "heygen": {
        "language": "id"
      }
    }
  }
}
```

```bash
curl --fail https://openrouter.ai/api/v1/audio/speech \
  -H "Authorization: Bearer $OPENROUTER_API_KEY" \
  -H "Content-Type: application/json" \
  --output narration.pcm \
  -d '{
    "model": "heygen/heygen-voice-1-turbo",
    "input": "Ini contoh kalimat untuk menguji suara Bahasa Indonesia.",
    "voice": "bram",
    "response_format": "pcm",
    "provider": {"options": {"heygen": {"language": "id"}}}
  }'

ffmpeg -y -f s16le -ar 44100 -ac 1 -i narration.pcm narration.wav
```

Important response headers:

| Header | Value |
|---|---|
| `Content-Type` | `audio/pcm;rate=44100;channels=1` |
| `X-Generation-Id` | Generation ID for tracking/billing |

`response_format: "mp3"` and `response_format: "wav"` are not supported by
HeyGen through OpenRouter; either can return `400`. Use `pcm`.

HeyGen does not support multi-speaker `input` arrays. Send one string and one
voice per request.

Always set `voice` explicitly. OpenRouter may allow a provider default for
HeyGen, but relying on it makes a run non-reproducible.

---

## 4. Voices

### 4.1 The 24 OpenRouter voice aliases

OpenRouter uses first-name aliases, not HeyGen's hex `voice_id`:

`nadine`, `tabitha`, `bram`, `gareth`, `noelle`, `meredith`, `sabrina`,
`lucian`, `weston`, `vincent`, `soren`, `elowen`, `jocelyn`, `marielle`,
`corinne`, `kieran`, `hugh`, `ewan`, `jonah`, `iona`, `cecily`, `simon`,
`felicity`, `rory`.

This list came from
`GET /api/v1/audio/speech/models/heygen/heygen-voice-1-turbo` on 2026-12-13.
OpenRouter publishes IDs only, not tone, gender, or accent descriptions.

### 4.2 Voice styles (third-party mirror)

The style grouping below is useful for shortlisting, but it is **not an
official source**. Audition voices in the HeyGen playground before committing
to one.

| Style | Voices |
|---|---|
| Bright & Energetic | Corinne, Ewan, Iona, Jocelyn |
| Upbeat & Lively | Felicity, Marielle, Rory, Sabrina |
| Calm & Gentle | **Bram**, Nadine, Simon |
| Warm & Friendly | Cecily, Kieran, Weston |
| Conversational & Easygoing | Gareth, Lucian, Tabitha |
| Warm & Soothing | Elowen, Noelle |
| Firm & Measured | Hugh, Soren |
| Clear & Professional | Jonah |
| Serious & Composed | Meredith |
| Thoughtful & Clear | Vincent |

Gender mirror (also third-party): female = Nadine, Tabitha, Elowen, Jocelyn,
Marielle, Corinne, Noelle, Iona, Cecily, Felicity, Meredith, Sabrina; male =
Jonah, Soren, Vincent, Lucian, Kieran, Hugh, Bram, Ewan, Simon, Weston, Gareth,
Rory.

**Important for Indonesian narration:** the 24 public voices are
English-native according to the style/gender mirror above; check
`language`/`locale` in the HeyGen API to confirm. `language: "id"` makes a voice
speak Indonesian, but it does not guarantee a native Indonesian accent. Accent
and pronunciation must be judged by a human at Gate 1. If the accent does not
work, the options are: try another voice, change the narrator, or clone an
Indonesian voice (requires permission and a human decision).

### 4.3 Previews and the official voice list

- HeyGen playground: <https://platform.heygen.com/models/heygen-voice>
- HeyGen API (requires `X-Api-Key`):
  `GET https://api.heygen.com/v3/models/audio/voices?type=public&limit=50`
- Each public voice includes `voice_id`, `name`, `language`, `gender`,
  `locale`, `tags`, `preview_audio_url`, and `status`.
- Available filters: `language`, `locale`, `gender`, `age`, `tags`, `query`.
- Example:
  `GET /v3/models/audio/voices?type=public&language=en&gender=male&tags=Deep`

### 4.4 Voice cloning (brief)

OpenRouter supports `input_references` for stateless voice cloning. For HeyGen,
OpenRouter documents `heygen/heygen-voice-1` with one `input_audio` reference
(WAV/MP3; only the first 3 minutes are used) and an optional `image_url` scene
image. This reference covers public voices; cloning is out of scope. Do not
clone a voice without the speaker's permission and a human decision.

---

## 5. Language

- Field: `provider.options.heygen.language`
- Format: lowercase ISO 639-1 code, such as `id`, `en`, `ja`.
- Regional codes such as `id-ID`, `en-US`, or `pt-BR` can return `400`; send
  the base code.
- If `language` is set, HeyGen speaks that language and **does not** verify
  that the text matches it. A wrong language produces the wrong accent.
- If `language` is omitted, HeyGen detects it from the text. For a run,
  set `id` explicitly.
- The direct HeyGen API returns a `Content-Language` header. OpenRouter's
  documented response headers are only `Content-Type` and `X-Generation-Id`,
  so do not rely on `Content-Language` through OpenRouter.
- 39 languages are supported, including `ar`, `bg`, `ca`, `cs`, `da`, `de`,
  `el`, `en`, `es`, `fa`, `fi`, `fr`, `he`, `hi`, `hr`, `hu`, **`id`**, `it`,
  `ja`, `ko`, `mk`, `ms`, `nl`, `pl`, `pt`, `ro`, `ru`, `sk`, `sl`, `sr`, `sv`,
  `ta`, `th`, `tl`/`fil`, `tr`, `uk`, `vi`, `zh`. The full list is in the
  HeyGen source below.

---

## 6. Prosody controls

All fields below are sent through:

```json
"provider": {
  "options": {
    "heygen": {
      "language": "id",
      "...": "..."
    }
  }
}
```

OpenRouter forwards provider options to HeyGen. However, the **OpenRouter model
card does not list** `pitch_shift`, `pitch_variance`, `expressiveness_boost`, or
`seed`; these are pass-through fields to the HeyGen API. Treat them as
changeable and re-test after provider updates.

| Field | Range / default | Via OpenRouter | Notes |
|---|---|---|---|
| `language` | ISO 639-1; `id` | Officially documented | Always set explicitly in each run |
| `pitch_shift` | -4..+4 semitones; default 0 | Pass-through; **verified locally** | Negative = deeper, positive = higher |
| `pitch_variance` | 0.5..2.0; default 1.0 | Pass-through; request 200, effect not separately measured | 1.0 preserves the voice's default variation |
| `expressiveness_boost` | 0.0..1.0; default 1.0 | Pass-through; request 200, perceptual effect not judged | Public/instant voices only; professional rejects it |
| `seed` | 0..4294967295; default random | Pass-through; **verified locally** | Best effort; same seed helps A/B tests |
| `speed` | 0.75..1.25 on the direct API | **Not supported** via OpenRouter | `speed != 1` can return `400`; use `atempo` post-processing |
| `instructions` | string | **No effect** on HeyGen | Use inline tags |
| `apply_text_normalization` | `auto`/`on`/`off` | Not documented via OpenRouter | Direct HeyGen API only |

### 6.1 `pitch_shift`

- Unit: semitones.
- Range: -4 to +4.
- Default: 0.
- Effect: shifts the voice's fundamental pitch. -1 is slightly deeper; -4 is
  very deep; +4 is higher.
- Local verification on 2026-12-13: `pitch_shift: -4` produced a median F0 of
  **91.7 Hz**, `+4` produced **129.7 Hz**, baseline about **103.9 Hz**
  (autocorrelation estimate, not a perceptual judgment).

### 6.2 `pitch_variance`

- Range: 0.5 to 2.0.
- Default: 1.0 = the voice's default pitch variation.
- Lower = flatter/more monotone; higher = more variation.
- Not separately measured here. Do not claim an effect without a
  listening test.

### 6.3 `expressiveness_boost`

- Range: 0.0 to 1.0.
- Default: 1.0.
- 0.0 = plainest reading; 1.0 = fullest emphasis, pitch movement, and rhythm.
- Public and instant voices only. Professional voices reject the field.
- **Automatically disabled** when `text` contains any tag other than `[pause]`.
  So `[serious] ...` plus `expressiveness_boost: 0.7` does not actually apply
  the boost. This is a common trap.
- Fair A/B: keep voice, model, text, punctuation, and language identical; change
  only the boost.

### 6.4 `seed`

- Range: 0 to 4294967295.
- Omitted: random seed, so the same request gives a new take.
- Set: HeyGen tries to repeat the same result. **Best effort**, not a
  bit-identical guarantee.
- Local verification: the same seed, same text, and `pitch_shift` -4 vs +4
  produced identical duration **4.989 s**; the audio differed because of pitch.
- Use seed for pitch/boost A/B tests, not to lock a final take forever.

### 6.5 `speed`

- Direct HeyGen API: 0.75 to 1.25.
- OpenRouter: **no speed control**. OpenRouter's docs state that `speed != 1`
  for HeyGen can return `400`.
- Without provider speed control, the remaining lever is post-processing with
  ffmpeg `atempo`, which preserves pitch.
- Do not smuggle `speed` into the OpenRouter payload; use `atempo` or move to
  the direct HeyGen API (an architecture change that needs a human decision).

### 6.6 `instructions` and SSML

- `instructions` has no effect on HeyGen through OpenRouter. Use tags instead.
- `<break time="0.5s"/>` is only for professional voices on the direct HeyGen
  API. Instant voices and all Turbo models can return `400` for `<break>`.
- `[pause]` is the supported way to add a pause on Turbo/instant voices.

---

## 7. Inline tags

### 7.1 Basic rules

- A tag is an **English** word/phrase in square brackets: `[serious]`,
  `[calm]`, `[pause]`, `[whispers]`, `[sighs]`.
- **There are no closing tags.** Do not write `[/serious]` or
  `[end whispers]`. A span ends when the next span tag appears, or after about
  17 seconds / 233 English characters.
- Write tags in lowercase exactly as HeyGen lists them. `[serious]` is valid;
  `[Very Serious]` is not.
- Put a **space after the tag**: `[serious] AC ...`. Without a space, the
  parser can merge the tag with the first word and corrupt it. Local test:
  `[serious]AC ...` corrupted the first words.
- One tag per position. Do not stack tags: `[angry] [whispers]` is invalid.
- Tags are not spoken. Other bracketed text is usually not spoken either; do
  not rely on that behavior.
- Tags count toward the 10,000-character limit and are billed as input.
- Public/instant voices perform tags; professional clones do not.
- For stronger/weaker emotion: `[slightly sad]`, `[extremely angry]` (only for
  allowed Feeling/Tone tags).

### 7.2 Span vs moment tags

| Type | Examples | Effect |
|---|---|---|
| Span (emotion/delivery/scenario) | `[serious]`, `[calm]`, `[slowly]`, `[like a news anchor]` | Changes the text **after** the tag until the next span tag / ~17 seconds |
| Moment | `[pause]`, `[hesitates]`, `[laughs]`, `[sighs]`, `[clears throat]` | One pause/sound at that position; delivery continues unchanged |

`[pause]` is special: it is the only tag that does **not** disable
`expressiveness_boost`. Every other tag disables it.

### 7.3 Common tags

| Category | Examples |
|---|---|
| Emotion | `[happy]`, `[sad]`, `[angry]`, `[excited]`, `[nervous]`, `[frustrated]`, `[surprised]`, `[scared]`, `[sarcastic]`, `[warm]`, `[serious]`, `[calm]`, `[on the verge of tears]`, `[deadpan, dry humor]` |
| Delivery | `[whispers]`, `[softly]`, `[shouts]`, `[deep voice]`, `[trembling voice]`, `[stammers]`, `[sings]`, `[slowly]`, `[quickly]`, `[pause]`, `[hesitates]`, `[enunciating clearly]`, `[monotone]`, `[breathy]`, `[low voice]`, `[high voice]` |
| Acoustic event | `[laughs]`, `[chuckles]`, `[giggles]`, `[sighs]`, `[gasps]`, `[sobs]`, `[sniffles]`, `[coughs]`, `[clears throat]`, `[groans]`, `[scoffs]`, `[hmm]` |
| Scenario | `[as if sharing a secret]`, `[like a sports commentator]`, `[like reading a bedtime story]`, `[talking to a small child]`, `[like a news anchor]` |

There are **201 tags** in total. The full list and audio samples are at
<https://developers.heygen.com/docs/voices/heygen-voice-audio-tags>.

### 7.4 Correct example

```text
[serious] Ini kalimat pertama. [pause] Ini kalimat kedua.
```

- `[serious]` lasts until the next span tag or about 17 seconds.
- The `[pause]` tag adds a brief pause; it does not close `[serious]`.
- No `[/serious]`.

Incorrect example:

```text
[serious]Ini kalimat pertama.[/serious] [pause] ...
```

- No space after `[serious]` -> the first word can be corrupted.
- `[/serious]` is not a tag; it is not spoken, but it adds a pause and can
  disrupt rhythm.
- Local test: the closing-tag form lost a word and added an unnecessary
  pause.

### 7.5 Interaction with `expressiveness_boost`

| Text | `expressiveness_boost` |
|---|---|
| No tags | Applied |
| `[pause]` only | Applied |
| `[serious]`, `[calm]`, `[slowly]`, any other tag | **Not applied** |

If you need boost, do not use span tags. If you need `[serious]`, shape the
delivery through the voice/tag choice instead of boost.

### 7.6 Duration cost

Tags are not spoken, but span tags can slow delivery. In local tests on a
12-word Indonesian sentence, adding `[serious]` plus two `[pause]` tags
stretched the clip from about 4.9 s to about 5.7 s. Treat that as an
order-of-magnitude warning, not a contract: measure the full narration after
TTS, and do not assume tags are free.

---

## 8. Word/character timestamps

OpenRouter can return timestamps directly from HeyGen. They are more reliable
for word splitting than ASR, but the timings must be adjusted if the audio is
later trimmed or tempo-changed.

### 8.1 Request

```json
{
  "model": "heygen/heygen-voice-1-turbo",
  "input": "Ini contoh kalimat untuk menguji suara Bahasa Indonesia.",
  "voice": "bram",
  "response_format": "pcm",
  "output_delivery": "url",
  "timestamp_granularities": ["word"],
  "provider": {"options": {"heygen": {"language": "id"}}}
}
```

Important:

- Set `response_format: "pcm"` explicitly. Without it, a timed request defaults
  to MP3; HeyGen does not support MP3 through OpenRouter and can return `400`.
- `output_delivery: "url"` returns JSON with `url`, `expires_at`, `media_type`,
  `words`, and `characters`.
- Without `output_delivery: "url"`, a timed response can be inline JSON with
  base64 audio.
- The URL is a bearer link and expires within 24 hours.
- Buffered timed responses are capped at roughly 10 MiB of decoded audio.
  HeyGen does not support SSE timestamps, so for a long narration test the cap
  or split the input. Do not assume `output_delivery: "url"` removes the cap.
- HeyGen returns timestamps as **buffered JSON**, not SSE.

### 8.2 Example response

```json
{
  "url": "https://...",
  "expires_at": 1797199027,
  "media_type": "audio/pcm;rate=44100;channels=1",
  "words": [
    {"text": "Kata", "start": 0.0, "end": 0.4},
    {"text": "contoh", "start": 0.45, "end": 0.9},
    {"text": "pertama.", "start": 0.95, "end": 1.4}
  ],
  "characters": null
}
```

Notes:

- `text` keeps punctuation (`"pertama."`).
- The timestamps above are illustrative; the real response timing depends on
  the voice and the submitted text.
- If tags are added to the input, timestamps follow the submitted text. The
  direct HeyGen API includes tag characters in `original_characters`; strip
  tags before building captions.

---

## 9. Audio format, delivery, and streaming

| Item | OpenRouter + HeyGen |
|---|---|
| Format | `pcm` only; 44.1 kHz mono; PCM16 little-endian |
| Default response | Raw bytes (`audio/pcm`) |
| `output_delivery: "url"` | JSON + signed URL (24 hours) |
| `timestamp_granularities` | Buffered JSON; requires `response_format: "pcm"` |
| `stream_format: "sse"` | Not used for HeyGen timestamps; OpenRouter documents buffered JSON, not SSE |
| Headers | `Content-Type`, `X-Generation-Id` |

The direct HeyGen API differs: without `output_format`, `/v3/models/audio/tts`
returns a 44.1 kHz mono WAV; `output_format` can select PCM/MP3/μ-law/A-law and
sample rate. Through OpenRouter, we are limited to PCM.

---

## 10. Pricing and limits

### 10.1 OpenRouter pricing (2026-12-13)

| Model | Price |
|---|---:|
| `heygen/heygen-voice-1-turbo` | US$4 / 1M characters |
| `heygen/heygen-voice-1` | US$15 / 1M characters |

Pricing is provider pass-through with no OpenRouter markup. Tags count as
characters and are billed. Check the model page before budgeting:
<https://openrouter.ai/heygen/heygen-voice-1-turbo> and
<https://openrouter.ai/heygen/heygen-voice-1>.

### 10.2 Technical limits

- `input`: 1-10,000 characters.
- Public voices: 24 aliases.
- Languages: 39.
- Tags: 201; counted toward the character limit.
- Direct HeyGen: 30 requests/minute per member by default; OpenRouter has its
  own rate limits.
- Buffered timestamps: roughly 10 MiB of audio; longer audio can error.
- Signed URLs: valid for up to 24 hours.
- EU in-region routing: not available for HeyGen via OpenRouter on 2026-12-13.
- Direct HeyGen Turbo Free: 3 free generations per workspace; the OpenRouter
  `:free` variant is not verified (see §2.1).

---

## 11. Errors and retry

OpenRouter returns JSON errors, not audio. Check the status before writing a
file.

| HTTP | Meaning | Action |
|---|---|---|
| `400` | Invalid parameter, unsupported format, `speed != 1`, wrong language, or bad tag/text | Fix the payload; do not retry blindly |
| `401` | Missing/invalid API key | Check `.env` |
| `402` | Out of credits | Add credits; do not retry |
| `403` | Spend limit/key disabled | Check the account |
| `404` | Unknown model | Check the model ID |
| `429` | Rate limited | Back off; honor `Retry-After` when present |
| `502` | Upstream HeyGen failure | Retry with backoff |
| `503` | Inference busy | Retry with backoff |

For `429`, do not spam. Use exponential backoff. In a run there is one
narration request; a network failure is not a reason to add takes without
approval.

---

## 12. Sources and cross-check

### 12.1 Primary sources

| Source | URL | Used for |
|---|---|---|
| OpenRouter TTS guide | <https://openrouter.ai/docs/guides/overview/multimodal/tts> | Request parameters, provider options, HeyGen section, timestamps, output |
| OpenRouter Create Speech API | <https://openrouter.ai/docs/api/api-reference/tts/create-speech> | `provider.options` schema, `output_delivery`, `timestamp_granularities`, 10 MiB cap |
| OpenRouter Turbo model page | <https://openrouter.ai/heygen/heygen-voice-1-turbo> | US$4/1M price, endpoint, errors |
| OpenRouter standard model page | <https://openrouter.ai/heygen/heygen-voice-1> | US$15/1M price |
| OpenRouter speech models API | <https://openrouter.ai/api/v1/audio/speech/models> | Voice list and parameters (auth required) |
| HeyGen TTS | <https://developers.heygen.com/docs/voices/heygen-voice-speech> | Request fields, 10k chars, 39 languages, Turbo Free, output, tags |
| HeyGen Generate Speech reference | <https://developers.heygen.com/docs/reference/generate-model-speech> | `seed`, `speed`, `pitch_shift`, `pitch_variance` ranges |
| HeyGen Audio Tags | <https://developers.heygen.com/docs/voices/heygen-voice-audio-tags> | 201 tags, span/moment, 17 s/233 chars, no closing tags, boost interaction |
| HeyGen Expressiveness | <https://developers.heygen.com/docs/voices/heygen-voice-expressiveness-boost> | 0.0-1.0 scale, default 1.0 |
| HeyGen Models | <https://developers.heygen.com/docs/models/heygen-voice> | `heygen-voice-1`, turbo, turbo-free; professional vs instant |
| HeyGen Voices | <https://developers.heygen.com/docs/voices/overview> | Public voice list, filters, previews |
| HeyGen Changelog | <https://developers.heygen.com/docs/changelog> | Seed/pitch for instant clones (Nov 2026), audio tags |

### 12.2 Third-party mirrors (not official)

- Runware, "Choosing a public voice" (2026-10-23):
  <https://runware.ai/docs/models/heygen-voice-1-0/guides/public-voices> —
  voice style grouping.
- CreativeClaw / Blyth AI — gender, accent, and style mirrors.

Use these only for shortlisting. The official source is the HeyGen
playground/API.

### 12.3 Quick checks when docs change

```bash
# Voice list and parameters (requires OPENROUTER_API_KEY)
curl -s https://openrouter.ai/api/v1/audio/speech/models/heygen/heygen-voice-1-turbo \
  -H "Authorization: Bearer $OPENROUTER_API_KEY" |
  jq '.output_modalities[0].supported_parameters.voice.values'
```

- [ ] Does `GET /api/v1/audio/speech/models/heygen/heygen-voice-1-turbo` still
      return 24 voices and the same parameters?
- [ ] Are the model pages still US$4/US$15 per 1M characters?
- [ ] Is `heygen/heygen-voice-1-turbo:free` still 404, or now available?
- [ ] Does HeyGen still support 39 languages and `language: "id"`?
- [ ] Are `pitch_shift` -4..+4, `pitch_variance` 0.5..2.0, and `seed`
      0..4294967295 still correct?
- [ ] Is `speed` still unsupported via OpenRouter?
- [ ] Are there still 201 tags, no closing tags, and a ~17 s/233-char span?
- [ ] Is `[pause]` still the only tag that preserves `expressiveness_boost`?
- [ ] Does the timestamp response still look like
      `{words:[{text,start,end}]}`, and does it still require
      `response_format: "pcm"`?
- [ ] Is the buffered timestamp cap still ~10 MiB?
- [ ] Test pitch -4 vs +4 with the same seed; if F0 does not change, the
      `provider.options.heygen` pass-through has changed.
- [ ] Update **Last verified** at the top.

---

## 13. Document change log

| Date | Change |
|---|---|
| 2026-12-13 | Initial document; based on OpenRouter docs, HeyGen docs, and local pitch/timestamp checks |
| 2026-12-14 | Removed video-specific tag notes, local verification records, and pipeline integration notes; examples are generic. |
