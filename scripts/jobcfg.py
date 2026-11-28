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

`AUDIO_PREP` adalah saklar prep audio di `scripts/04_tts_align.py` dan
disimpan sebagai string, bukan INT/FLOAT: `1` (default) memakai pangkas jeda
0.12/0.30 dtk + atempo maks 1.10x + loudnorm prep; `0` memakai perilaku lama
(0.15/0.4 tanpa atempo/loudnorm). `run.py` meneruskan nilai ini apa adanya ke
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
- Kalau tidak ada, `versi_berikut()` membaca `production/<slug>/riwayat.md`
  dan memakai versi terakhir + 1 (mulai 1).
- `riwayat.md` adalah tabel Markdown; `tulis_baris_riwayat()` menambah satu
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
    "TOPBAR_TOP": "54",
    # Label kanal di topbar/cover. Jangan memakai nama brand; isi kata netral
    # seperti "SAINS", "SAINS WARNA", atau "SAINS DAPUR".
    "TOPBAR_LABEL": "SAINS",
    # 1 = cek kata brand terlarang sebelum render/finalisasi. Produksi lama
    # default 0 supaya tetap bisa direproduksi; template baru memakai 1.
    "BRAND_GUARD": "0",
    # 1 = buat musik.json default (tick label + thump punchline) kalau file
    # itu belum ada. Produksi lama default 0; template baru memakai 1.
    "SFX_DEFAULT": "0",
    "SPP": "16",
}

URUTAN = list(DEFAULTS)

# Nilai yang harus jadi angka (bukan string) di JSON.
INT_KEYS = {
    "FPS", "CAPTION_MAX_WORDS", "CAPTION_MAX_CHARS",
    "CAPTION_BOTTOM", "TOPBAR_TOP", "SPP",
}
FLOAT_KEYS = {"OFFSET", "TAIL", "TARGET_DUR"}

# Kolom riwayat.md (P2-1). Urutan ini juga urutan sel di tabel Markdown.
RIWAYAT_KOLOM = (
    "versi", "tanggal", "durasi", "kata",
    "perubahan", "skor", "output", "catatan",
)

# Dipakai hanya kalau template/riwayat.md.example tidak ada.
RIWAYAT_HEADER = """# Riwayat versi produksi

Satu baris = satu finalisasi. Ditulis `scripts/06_finalize.sh`; jangan
menghapus baris lama. Versi dipatok lewat `VERSION` di `job.env`, atau
otomatis naik dari versi terakhir.

| Versi | Tanggal | Durasi | Kata | Perubahan | Skor juri | Output | Catatan |
|---:|---|---:|---:|---|---|---|---|
"""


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


# ---------------------------------------------------------------
# Versi output + riwayat.md (P2-1)
# ---------------------------------------------------------------
def _root(production: Path | None = None) -> Path:
    return Path(production).resolve() if production else production_root()


def parse_baris_riwayat(baris: str) -> dict | None:
    """Ubah satu baris tabel riwayat.md jadi dict, atau None.

    Header, baris pemisah (`|---|`), dan baris yang kolom versinya bukan
    angka bulat positif diabaikan. Sel berisi teks bebas; `|` di dalam teks
    tidak didukung (penulis selalu membersihkannya).
    """
    teks = baris.strip()
    if not teks.startswith("|"):
        return None

    sel = [s.strip() for s in teks.strip("|").split("|")]
    if len(sel) < len(RIWAYAT_KOLOM):
        return None
    if not sel[0].isdigit():
        return None

    versi = int(sel[0])
    if versi < 1:
        return None
    data = dict(zip(RIWAYAT_KOLOM, sel[:len(RIWAYAT_KOLOM)]))
    data["versi"] = versi
    return data


def baca_riwayat(production: Path | None = None) -> list[dict]:
    """Baca semua baris data riwayat.md (urutan file dipertahankan)."""
    path = _root(production) / "riwayat.md"
    if not path.exists():
        return []

    hasil = []
    for baris in path.read_text(encoding="utf-8").splitlines():
        data = parse_baris_riwayat(baris)
        if data is not None:
            hasil.append(data)
    return hasil


def versi_terakhir(production: Path | None = None) -> int:
    """Versi tertinggi di riwayat.md; 0 kalau riwayat belum ada/berisi."""
    return max((baris["versi"] for baris in baca_riwayat(production)),
               default=0)


