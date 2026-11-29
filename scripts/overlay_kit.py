#!/usr/bin/env python3
"""overlay_kit.py — overlay primitives not already in `overlay_engine.py`.

The engine holds the karaoke caption, labels from `labels.json`, the GSAP
timeline, the base metal CSS, the progress bar, and document assembly. This
kit only adds content primitives that were often copied between films:

- `safe_area()` — safe area bounds (top 10%, bottom 20%) as numbers;
- `text_card()` — metal card with title + description (kicker/body optional);
- `chip_row()` — a row of metal chips on top of `oe.chip`, optional `top`;
- `stat_counter()` + `stat_counter_js()` + `format_number()` — a large
  count card and its animation;
- `progress_bar()` — the metal progress bar only.

Every function uses the existing `overlay_engine`; no karaoke caption,
timeline, or base CSS is copied here. A production build still calls the
engine for caption/labels:

    import overlay_engine as oe
    import overlay_kit as ok

    base = ok.progress_bar(total, tl)
    card = ok.text_card("card-x", start, end, "paper", 320, 340,
                        title="Judul", description="Isi kartu.")
    chips = ok.chip_row("hook-chips", start, duration, [
        {"id": "hook-au", "letter": "Au", "name": "GOLD",
         "color": oe.GOLD, "ink": oe.OBSIDIAN, "large": True},
    ], top=500)
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlay_engine as oe  # noqa: E402

WIDTH, HEIGHT = oe.WIDTH, oe.HEIGHT

# Platform UI area (TikTok/Reels): top 10%, bottom 20%. One source shared
# with `overlay_engine` so the safe-area report and the kit cannot diverge.
SAFE_TOP_PCT = oe.SAFE_TOP_PCT
SAFE_BOTTOM_PCT = oe.SAFE_BOTTOM_PCT


# ------------------------------------------------------------
# Safe area
# ------------------------------------------------------------
@dataclass(frozen=True)
class SafeArea:
    """Safe area bounds in pixels, measured from the frame edges."""

    width: int
    height: int
    top: int
    bottom: int

    @property
    def limit_bottom(self) -> int:
        """The last y coordinate that is still safe for critical text."""
        return self.height - self.bottom

    def within_safe(self, top: int, height_2: int) -> bool:
        """True when the `top`..`top+height` box stays out of the UI area."""
        return top >= self.top and (top + height_2) <= self.limit_bottom

    def summary_line(self) -> str:
        return (f"{self.width}x{self.height}: safe y={self.top}.."
                f"{self.limit_bottom} (top {self.top}px, bottom "
                f"{self.bottom}px)")


def safe_area(width: int = WIDTH, height: int = HEIGHT,
              top_pct: float = SAFE_TOP_PCT,
              bottom_pct: float = SAFE_BOTTOM_PCT) -> SafeArea:
    """Safe area bounds for critical text (not a gate, just numbers)."""
    return SafeArea(
        width=int(width),
        height=int(height),
        top=round(int(height) * float(top_pct)),
        bottom=round(int(height) * float(bottom_pct)),
    )


# ------------------------------------------------------------
# Card + chip
# ------------------------------------------------------------
def text_card(id_, start, end, theme, top, height, *, title=None,
              description="", body="", kicker=None, kicker_style=None,
              indent=8):
    """An `oe.card` with the default title + description content.

    `title` and `description` are the default card content. `kicker` and
    `body` are optional: a small kicker above the title, and free HTML body
    pasted as-is. Both are only written when filled in; there is no default
    `.note`.
    """
    pad = " " * indent
    content = ""
    if kicker is not None:
        content += f'\n{pad}<div class="kicker"'
        if kicker_style:
            content += f' style="{kicker_style}"'
        content += f">{kicker}</div>"
    if title:
        content += f'\n{pad}<div class="title">{title}</div>'
    if description:
        content += f'\n{pad}<div class="description">{description}</div>'
    content += body
    return oe.card(id_, start, end, theme, top, height, content)


def chip_row(id_, start, duration, chips, *, top=None, track=4, indent=6, large=False):
    """A row of metal chips inside one clip block.

    `chips` is a list of dicts: `id`, `letter`, `name`, `color`, optional
    `ink` (default white) and `large` (default False). `top` optionally
    shifts the chip row from its default CSS position (px), for example so
    it does not collide with a multi-line headline; by default no inline
    top is written.
    """
    def _chip(c):
        return oe.chip(c["letter"], c["name"], c["color"],
                       c.get("ink", "#ffffff"),
                       large=bool(c.get("large", False)))

    content = "".join(
        f'\n{" " * (indent + 2)}<div class="chip-wrap" id="{c["id"]}">'
        f'{_chip(c)}</div>'
        for c in chips
    )
    style = "" if top is None else f' style="top:{int(top)}px"'
    return (
        f'<div id="{id_}" class="clip chips-row"{style} data-start="{start:.2f}"\n'
        f'{" " * (indent + 5)}data-duration="{max(0.2, duration):.2f}" '
        f'data-track-index="{track}">'
        f'{content}\n{" " * indent}</div>'
    )


# ------------------------------------------------------------
# Count
# ------------------------------------------------------------
def format_number(value) -> str:
    """Format a number Indonesian-style: 6220800 → `6.220.800`."""
    return f"{int(round(float(value))):,}".replace(",", ".")


def stat_counter(id_, start, duration, *, kicker, formula, note,
                 id_number, value=0, cls="counter", track=4, indent=6):
    """Count card: kicker, formula, large number, note."""
    pad = " " * indent
    pad2 = " " * (indent + 2)
    return (
        f'<div id="{id_}" class="clip {cls}" data-start="{start:.2f}"\n'
        f'{" " * (indent + 5)}data-duration="{max(0.2, duration):.2f}" '
        f'data-track-index="{track}">\n'
        f'{pad2}<div class="kicker">{kicker}</div>\n'
        f'{pad2}<div class="formula">{formula}</div>\n'
        f'{pad2}<div class="number" id="{id_number}">{value}</div>\n'
        f'{pad2}<div class="note">{note}</div>\n'
        f"{pad}</div>"
    )


def stat_counter_js(number_id, value, start_2, duration_2, *, variabel="hitung",
                    locale="id-ID"):
    """GSAP JS: the number climbs 0 → `value` with `locale` thousands separators."""
    return f'''
      const {variabel} = {{v: 0}};
      tl.to({variabel}, {{v: {int(value)}, duration: {duration_2:.2f}, ease: "power2.out", onUpdate: () => {{
        document.getElementById("{number_id}").textContent =
          Math.round({variabel}.v).toLocaleString("{locale}");
      }}}}, {start_2:.2f});
    '''


# ------------------------------------------------------------
# Progress bar
# ------------------------------------------------------------
def progress_bar(total, tl=None, start_2=0, *, loop=False):
    """6 px metal progress bar; the tween is added to `tl` when given.

    `loop=True` shortens the tween so it finishes before `oe.loop_out`
    clears the bar at `total - oe.LOOP_EKOR`; without this HyperFrames
    reports a progress tween overlapping the loop reset.
    """
    if tl is not None:
        position = "0" if not start_2 else f"{start_2:.2f}"
        duration_2 = (max(0.01, total - oe.LOOP_EKOR - 0.01) if loop
                  else total)
        tl.add(
            f'tl.fromTo("#progress-fill", {{scaleX:0}}, '
            f'{{scaleX:1, duration:{duration_2:.2f}, ease:"none"}}, {position});'
        )
    return oe.progress()
