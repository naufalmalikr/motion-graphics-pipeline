#!/usr/bin/env python3
"""The film-duration contract, in one place.

Bands:

- normal: 58.0-60.0 s
- warn:   60.0-75.0 s (slower explainer; human pace check at Gate 1)
- long:   75.0-90.0 s (PASS only with explicit human approval)
- fail:   >90.0 s

The 58 s floor is kept from the old 58-62 s contract. A shorter film is a
warning, not a fail, because the 150-158 word count is the real guard against a
thin script.

The atempo rescue starts above the 75 s warn ceiling, so a take that is already
60-75 s keeps its natural pace. At most 1.10x, and a take that is still above
90 s after the rescue is a hard fail.
"""

from __future__ import annotations

DUR_MIN = 58.0
DUR_NORMAL_MAX = 60.0
DUR_WARN_MAX = 75.0
DUR_LONG_MAX = 90.0

ATEMPO_TRIGGER_DUR = DUR_WARN_MAX
ATEMPO_MAX = 1.10


def band(duration: float) -> str:
    """Return 'ok', 'warn', 'long', or 'fail' for a final duration."""
    if duration > DUR_LONG_MAX:
        return "fail"
    if duration > DUR_WARN_MAX:
        return "long"
    if duration < DUR_MIN or duration > DUR_NORMAL_MAX:
        return "warn"
    return "ok"


def detail(duration: float) -> str:
    """Human-readable explanation for the band of `duration`."""
    if duration > DUR_LONG_MAX:
        return (
            f"{duration:.1f} s > {DUR_LONG_MAX:.0f} s hard limit; "
            "trim the narration or re-record"
        )
    if duration > DUR_WARN_MAX:
        return (
            f"{duration:.1f} s in the {DUR_WARN_MAX:.0f}-{DUR_LONG_MAX:.0f} s "
            "long band; needs explicit human approval"
        )
    if duration < DUR_MIN:
        return (
            f"{duration:.1f} s < {DUR_MIN:.0f} s; too short for the "
            f"{DUR_MIN:.0f}-{DUR_NORMAL_MAX:.0f} s normal band"
        )
    if duration > DUR_NORMAL_MAX:
        return (
            f"{duration:.1f} s in the {DUR_NORMAL_MAX:.0f}-{DUR_WARN_MAX:.0f} s "
            "warn band; acceptable for a slower explainer, human pace check"
        )
    return (
        f"{duration:.1f} s in the {DUR_MIN:.0f}-{DUR_NORMAL_MAX:.0f} s "
        "normal band"
    )
