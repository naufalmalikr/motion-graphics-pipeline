#!/usr/bin/env python3
"""overlay_engine.py — HyperFrames overlay engine with no production content.

The engine holds what every film shares:

- the base metallic CSS: silver/bronze/gold palette, metal cards, metal chips,
  karaoke caption, and progress bar;
- the karaoke caption: bronze glyphs with an obsidian outline; a spoken word
  turns gold. `make_chunks` (max words/characters, sentence-safe),
  `caption_clips`, and `caption_html` write the fade + per-word highlight;
- chips write the full word (no invented abbreviation); the type auto-sizes to
  fit on one line (`chip_font_size`);
- labels from data: `load_labels`, `anchor_time`, and `label_clips` read
  `01-research/labels.json` (text, anchor, offset, duration, style). There is
  no hardcoded label mapping in `build.py`; a missing `labels.json` fails hard;
- the GSAP timeline (`Timeline.slide_in`, `.out`, `.add`), the seam closing
  (`loop_out`), and HTML document assembly (`html_document`);
- production loading: `load_jobcfg`, `load_content`, `duration_plate`,
  `run` (CLI parser + writes `05-overlay/index.html`).

The production default shows only a progress bar at the top of the frame.

Film content lives in `production/<slug>/05-overlay/build.py`:

    import overlay_engine as oe

    def build(context):
        tl = oe.Timeline()
        chunks = oe.make_chunks(context.word)
        caps = oe.caption_clips(chunks, context.total)
        content = [oe.progress(), oe.caption_html(caps, tl)]
        css = oe.base_css(context.caption_bottom)
        return oe.Result(
            oe.html_document(context.total, css, content, tl.lines),
            {}, chunks, caps,
        )

    if __name__ == "__main__":
        oe.run(build, description=__doc__)

This module **must not** call `production_root()` at import time: the engine
must be importable without a production folder (used by unit tests and
`--help`). The `align_captions` import is also deferred because that module
reads the production folder when imported.
"""

import argparse
import contextlib
import html
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobcfg import load as load_jobcfg  # noqa: E402
from prodpaths import REPO_ROOT, production_root  # noqa: E402

WIDTH, HEIGHT = 1080, 1920

# Metallic palette (sRGB) — one source for the base CSS and content.
SILVER = "#e9ebee"        # ground / page, bright silver
SILVER_2 = "#f4f5f7"      # top of silver card / bright metal
SILVER_3 = "#c9cdd4"      # bottom of silver card / lines
OBSIDIAN = "#17181c"      # primary text, caption outline
OBSIDIAN_2 = "#24262c"    # base of dark card
OBSIDIAN_3 = "#0d0e11"    # dark end of card
STEEL = "#8a9099"         # mid metallic grey
BRONZE = "#a97142"        # progress bar base / unspoken caption word
BRONZE_DEEP = "#7a4e2b"   # dark end of progress / bronze chip
BRONZE_LIGHT = "#d0a06a"  # progress bar sheen
GOLD = "#e8b923"          # gold sheen base / spoken caption word
GOLD_BRIGHT = "#ffd75e"   # `.headline .hl` / `.stamp` only (bright gold)
GOLD_DEEP = "#b8860b"     # dark end of the gold gradient
MUTED = "#5b5f67"         # secondary text when allowed

# Short aliases for tokens used by the CSS and the theme helpers.
# GREEN/BLUE have no metallic counterpart; do not use them in new content.
INK = OBSIDIAN
GROUND = SILVER
PAPER = SILVER_2
DARK = OBSIDIAN_2
HOT = BRONZE
HL = GOLD  # spoken-caption alias (.hl/.stamp use GOLD_BRIGHT)
GREEN = "#128a4e"
BLUE = "#1a4fd6"

# Karaoke caption colour contract: bronze = not yet spoken, gold = spoken.
# The order is deliberate; do not flip it back per production.
CAPTION_UNSPOKEN = BRONZE
CAPTION_SPOKEN = GOLD

# Overlay position (px from the frame edge). job.env can override it via
# CAPTION_BOTTOM.
CAPTION_BOTTOM = 300

# Seam event 50 ms before the end: the last video frame (30 fps) is already
# clean of overlay content and the progress bar is empty. The scene itself
# makes the N -> 1 motion smooth; there is no still-frame loop here.
LOOP_EKOR = 0.05

# Critical-text safe area limits (percent of frame height). Shared by the
# safe-area report here and `overlay_kit.safe_area()`.
SAFE_TOP_PCT = 0.10
SAFE_BOTTOM_PCT = 0.20

# HTML block separator inside <div id="root">.
PEMISAH = "\n      "


# ------------------------------------------------------------
# Util
# ------------------------------------------------------------
def esc(text_2: str) -> str:
    return html.escape(text_2, quote=False)


def duration_plate(path: Path) -> float | None:
    """Video file duration via ffprobe; None if it is missing or fails."""
    path = Path(path)
    if not path.exists():
        return None
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)],
            capture_output=True, text=True,
        )
    except OSError:
        return None
    if result.returncode != 0:
        return None
    try:
        return float(result.stdout.strip())
    except ValueError:
        return None


@contextlib.contextmanager
def _production_active(production: Path):
    """Force production_root() temporarily while importing align_captions.

    `align_captions` calls `production_root()` when imported. If the engine is
    used from outside the production folder (run.py from the repo root, unit
    tests), that import would stop. The old environment is restored afterwards.
    """
    import prodpaths

    old_env = os.environ.get("MGP_PRODUCTION")
    old_fn = prodpaths.production_root
    os.environ["MGP_PRODUCTION"] = str(production)
    prodpaths.production_root = lambda: Path(production)
    try:
        yield
    finally:
        prodpaths.production_root = old_fn
        if old_env is None:
            os.environ.pop("MGP_PRODUCTION", None)
        else:
            os.environ["MGP_PRODUCTION"] = old_env


