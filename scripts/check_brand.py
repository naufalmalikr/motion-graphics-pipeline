#!/usr/bin/env python3
"""check_brand.py — pastikan kata brand terlarang tidak ada di konten produksi.

Yang dipindai (kalau ada):

- `01-research/narration.txt`, `caption.txt`, `facts.md`, `storyboard.md`,
  `labels.json`, `spelling.json`, dan `models.json` (judul model bisa jadi teks
  caption);
- `02-blender/scene.py` (teks 3D dan label scene);
- `05-overlay/build.py` dan `05-overlay/index.html` (label overlay);
- `07_cover.sh` (teks cover);
- `job.env`;
- `--caption PATH` (caption final di `06-output/`).

Yang **tidak** dipindai: `report.md`, `history.md`, dan `performance.md`.
Itu catatan historis; mengubahnya akan memalsukan riwayat produksi.

Exit 0 kalau bersih, 1 kalau ada kata terlarang.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brand_guard  # noqa: E402
from prodpaths import production_root  # noqa: E402

# Path relatif terhadap folder produksi.
FILE_ACTIVE = (
    "01-research/narration.txt",
    "01-research/caption.txt",
    "01-research/facts.md",
    "01-research/storyboard.md",
    "01-research/labels.json",
    "01-research/spelling.json",
    "01-research/models.json",
    "02-blender/scene.py",
    "05-overlay/build.py",
    "05-overlay/index.html",
    "07_cover.sh",
    "job.env",
)


def _root(production: str | None) -> Path:
    if production:
        p = Path(production).expanduser()
        if not p.is_absolute() and not p.is_dir():
            p = Path(__file__).resolve().parents[1] / p
        return p.resolve()
    return production_root()


def check(production: str | Path, caption: str | Path | None = None) -> list[dict]:
    """Kembalikan daftar temuan: path, baris, kata, isi baris."""
    root = Path(production).resolve()
    target = [root / rel for rel in FILE_ACTIVE]
    if caption:
        target.append(Path(caption).expanduser().resolve())

    finding: list[dict] = []
    for path in target:
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as err:
            print(f"⚠️  Tidak bisa membaca {path}: {err}", file=sys.stderr)
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            word = brand_guard.temukan(line)
            if not word:
                continue
            finding.append({
                "path": str(path),
                "line": number,
                "words": word,
                "text": line.strip()[:160],
            })
    return finding


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cek kata brand terlarang di konten produksi."
    )
    parser.add_argument(
        "-p", "--production", metavar="DIR",
        help="Folder produksi (default: MGP_PRODUCTION / folder aktif)",
    )
    parser.add_argument(
        "--caption", metavar="PATH",
        help="Caption final tambahan yang ikut dipindai (mis. 06-output/caption.txt)",
    )
    parser.add_argument("--json", action="store_true", help="Keluaran JSON")
    args = parser.parse_args(argv)

    root = _root(args.production)
    finding = check(root, args.caption)

    if args.json:
        print(json.dumps({"production": str(root), "findings": finding},
                         ensure_ascii=False, indent=2))
    elif finding:
        print(f"❌ Kata brand terlarang ditemukan di {root}:")
        for item in finding:
            print(f"  {item['path']}:{item['line']}: {item['text']}")
        print("\nGanti dengan kata netral. Jangan memakai nama brand di konten.")
    else:
        print(f"✅ Bersih: tidak ada kata brand terlarang di {root}")

    return 1 if finding else 0


if __name__ == "__main__":
    raise SystemExit(main())