def _parse_versi(mentah: str, sumber: str) -> int:
    teks = mentah.strip()
    if not teks.isdigit() or int(teks) < 1:
        raise ValueError(
            f"{sumber}={mentah!r} bukan versi bulat >= 1."
        )
    return int(teks)


def versi_berikut(production: Path | None = None) -> int:
    """Versi untuk finalisasi berikutnya.

    Urutan sumber:
    1. environment `VERSION` (mis. `VERSION=3 bash ../../scripts/...`);
    2. `VERSION` di `job.env`;
    3. versi terakhir di `riwayat.md` + 1 (mulai 1).

    Sumber 1 dan 2 mematok versi: finalisasi ulang memperbarui versi itu,
    bukan menaikkannya. Tanpa VERSION, setiap finalisasi naik satu versi.
    """
    root = _root(production)

    env = os.environ.get("VERSION", "").strip()
    if env:
        return _parse_versi(env, "environment VERSION")

    file_env = baca_env_file(root / "job.env").get("VERSION", "").strip()
    if file_env:
        return _parse_versi(file_env, "job.env VERSION")

    return versi_terakhir(root) + 1


def jumlah_kata(production: Path | None = None) -> int | None:
    """Jumlah kata di words.json, atau None kalau file belum ada."""
    info = muat(production).get("words")
    return int(info["count"]) if info else None


def _bersihkan_sel(nilai) -> str:
    """Satu sel tabel: tanpa newline dan tanpa `|` yang merusak kolom."""
    teks = str(nilai).replace("\r", " ").replace("\n", " ")
    return teks.replace("|", "/").strip()


def format_baris_riwayat(entri: dict) -> str:
    """Format satu dict versi jadi baris tabel Markdown."""
    versi = int(entri["versi"])
    if versi < 1:
        raise ValueError(f"versi riwayat harus >= 1, bukan {versi}.")
    nilai = dict(entri, versi=str(versi))
    sel = [_bersihkan_sel(nilai.get(kunci, "")) for kunci in RIWAYAT_KOLOM]
    return "| " + " | ".join(sel) + " |"


def tulis_baris_riwayat(production: Path | None = None, entri: dict | None = None,
                        template: Path | None = None) -> Path:
    """Tambah/perbarui satu baris di production/<slug>/riwayat.md.

    - File belum ada: disalin dari `template` (default
      `template/riwayat.md.example`), atau header bawaan.
    - Versi yang sama sudah ada: baris itu diganti di tempat (idempoten).
    - Versi baru: ditambahkan di akhir; baris lama tidak disentuh.
    """
    if entri is None:
        raise ValueError("entri riwayat kosong.")

    root = _root(production)
    path = root / "riwayat.md"
    baris_baru = format_baris_riwayat(entri)

    if path.exists():
        teks = path.read_text(encoding="utf-8")
    else:
        kandidat = template or (Path(__file__).resolve().parent.parent
                                / "template" / "riwayat.md.example")
        if kandidat and Path(kandidat).is_file():
            teks = Path(kandidat).read_text(encoding="utf-8")
        else:
            teks = RIWAYAT_HEADER

    baris = teks.splitlines()
    if not baris:
        baris = RIWAYAT_HEADER.splitlines()

    versi = int(entri["versi"])
    posisi = None
    for i, lama in enumerate(baris):
        data = parse_baris_riwayat(lama)
        if data is not None and data["versi"] == versi:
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
        help="cetak satu nilai saja (contoh: --key DUR; VERSION = versi berikut)",
    )
    mode.add_argument(
        "--versi-berikut", action="store_true",
        help="cetak nomor versi untuk finalisasi berikutnya (VERSION/riwayat)",
    )
    args = parser.parse_args()

    root = Path(args.production).resolve() if args.production else None

    if args.versi_berikut:
        try:
            print(versi_berikut(root))
        except ValueError as e:
            sys.exit(f"ERROR: {e}")
        return

    cfg = muat(root)

    if args.key:
        kunci = args.key.strip().upper()
        if kunci == "VERSION":
            try:
                print(versi_berikut(root))
            except ValueError as e:
                sys.exit(f"ERROR: {e}")
            return
        if kunci not in cfg:
            sys.exit(
                f"ERROR: kunci {args.key!r} tidak dikenal. "
                f"Pilihan: {', '.join(URUTAN + ['DUR', 'FRAMES', 'VERSION'])}"
            )
        print(_teks_nilai(cfg[kunci]))
        return

    if args.shell:
        print("\n".join(baris_shell(cfg)))
        return

    print(json.dumps(cfg, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
