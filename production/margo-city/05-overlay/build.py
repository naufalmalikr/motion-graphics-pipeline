#!/usr/bin/env python3
"""Overlay for the drone tour of Margo City.

Content only. The karaoke caption, metallic CSS, GSAP timeline, label timing,
and seam closing live in `scripts/overlay_engine.py`; the progress bar primitive
lives in `scripts/overlay_kit.py`.

What this production adds on top of the caption:

- a progress bar at the top (the only element in the top safe margin);
- all 10 labels from `01-research/labels.json`: the headline MARGO CITY and
  nine chips (SEJAK 2006, 9,2 HEKTAR, MAHKOTA 40 METER, PERLUASAN 2021,
  200+ TENANT · 41.000 M², 2.200+ SLOT MOBIL, 1.000+ SLOT MOTOR, 3 MUSHOLLA,
  DETOS) — timing comes from the spoken anchor word, never a hardcoded second;
- no cards, no hardcoded anchor times, no invented abbreviations, and no
  example UI.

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

    chunks = oe.make_chunks(word, max_word=context.max_word,
                            max_char=context.max_char)
    caps = oe.caption_clips(chunks, total)

    tl = oe.Timeline()

    # Progress bar: the only element that lives in the top safety margin.
    base = ok.progress_bar(total, tl, loop=True)

    # Labels: data-driven, anchored to the spoken word. Text, order, style,
    # duration, and colour all come from 01-research/labels.json.
    labels = oe.label_clips(None, C, total, production=context.production)
    for clip in labels.clips:
        tl.slide_in(f"#{clip.id}", clip.start, dur=0.32, scale=0.96)
        tl.out(f"#{clip.id}", clip.end - 0.18)

    caption_html = oe.caption_html(caps, tl)

    # Fade every content element before the last video frame so N -> 1 is a
    # clean step (the scene renders N+1; the guard has no overlay).
    oe.loop_out(tl, total)

    content = [base, labels.html, caption_html]
    # Keep the headline inside the platform left/right insets (120 px) as well.
    css = oe.base_css(context.caption_bottom) + (
        "\n.headline { left: 120px; width: 840px; }\n"
    )
    html_out = oe.html_document(total, css, content, tl.lines)
    return oe.Result(
        html_out,
        {clip.id: clip.start for clip in labels.clips},
        chunks,
        caps,
    )


def main(argv=None):
    return oe.run(build, argv=argv, description=__doc__)


if __name__ == "__main__":
    main()
