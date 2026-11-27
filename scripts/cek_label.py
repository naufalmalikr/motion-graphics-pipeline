#!/usr/bin/env python3
"""cek_label.py — lint label overlay dari `01-riset/labels.json` (P1-5).

Label overlay (tag bab, chip, headline kecil) sekarang berasal dari data, bukan
dari daftar hardcoded di `05-overlay/build.py`. Script ini memastikan data itu
masih cocok dengan naskah, audio, dan fakta sebelum overlay dirender.

Yang diperiksa:

1. `labels.json` ada dan bisa dibaca (skema `{"labels": [...]}`).
2. Semua `anchor`/`anchor_end` ditemukan di `words.json`/`script.json`
   (lewat `scripts/cues.py`, aturan yang sama dengan build overlay).
3. Label mulai dalam ±0,3 detik dari kata/kalimat anchor (`offset`).
4. Durasi label > 0,3 detik; kalau ada `anchor_end` + `duration`, label tidak
   melewati cue berikutnya; label juga tidak melewati durasi film.
5. Tidak ada dua label di area yang sama yang tumpang tindih > 0,05 detik.
   `area` opsional dan default-nya `style`; tag dan headline di area berbeda
   boleh tampil bersamaan, tetapi dua style berbeda di `area` yang sama tidak.
6. Angka di teks label ada di `01-riset/fakta.md`. Nomor bab di awal teks
   (`01 / LAYAR`, `08 / JAWABAN`) bukan klaim fakta dan tidak dicek.

Contoh:

    python scripts/cek_label.py --production production/<slug>
    python scripts/cek_label.py --production production/<slug> --strict
    python scripts/cek_label.py --production production/<slug> --json

Exit 1 kalau ada FAIL. `--strict` juga menggagalkan WARN (mis. `labels.json`
hilang atau `fakta.md` tidak ada). Tanpa `--strict`, peringatan hanya dicatat.

Skema satu label:

    {"text": "SUBPIKSEL", "anchor": "S12 tiga subpiksel",
     "offset": 0.0, "duration": 1.5, "style": "tag", "area": "tag"}

`anchor` boleh SID kalimat (`S12`), `SID kata/frasa` (`S12 tiga subpiksel`),
frasa lintas SID, atau `END` (akhir film). `anchor_end` opsional; kalau diisi,
label berakhir di cue itu (kecuali `duration` juga diisi). `area` opsional;
default-nya `style`. Lihat `template/01-riset/labels.json.example`.

Integrasi: `run.py` menjalankan `cek_label.py --production <dir> --strict`
tepat sebelum tahap 6 (build overlay), setelah `words.json` siap. Gagal =
jangan build overlay. Script ini juga bisa dijalankan manual dari root repo
dengan `--production` atau dari folder produksi tanpa argumen.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:  # diimpor sebagai `scripts.cek_label` (unit test)
    from scripts import prodpaths
except ImportError:  # dijalankan langsung: python scripts/cek_label.py
    import prodpaths

sys.path.insert(0, str(Path(__file__).resolve().parent))

import overlay_engine as oe  # noqa: E402
from cues import Cues  # noqa: E402
from jobcfg import muat as muat_jobcfg  # noqa: E402

OFFSET_TOLERAN = 0.3
DURASI_MIN = 0.3
OVERLAP_TOLERAN = 0.05
BATAS_TOLERAN = 0.05

# Nomor bab di awal tag: "01 / LAYAR". Bukan angka fakta.
ORDINAL_RE = re.compile(r"^\s*\d{1,2}\s*/\s*")
DIGIT_RE = re.compile(r"\d+(?:[.,]\d+)*")


def _check(cek_id: str, nama: str, status: str, detail: str) -> dict:
    return {"id": cek_id, "nama": nama, "status": status, "detail": detail}


def _potong(items: list[str], maks: int = 6) -> str:
    if len(items) <= maks:
        return ", ".join(items)
    return ", ".join(items[:maks]) + f", ... (+{len(items) - maks})"


def _fmt(nilai: float) -> str:
    return f"{nilai:.2f}".replace(".", ",")


def angka_label(teks: str) -> list[str]:
    """Angka digit di teks label, tanpa nomor bab di awal."""
    return DIGIT_RE.findall(ORDINAL_RE.sub("", str(teks)))


def angka_ada_di_fakta(token: str, fakta: str) -> bool:
    """Cocokkan angka label dengan fakta.md (titik/ribuan dinormalisasi)."""
    if not fakta:
        return False
    kandidat = {token, token.replace(".", "").replace(",", "")}
    for varian in kandidat:
        pola = rf"(?<![\d.,]){re.escape(varian)}(?![\d.,])"
        if re.search(pola, fakta):
            return True
    return False


def resolve_production(explicit: str | None) -> Path:
    """Cari folder produksi lewat prodpaths, fallback ke --production."""
    eksplisit: Path | None = None
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_absolute() and not p.is_dir():
            p = prodpaths.REPO_ROOT / p
        eksplisit = p.resolve()
    try:
        return prodpaths.production_root()
    except SystemExit:
        if eksplisit is not None and eksplisit.is_dir():
            return eksplisit
        if eksplisit is not None:
            raise SystemExit(
                f"ERROR: folder produksi tidak ditemukan: {eksplisit}\n"
                "Cek --production production/<slug>."
            )
        raise


def _muat_words(production: Path) -> tuple[Cues, float]:
    words_path = production / "04-audio" / "words.json"
    if not words_path.is_file():
        raise SystemExit(
            f"ERROR: {words_path} tidak ada. Jalankan tahap 2 (TTS + alignment) "
            "dulu; tanpa words.json anchor label tidak bisa dicek."
        )
    script_path = production / "04-audio" / "script.json"
    C = Cues(
        words_path=words_path,
        script_path=script_path if script_path.is_file() else None,
    )
    try:
        total = float(muat_jobcfg(production)["DUR"])
    except (SystemExit, KeyError, ValueError):
        total = float(getattr(C, "dur", 0.0) or 0.0)
    return C, total


def lint_labels(production: Path, strict: bool = False) -> dict:
    """Periksa labels.json satu produksi. Tidak mencetak; dipakai unit test."""
    production = Path(production)
    labels_path = production / "01-riset" / "labels.json"
    fakta_path = production / "01-riset" / "fakta.md"
    fakta = fakta_path.read_text(encoding="utf-8-sig") if fakta_path.is_file() else ""

    checks: list[dict] = []
    label_list: list[dict] = []
    path_dipakai: Path | None = labels_path if labels_path.is_file() else None

    if not labels_path.is_file():
        checks.append(_check(
            "labels_json", "labels.json",
            "fail" if strict else "warn",
            f"{labels_path} belum ada; produksi baru wajib punya labels.json. "
            "Build overlay tanpa fallback akan gagal (fallback hanya untuk "
            "legacy dengan --allow-fallback).",
        ))
    else:
        try:
            data = json.loads(labels_path.read_text(encoding="utf-8-sig"))
            label_list = data.get("labels") if isinstance(data, dict) else data
            if not isinstance(label_list, list):
                raise ValueError("kunci 'labels' harus berupa list")
            checks.append(_check(
                "labels_json", "labels.json", "ok",
                f"{len(label_list)} label dari {labels_path}",
            ))
            if not label_list:
                checks.append(_check(
                    "labels_kosong", "Label kosong", "warn",
                    "labels.json tidak berisi label; overlay tidak akan "
                    "menampilkan tag bab.",
                ))
        except (ValueError, json.JSONDecodeError) as exc:
            checks.append(_check(
                "labels_json", "labels.json", "fail",
                f"{labels_path} tidak bisa dibaca: {exc}",
            ))
            label_list = []

    C = None
    total = 0.0
    if label_list:
        C, total = _muat_words(production)
        checks.append(_check(
            "durasi_film", "Durasi film", "ok",
            f"DUR {_fmt(total)} dtk (job.env/words.json)",
        ))

    valid: list[dict] = []
    for i, lab in enumerate(label_list):
        if not isinstance(lab, dict):
            checks.append(_check(
                f"label_{i}", f"Label #{i + 1}", "fail",
                "entri label harus objek JSON",
            ))
            continue

        teks = str(lab.get("text", "")).strip()
        nama = f"Label #{i + 1} {teks!r}" if teks else f"Label #{i + 1}"
        anchor = str(lab.get("anchor", "")).strip()
        anchor_end = lab.get("anchor_end")
        anchor_end = str(anchor_end).strip() if anchor_end is not None else ""
        style = str(lab.get("style", "tag")).strip().lower()
        # Area visual label; default-nya style supaya data lama tetap jalan.
        area = str(lab.get("area") or style).strip() or style

        if not teks:
            checks.append(_check(f"label_{i}_teks", nama, "fail",
                                 "field 'text' kosong"))
            continue
        if style not in oe.LABEL_STYLES:
            checks.append(_check(
                f"label_{i}_style", nama, "fail",
                f"style {style!r} tidak didukung "
                f"(pilih {', '.join(oe.LABEL_STYLES)})",
            ))
            continue

        # --- anchor ---
        try:
            waktu_anchor = oe.waktu_anchor(C, anchor, total)
        except (KeyError, SystemExit, ValueError) as exc:
            checks.append(_check(
                f"label_{i}_anchor", nama, "fail",
                f"anchor {anchor!r} tidak ditemukan di words.json/script.json: "
                f"{exc}",
            ))
            continue
        checks.append(_check(
            f"label_{i}_anchor", nama, "ok",
            f"anchor {anchor!r} = {_fmt(waktu_anchor)} dtk",
        ))

        try:
            offset = float(lab.get("offset", 0.0) or 0.0)
        except (TypeError, ValueError):
            checks.append(_check(f"label_{i}_offset", nama, "fail",
                                 "offset bukan angka"))
            continue
        if abs(offset) > OFFSET_TOLERAN + 1e-9:
            checks.append(_check(
                f"label_{i}_offset", nama, "fail",
                f"offset {offset:+.2f} dtk di luar ±{OFFSET_TOLERAN} dtk "
                "dari kata anchor",
            ))
        else:
            checks.append(_check(
                f"label_{i}_offset", nama, "ok",
                f"mulai {_fmt(waktu_anchor + offset)} dtk "
                f"(offset {offset:+.2f}, toleransi ±{OFFSET_TOLERAN})",
            ))

        # --- akhir / durasi ---
        mulai = waktu_anchor + offset
        durasi_field = lab.get("duration")
        try:
            durasi_field = (None if durasi_field in (None, "")
                            else float(durasi_field))
        except (TypeError, ValueError):
            checks.append(_check(f"label_{i}_durasi", nama, "fail",
                                 "duration bukan angka"))
            continue

        akhir_cue = None
        if anchor_end:
            try:
                akhir_cue = oe.waktu_anchor(C, anchor_end, total)
            except (KeyError, SystemExit, ValueError) as exc:
                checks.append(_check(
                    f"label_{i}_anchor_end", nama, "fail",
                    f"anchor_end {anchor_end!r} tidak ditemukan: {exc}",
                ))
                continue

        if akhir_cue is not None and durasi_field is not None:
            akhir = mulai + durasi_field
            batas = akhir_cue + BATAS_TOLERAN
            if akhir > batas:
                checks.append(_check(
                    f"label_{i}_durasi", nama, "fail",
                    f"selesai {_fmt(akhir)} dtk melewati cue berikutnya "
                    f"{anchor_end!r} pada {_fmt(akhir_cue)} dtk",
                ))
                continue
        elif akhir_cue is not None:
            akhir = akhir_cue + offset
        elif durasi_field is not None:
            akhir = mulai + durasi_field
        else:
            checks.append(_check(
                f"label_{i}_durasi", nama, "fail",
                "tidak ada 'anchor_end' atau 'duration'; akhir label tidak jelas",
            ))
            continue

        durasi = akhir - mulai
        if durasi <= DURASI_MIN:
            checks.append(_check(
                f"label_{i}_durasi", nama, "fail",
                f"durasi {_fmt(durasi)} dtk <= {DURASI_MIN} dtk",
            ))
            continue
        if akhir > total + BATAS_TOLERAN:
            checks.append(_check(
                f"label_{i}_durasi", nama, "fail",
                f"selesai {_fmt(akhir)} dtk melewati durasi film "
                f"{_fmt(total)} dtk",
            ))
            continue
        checks.append(_check(
            f"label_{i}_durasi", nama, "ok",
            f"{_fmt(mulai)}–{_fmt(akhir)} dtk ({_fmt(durasi)} dtk)",
        ))

        # --- angka vs fakta.md ---
        angka = angka_label(teks)
        if angka:
            unik = list(dict.fromkeys(angka))
            hilang = [a for a in unik if not angka_ada_di_fakta(a, fakta)]
            if not fakta:
                checks.append(_check(
                    f"label_{i}_angka", nama,
                    "fail" if strict else "warn",
                    "fakta.md tidak ada; angka label tidak bisa dicek: "
                    + _potong(unik),
                ))
            elif hilang:
                checks.append(_check(
                    f"label_{i}_angka", nama, "fail",
                    "angka tidak ada di fakta.md: " + _potong(hilang),
                ))
            else:
                checks.append(_check(
                    f"label_{i}_angka", nama, "ok",
                    "angka ada di fakta.md: " + _potong(unik),
                ))

        valid.append({
            "teks": teks, "style": style, "area": area,
            "start": mulai, "end": akhir, "anchor": anchor,
        })

    # --- overlap hanya di area yang sama ---
    # Default area = style, jadi data lama tetap dicek per gaya. Dua style
    # berbeda yang sengaja ditaruh di area yang sama tetap gagal.
    tumpang: list[str] = []
    for a in range(len(valid)):
        for b in range(a + 1, len(valid)):
            kiri, kanan = valid[a], valid[b]
            if kiri["area"] != kanan["area"]:
                continue
            lebar = min(kiri["end"], kanan["end"]) - max(kiri["start"],
                                                         kanan["start"])
            if lebar > OVERLAP_TOLERAN:
                tumpang.append(
                    f"{kiri['teks']!r} vs {kanan['teks']!r} "
                    f"({_fmt(lebar)} dtk, area {kiri['area']})"
                )
    if len(valid) >= 2:
        if tumpang:
            checks.append(_check(
                "overlap", "Overlap label", "fail",
                "label bertumpang tindih di area yang sama: "
                + _potong(tumpang, 4),
            ))
        else:
            checks.append(_check(
                "overlap", "Overlap label", "ok",
                f"tidak ada overlap >{OVERLAP_TOLERAN:g} dtk pada area "
                "yang sama",
            ))

    ringkasan = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
    for c in checks:
        ringkasan[c["status"]] = ringkasan.get(c["status"], 0) + 1

    gagal = ringkasan["fail"] > 0 or (strict and ringkasan["warn"] > 0)
    laporan = {
        "production": str(production),
        "labels_path": str(path_dipakai) if path_dipakai else None,
        "fakta_path": str(fakta_path) if fakta_path.is_file() else None,
        "strict": strict,
        "jumlah_label": len(label_list),
        "label_valid": len(valid),
        "checks": checks,
        "ringkasan": ringkasan,
        "verdict": "FAIL" if gagal else "PASS",
        "exit_code": 1 if gagal else 0,
    }
    return laporan


def cetak_manusia(laporan: dict) -> None:
    print(f"Produksi : {laporan['production']}")
    print(f"Labels   : {laporan['labels_path'] or '(tidak ditemukan)'}")
    print(f"Fakta    : {laporan['fakta_path'] or '(tidak ditemukan)'}")
    print(f"Mode     : {'strict' if laporan['strict'] else 'normal'}")
    print(f"Ukur     : {laporan['jumlah_label']} label, "
          f"{laporan['label_valid']} valid")
    print()
    for c in laporan["checks"]:
        print(f"[{c['status']}]".ljust(7) + f"{c['nama']:<34} {c['detail']}")
    print()
    r = laporan["ringkasan"]
    print(f"Ringkasan: {r['ok']} ok, {r['warn']} warn, "
          f"{r['fail']} fail, {r['info']} info")
    if laporan["verdict"] == "FAIL":
        print(f"VERDICT: FAIL — perbaiki labels.json/anchor sebelum build "
              f"overlay (strict={laporan['strict']}).")
    elif r["warn"]:
        print(f"VERDICT: PASS — {r['warn']} peringatan "
              "(catat; pakai --strict untuk menggagalkan).")
    else:
        print("VERDICT: PASS — tidak ada peringatan")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint label overlay dari 01-riset/labels.json (P1-5).",
    )
    parser.add_argument(
        "--production",
        help="Folder produksi, mis. production/<slug> (default: cari otomatis)",
    )
    parser.add_argument(
        "--strict", action="store_true",
        help="WARN juga menggagalkan (mis. labels.json atau fakta.md tidak ada)",
    )
    parser.add_argument("--json", action="store_true", help="Keluaran JSON")
    args = parser.parse_args(argv)

    production = resolve_production(args.production)
    laporan = lint_labels(production, strict=args.strict)

    if args.json:
        print(json.dumps(laporan, ensure_ascii=False, indent=2))
    else:
        cetak_manusia(laporan)
    return laporan["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