def phrase_time(word: list[dict], phrase: str, production: Path | None = None):
    """Start time of a phrase in the word list (see align_captions)."""
    ctx = _production_active(Path(production)) if production else contextlib.nullcontext()
    with ctx:
        from align_captions import phrase_time as _find
        return _find(word, phrase)


def load_content(production: Path) -> tuple[list[dict], str]:
    """Read the production narration + words.json; exit with a clear message
    if either is missing."""
    production = Path(production)
    narration_path = production / "01-research" / "narration.txt"
    words_path = production / "04-audio" / "words.json"

    if not words_path.exists():
        sys.exit(f"ERROR: {words_path} does not exist. Run stage 2 first.")
    if not narration_path.exists():
        sys.exit(f"ERROR: {narration_path} does not exist.")

    with _production_active(production):
        from align_captions import load
        word, narration = load(narration_path, words_path)

    if not word:
        sys.exit("ERROR: narration is empty.")
    return word, narration


# ------------------------------------------------------------
# Karaoke caption
# ------------------------------------------------------------
SENTENCE_END = re.compile(r"[.!?…][\"'”’)\]]*$")
# Words that must not END a caption block: the reader would hang on them.
CONJ = {"dan", "tapi", "jadi", "sehingga", "karena", "sementara", "lalu",
        "atau", "padahal", "justru"}
PREP = {"di", "ke", "dari", "pada", "dalam", "untuk", "dengan", "oleh",
        "sebagai", "tanpa", "sampai", "seperti", "antara", "setelah",
        "sebelum"}


def _word_core(word: str) -> str:
    """Lower-case word without trailing punctuation."""
    return re.sub(r"[^\w]+$", "", word).lower()


def _block_text(segment) -> str:
    return " ".join(w["word"] for w in segment)


def _fits(segment, max_word, max_char) -> bool:
    return len(segment) <= max_word and len(_block_text(segment)) <= max_char


