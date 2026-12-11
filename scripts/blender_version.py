#!/usr/bin/env python3
"""blender_version.py — the pinned Blender for 3D authoring.

Blender **5.3.1** is the pipeline default. Blender only authors the scene:
it builds geometry, materials, pivots, and shape keys, exports one GLB plus
`02-three/parts.json`, and stops. The plate itself is rendered by Chrome
headless + Three.js WebGL2, so Blender needs no GPU/render device here.

Stage 3 preflight calls `problem()` before authoring. An older Blender fails
with one clear line instead of a `bpy` API error halfway through the build.
The check accepts 5.3.1 and newer; the documented default is 5.3.1.
"""

from __future__ import annotations

import re
import shutil
import subprocess

DEFAULT_BINARY = "blender"
MIN_VERSION = (5, 3, 1)
MIN_VERSION_TEXT = ".".join(str(part) for part in MIN_VERSION)

_VERSION_RE = re.compile(r"\bBlender\s+(\d+)\.(\d+)(?:\.(\d+))?")


def parse_version(output: str) -> tuple[int, int, int] | None:
    """Parse `Blender 5.3.1 (hash ...)`; None when no version is present."""
    match = _VERSION_RE.search(output or "")
    if not match:
        return None
    return tuple(int(part or 0) for part in match.groups())


def version_text(version: tuple[int, int, int]) -> str:
    """(5, 3, 1) → "5.3.1" for messages and records."""
    return ".".join(str(part) for part in version)


def find(binary: str = DEFAULT_BINARY) -> str | None:
    """Executable on PATH, or None. Kept separate so tests can patch it."""
    return shutil.which(binary)


def version_of(path: str) -> tuple[int, int, int] | None:
    """Run `<path> --version` and parse it; None when it cannot be read."""
    try:
        result = subprocess.run(
            [path, "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_version(result.stdout or result.stderr)


def problem(binary: str = DEFAULT_BINARY) -> str | None:
    """One preflight line when Blender is missing/too old, else None."""
    path = find(binary)
    if path is None:
        return (
            f"  - {binary} is not on PATH; Blender {MIN_VERSION_TEXT}+ is "
            "required for authoring"
        )
    version = version_of(path)
    if version is None:
        return (
            f"  - cannot read `{path} --version`; Blender "
            f"{MIN_VERSION_TEXT}+ is required for authoring"
        )
    if version < MIN_VERSION:
        return (
            f"  - Blender {MIN_VERSION_TEXT}+ is required (found "
            f"{version_text(version)} at {path}); put the default Blender "
            "first on PATH"
        )
    return None
