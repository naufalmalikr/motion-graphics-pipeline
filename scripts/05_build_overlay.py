#!/usr/bin/env python3
"""05_build_overlay.py — entry point bersama overlay HyperFrames.

Urutan yang dipakai:

1. Kalau produksi punya `05-overlay/build.py` (lihat `SCENE`/`OVERLAY` di
   `job.env`), file itu yang dijalankan. Konten film milik produksi; mesin
   caption/timeline ada di `scripts/overlay_engine.py`.
2. Kalau tidak ada, pakai konten legacy RGB supaya produksi lama tetap bisa
   direproduksi tanpa perubahan output (lihat `overlay_legacy_rgb.py`).

Cue produksi adalah kanonik: `production/<slug>/05-overlay/build.py` memakai
`scripts/cues.py` dan metadata `sentences` di `04-audio/words.json` (atau
`script.json` kalau ada). File ini hanya dispatcher dan fallback legacy;
jangan menambahkan logika cue baru di sini.

Cara pakai:

    python scripts/05_build_overlay.py --production production/<slug>

`overlay_engine.jalankan` yang menangani argumen `--chunk`,
`--caption-bottom`, `--topbar-top`, `--allow-fallback`, membaca
`job.env`/`words.json`, dan menulis `05-overlay/index.html`.

`--allow-fallback` hanya untuk produksi lama: anchor cue yang hilang menjadi
`None` + peringatan, bukan gagal keras. Produksi baru tidak boleh memakainya.
"""

import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobcfg import muat as muat_jobcfg  # noqa: E402
from prodpaths import production_root  # noqa: E402

DEFAULT_BUILD = "05-overlay/build.py"


def cari_build(root: Path, rel: str = DEFAULT_BUILD) -> Path | None:
    """Path overlay produksi (dari job.env `OVERLAY`), atau None."""
    kandidat = Path(root) / rel
    return kandidat if kandidat.is_file() else None


def main() -> None:
    root = production_root()
    build = cari_build(root, muat_jobcfg(root).get("OVERLAY", DEFAULT_BUILD))
    if build is not None:
        print(f"→ Overlay produksi: {build}")
        runpy.run_path(str(build), run_name="__main__")
        return

    from overlay_legacy_rgb import jalankan_legacy
    jalankan_legacy(root)


if __name__ == "__main__":
    main()
