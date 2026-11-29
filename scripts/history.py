#!/usr/bin/env python3
"""history.py — tulis satu baris `production/<slug>/history.md` (P2-1).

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

    python scripts/history.py --production production/<slug> \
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


def _desimal_id(value: float, digit: int = 1) -> str:
    return f"{value:.{digit}f}".replace(".", ",")


def _mean_number(data: dict | None) -> float | None:
    """Rata-rata nilai numerik sebuah blok rubrik; None kalau tidak ada."""
    if not isinstance(data, dict):
        return None
    number = []
    for value in data.values():
        if isinstance(value, bool):
            continue
        try:
            number.append(float(value))
        except (TypeError, ValueError):
            continue
    if not number:
        return None
    return sum(number) / len(number)


def _number_judge(path: Path) -> int | None:
    cocok = re.fullmatch(r"judge-v(\d+)\.json", path.name)
    return int(cocok.group(1)) if cocok else None


def judge_score(production: Path) -> str:
    """Ringkas judge-v<N>.json terbaru: `konten / teknis (PUTUSAN)`.

    Kosong kalau belum ada hasil juri. File yang bukan JSON valid dilewati;
    kalau file terbaru rusak, file sebelumnya dipakai.
    """
    folder = Path(production) / "06-output" / "juri"
    if not folder.is_dir():
        return ""

    kandidat = []
    for path in folder.glob("judge-v*.json"):
        number_2 = _number_judge(path)
        if number_2 is not None:
            kandidat.append((number_2, path))

    for _, path in sorted(kandidat, reverse=True):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue

        content = _mean_number(data.get("konten"))
        technical = _mean_number(data.get("teknis"))
        if content is None and technical is None:
            continue

        left = _desimal_id(content) if content is not None else "-"
        right = _desimal_id(technical) if technical is not None else "-"
        text = f"{left} / {right}"
        verdict = str(data.get("putusan", "")).strip()
        if verdict:
            text += f" ({verdict})"
        return text
    return ""


def format_duration(raw) -> str:
    """Detik -> `60,13 dtk`; teks yang sudah berisi satuan dibiarkan."""
    if raw is None:
        return ""
    text = str(raw).strip()
    if not text:
        return ""
    try:
        seconds = float(text)
    except ValueError:
        return text
    return f"{_desimal_id(seconds, 2)} dtk"


def write(production: Path, version: int | None = None,
          date: str | None = None, duration: str | None = None,
          words: int | None = None, changes: str = "finalize",
          score: str | None = None, output: str = "",
          notes: str = "", template: Path | None = None) -> tuple[Path, int]:
    """Tulis/perbarui satu baris; return (path, versi)."""
    root = Path(production).resolve()
    if version is None:
        version = jobcfg.next_version(root)

    if date is None:
        date = datetime.now().astimezone().strftime("%Y-%m-%d")
    if words is None:
        words = jobcfg.word_count(root)
    if score is None:
        score = judge_score(root)

    entry = {
        "version": version,
        "date": date,
        "duration": format_duration(duration),
        "words": "" if words is None else words,
        "changes": changes or "finalize",
        "score": score,
        "output": output,
        "notes": notes,
    }
    path = jobcfg.write_history_row(
        root, entry, template=template,
    )
    return path, version


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Tulis satu baris history.md untuk satu versi output.",
    )
    parser.add_argument("--production", metavar="DIR",
                        help="folder produksi (default: MGP_PRODUCTION/cwd)")
    parser.add_argument("--version", type=int, default=None,
                        help="nomor versi (default: versi berikutnya)")
    parser.add_argument("--date", default=None,
                        help="tanggal lokal YYYY-MM-DD (default: hari ini)")
    parser.add_argument("--duration", default=None,
                        help="durasi terukur dalam detik")
    parser.add_argument("--words", type=int, default=None,
                        help="jumlah kata (default: dari words.json)")
    parser.add_argument("--changes", default="finalize",
                        help="ringkasan perubahan (default: finalisasi)")
    parser.add_argument("--score", default=None,
                        help="skor juri; default: baca judge-v*.json terbaru")
    parser.add_argument("--output", default="",
                        help="daftar file output yang dibuat")
    parser.add_argument("--notes", default="",
                        help="catatan tambahan (mis. loudness)")
    parser.add_argument("--template", default=None,
                        help="history.md.example untuk produksi baru")
    args = parser.parse_args()

    if args.version is not None and args.version < 1:
        sys.exit(f"ERROR: --versi harus >= 1, bukan {args.version}.")

    root = Path(args.production).resolve() if args.production \
        else jobcfg.production_root()

    try:
        path, version_2 = write(
            root,
            version=args.version,
            date=args.date,
            duration=args.duration,
            words=args.words,
            changes=args.changes,
            score=args.score,
            output=args.output,
            notes=args.notes,
            template=Path(args.template) if args.template else None,
        )
    except ValueError as e:
        sys.exit(f"ERROR: {e}")

    print(f"→ riwayat v{version_2}: {path}")


if __name__ == "__main__":
    main()
