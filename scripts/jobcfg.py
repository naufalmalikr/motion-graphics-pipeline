#!/usr/bin/env python3
"""jobcfg.py — satu sumber angka untuk satu produksi.

Sumber, urut dari yang paling kuat:

1. environment (`FPS=24 python ...`) — menang atas file;
2. `production/<slug>/job.env` (format `KEY=VALUE`, komentar `#`);
3. default aman di `DEFAULTS` di bawah.

`DUR` dihitung dari `words.json`:

    DUR    = OFFSET + words.dur + TAIL
    FRAMES = round(DUR * FPS)

Schema lama (`[{word, start, end}, ...]`): `words.dur` = `end` kata terakhir.
Schema baru (`{dur, offset, tail, sentences, words}`): `words.dur` = `dur`.
Kalau `words.json` belum ada, `DUR = TARGET_DUR` dan `words` bernilai `null`
(bukan error).

Cara pakai:

    python scripts/jobcfg.py --production production/<slug>        # JSON
    python scripts/jobcfg.py --production production/<slug> --shell  # KEY='...'
    python scripts/jobcfg.py --production production/<slug> --key DUR

`--shell` selalu mengutip nilai dengan kutip tunggal, jadi aman dipakai
dengan `eval "$(... --shell)"` / `source`.
"""

import argparse
import contextlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prodpaths import production_root  # noqa: E402

# Urutan ini juga urutan output --shell.
DEFAULTS = {
    "NAME": "judul-produksi",
    "SCENE": "02-blender/scene.py",
    "OVERLAY": "05-overlay/build.py",
    "FPS": "30",
    "OFFSET": "0.0",
    "TAIL": "0.4",
    "TARGET_DUR": "60",
    "CAPTION_STYLE": "karaoke",
    "CAPTION_MAX_WORDS": "6",
    "CAPTION_MAX_CHARS": "34",
    "CAPTION_BOTTOM": "220",
    "TOPBAR_TOP": "54",
    "SPP": "16",
}

URUTAN = list(DEFAULTS)

# Nilai yang harus jadi angka (bukan string) di JSON.
INT_KEYS = {
    "FPS", "CAPTION_MAX_WORDS", "CAPTION_MAX_CHARS",
    "CAPTION_BOTTOM", "TOPBAR_TOP", "SPP",
}
FLOAT_KEYS = {"OFFSET", "TAIL", "TARGET_DUR"}


def baca_env_file(path: Path) -> dict[str, str]:
    """Baca `KEY=VALUE`; komentar `#`, baris kosong, dan kutip diabaikan."""
    hasil: dict[str, str] = {}
    if not path.exists():
        return hasil

    for baris in path.read_text(encoding="utf-8").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#"):
            continue
        if baris.startswith("export "):
            baris = baris[len("export "):].lstrip()
        if "=" not in baris:
            continue

        kunci, nilai = baris.split("=", 1)
        kunci = kunci.strip()
        if not kunci:
            continue
        nilai = nilai.strip()
        if len(nilai) >= 2 and nilai[0] == nilai[-1] and nilai[0] in "\"'":
            nilai = nilai[1:-1]
        hasil[kunci] = nilai

    return hasil


def baca_konfigurasi(production: Path | None = None) -> dict[str, str]:
    """Gabungkan default → job.env → environment (environment menang)."""
    root = Path(production).resolve() if production else production_root()

    nilai = dict(DEFAULTS)
    nilai.update(baca_env_file(root / "job.env"))
    for kunci in URUTAN:
        env = os.environ.get(kunci, "").strip()
        if env:
            nilai[kunci] = env
    return nilai


def _ke_int(kunci: str, mentah: str) -> int:
    try:
        return int(float(mentah))
    except ValueError:
        sys.exit(f"ERROR: {kunci}={mentah!r} bukan angka bulat.")


def _ke_float(kunci: str, mentah: str) -> float:
    try:
        return float(mentah)
    except ValueError:
        sys.exit(f"ERROR: {kunci}={mentah!r} bukan angka.")


