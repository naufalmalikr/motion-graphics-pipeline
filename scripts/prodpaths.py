"""prodpaths.py — cari folder produksi yang sedang dipakai.

Satu repo bisa berisi banyak video di `production/<judul>/`. Script tahap
dijalankan dari folder produksi (oleh `run.py`), jadi modul ini mencari
folder yang punya `01-research/` dan `05-overlay/`.

Urutan pencarian:
1. environment `MGP_PRODUCTION`
2. argumen `--production <dir>` (di mana pun posisinya)
3. current working directory, lalu parent-nya
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = REPO_ROOT / "template"
PRODUCTION_DIR = REPO_ROOT / "production"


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
    for kandidat in _kandidat():
        p = kandidat if kandidat.is_absolute() else REPO_ROOT / kandidat
        p = p.resolve()
        if p == TEMPLATE_DIR:
            continue
        if (p / "01-research").is_dir() and (p / "05-overlay").is_dir():
            return p

    raise SystemExit(
        "ERROR: folder produksi tidak ditemukan.\n"
        "Jalankan dari dalam production/<judul>/, atau set "
        "MGP_PRODUCTION=production/<judul>, "
        "atau tambahkan --production production/<judul>."
    )