def split_sentences(word):
    """Split the word list at . ! ? … (tolerant of trailing quotes)."""
    out, cur = [], []
    for w in word:
        cur.append(w)
        if SENTENCE_END.search(w["word"]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _may_end(segment) -> bool:
    """A block may not end on a conjunction or preposition."""
    if len(segment) == 1:
        return True
    return _word_core(segment[-1]["word"]) not in CONJ | PREP


def _pause_before(words, j) -> float:
    """Silence before words[j] in seconds (0.0 at a sentence start)."""
    if j <= 0 or j >= len(words):
        return 0.0
    return max(0.0, words[j]["start"] - words[j - 1]["end"])


def _block_cost(words, i, j, target) -> float:
    """Lower is better: balanced length, real pauses, natural openers."""
    segment = words[i:j]
    cost = (len(_block_text(segment)) - target) ** 2
    cost -= 90 * min(0.5, _pause_before(words, j))
    if j < len(words) and words[j - 1]["word"].endswith(","):
        cost -= 26
    first = _word_core(segment[0]["word"])
    if first in CONJ:
        cost -= 18
    elif first in PREP:
        cost += 8
    return cost


def _split_sentence(sentence, max_word, max_char):
    """Balanced split of one sentence; never crosses a sentence boundary."""
    if _fits(sentence, max_word, max_char):
        return [sentence]
    n = len(sentence)
    inf = float("inf")

    # Fewest blocks that respect the limits and the "no dangling word" rule.
    fewest = [inf] * (n + 1)
    fewest[0] = 0
    for j in range(1, n + 1):
        for i in range(j):
            if fewest[i] < inf and _fits(sentence[i:j], max_word, max_char) \
                    and _may_end(sentence[i:j]):
                fewest[j] = min(fewest[j], fewest[i] + 1)
    blocks = fewest[n]
    if blocks == inf:                 # a single word is longer than max_char
        return [[w] for w in sentence]

    target = len(_block_text(sentence)) / blocks
    cost = [[inf] * (blocks + 1) for _ in range(n + 1)]
    back = [[None] * (blocks + 1) for _ in range(n + 1)]
    cost[0][0] = 0
    for b in range(1, blocks + 1):
        for j in range(1, n + 1):
            for i in range(j):
                if cost[i][b - 1] == inf:
                    continue
                segment = sentence[i:j]
                if not _fits(segment, max_word, max_char) \
                        or not _may_end(segment):
                    continue
                candidate = cost[i][b - 1] + _block_cost(sentence, i, j, target)
                if candidate < cost[j][b]:
                    cost[j][b] = candidate
                    back[j][b] = i
    out, j = [], n
    for b in range(blocks, 0, -1):
        i = back[j][b]
        if i is None:
            return [[w] for w in sentence]
        out.append(sentence[i:j])
        j = i
    return list(reversed(out))


def make_chunks(word, max_word=6, max_char=34):
    """Split the narration into caption blocks.

    One sentence is never merged into the next, and a block never ends on a
    conjunction or preposition, so the caption cannot read as "...AC di" /
    "jendela". Within a sentence the split is balanced by character count and
    prefers a real pause in `words.json` or a comma.
    """
    return [block for sentence in split_sentences(word)
            for block in _split_sentence(sentence, max_word, max_char)]


def caption_clips(chunks, total_duration):
    """Turn word blocks into (index, start, end, html span, words)."""
    blocks = []
    for i, ch in enumerate(chunks):
        start = max(0.0, ch[0]["start"] - 0.05)
        next_start = (chunks[i + 1][0]["start"] - 0.02
                      if i + 1 < len(chunks) else total_duration)
        end = min(next_start, ch[-1]["end"] + 0.24)
        end = max(end, start + 0.7)
        spans = []
        for w in ch:
            offset = max(0.0, w["start"] - start)
            spans.append(
                f'<span data-t="{offset:.2f}">{esc(w["word"])}</span>'
            )
        blocks.append((i, start, end, " ".join(spans), ch))
    return blocks


def caption_html(caps, tl, spoken_color=CAPTION_SPOKEN) -> str:
    """Caption block HTML + fade animation and per-word karaoke highlight.

    The base caption text is `CAPTION_UNSPOKEN` = bronze (see `base_css`);
    a word changes to `spoken_color` (default `CAPTION_SPOKEN` = gold) once
    it has been spoken. The word lights up as it is read.
    """
    part = []
    for i, start, end, spans, ch in caps:
        part.append(
            f'<div id="cap{i}" class="clip caption" data-start="{start:.2f}" '
            f'data-duration="{max(0.2, end - start):.2f}" data-track-index="8">{spans}</div>'
        )
        tl.add(
            f'tl.fromTo("#cap{i}", {{opacity:0, y:26}}, '
            f'{{opacity:1, y:0, duration:0.22, ease:"power2.out"}}, {start:.2f});'
        )
        tl.add(
            f'tl.to("#cap{i}", {{opacity:0, y:-14, duration:0.18}}, '
            f'{max(start + 0.25, end - 0.18):.2f});'
        )

    # per-word karaoke
    tl.add(f'''
      document.querySelectorAll(".caption span").forEach(el => {{
        const offset = parseFloat(el.dataset.t);
        const clip = el.closest(".clip");
        const mulai = parseFloat(clip.dataset.start);
        tl.to(el, {{color: "{spoken_color}", duration: 0.01}}, mulai + offset);
      }});
    ''')
    return "".join(part)


# ------------------------------------------------------------
# GSAP timeline
# ------------------------------------------------------------
class Timeline:
    """A collection of JS lines; joined with spaces when the document is built."""

    def __init__(self):
        self.lines: list[str] = []

    def add(self, js: str) -> "Timeline":
        self.lines.append(js)
        return self

    def slide_in(self, cell, start_2, dur=0.45, y=26, scale=None,
                 ease="power2.out") -> "Timeline":
        if scale is None:
            self.add(
                f'tl.fromTo("{cell}", {{opacity:0, y:{y}}}, '
                f'{{opacity:1, y:0, duration:{dur}, ease:"{ease}"}}, {start_2:.2f});'
            )
        else:
            self.add(
                f'tl.fromTo("{cell}", {{opacity:0, y:{y}, scale:{scale}}}, '
                f'{{opacity:1, y:0, scale:1, duration:{dur}, ease:"{ease}"}}, {start_2:.2f});'
            )
        return self

    def out(self, cell, finished, dur=0.3, y=-16) -> "Timeline":
        self.add(
            f'tl.to("{cell}", {{opacity:0, y:{y}, duration:{dur}, '
            f'ease:"power2.in"}}, {max(0.0, finished - dur):.2f});'
        )
        return self

    def __len__(self) -> int:
        return len(self.lines)

    def __iter__(self):
        return iter(self.lines)


# ------------------------------------------------------------
# HTML: pieces shared by every film
# ------------------------------------------------------------
# Chip label sizes by character count: full words, one line, no abbreviation.
CHIP_SIZES = ((6, 46), (9, 38), (12, 31), (15, 26))
CHIP_MIN_SIZE = 22


def chip_font_size(text_2: str) -> int:
    """Font px for a chip label: shorter word, bigger type."""
    n = len(text_2)
    for limit, size in CHIP_SIZES:
        if n <= limit:
            return size
    return CHIP_MIN_SIZE


def chip(text_2, color, ink="#ffffff", *, size=None):
    """One metal chip: one full word, auto-sized to fit on one line.

    There is no letter/sub pair any more: an invented abbreviation such as
    "EV" teaches the viewer nothing. Write the whole word and let the type
    shrink to fit.
    """
    px = int(size) if size is not None else chip_font_size(text_2)
    return (
        f'<div class="chip" style="--chip:{color};--chip-ink:{ink};'
        f'font-size:{px}px">{esc(text_2)}</div>'
    )


def headline(id_, start, end, content, top=220, size=76, color=INK):
    return (
        f'<div id="{id_}" class="clip headline" data-start="{start:.2f}" '
        f'data-duration="{max(0.2, end - start):.2f}" data-track-index="3" '
        f'style="top:{top}px;font-size:{size}px;color:{color};">{content}</div>'
    )


def card(id_, start, end, theme, top, height, inner):
    return (
        f'<div id="{id_}" class="clip card {theme}" data-start="{start:.2f}" '
        f'data-duration="{max(0.2, end - start):.2f}" data-track-index="2" '
        f'style="top:{top}px;height:{height}px;">{inner}</div>'
    )


def final_card(id_, start, end, theme, left, inner):
    return (
        f'<div id="{id_}" class="clip card final-card {theme}" '
        f'data-start="{start:.2f}" data-duration="{max(0.2, end - start):.2f}" '
        f'data-track-index="2" style="left:{left}px;top:1120px;'
        f'width:450px;height:275px;">{inner}</div>'
    )


# ------------------------------------------------------------
# Labels from data (01-research/labels.json)
# ------------------------------------------------------------
LABEL_STYLES = ("chip", "headline")
LABEL_END = "END"  # special anchor_end: end of film (total)

_SID_RE = re.compile(r"^(S\d{1,3})(?:\s+(.*))?$", re.IGNORECASE)


@dataclass(frozen=True)
class LabelClip:
    """One label that already has absolute times."""

    id: str
    text: str
    style: str
    anchor: str
    anchor_end: str | None
    start: float
    end: float

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class LabelSet:
    """Result of `label_clips`: HTML ready to paste + the time of each label."""

    clips: tuple[LabelClip, ...]
    html: str
    path: Path | None

    def __len__(self) -> int:
        return len(self.clips)

    def __iter__(self):
        return iter(self.clips)


def anchor_time(cues, anchor: str, total: float):
    """Absolute time for a label anchor.

    Accepted forms:

    - ``"S12"`` → start of sentence S12 (`cues.sentence`);
    - ``"S12 tiga subpiksel"`` → word/phrase inside S12 (`cues.T`);
    - ``"END"``/``"TOTAL"`` → end of the film (`total`);
    - any other text → cross-SID phrase (`cues.phrase`).

    A missing anchor still fails hard via `Cues` (CueError).
    """
    if anchor is None:
        raise ValueError("label anchor must not be empty")
    text_2 = str(anchor).strip()
    if not text_2:
        raise ValueError("label anchor must not be empty")
    if text_2.upper() in (LABEL_END, "TOTAL", "$END"):
        return float(total)

    m = _SID_RE.match(text_2)
    if m:
        sid = m.group(1).upper()
        word = (m.group(2) or "").strip()
        if not word:
            return float(cues.sentence(sid))
        return float(cues.T(sid, word))
    return float(cues.phrase(text_2))


def load_labels(title_labels=None, production=None):
    """Read labels from a path/dict/list; return a dict with ``labels``.

    ``None`` means look for ``<production>/01-research/labels.json``. If that
    file is missing, this function **fails hard** (``FileNotFoundError``):
    every production must have a ``labels.json``.
    """
    path = None
    if isinstance(title_labels, (str, os.PathLike)):
        path = Path(title_labels)
    elif title_labels is None and production is not None:
        path = Path(production) / "01-research" / "labels.json"

    if path is not None and path.is_file():
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        labels = data.get("labels") if isinstance(data, dict) else data
        if not isinstance(labels, list):
            raise ValueError(f"{path}: the 'labels' key must be a list")
        return {"labels": labels, "path": path}

    if isinstance(title_labels, dict):
        labels = title_labels.get("labels")
        if not isinstance(labels, list):
            raise ValueError("the labels object must have a 'labels' key (list)")
        return {"labels": labels, "path": None}
    if isinstance(title_labels, list):
        return {"labels": title_labels, "path": None}

    raise FileNotFoundError(path or "labels.json")


def _label_html(clip: LabelClip, data: dict) -> str:
    """HTML for one label according to its ``style`` (no animation)."""
    if clip.style == "headline":
        return headline(
            clip.id, clip.start, clip.end, esc(clip.text),
            top=int(data.get("top", 220)),
            size=int(data.get("size", 76)),
            color=data.get("color", INK),
        )
    if clip.style == "chip":
        color_2 = data.get("color", HOT)
        ink = data.get("ink", "#ffffff")
        left_2 = int(data.get("left", 70))
        top_2 = int(data.get("top", 318))
        # `size` in a chip label is the font px; a headline keeps its old
        # meaning (the headline font size).
        name_2 = str(data.get("name") or clip.text)
        size_2 = data.get("size")
        return (
            f'<div id="{clip.id}" class="clip label-chip" '
            f'data-start="{clip.start:.2f}" '
            f'data-duration="{max(0.2, clip.end - clip.start):.2f}" '
            f'data-track-index="6" style="position:absolute;left:{left_2}px;'
            f'top:{top_2}px;z-index:36;">'
            f"{chip(name_2, color_2, ink, size=size_2)}</div>"
        )
    raise ValueError(
        f"unsupported label style: {clip.style!r} "
        f"(choose {', '.join(LABEL_STYLES)})"
    )


def label_clips(title_labels, cues, total, *, production=None,
                id_prefix="lbl") -> LabelSet:
    """Build overlay labels from ``labels.json``.

    ``title_labels`` may be a path, a dict ``{"labels": [...]}``, a list, or
    ``None`` (look for ``01-research/labels.json`` in the production folder).
    ``cues`` is a `cues.Cues` object (or a content adapter) used to resolve
    ``anchor``/``anchor_end``; a missing anchor fails hard. ``total`` is used
    for the special ``END`` anchor and the end-of-film limit.

    Schema for one label::

        {"text": "SUBPIKSEL", "anchor": "S12 tiga subpiksel",
         "offset": 0.0, "duration": 1.5, "style": "headline"}

    - ``anchor`` is required: sentence SID, ``SID word``, phrase, or ``END``.
    - ``anchor_end`` is optional: marks the next cue; when present, the label
      ends there (unless ``duration`` is also given).
    - ``duration`` is optional: label length in seconds.
    - ``offset`` is optional: shift the start/end from the anchor (seconds).
    - ``style``: ``chip`` or ``headline``.

    There is no label mapping in build.py: text, order, timing, and style all
    come from data. Enter/exit animation stays the content's job (loop over
    ``clips``), so GSAP timing is not hidden inside the engine.
    """
    if cues is None:
        raise ValueError("label_clips needs cues to resolve anchors")
    if total is None:
        total = getattr(cues, "dur", 0.0)
    production = production or getattr(cues, "produksi", None)

    data = load_labels(title_labels, production)
    clips: list[LabelClip] = []
    part: list[str] = []

    for i, lab in enumerate(data["labels"]):
        if not isinstance(lab, dict):
            raise ValueError(f"label #{i} must be a JSON object, not "
                             f"{type(lab).__name__}")
        text_2 = str(lab.get("text", "")).strip()
        if not text_2:
            raise ValueError(f"label #{i} has no 'text'")
        anchor = str(lab.get("anchor", "")).strip()
        if not anchor:
            raise ValueError(f"label #{i} ({text_2!r}) has no 'anchor'")
        anchor_end = lab.get("anchor_end")
        if anchor_end is not None:
            anchor_end = str(anchor_end).strip() or None

        style = str(lab.get("style", "headline")).strip().lower()
        if style not in LABEL_STYLES:
            raise ValueError(
                f"label {text_2!r}: unsupported style {style!r} "
                f"(choose {', '.join(LABEL_STYLES)})"
            )

        offset = float(lab.get("offset", 0.0) or 0.0)
        duration = lab.get("duration")
        duration = None if duration in (None, "") else float(duration)

        start_2 = anchor_time(cues, anchor, total) + offset
        if anchor_end:
            end_cue = anchor_time(cues, anchor_end, total) + offset
            end_2 = start_2 + duration if duration is not None else end_cue
        elif duration is not None:
            end_2 = start_2 + duration
        else:
            raise ValueError(
                f"label {text_2!r}: fill in 'anchor_end' or 'duration'"
            )
        if end_2 <= start_2:
            raise ValueError(
                f"label {text_2!r}: end {end_2:.2f}s <= start {start_2:.2f}s"
            )

        clip = LabelClip(
            id=f"{id_prefix}{i}",
            text=text_2,
            style=style,
            anchor=anchor,
            anchor_end=anchor_end,
            start=start_2,
            end=end_2,
        )
        clips.append(clip)
        part.append(_label_html(clip, lab))

    return LabelSet(
        clips=tuple(clips),
        html="".join(part),
        path=data.get("path"),
    )


def progress():
    """Progress bar markup: track + fill, no channel label."""
    return '<div id="progress" class="progress"><div id="progress-fill"></div></div>'


def dark_layer(total):
    """Full-frame dark layer; its opacity is set by the content timeline."""
    return (
        f'<div id="dim-dark" class="clip dim-dark" data-start="0" '
        f'data-duration="{total:.2f}" data-track-index="1"></div>'
    )


def loop_out(tl, total, *, fade=0.22):
    """Fade content out and clear the progress bar before the last video frame.

    The seam event sits at ``total - 0.05`` on purpose, not ``total - 1/fps``:
    the last 30 fps frame (2.9667 s for a 3 s film) must already be clear of
    caption/cards and the progress bar. The fade starts at
    ``max(0, loop_at - fade)`` and ends at ``loop_at``, so the last caption
    word is not cut off.

    Frame N+1 (guard) does not enter the video and has no overlay elements.
    The progress tween from ``progress_bar(..., loop=True)`` is already done
    before ``loop_at``, so one ``tl.set`` is enough to clear the bar on the
    last frame.
    """
    total = float(total)
    loop_at = max(0.0, total - LOOP_EKOR)
    start_2 = max(0.0, loop_at - max(0.0, float(fade)))
    duration_2 = max(0.0, loop_at - start_2)

    tl.add(
        f'tl.to(".caption, .card, .headline, .chips-row, .stamp", '
        f'{{opacity:0, duration:{duration_2:.2f}, ease:"power2.in"}}, {start_2:.2f});'
    )
    tl.add(f'tl.set("#progress-fill", {{scaleX:0}}, {loop_at:.2f});')


# ------------------------------------------------------------
# Music/SFX audio for the preview (P2-3)
# ------------------------------------------------------------
def _cues_preview(production: Path):
    """Production cues for SFX anchors/ducking; None when words.json is missing."""
    import cues as cue_mod

    words = Path(production) / "04-audio" / "words.json"
    if not words.is_file():
        return None
    script = Path(production) / "04-audio" / "script.json"
    return cue_mod.Cues(
        words_path=words,
        script_path=script if script.is_file() else None,
    )


def audio_overlay(overlay_dir: Path, total: float, *,
                  allow_missing: bool = False):
    """`(html, js)` for music/SFX, or None when music.json is missing.

    Without `05-overlay/music.json`, this function changes nothing: the HTML
    written stays byte-identical to the pre-P2-3 version. `js` uses GSAP
    `volume` so the preview (`npx hyperframes preview`) hears the music drop
    while the narration speaks — the same ducking as `scripts/music.py`
    during finalization, just an audio approximation (not the final mix).
    """
    overlay_dir = Path(overlay_dir)
    path = overlay_dir / "music.json"
    if not path.is_file():
        return None

    import music

    data = music.validate(music.load(path), overlay_dir.parent,
                          allow_missing=allow_missing)

    cues = None
    if data["music"] or any(e.get("anchor") for e in data["sfx"]):
        try:
            cues = _cues_preview(overlay_dir.parent)
        except (music.MusikError, ValueError):
            if any(e.get("anchor") for e in data["sfx"]):
                raise
            print("⚠️  words.json does not exist yet: static ducking preview.",
                  file=sys.stderr)

    sfx = music.resolve_sfx(data, cues, duration=total)

    clip_html: list[str] = []
    clip_js: list[str] = []

    music_data = data["music"]
    if music_data:
        volume = 10 ** (float(music_data["gain_db"]) / 20)
        ducked = 10 ** ((float(music_data["gain_db"])
                         + float(music_data["ducking_db"])) / 20)
        duration_out = max(0.0, total - float(music_data["fade_out"]))
        clip_html.append(
            f'<audio id="musik-bed" class="clip" '
            f'src="{html.escape(music_data["file"], quote=True)}" '
            f'data-start="0" data-duration="{total:.2f}" '
            f'data-track-index="2" preload="auto"></audio>'
        )
        step = [
            f'bed.volume = {volume:.4f};',
            f'tl.fromTo(bed, {{volume:0}}, {{volume:{volume:.4f}, '
            f'duration:{float(music_data["fade_in"]):.3f}, ease:"none"}}, 0);',
        ]
        if float(music_data["fade_out"]) > 0:
            step.append(
                f'tl.to(bed, {{volume:0, duration:{float(music_data["fade_out"]):.3f}, '
                f'ease:"none"}}, {duration_out:.2f});'
            )
        intervals = music.speech_intervals(cues, total)
        for a, b in intervals:
            step.append(
                f'tl.to(bed, {{volume:{ducked:.4f}, duration:0.15}}, {a:.2f});'
            )
            step.append(
                f'tl.to(bed, {{volume:{volume:.4f}, duration:0.25}}, {b:.2f});'
            )
        clip_js.append(
            '(() => { const bed = document.getElementById("musik-bed");'
            ' if (!bed) return; ' + " ".join(step) + ' })();'
        )

    for i, entry in enumerate(sfx, start=1):
        old = duration_plate(Path(entry["path"])) or 1.0
        clip_html.append(
            f'<audio id="sfx-{i}" class="clip" '
            f'src="{html.escape(entry["file"], quote=True)}" '
            f'data-start="{float(entry["start"]):.2f}" data-duration="{old:.2f}" '
            f'data-track-index="2" preload="auto"></audio>'
        )

    if not clip_html:
        return None
    return "\n      ".join(clip_html), " ".join(clip_js)


def insert_audio(document: str, audio_html: str, audio_js: str = "") -> str:
    """Insert the `<audio>` after the plate and the ducking JS before the
    timeline is stored.

    The anchors are literal strings from `html_document`; if not found, the
    document is returned as-is with a warning (do not break valid HTML).
    """
    if not audio_html:
        return document

    anchor_2 = "muted playsinline></video>"
    pos = document.find(anchor_2)
    if pos < 0:
        print("⚠️  audio overlay: </video> anchor not found; skipped.",
              file=sys.stderr)
        return document
    pos += len(anchor_2)
    document = document[:pos] + "\n      " + audio_html + document[pos:]

    if audio_js:
        anchor_js = 'window.__timelines["main"] = tl;'
        pos = document.find(anchor_js)
        if pos < 0:
            print("⚠️  audio overlay: timeline anchor not found; "
                  "ducking JS skipped.", file=sys.stderr)
        else:
            document = (document[:pos] + audio_js + "\n      "
                       + document[pos:])
    return document


# ------------------------------------------------------------
# Base CSS
# ------------------------------------------------------------
def base_css(caption_bottom=CAPTION_BOTTOM, extra=""):
    """Metal house-style CSS + `extra` (content CSS) before the caption.

    `extra` is written before the `.caption` rules on purpose so the karaoke
    caption style (bronze base + gold spoken word + obsidian outline, no card)
    cannot be overridden by ordinary content CSS.
    """
    return f'''
      :root {{
        --ground: {GROUND};
        --silver: {SILVER};
        --silver-2: {SILVER_2};
        --silver-3: {SILVER_3};
        --ink: {INK};
        --obsidian: {OBSIDIAN};
        --obsidian-2: {OBSIDIAN_2};
        --obsidian-3: {OBSIDIAN_3};
        --paper: {PAPER};
        --dark: {DARK};
        --steel: {STEEL};
        --bronze: {BRONZE};
        --bronze-deep: {BRONZE_DEEP};
        --bronze-light: {BRONZE_LIGHT};
        --gold: {GOLD};
        --gold-bright: {GOLD_BRIGHT};
        --gold-deep: {GOLD_DEEP};
        --hl: {HL};
        --hot: {HOT};
        --caption-unspoken: {CAPTION_UNSPOKEN};
        --caption-spoken: {CAPTION_SPOKEN};
        --hot-ink: {BRONZE_DEEP};
        --muted: {MUTED};
        --font: Lato, "Liberation Sans", Arial, sans-serif;
        --mono: "DejaVu Sans Mono", "Liberation Mono", monospace;
      }}
      * {{ margin:0; padding:0; box-sizing:border-box; }}
      html, body {{ width:{WIDTH}px; height:{HEIGHT}px; overflow:hidden; background:var(--ground); font-family:var(--font); }}
      #root {{ width:100%; height:100%; position:relative; overflow:hidden; background:var(--ground); }}
      .plate {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
      .dim-dark {{ position:absolute; inset:0; background:#08080a; opacity:0; pointer-events:none; }}
      .progress {{ position:absolute; left:0; top:0; width:100%; height:6px; background:rgba(13,14,17,.18); z-index:40; }}
      #progress-fill {{ width:100%; height:100%; background:linear-gradient(90deg, var(--bronze-deep) 0%, var(--bronze) 42%, var(--bronze-light) 76%, var(--bronze) 100%); box-shadow:inset 0 1px 0 rgba(255,255,255,.45), 0 0 12px rgba(169,113,66,.35); transform-origin:left center; }}
      .headline {{ position:absolute; left:70px; width:940px; font-weight:900; line-height:.98; letter-spacing:-2px; color:var(--obsidian); z-index:12; }}
      .headline .hl {{ color:var(--obsidian); background:linear-gradient(180deg, var(--gold-bright) 0%, var(--gold) 58%, var(--gold-deep) 100%); padding:0 14px 4px; border-radius:12px; -webkit-box-decoration-break:clone; box-decoration-break:clone; box-shadow:inset 0 2px 0 rgba(255,255,255,.55), inset 0 -3px 0 rgba(0,0,0,.18); }}
      .headline .box, .final-line .box {{ background:var(--gold-bright); color:var(--obsidian); padding:0 12px; border-radius:12px; }}
      .card {{ position:absolute; left:60px; width:960px; border-radius:36px; padding:38px 46px; z-index:10; isolation:isolate; overflow:hidden; }}
      .card.paper {{ background:linear-gradient(180deg, rgba(255,255,255,.92) 0%, rgba(255,255,255,0) 24%), linear-gradient(160deg, var(--silver-2) 0%, var(--silver) 56%, var(--silver-3) 100%); color:var(--obsidian); border:1px solid rgba(23,24,28,.18); box-shadow:inset 0 3px 0 rgba(255,255,255,.92), inset 0 -4px 0 rgba(23,24,28,.10), 0 34px 80px rgba(23,24,28,.18); }}
      .card.steel {{ background:linear-gradient(180deg, rgba(255,255,255,.45) 0%, rgba(255,255,255,0) 24%), linear-gradient(160deg, #aab0b8 0%, var(--steel) 52%, #626973 100%); color:var(--silver-2); border:1px solid rgba(255,255,255,.32); box-shadow:inset 0 3px 0 rgba(255,255,255,.55), inset 0 -4px 0 rgba(0,0,0,.30), 0 34px 80px rgba(23,24,28,.24); }}
      .card.dark {{ background:linear-gradient(180deg, rgba(255,255,255,.14) 0%, rgba(255,255,255,0) 18%), linear-gradient(160deg, var(--obsidian-2) 0%, var(--obsidian) 56%, var(--obsidian-3) 100%); color:var(--silver); border:1px solid rgba(255,255,255,.14); box-shadow:inset 0 2px 0 rgba(255,255,255,.20), inset 0 -4px 0 rgba(0,0,0,.50), 0 34px 90px rgba(0,0,0,.36); }}
      .counter-label {{ font-family:var(--mono); font-size:20px; letter-spacing:3px; opacity:.62; margin-bottom:8px; }}
      .title {{ font-size:42px; font-weight:900; letter-spacing:-1px; line-height:1.02; }}
      .description {{ margin-top:14px; font-size:32px; font-weight:500; line-height:1.3; opacity:.86; max-width:820px; }}
      .note {{ font-family:var(--mono); font-size:20px; letter-spacing:.5px; opacity:.68; line-height:1.4; }}
      .chips-row {{ position:absolute; left:70px; top:340px; width:940px; display:flex; flex-wrap:wrap; justify-content:center; align-items:center; gap:14px; padding:14px 16px; border-radius:34px; background:linear-gradient(180deg, var(--silver-2) 0%, var(--silver) 55%, var(--silver-3) 100%); border:1px solid rgba(23,24,28,.16); box-shadow:inset 0 3px 0 rgba(255,255,255,.9), inset 0 -4px 0 rgba(23,24,28,.12), 0 24px 50px rgba(23,24,28,.14); z-index:14; }}
      .chip {{ --chip:{STEEL}; --chip-ink:#ffffff; display:inline-flex; align-items:center; justify-content:center; height:96px; padding:0 28px; border-radius:22px; white-space:nowrap; color:var(--chip-ink); font-weight:900; line-height:1; letter-spacing:-.5px; background:linear-gradient(180deg, rgba(255,255,255,.62) 0%, rgba(255,255,255,.14) 20%, rgba(0,0,0,.08) 56%, rgba(0,0,0,.34) 100%), var(--chip); border:1px solid rgba(255,255,255,.24); box-shadow:inset 0 3px 0 rgba(255,255,255,.65), inset 0 -5px 0 rgba(0,0,0,.35), 0 18px 36px rgba(23,24,28,.18); text-shadow:0 1px 2px rgba(0,0,0,.22); }}
      .label-chip .chip {{ height:110px; padding:0 34px; border-radius:26px; }}
      .stamp {{ position:absolute; left:50%; top:760px; transform:translateX(-50%) rotate(-7deg); background:linear-gradient(180deg, var(--gold-bright) 0%, var(--gold) 58%, var(--gold-deep) 100%); color:var(--obsidian); font-size:56px; font-weight:900; letter-spacing:-1px; padding:16px 30px; border-radius:18px; z-index:16; box-shadow:inset 0 2px 0 rgba(255,255,255,.55), inset 0 -3px 0 rgba(0,0,0,.18), 0 14px 34px rgba(0,0,0,.2); }}
''' + extra + f'''      /* 6px total stroke = 3px outside the glyph: the bright-silver plate
         needs the heavier obsidian outline for the caption to stay readable. */
      .caption {{ position:absolute; left:80px; right:80px; bottom:{caption_bottom}px; background:none; border:0; padding:0; color:var(--caption-unspoken); font-size:50px; font-weight:700; line-height:1.26; text-align:center; z-index:30; -webkit-text-stroke: 6px var(--obsidian); paint-order: stroke fill; text-shadow:0 4px 16px rgba(23,24,28,.45); }}
      .caption span {{ display:inline-block; margin:0 5px; }}
    '''


# ------------------------------------------------------------
# Document
# ------------------------------------------------------------
def html_document(total, css, content: list[str], js: list[str]) -> str:
    """Assemble the HyperFrames `index.html` from CSS, content blocks, and JS lines."""
    return f'''<!doctype html>
<html lang="id">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width={WIDTH}, height={HEIGHT}" />
    <script src="assets/vendor/gsap.min.js"
            onerror="this.onerror=null;this.src='https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js'"></script>
    <style>{css}</style>
  </head>
  <body>
    <div id="root"
         data-composition-id="main"
         data-start="0"
         data-duration="{total:.2f}"
         data-width="{WIDTH}"
         data-height="{HEIGHT}">
      <video class="plate clip" id="plate" src="assets/plate.mp4"
             data-start="0" data-duration="{total:.2f}"
             data-track-index="0" muted playsinline></video>
      {PEMISAH.join(content)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
      {" ".join(js)}
      window.__timelines["main"] = tl;
      tl.seek(0);
    </script>
  </body>
</html>
'''


# ------------------------------------------------------------
# CLI + production loading
# ------------------------------------------------------------
@dataclass(frozen=True)
class Context:
    """Everything content needs to build one overlay."""

    production: Path
    overlay_dir: Path
    configuration: dict
    word: list[dict]
    narration: str
    total: float
    caption_bottom: int
    max_word: int
    max_char: int
    argument: argparse.Namespace | None = None


@dataclass
class Result:
    """`build(context)` result; the engine writes the file and prints the report."""

    html: str
    cues: dict
    chunks: list = field(default_factory=list)
    caps: list = field(default_factory=list)


def _root_production(production=None, arg_production=None) -> Path:
    if production is not None:
        return Path(production).resolve()
    if arg_production:
        p = Path(arg_production)
        return p.resolve() if p.is_absolute() else (REPO_ROOT / p).resolve()
    return production_root()


def parser_cli(description: str | None = None) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=description or "Build HyperFrames overlay for one production.",
    )
    parser.add_argument(
        "--production", metavar="DIR",
        help="Production folder (default: MGP_PRODUCTION or the current folder)",
    )
    parser.add_argument("--chunk", type=int, default=None,
                        help="maximum words per caption block "
                             "(default: job.env CAPTION_MAX_WORDS)")
    parser.add_argument("--caption-bottom", type=int, default=None, metavar="PX",
                        help="caption bottom edge distance from the bottom "
                             "of the frame (default: job.env CAPTION_BOTTOM)")
    return parser


