# AI Judge Protocol

The judge prompts are OpenCode subagents under `.opencode/agents/`. The main
agent dispatches the matching gate judge before Gates 0, 2, and 3. Each judge is
read-only except for writing its own gate JSON file to the `OUTPUT_FILE` path
given by the caller (`production/<slug>/06-output/judge/gate<G>-r<N>.json`), then
replies briefly; the main agent reads and validates that file. Gate 1 (listen to
TTS) and Gate 4 (watch the final film) have no pre-gate judge: they are pure
human listening and watching.

| Agent | Gate | Used for | Output |
|---|---|---|---|
| `judge-gate0` (`judge-gate0.md`) | 0 | pre-gate review before stage 2: narration, facts, storyboard, labels plan, caption, spelling | 6+5 rubric JSON + verdict + confidence |
| `judge-gate2` (`judge-gate2.md`) | 2 | pre-gate review after stage 3: contact sheet, 3–5 stills, `qa-scene.json`, seam | 6+5 rubric JSON + verdict + confidence |
| `judge-gate3` (`judge-gate3.md`) | 3 | pre-gate review after stage 6: labels, timing, caption rules, 3-second preview stills | 6+5 rubric JSON + verdict + confidence |

## Pre-gate judge protocol (Gates 0, 2, 3; default max 5 rounds)

Before presenting Gates 0, 2, and 3 to the human, the main agent runs an internal
review loop:

1. Assemble the gate packet below and run the deciding checks.
2. Choose the next round number `N` (starting at 1; never overwrite an earlier
   round). Rounds 1–5 are the default cap; `N > 5` requires explicit human
   approval. Ensure `production/<slug>/06-output/judge/` exists, and dispatch a
   **fresh gate judge subagent** (`judge-gate0`, `judge-gate2`, or
   `judge-gate3`, matching the gate) with the packet and
   `OUTPUT_FILE: production/<slug>/06-output/judge/gate<G>-r<N>.json`. The judge
   writes only that JSON file and replies `Hasil sudah tertulis di <path>.`
3. The main agent reads the file, validates the JSON, triages findings, and
   delegates fixes to the file owner.
4. Re-run the deciding command, then re-judge. Stop early when there is no new
   actionable finding or no improvement; otherwise stop after round 5 and
   present the open findings to the human. Do not run round 6 or later without
   explicit human approval.
5. Present the latest judge JSON, its `keyakinan_lanjut`, and any open findings
   with the evidence at the gate. The human decides: approve the gate, approve
   the next judge round based on the latest `saran`, or direct a manual
   correction. The judge is advisory; the human still decides.

Rounds beyond 5 are one at a time: the human approves the next round based on
the latest `saran`, then the loop stops and presents to the human again unless
the human explicitly approves more. A manual correction is directed by the
human outside the judge loop; record it in the gate notes and re-run the
deciding check; do not add a judge round unless the human asks.

Every judge JSON must include:

```json
"keyakinan_lanjut": 0
```

`keyakinan_lanjut` is an integer percentage 0–100: confidence that the artifact
is ready to proceed to the human at that gate on the data given. Missing
evidence must lower it and be listed in `masalah`; never invent evidence. It is
not a gate threshold and does not replace `putusan` or the human decision.

Gate packets:

| Gate | Evidence to send | Extra gate context | Judge limitation |
|---|---|---|---|
| 0 | narration (TTS tags removed), `facts.md`, title | `storyboard.md`, `labels.json`, `caption.txt`, `spelling.json`, check output | no `words.json`, audio, or stills yet: `narator`, word-label sync, visual are not scored |
| 2 | contact sheet, 3–5 stills, `qa-scene.json` | `check_parts.py` / `qa_three.py` / `check_loop.py` output | stills, not playback; cannot judge motion feel or audio |
| 3 | `labels.json`, `words.json`, 3-second preview stills | `check_labels.py --strict` output, HyperFrames lint | stills/text; cannot hear or watch playback |

At early gates, placeholders with no file yet are written as `-` or "missing";
the judge must apply the missing-evidence rule (neutral 5 + written limitation,
excluded from averages and verdict) instead of inventing a score. Rounds are
stored as `gate<G>-r<N>.json`. There is no final AI score; Gate 4 is human
watching only.

## Storing the result

- Each round is written directly by the judge subagent to
  `production/<slug>/06-output/judge/gate<G>-r<N>.json` (`G` = 0, 2, or 3;
  `N` = 1, 2, ...; default cap 5, beyond that only with explicit human
  approval). Do not overwrite an earlier round. The judge's chat reply is only
  `Hasil sudah tertulis di <path>.`; the main agent must read and validate the
  file itself.
- `06-output/judge/` is gitignored like the rest of `06-output/`: these are
  local AI working files, not committed artifacts.
- Summarize the rounds and latest `keyakinan_lanjut` in `report.md` under
  Quality gate. The JSON keys `konten`, `teknis`, `masalah`, `saran`, `putusan`,
  `detik`, `perbaikan`, `keyakinan_lanjut`, and the rubric dimension names are
  kept exactly as written in the gate judge subagents.
- Validate the written file before triaging:

```bash
# from the repo root
PROD=production/<slug>
G=3
N=1
python3 -m json.tool "$PROD/06-output/judge/gate$G-r$N.json" > /dev/null \
  && echo "JSON valid: $PROD/06-output/judge/gate$G-r$N.json"
```

## Usage notes

- Do not send the whole video to the judge. A transcript + frames is cheap
  enough and the result is more objective. For stills-based gates, extract 4–6
  frames from different seconds, e.g.:

  ```bash
  ffmpeg -i 06-output/film-final.mp4 \
    -vf "select='eq(n\,30)+eq(n\,150)+eq(n\,300)+eq(n\,450)+eq(n\,600)+eq(n\,750)'" \
    -vsync 0 frame_%02d.jpg
  ```

- Keep every judge round locally in `06-output/judge/` (gitignored). After 10
  films, you have data to see which dimensions correlate most with performance.
- **The AI judge is not the truth.** It is fast, not right. You decide.

## Evidence checklist before scoring

Run this before sending data to the gate judge. If one point is missing, write
it in `masalah`; do not let the judge invent it.

- [ ] **The first 3 seconds** state a daily-life fact the audience knows, then ask the one core question; not a title/logo.
- [ ] **One question** is answered completely; no dangling side stories.
- [ ] **Technical terms** are explained in the same sentence where they appear.
- [ ] **All numbers** are in `facts.md` with the label RESMI/MEDIA/DIMODELKAN.
- [ ] **The caption does not cover the object** and stays in the safe area (check `caption-crops.jpg`).
- [ ] **The loop connects**: the last sentence hangs and is completed by the first sentence.
- [ ] **Loudness** −16 LUFS ±1 and true peak ≤ −1.5 dBTP (from `qa-final.json`), checked by the human at Gate 4.
