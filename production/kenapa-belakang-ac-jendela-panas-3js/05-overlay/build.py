#!/usr/bin/env python3
"""Overlay for "Kenapa belakang AC jendela panas?"

Content only. The karaoke caption, metallic CSS, GSAP timeline, label timing,
and seam closing live in `scripts/overlay_engine.py`; the card/chip/progress
primitives live in `scripts/overlay_kit.py`.

What this production adds on top of the caption:

- a progress bar at the top (the only element in the top safe margin);
- the label plan from `01-research/labels.json` (two headlines, four part
  chips) — timing comes from the spoken anchor word, never a hardcoded second;
- one small explanatory card on the indoor beat (S06), because the narration
  says "memindahkan panas", and one on the final beat, because the closing
  sentence reframes the whole film. Both are text-only; nothing here repeats
  a number that is not in `facts.md`.

Usage:
    python production/<slug>/05-overlay/build.py --production production/<slug>
"""

import sys
from pathlib import Path


def _find_repo(start: Path) -> Path:
    for p in [start, *start.parents]:
        if (p / "scripts" / "overlay_engine.py").is_file():
            return p
    raise SystemExit("ERROR: scripts/overlay_engine.py not found.")


REPO_ROOT = _find_repo(Path(__file__).resolve().parent)
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import cues as cue_mod  # noqa: E402
import overlay_engine as oe  # noqa: E402
import overlay_kit as ok  # noqa: E402


def build(context: "oe.Context") -> "oe.Result":
    word = context.word
    total = context.total

    words_path = context.production / "04-audio" / "words.json"
    script_path = context.production / "04-audio" / "script.json"
    C = cue_mod.Cues(
        words_path=words_path,
        script_path=script_path if script_path.is_file() else None,
    )

    # --- timing from the spoken word, not from guessed seconds -------------
    cues = {
        "s01": C.sentence("S01"),
        "s02": C.sentence("S02"),
        "s05": C.sentence("S05"),
        "s06": C.sentence("S06"),
        "s07": C.sentence("S07"),
        "s08": C.sentence("S08"),
        "s11": C.sentence("S11"),
        "s13": C.sentence("S13"),
        "s14": C.sentence("S14"),
        "s15": C.sentence("S15"),
        "end": C.sentence("S15", end=True),
    }

    chunks = oe.make_chunks(word, max_word=context.max_word,
                            max_char=context.max_char)
    caps = oe.caption_clips(chunks, total)

    tl = oe.Timeline()

    # Progress bar: the only element that lives in the top safety margin.
    base = ok.progress_bar(total, tl, loop=True)

    # --- labels: data-driven, anchored to the spoken word -----------------
    labels = oe.label_clips(None, C, total, production=context.production)
    for clip in labels:
        tl.slide_in(f"#{clip.id}", clip.start, dur=0.32, scale=0.96)

    # --- one explanatory card on the "it moves heat" beat -----------------
    # The card belongs to S05–S06 ("it moves heat from inside to outside").
    # It must be gone BEFORE the cutaway cut at S07, otherwise its last 0.35 s
    # sits on top of the new diagram and covers the discharge pipe: that is
    # part of why the loop read as cluttered from ~21 s.
    card_start = cues["s05"] - 0.15
    card_end = min(total - 0.4, cues["s07"] - 0.10)
    card_block = ok.text_card(
        "card-pindah", max(0.2, card_start), card_end, "paper", 560, 250,
        title="Memindahkan panas.",
        description="Dingin di kamar = panas yang sudah dibawa keluar.",
    )
    tl.slide_in("#card-pindah", max(0.2, card_start), dur=0.45, scale=0.97)
    tl.out("#card-pindah", card_end - 0.2)

    # --- one closing card that states the answer -------------------------
    close_start = cues["s14"] + 0.15
    close_end = min(total - 0.25, cues["end"] + 0.30)
    close_block = ok.text_card(
        "card-loop", close_start, close_end, "dark", 560, 250,
        title="Pompa panas.",
        description="Bukan mesin pembuat dingin, tapi pemindah panas.",
    )
    tl.slide_in("#card-loop", close_start, dur=0.45, scale=0.97)

    caption_html = oe.caption_html(caps, tl)

    # Fade every content element before the last video frame so N -> 1 is a
    # clean step (the scene renders N+1; the guard has no overlay).
    oe.loop_out(tl, total)

    content = [
        base,
        oe.dark_layer(total) if False else "",
        labels.html,
        card_block,
        close_block,
        caption_html,
    ]
    content = [block for block in content if block]

    css = oe.base_css(context.caption_bottom)
    html_out = oe.html_document(total, css, content, tl.lines)
    return oe.Result(html_out, cues, chunks, caps)


def main(argv=None):
    return oe.run(build, argv=argv, description=__doc__)


if __name__ == "__main__":
    main()
