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


def read_configuration(production: Path | None = None) -> dict[str, str]:
    """Gabungkan default → job.env → environment (environment menang)."""
    root = Path(production).resolve() if production else production_root()

    nilai = dict(DEFAULTS)
    nilai.update(read_env_file(root / "job.env"))
    for kunci in JOB_KEYS:
        env = os.environ.get(kunci, "").strip()
        if env:
            nilai[kunci] = env
    return nilai


def _to_int(kunci: str, mentah: str) -> int:
    try:
        return int(float(mentah))
    except ValueError:
        sys.exit(f"ERROR: {kunci}={mentah!r} bukan angka bulat.")


def _to_float(kunci: str, mentah: str) -> float:
    try:
        return float(mentah)
    except ValueError:
        sys.exit(f"ERROR: {kunci}={mentah!r} bukan angka.")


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
    for kunci in JOB_KEYS:
        mentah = dasar[kunci]
        if kunci in INT_KEYS:
            cfg[kunci] = _to_int(kunci, mentah)
        elif kunci in FLOAT_KEYS:
            cfg[kunci] = _to_float(kunci, mentah)
        else:
            cfg[kunci] = mentah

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


def parse_history_row(baris: str) -> dict | None:
    """Ubah satu baris tabel history.md jadi dict, atau None.

    Header, baris pemisah (`|---|`), dan baris yang kolom versinya bukan
    angka bulat positif diabaikan. Sel berisi teks bebas; `|` di dalam teks
    tidak didukung (penulis selalu membersihkannya).
    """
    teks = baris.strip()
    if not teks.startswith("|"):
        return None

    sel = [s.strip() for s in teks.strip("|").split("|")]
    if len(sel) < len(HISTORY_COLUMNS):
        return None
    if not sel[0].isdigit():
        return None

    versi = int(sel[0])
    if versi < 1:
        return None
    data = dict(zip(HISTORY_COLUMNS, sel[:len(HISTORY_COLUMNS)]))
    data["version"] = versi
    return data


def read_history(production: Path | None = None) -> list[dict]:
    """Baca semua baris data history.md (urutan file dipertahankan)."""
    path = _root(production) / "history.md"
    if not path.exists():
        return []

    hasil = []
    for baris in path.read_text(encoding="utf-8").splitlines():
        data = parse_history_row(baris)
        if data is not None:
            hasil.append(data)
    return hasil


def last_version(production: Path | None = None) -> int:
    """Versi tertinggi di history.md; 0 kalau riwayat belum ada/berisi."""
    return max((baris["version"] for baris in read_history(production)),
               default=0)


def _parse_version(mentah: str, sumber: str) -> int:
    teks = mentah.strip()
    if not teks.isdigit() or int(teks) < 1:
        raise ValueError(
            f"{sumber}={mentah!r} bukan versi bulat >= 1."
        )
    return int(teks)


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


def _bersihkan_cell(nilai) -> str:
    """Satu sel tabel: tanpa newline dan tanpa `|` yang merusak kolom."""
    teks = str(nilai).replace("\r", " ").replace("\n", " ")
    return teks.replace("|", "/").strip()


def format_history_row(entri: dict) -> str:
    """Format satu dict versi jadi baris tabel Markdown."""
    version = int(entri["version"])
    if version < 1:
        raise ValueError(f"history version must be >= 1, got {version}.")
    nilai = dict(entri, version=str(version))
    sel = [_bersihkan_cell(nilai.get(kunci, "")) for kunci in HISTORY_COLUMNS]
    return "| " + " | ".join(sel) + " |"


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
    baris_baru = format_history_row(entri)

    if path.exists():
        teks = path.read_text(encoding="utf-8")
    else:
        kandidat = template or (Path(__file__).resolve().parent.parent
                                / "template" / "history.md.example")
        if kandidat and Path(kandidat).is_file():
            teks = Path(kandidat).read_text(encoding="utf-8")
        else:
            teks = HISTORY_HEADER

    baris = teks.splitlines()
    if not baris:
        baris = HISTORY_HEADER.splitlines()

    version = int(entri["version"])
    posisi = None
    for i, lama in enumerate(baris):
        data = parse_history_row(lama)
        if data is not None and data["version"] == version:
            posisi = i
            break

    if posisi is None:
        # Buang baris kosong di ujung supaya tabel tetap rapat.
        while baris and not baris[-1].strip():
            baris.pop()
        baris.append(baris_baru)
    else:
        baris[posisi] = baris_baru

    sementara = path.with_name(path.name + ".tmp")
    sementara.write_text("\n".join(baris) + "\n", encoding="utf-8")
    os.replace(sementara, path)
    return path


def _text_value(nilai) -> str:
    if isinstance(nilai, bool):
        return "1" if nilai else "0"
    return str(nilai)


def shell_quote(nilai) -> str:
    """Kutip satu nilai supaya aman di `eval`/`source` bash."""
    teks = _text_value(nilai)
    return "'" + teks.replace("'", "'\\''") + "'"


def shell_lines(cfg: dict) -> list[str]:
    kunci = JOB_KEYS + ["DUR", "FRAMES", "RENDER_FRAMES"]
    return [f"{k}={shell_quote(cfg[k])}" for k in kunci]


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
        kunci = args.key.strip().upper()
        if kunci == "VERSION":
            try:
                print(next_version(root))
            except ValueError as e:
                sys.exit(f"ERROR: {e}")
            return
        if kunci not in cfg:
            sys.exit(
                f"ERROR: kunci {args.key!r} tidak dikenal. "
                f"Pilihan: {', '.join(JOB_KEYS + ['DUR', 'FRAMES', 'RENDER_FRAMES', 'VERSION'])}"
            )
        print(_text_value(cfg[kunci]))
        return

    if args.shell:
        print("\n".join(shell_lines(cfg)))
        return

    print(json.dumps(cfg, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