def report_safe_area(caption_bottom: int) -> None:
    """Print the caption position and a simple safe-zone verdict (not a gate)."""
    bottom_pct = caption_bottom / HEIGHT * 100
    limit_bottom = HEIGHT * SAFE_BOTTOM_PCT

    print(f"→ Caption bottom: {caption_bottom}px ({bottom_pct:.1f}% of frame height)")
    print("   Approximate TikTok/Reels safe zone: top 10% "
          f"({HEIGHT * SAFE_TOP_PCT:.0f}px) + bottom 20% ({limit_bottom:.0f}px).")

    if caption_bottom < 180:
        print(f"   WARNING: caption {caption_bottom}px < 180px — the caption's "
              f"bottom edge is very close to the frame edge "
              f"({bottom_pct:.1f}% from the bottom).")

    if caption_bottom >= limit_bottom:
        print("   Caption verdict: outside the bottom 20% UI area.")
    else:
        print("   Caption verdict: the bottom edge is still in the bottom UI "
              f"area; needs ≥{limit_bottom:.0f}px to leave the 20%.")


def run(build, production=None, argv=None, description=None) -> Result:
    """Shared entry point: read the production, call `build(context)`, write."""
    args = parser_cli(description).parse_args(argv)
    root = _root_production(production, args.production)
    configuration = load_jobcfg(root)

    caption_bottom = (args.caption_bottom if args.caption_bottom is not None
                      else configuration["CAPTION_BOTTOM"])
    max_word = (args.chunk if args.chunk is not None
                else configuration["CAPTION_MAX_WORDS"])
    max_char = configuration["CAPTION_MAX_CHARS"]
    if caption_bottom < 0:
        sys.exit("ERROR: the overlay position must not be negative.")
    if max_word < 1 or max_char < 1:
        sys.exit("ERROR: the caption limit must be greater than 0.")

    overlay_dir = root / "05-overlay"
    word, narration = load_content(root)

    plate = overlay_dir / "assets" / "plate.mp4"
    # Do not trust an old plate that is shorter than the narration: it may be
    # left over from a previous film render. Use the longest one against the
    # frame-quantized DUR from jobcfg (OFFSET + words.dur + TAIL), never the raw
    # seconds: a DUR of 60.41 at 30 fps is 1812 frames (60.40 s), and using the
    # raw value would append a duplicate last frame after the plate ends.
    frame_dur = configuration["FRAMES"] / configuration["FPS"]
    total = max(duration_plate(plate) or 0.0, frame_dur)

    context = Context(
        production=root,
        overlay_dir=overlay_dir,
        configuration=configuration,
        word=word,
        narration=narration,
        total=total,
        caption_bottom=caption_bottom,
        max_word=max_word,
        max_char=max_char,
        argument=args,
    )
    result = build(context)

    # Music/SFX are for the preview only (P2-3). Without music.json, the HTML
    # is not touched at all (byte-identical to the pre-P2-3 output).
    audio = audio_overlay(overlay_dir, total)
    if audio is not None:
        audio_html, audio_js = audio
        result.html = insert_audio(result.html, audio_html, audio_js)
        print(f"→ Audio overlay: {audio_html.count('<audio')} clip(s) "
              "(music/SFX) for the preview")

    overlay_dir.mkdir(parents=True, exist_ok=True)
    (overlay_dir / "index.html").write_text(result.html, encoding="utf-8")

    print(f"→ job.env: FPS {configuration['FPS']}, DUR {configuration['DUR']:.2f}s "
          f"({configuration['FRAMES']} frame)")
    print(f"→ Caption: max {max_word} words / {max_char} characters")
    print(f"→ {len(word)} words → {len(result.caps)} caption blocks")
    print(f"→ Duration: {total:.2f} seconds")
    report_safe_area(caption_bottom)
    for name_2, time in result.cues.items():
        print(f"   {name_2:14s} {time:6.2f}s")
    print(f"→ Output: {overlay_dir / 'index.html'}")
    print("")
    print("Next steps:")
    print("  cd 05-overlay && npx hyperframes lint .")
    print("  cd 05-overlay && npx hyperframes render -o ../06-output/film-silent.mp4")
    return result
