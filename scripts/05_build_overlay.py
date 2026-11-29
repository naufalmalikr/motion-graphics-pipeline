#!/usr/bin/env python3
"""05_build_overlay.py — shared entry point for the HyperFrames overlay.

Order used:

1. When the production has `05-overlay/build.py` (see `SCENE`/`OVERLAY` in
   `job.env`), that file is the one that runs. The film content belongs to the
   production; the caption/timeline engine lives in
   `scripts/overlay_engine.py`.

Production cues are canonical: `production/<slug>/05-overlay/build.py` uses
`scripts/cues.py` and the `sentences` metadata in `04-audio/words.json` (or
`script.json` when present). This file is only a dispatcher; do not add new
cue logic here.

Usage:

    python scripts/05_build_overlay.py --production production/<slug>

`overlay_engine.run` handles the `--chunk` and `--caption-bottom` arguments,
reads `job.env`/`words.json`, and writes `05-overlay/index.html`.

When `05-overlay/build.py` is missing, the build fails with a clear message.
Copy `template/05-overlay/build.py.example`; there is no fallback content.
"""

import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobcfg import load as load_jobcfg  # noqa: E402
from prodpaths import production_root  # noqa: E402

DEFAULT_BUILD = "05-overlay/build.py"


def find_build(root: Path, rel: str = DEFAULT_BUILD) -> Path | None:
    """The production overlay path (from job.env `OVERLAY`), or None."""
    candidate = Path(root) / rel
    return candidate if candidate.is_file() else None


def main() -> None:
    # `--help` must work outside a production folder: the production path is
    # only resolved once we really need to dispatch.
    if any(arg in ("-h", "--help") for arg in sys.argv[1:]):
        print(__doc__)
        return
    root = production_root()
    rel = load_jobcfg(root).get("OVERLAY", DEFAULT_BUILD)
    build = find_build(root, rel)
    if build is None:
        sys.exit(
            f"ERROR: {root / rel} is missing.\n"
            "Copy template/05-overlay/build.py.example to "
            "05-overlay/build.py, then fill in its content."
        )
    print(f"→ Production overlay: {build}")
    runpy.run_path(str(build), run_name="__main__")


if __name__ == "__main__":
    main()
