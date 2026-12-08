"""prodpaths.py — find the production folder currently in use.

One repo can hold many videos under `production/<slug>/`. Stage scripts run
from the production folder (by `run.py`), so this module looks for the folder
that has `01-research/` and `05-overlay/`.

Search order:
1. the `MGP_PRODUCTION` environment variable
2. the `--production <dir>` argument (wherever it appears)
3. the current working directory, then its parents
"""

import os
import sys
from pathlib import Path

try:  # direct script imports (`sys.path` already has scripts/) and package imports
    from envfile import load_machine_env
except ImportError:  # pragma: no cover - tests importing `scripts.prodpaths`
    from scripts.envfile import load_machine_env

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = REPO_ROOT / "template"
PRODUCTION_DIR = REPO_ROOT / "production"

# Machine-only settings (CHROME, PORT) from `.env`; TTS keys stay file-only
# and are read by the TTS code through `scripts/envfile.py:tts_config()`.
load_machine_env(REPO_ROOT)


def _from_argument() -> Path | None:
    args = sys.argv[1:]
    for i, arg in enumerate(args):
        if arg == "--production" and i + 1 < len(args):
            return Path(args[i + 1])
        if arg.startswith("--production="):
            return Path(arg.split("=", 1)[1])
    return None


def _kandidat() -> list[Path]:
    result = []

    env = os.environ.get("MGP_PRODUCTION", "").strip()
    if env:
        result.append(Path(env))

    arg = _from_argument()
    if arg is not None:
        result.append(arg)

    cwd = Path.cwd()
    result.append(cwd)
    result.extend(cwd.parents[:3])

    return result


def production_root() -> Path:
    for candidates in _kandidat():
        p = candidates if candidates.is_absolute() else REPO_ROOT / candidates
        p = p.resolve()
        if p == TEMPLATE_DIR:
            continue
        if (p / "01-research").is_dir() and (p / "05-overlay").is_dir():
            return p

    raise SystemExit(
        "ERROR: production folder not found.\n"
        "Run from inside production/<slug>/, or set "
        "MGP_PRODUCTION=production/<slug>, "
        "or add --production production/<slug>."
    )
