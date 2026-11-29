#!/usr/bin/env python3
"""riwayat.py — tulis satu baris `production/<slug>/history.md` (P2-1).

Dipanggil `scripts/06_finalize.sh` setelah semua output jadi. Skrip ini juga
bisa dipakai manual kalau perlu mengoreksi catatan satu versi.

Yang diisi:

- versi      : `--versi`, atau `jobcfg.versi_berikut()` (VERSION / riwayat);
- tanggal    : lokal, `YYYY-MM-DD`;
- durasi     : `--durasi` (detik, ditulis dengan koma Indonesia + " dtk");
- kata       : `--kata`, atau jumlah kata `04-audio/words.json`;
- perubahan  : `--perubahan` (default "finalisasi");
- skor juri  : `--skor`, atau rata-rata konten/teknis dari
               `06-output/judge/judge-v<N>.json` terbaru (kosong kalau tidak ada);
- output     : `--output`, daftar file yang dibuat;
- catatan    : `--catatan`.

Baris dengan versi yang sama diperbarui, bukan diduplikasi.

Pakai (dari root repo):

    python scripts/riwayat.py --production production/<slug> \
        --versi 1 --durasi 60.133 \
        --output "film-final.mp4, <slug>-v1.mp4, cover.jpg" \
        --catatan "I=-16,2 LUFS, TP=-1,9 dBTP"
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jobcfg  # noqa: E402


def _desimal_id(nilai: float, digit: int = 1) -> str:
    return f"{nilai:.{digit}f}".replace(".", ",")


def _rata_angka(data: dict | None) -> float | None:
    """Rata-rata nilai numerik sebuah blok rubrik; None kalau tidak ada."""
    if not isinstance(data, dict):
        return None
    angka = []
    for nilai in data.values():
        if isinstance(nilai, bool):
            continue
        try:
            angka.append(float(nilai))
        except (TypeError, ValueError):
            continue
    if not angka:
        return None
    return sum(angka) / len(angka)


def _nomor_juri(path: Path) -> int | None:
    cocok = re.fullmatch(r"judge-v(\d+)\.json", path.name)
    return int(cocok.group(1)) if cocok else None


def skor_juri(production: Path) -> str:
    """Ringkas judge-v<N>.json terbaru: `konten / teknis (PUTUSAN)`.

    Kosong kalau belum ada hasil juri. File yang bukan JSON valid dilewati;
    kalau file terbaru rusak, file sebelumnya dipakai.
    """
    folder = Path(production) / "06-output" / "juri"
    if not folder.is_dir():
        return ""

    kandidat = []
    for path in folder.glob("judge-v*.json"):
        nomor = _nomor_juri(path)
        if nomor is not None:
            kandidat.append((nomor, path))

    for _, path in sorted(kandidat, reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue

        konten = _rata_angka(data.get("konten"))
        teknis = _rata_angka(data.get("teknis"))
        if konten is None and teknis is None:
            continue

        kiri = _desimal_id(konten) if konten is not None else "-"
        kanan = _desimal_id(teknis) if teknis is not None else "-"
        teks = f"{kiri} / {kanan}"
        putusan = str(data.get("putusan", "")).strip()
        if putusan:
            teks += f" ({putusan})"
        return teks
    return ""


def format_durasi(mentah) -> str:
    """Detik -> `60,13 dtk`; teks yang sudah berisi satuan dibiarkan."""
    if mentah is None:
        return ""
    teks = str(mentah).strip()
    if not teks:
        return ""
    try:
        detik = float(teks)
    except ValueError:
        return teks
    return f"{_desimal_id(detik, 2)} dtk"


def tulis(production: Path, versi: int | None = None,
          tanggal: str | None = None, durasi: str | None = None,
          kata: int | None = None, perubahan: str = "finalisasi",
          skor: str | None = None, output: str = "",
          catatan: str = "", template: Path | None = None) -> tuple[Path, int]:
    """Tulis/perbarui satu baris; return (path, versi)."""
    root = Path(production).resolve()
    if versi is None:
        versi = jobcfg.versi_berikut(root)

    if tanggal is None:
        tanggal = datetime.now().astimezone().strftime("%Y-%m-%d")
    if kata is None:
        kata = jobcfg.jumlah_kata(root)
    if skor is None:
        skor = skor_juri(root)

    entri = {
        "versi": versi,
        "tanggal": tanggal,
        "durasi": format_durasi(durasi),
        "kata": "" if kata is None else kata,
        "perubahan": perubahan or "finalisasi",
        "skor": skor,
        "output": output,
        "catatan": catatan,
    }
    path = jobcfg.tulis_baris_riwayat(
        root, entri, template=template,
    )
    return path, versi


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Tulis satu baris history.md untuk satu versi output.",
    )
    parser.add_argument("--production", metavar="DIR",
                        help="folder produksi (default: MGP_PRODUCTION/cwd)")
    parser.add_argument("--versi", type=int, default=None,
                        help="nomor versi (default: versi berikutnya)")
    parser.add_argument("--tanggal", default=None,
                        help="tanggal lokal YYYY-MM-DD (default: hari ini)")
    parser.add_argument("--durasi", default=None,
                        help="durasi terukur dalam detik")
    parser.add_argument("--kata", type=int, default=None,
                        help="jumlah kata (default: dari words.json)")
    parser.add_argument("--perubahan", default="finalisasi",
                        help="ringkasan perubahan (default: finalisasi)")
    parser.add_argument("--skor", default=None,
                        help="skor juri; default: baca judge-v*.json terbaru")
    parser.add_argument("--output", default="",
                        help="daftar file output yang dibuat")
    parser.add_argument("--catatan", default="",
                        help="catatan tambahan (mis. loudness)")
    parser.add_argument("--template", default=None,
                        help="history.md.example untuk produksi baru")
    args = parser.parse_args()

    if args.versi is not None and args.versi < 1:
        sys.exit(f"ERROR: --versi harus >= 1, bukan {args.versi}.")

    root = Path(args.production).resolve() if args.production \
        else jobcfg.production_root()

    try:
        path, versi = tulis(
            root,
            versi=args.versi,
            tanggal=args.tanggal,
            durasi=args.durasi,
            kata=args.kata,
            perubahan=args.perubahan,
            skor=args.skor,
            output=args.output,
            catatan=args.catatan,
            template=Path(args.template) if args.template else None,
        )
    except ValueError as e:
        sys.exit(f"ERROR: {e}")

    print(f"→ riwayat v{versi}: {path}")


if __name__ == "__main__":
    main()