@contextlib.contextmanager
def _produksi_aktif(production: Path):
    """Paksa production_root() sementara supaya import align_captions aman.

    `align_captions` memanggil `production_root()` saat diimpor; kalau cwd
    bukan folder produksi dan environment kosong (mis. run.py dari akar
    repo), import itu akan berhenti. Fungsi ini menambal sementara, jadi
    folder uji tanpa 01-riset/05-overlay pun tetap bisa membaca words.json.
    Nilai lama dipulihkan setelahnya.
    """
    import prodpaths

    lama_env = os.environ.get("MGP_PRODUCTION")
    lama_fn = prodpaths.production_root
    os.environ["MGP_PRODUCTION"] = str(production)
    prodpaths.production_root = lambda: Path(production)
    try:
        yield
    finally:
        prodpaths.production_root = lama_fn
        if lama_env is None:
            os.environ.pop("MGP_PRODUCTION", None)
        else:
            os.environ["MGP_PRODUCTION"] = lama_env


def _durasi_words(words_path: Path) -> tuple[float | None, dict | None]:
    """Baca words.json lewat align_captions; return (dur, info)."""
    if not words_path.exists():
        return None, None

    with _produksi_aktif(words_path.parent.parent):
        from align_captions import muat_words

    kata, meta = muat_words(words_path)

    if meta and "dur" in meta:
        schema = "baru"
        dur = float(meta["dur"])
    elif kata:
        schema = "lama"
        dur = float(kata[-1]["end"])
    else:
        schema = "baru" if meta else "lama"
        dur = None

    info = {
        "schema": schema,
        "count": len(kata),
        "dur": round(dur, 3) if dur is not None else None,
    }
    return dur, info


def muat(production: Path | None = None) -> dict:
    """Semua nilai job.env + DUR, FRAMES, dan info words.json."""
    root = Path(production).resolve() if production else production_root()
    dasar = baca_konfigurasi(root)

    cfg: dict = {}
    for kunci in URUTAN:
        mentah = dasar[kunci]
        if kunci in INT_KEYS:
            cfg[kunci] = _ke_int(kunci, mentah)
        elif kunci in FLOAT_KEYS:
            cfg[kunci] = _ke_float(kunci, mentah)
        else:
            cfg[kunci] = mentah

    words_dur, words_info = _durasi_words(root / "04-audio" / "words.json")
    if words_dur is None:
        dur = float(cfg["TARGET_DUR"])
    else:
        dur = cfg["OFFSET"] + words_dur + cfg["TAIL"]

    cfg["DUR"] = round(dur, 3)
    cfg["FRAMES"] = int(round(dur * cfg["FPS"]))
    cfg["words"] = words_info
    return cfg


def _teks_nilai(nilai) -> str:
    if isinstance(nilai, bool):
        return "1" if nilai else "0"
    return str(nilai)


def kutip_shell(nilai) -> str:
    """Kutip satu nilai supaya aman di `eval`/`source` bash."""
    teks = _teks_nilai(nilai)
    return "'" + teks.replace("'", "'\\''") + "'"


def baris_shell(cfg: dict) -> list[str]:
    kunci = URUTAN + ["DUR", "FRAMES"]
    return [f"{k}={kutip_shell(cfg[k])}" for k in kunci]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Baca job.env + words.json sebagai satu sumber angka.",
    )
    parser.add_argument(
        "--production", metavar="DIR",
        help="Folder produksi (default: MGP_PRODUCTION atau folder aktif)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--shell", action="store_true",
        help="cetak KEY='VALUE' satu per baris (aman untuk eval/source)",
    )
    mode.add_argument(
        "--key", metavar="NAME",
        help="cetak satu nilai saja (contoh: --key DUR)",
    )
    args = parser.parse_args()

    root = Path(args.production).resolve() if args.production else None
    cfg = muat(root)

    if args.key:
        kunci = args.key.strip().upper()
        if kunci not in cfg:
            sys.exit(
                f"ERROR: kunci {args.key!r} tidak dikenal. "
                f"Pilihan: {', '.join(URUTAN + ['DUR', 'FRAMES'])}"
            )
        print(_teks_nilai(cfg[kunci]))
        return

    if args.shell:
        print("\n".join(baris_shell(cfg)))
        return

    print(json.dumps(cfg, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
