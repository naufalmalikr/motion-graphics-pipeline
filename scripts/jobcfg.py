#!/usr/bin/env python3
"""jobcfg.py — satu sumber angka untuk satu produksi.

Sumber, urut dari yang paling kuat:

1. environment (`FPS=24 python ...`) — menang atas file;
2. `production/<slug>/job.env` (format `KEY=VALUE`, komentar `#`);
3. default aman di `DEFAULTS` di bawah.

`DUR` dihitung dari `words.json`:

    DUR           = OFFSET + words.dur + TAIL
    FRAMES        = round(DUR * FPS)   # frame yang masuk video
    RENDER_FRAMES = FRAMES + 1         # frame guard; N+1 = frame 1

Scene selalu merender `RENDER_FRAMES`; encode hanya `FRAMES`. Frame guard
tidak masuk video: ia hanya membuktikan langkah N -> 1 adalah langkah normal,
bukan lompatan.

`words.json` berbentuk `{dur, offset, tail, sentences, words}`; `words.dur`
dipakai langsung. Kalau `words.json` belum ada, `DUR = TARGET_DUR` dan
`words` bernilai `null` (bukan error).

`AUDIO_PREP` adalah saklar prep audio di `scripts/04_tts_align.py` dan
disimpan sebagai string, bukan INT/FLOAT: `1` (default) memakai pangkas jeda
0.12/0.30 dtk + atempo maks 1.10x + loudnorm prep; `0` memakai pangkas jeda
0.15/0.4 tanpa atempo/loudnorm. `run.py` meneruskan nilai ini apa adanya ke
script tahap lewat environment.

Cara pakai:

    python scripts/jobcfg.py --production production/<slug>        # JSON
    python scripts/jobcfg.py --production production/<slug> --shell  # KEY='...'
    python scripts/jobcfg.py --production production/<slug> --key DUR
    python scripts/jobcfg.py --production production/<slug> --versi-berikut

`--shell` selalu mengutip nilai dengan kutip tunggal, jadi aman dipakai
dengan `eval "$(... --shell)"` / `source`.

Versi output (P2-1):

- `VERSION` opsional di `job.env` (atau environment). Kalau diisi, versi
  dipatok ke angka itu — finalisasi ulang menimpa output versi yang sama.
- Kalau tidak ada, `versi_berikut()` membaca `production/<slug>/history.md`
  dan memakai versi terakhir + 1 (mulai 1).
- `history.md` adalah tabel Markdown; `tulis_baris_riwayat()` menambah satu
  baris atau memperbarui baris dengan versi yang sama (tidak duplikat).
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
    # String, bukan INT/FLOAT: nilai diteruskan apa adanya ke 04_tts_align.py.
    "AUDIO_PREP": "1",
    "CAPTION_STYLE": "karaoke",
    "CAPTION_MAX_WORDS": "6",
    "CAPTION_MAX_CHARS": "34",
    "CAPTION_BOTTOM": "300",
    # 1 = cek kata brand terlarang sebelum render/finalisasi.
    "BRAND_GUARD": "1",
    # 1 = buat music.json default (tick label + thump punchline) kalau file
    # itu belum ada.
    "SFX_DEFAULT": "1",
    "SPP": "16",
}

JOB_KEYS = list(DEFAULTS)

# Nilai yang harus jadi angka (bukan string) di JSON.
INT_KEYS = {
    "FPS", "CAPTION_MAX_WORDS", "CAPTION_MAX_CHARS",
    "CAPTION_BOTTOM", "SPP",
}
FLOAT_KEYS = {"OFFSET", "TAIL", "TARGET_DUR"}

# Kolom history.md (P2-1). Urutan ini juga urutan sel di tabel Markdown.
HISTORY_COLUMNS = (
    "version", "date", "duration", "words",
    "changes", "score", "output", "notes",
)

# Dipakai hanya kalau template/history.md.example tidak ada.
HISTORY_HEADER = """# Riwayat versi produksi

Satu baris = satu finalisasi. Ditulis `scripts/06_finalize.sh`; jangan
menghapus baris lama. Versi dipatok lewat `VERSION` di `job.env`, atau
otomatis naik dari versi terakhir.

| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |
|---:|---|---:|---:|---|---|---|---|
"""


def read_env_file(path: Path) -> dict[str, str]:
    """Baca `KEY=VALUE`; komentar `#`, baris kosong, dan kutip diabaikan."""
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


def read_configuration(production: Path | None = None) -> dict[str, str]:
    """Gabungkan default → job.env → environment (environment menang)."""
    root = Path(production).resolve() if production else production_root()

    value = dict(DEFAULTS)
    value.update(read_env_file(root / "job.env"))
    for key in JOB_KEYS:
        env = os.environ.get(key, "").strip()
        if env:
            value[key] = env
    return value


def _to_int(key: str, raw: str) -> int:
    try:
        return int(float(raw))
    except ValueError:
        sys.exit(f"ERROR: {key}={raw!r} bukan angka bulat.")


def _to_float(key: str, raw: str) -> float:
    try:
        return float(raw)
    except ValueError:
        sys.exit(f"ERROR: {key}={raw!r} bukan angka.")


@contextlib.contextmanager
def _production_active(production: Path):
    """Paksa production_root() sementara supaya import align_captions aman.

    `align_captions` memanggil `production_root()` saat diimpor; kalau cwd
    bukan folder produksi dan environment kosong (mis. run.py dari akar
    repo), import itu akan berhenti. Fungsi ini menambal sementara, jadi
    folder uji tanpa 01-research/05-overlay pun tetap bisa membaca words.json.
    Nilai lama dipulihkan setelahnya.
    """
    import prodpaths

    old_env = os.environ.get("MGP_PRODUCTION")
    old_fn = prodpaths.production_root
    os.environ["MGP_PRODUCTION"] = str(production)
    prodpaths.production_root = lambda: Path(production)
    try:
        yield
    finally:
        prodpaths.production_root = old_fn
        if old_env is None:
            os.environ.pop("MGP_PRODUCTION", None)
        else:
            os.environ["MGP_PRODUCTION"] = old_env


def _duration_words(words_path: Path) -> tuple[float | None, dict | None]:
    """Baca words.json lewat align_captions; return (dur, info)."""
    if not words_path.exists():
        return None, None

    with _production_active(words_path.parent.parent):
        from align_captions import load_words

    word, meta = load_words(words_path)
    if "dur" not in meta:
        raise ValueError(f"{words_path}: 'dur' wajib ada di words.json")

    dur = float(meta["dur"])
    info = {
        "count": len(word),
        "dur": round(dur, 3),
    }
    return dur, info


def load(production: Path | None = None) -> dict:
    """Semua nilai job.env + DUR, FRAMES, dan info words.json."""
    root = Path(production).resolve() if production else production_root()
    dasar = read_configuration(root)

    cfg: dict = {}
    for key in JOB_KEYS:
        raw = dasar[key]
        if key in INT_KEYS:
            cfg[key] = _to_int(key, raw)
        elif key in FLOAT_KEYS:
            cfg[key] = _to_float(key, raw)
        else:
            cfg[key] = raw

    words_dur, words_info = _duration_words(root / "04-audio" / "words.json")
    if words_dur is None:
        dur = float(cfg["TARGET_DUR"])
    else:
        dur = cfg["OFFSET"] + words_dur + cfg["TAIL"]

    cfg["DUR"] = round(dur, 3)
    cfg["FRAMES"] = int(round(dur * cfg["FPS"]))
    cfg["RENDER_FRAMES"] = cfg["FRAMES"] + 1
    cfg["words"] = words_info
    return cfg


# ---------------------------------------------------------------
# Versi output + history.md (P2-1)
# ---------------------------------------------------------------
def _root(production: Path | None = None) -> Path:
    return Path(production).resolve() if production else production_root()


def parse_history_row(line: str) -> dict | None:
    """Ubah satu baris tabel history.md jadi dict, atau None.

    Header, baris pemisah (`|---|`), dan baris yang kolom versinya bukan
    angka bulat positif diabaikan. Sel berisi teks bebas; `|` di dalam teks
    tidak didukung (penulis selalu membersihkannya).
    """
    text = line.strip()
    if not text.startswith("|"):
        return None

    cell = [s.strip() for s in text.strip("|").split("|")]
    if len(cell) < len(HISTORY_COLUMNS):
        return None
    if not cell[0].isdigit():
        return None

    version_2 = int(cell[0])
    if version_2 < 1:
        return None
    data = dict(zip(HISTORY_COLUMNS, cell[:len(HISTORY_COLUMNS)]))
    data["version"] = version_2
    return data


def read_history(production: Path | None = None) -> list[dict]:
    """Baca semua baris data history.md (urutan file dipertahankan)."""
    path = _root(production) / "history.md"
    if not path.exists():
        return []

    result = []
    for line in path.read_text(encoding="utf-8").splitlines():
        data = parse_history_row(line)
        if data is not None:
            result.append(data)
    return result


def last_version(production: Path | None = None) -> int:
    """Versi tertinggi di history.md; 0 kalau riwayat belum ada/berisi."""
    return max((line["version"] for line in read_history(production)),
               default=0)


def _parse_version(raw: str, source: str) -> int:
    text = raw.strip()
    if not text.isdigit() or int(text) < 1:
        raise ValueError(
            f"{source}={raw!r} bukan versi bulat >= 1."
        )
    return int(text)


def next_version(production: Path | None = None) -> int:
    """Versi untuk finalisasi berikutnya.

    Urutan sumber:
    1. environment `VERSION` (mis. `VERSION=3 bash ../../scripts/...`);
    2. `VERSION` di `job.env`;
    3. versi terakhir di `history.md` + 1 (mulai 1).

    Sumber 1 dan 2 mematok versi: finalisasi ulang memperbarui versi itu,
    bukan menaikkannya. Tanpa VERSION, setiap finalisasi naik satu versi.
    """
    root = _root(production)

    env = os.environ.get("VERSION", "").strip()
    if env:
        return _parse_version(env, "environment VERSION")

    file_env = read_env_file(root / "job.env").get("VERSION", "").strip()
    if file_env:
        return _parse_version(file_env, "job.env VERSION")

    return last_version(root) + 1


def word_count(production: Path | None = None) -> int | None:
    """Jumlah kata di words.json, atau None kalau file belum ada."""
    info = load(production).get("words")
    return int(info["count"]) if info else None


def _bersihkan_cell(value) -> str:
    """Satu sel tabel: tanpa newline dan tanpa `|` yang merusak kolom."""
    text = str(value).replace("\r", " ").replace("\n", " ")
    return text.replace("|", "/").strip()


def format_history_row(entri: dict) -> str:
    """Format satu dict versi jadi baris tabel Markdown."""
    version = int(entri["version"])
    if version < 1:
        raise ValueError(f"history version must be >= 1, got {version}.")
    value = dict(entri, version=str(version))
    cell = [_bersihkan_cell(value.get(key, "")) for key in HISTORY_COLUMNS]
    return "| " + " | ".join(cell) + " |"


def write_history_row(production: Path | None = None, entri: dict | None = None,
                        template: Path | None = None) -> Path:
    """Tambah/perbarui satu baris di production/<slug>/history.md.

    - File belum ada: disalin dari `template` (default
      `template/history.md.example`), atau header bawaan.
    - Versi yang sama sudah ada: baris itu diganti di tempat (idempoten).
    - Versi baru: ditambahkan di akhir; baris lama tidak disentuh.
    """
    if entri is None:
        raise ValueError("entri riwayat kosong.")

    root = _root(production)
    path = root / "history.md"
    line_new = format_history_row(entri)

    if path.exists():
        text = path.read_text(encoding="utf-8")
    else:
        kandidat = template or (Path(__file__).resolve().parent.parent
                                / "template" / "history.md.example")
        if kandidat and Path(kandidat).is_file():
            text = Path(kandidat).read_text(encoding="utf-8")
        else:
            text = HISTORY_HEADER

    line = text.splitlines()
    if not line:
        line = HISTORY_HEADER.splitlines()

    version = int(entri["version"])
    position = None
    for i, old in enumerate(line):
        data = parse_history_row(old)
        if data is not None and data["version"] == version:
            position = i
            break

    if position is None:
        # Buang baris kosong di ujung supaya tabel tetap rapat.
        while line and not line[-1].strip():
            line.pop()
        line.append(line_new)
    else:
        line[position] = line_new

    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text("\n".join(line) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def _text_value(value) -> str:
    if isinstance(value, bool):
        return "1" if value else "0"
    return str(value)


def shell_quote(value) -> str:
    """Kutip satu nilai supaya aman di `eval`/`source` bash."""
    text = _text_value(value)
    return "'" + text.replace("'", "'\\''") + "'"


def shell_lines(cfg: dict) -> list[str]:
    key = JOB_KEYS + ["DUR", "FRAMES", "RENDER_FRAMES"]
    return [f"{k}={shell_quote(cfg[k])}" for k in key]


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
        help="cetak satu nilai saja (contoh: --key DUR; VERSION = versi berikut)",
    )
    mode.add_argument(
        "--next-version", action="store_true",
        help="cetak nomor versi untuk finalisasi berikutnya (VERSION/riwayat)",
    )
    args = parser.parse_args()

    root = Path(args.production).resolve() if args.production else None

    if args.next_version:
        try:
            print(next_version(root))
        except ValueError as e:
            sys.exit(f"ERROR: {e}")
        return

    cfg = load(root)

    if args.key:
        key = args.key.strip().upper()
        if key == "VERSION":
            try:
                print(next_version(root))
            except ValueError as e:
                sys.exit(f"ERROR: {e}")
            return
        if key not in cfg:
            sys.exit(
                f"ERROR: kunci {args.key!r} tidak dikenal. "
                f"Pilihan: {', '.join(JOB_KEYS + ['DUR', 'FRAMES', 'RENDER_FRAMES', 'VERSION'])}"
            )
        print(_text_value(cfg[key]))
        return

    if args.shell:
        print("\n".join(shell_lines(cfg)))
        return

    print(json.dumps(cfg, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
