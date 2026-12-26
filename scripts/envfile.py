#!/usr/bin/env python3
"""envfile.py — strict `.env` configuration for global pipeline settings.

Two kinds of values live in `.env` at the repo root (never committed):

1. TTS settings (`TTS_KEYS`). They are read **only** from the file by
   `tts_config()`; the process environment is deliberately not consulted and
   there are no TTS CLI flags. This keeps one source of truth and makes a
   missing key a clear, early error.
2. Machine paths (`MACHINE_KEYS`: `CHROME`, `PORT`). `load_machine_env()` puts
   them into `os.environ` without overriding a value that is already set, so a
   shell can still win for a single run.

Per-production numbers stay in `production/<slug>/job.env` (see
`scripts/jobcfg.py`); this file is only for machine/global configuration.

The parser is the same simple `KEY=VALUE` reader used for `job.env`:
comments, blank lines, an optional `export ` prefix, and single/double quotes.
"""

from __future__ import annotations

import os
from pathlib import Path

# TTS keys: file only. `OPENROUTER_API_KEY` may legitimately be empty.
TTS_KEYS = (
    "TTS_ENGINE",
    "OPENROUTER_API_KEY",
    "OPENROUTER_MODEL",
    "OPENROUTER_VOICE",
    "OPENROUTER_LANGUAGE",
    "OPENROUTER_REFERENCE_AUDIO",
    "PIPER_MODEL",
    "GOOGLE_APPLICATION_CREDENTIALS",
)

# Machine keys: copied into os.environ (unless already set).
MACHINE_KEYS = ("CHROME", "PORT")

# Effective defaults when a key is absent or empty in `.env`.
TTS_DEFAULTS = {
    "TTS_ENGINE": "openrouter",
    "OPENROUTER_API_KEY": "",
    "OPENROUTER_MODEL": "fish-audio/s3-pro:free",
    "OPENROUTER_VOICE": "248cf6d6ff744c2ba09d379de5c118ae",
    "OPENROUTER_LANGUAGE": "id",
    "OPENROUTER_REFERENCE_AUDIO": "",
    "PIPER_MODEL": "id_ID-voice.onnx",
    "GOOGLE_APPLICATION_CREDENTIALS": "",
}

VALID_TTS_ENGINES = ("edge", "google", "piper", "openrouter")


def read_env_file(path: Path) -> dict[str, str]:
    """Read `KEY=VALUE`; `#` comments, empty lines, and quotes are ignored."""
    result: dict[str, str] = {}
    if not path.exists():
        return result

    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        result[key] = value

    return result


def tts_config(repo_root: Path, path: Path | None = None) -> dict[str, str]:
    """Effective TTS settings from `.env` only (never `os.environ`).

    A missing or empty value falls back to `TTS_DEFAULTS`; an empty
    `OPENROUTER_API_KEY` stays empty so the caller can report it clearly.
    """
    file_path = Path(path) if path is not None else Path(repo_root) / ".env"
    raw = read_env_file(file_path)

    cfg: dict[str, str] = {}
    for key in TTS_KEYS:
        value = raw.get(key, "").strip()
        cfg[key] = value if value else TTS_DEFAULTS.get(key, "")
    return cfg


def load_machine_env(repo_root: Path, path: Path | None = None) -> dict[str, str]:
    """Load only `MACHINE_KEYS` into `os.environ`; never override.

    Empty values are ignored so a commented/empty `CHROME=` line in a copied
    `.env.example` cannot erase a real environment path. TTS keys are not
    loaded: TTS code reads `.env` directly through `tts_config()`.

    Returns the values that were applied (useful for tests).
    """
    file_path = Path(path) if path is not None else Path(repo_root) / ".env"
    raw = read_env_file(file_path)

    applied: dict[str, str] = {}
    for key in MACHINE_KEYS:
        if os.environ.get(key, "").strip():
            continue
        value = raw.get(key, "").strip()
        if not value:
            continue
        os.environ[key] = value
        applied[key] = value
    return applied
