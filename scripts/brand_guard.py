#!/usr/bin/env python3
"""brand_guard.py — one place for words that are forbidden in content.

The word "bedah" (and its derivatives: dibedah, membedah, bedahwarna) must not
appear in the narration, caption, overlay labels, cover, or 3D text. This
module is pure string work: it reads no files and needs no Blender.

Used by:
- `check_narration.py` (narration + production caption);
- `check_brand.py` (scan active production files);
- overlay labels and 3D text in productions.
"""

from __future__ import annotations

# casefold: "BEDAH", "Bedah", "dibedah", "bedahwarna" are all caught.
WORD_TERLARANG = ("bedah",)


def temukan(text: str) -> list[str]:
    """Return the forbidden words found (without duplicates)."""
    if not text:
        return []
    lipat = text.casefold()
    return [word for word in WORD_TERLARANG if word in lipat]


def ensure_clean(text: str, konteks: str = "text") -> None:
    """Raise ValueError if `text` contains a forbidden word."""
    ketemu = temukan(text)
    if ketemu:
        raise ValueError(
            f"{konteks} contains a forbidden word: {', '.join(ketemu)}. "
            "Replace it with a neutral word (e.g. dibongkar, dibuka, dijelaskan)."
        )
