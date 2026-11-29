#!/usr/bin/env python3
"""05_build_overlay.py — entry point bersama overlay HyperFrames.

Urutan yang dipakai:

1. Kalau produksi punya `05-overlay/build.py` (lihat `SCENE`/`OVERLAY` di
   `job.env`), file itu yang dijalankan. Konten film milik produksi; mesin
   caption/timeline ada di `scripts/overlay_engine.py`.

Cue produksi adalah kanonik: `production/<slug>/05-overlay/build.py` memakai
`scripts/cues.py` dan metadata `sentences` di `04-audio/words.json` (atau
`script.json` kalau ada). File ini hanya dispatcher; jangan menambahkan logika
cue baru di sini.

Cara pakai:

    python scripts/05_build_overlay.py --production production/<slug>

`overlay_engine.jalankan` yang menangani argumen `--chunk` dan
`--caption-bottom`, membaca `job.env`/`words.json`, dan menulis
`05-overlay/index.html`.

Kalau `05-overlay/build.py` belum ada, build gagal dengan pesan jelas.
Salin `template/05-overlay/build.py.example`; tidak ada konten cadangan.
"""

import runpy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jobcfg import load as load_jobcfg  # noqa: E402
from prodpaths import production_root  # noqa: E402

DEFAULT_BUILD = "05-overlay/build.py"


def find_build(root: Path, rel: str = DEFAULT_BUILD) -> Path | None:
    """Path overlay produksi (dari job.env `OVERLAY`), atau None."""
    kandidat = Path(root) / rel
    return kandidat if kandidat.is_file() else None


def main() -> None:
    root = production_root()
    rel = load_jobcfg(root).get("OVERLAY", DEFAULT_BUILD)
    build = find_build(root, rel)
    if build is None:
        sys.exit(
            f"ERROR: {root / rel} tidak ada.\n"
            "Salin template/05-overlay/build.py.example ke "
            "05-overlay/build.py, lalu isi kontennya."
        )
    print(f"→ Overlay produksi: {build}")
    runpy.run_path(str(build), run_name="__main__")


if __name__ == "__main__":
    main()
