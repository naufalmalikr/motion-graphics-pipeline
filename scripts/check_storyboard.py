#!/usr/bin/env python3
"""check_storyboard.py — lint rencana adegan `01-research/storyboard.md` (Gate 0).

Rencana adegan adalah tabel beat visual: satu baris = satu beat, kolom =
SID naskah, objek yang tampil, aksi, dan peran beat. Script ini memastikan
rencana itu masih cocok dengan naskah sebelum TTS dirender.

Yang diperiksa:

1. `storyboard.md` ada dan punya tabel dengan kolom `SID`, `Objek`, `Aksi`,
   `Peran` (urutan bebas, huruf besar/kecil tidak masalah).
2. Setiap baris beat mengisi keempat kolom; SID boleh rentang (`S02–S05`).
3. Setiap SID di tabel ada di `01-research/narration.txt`. Naskah ber-prefix
   (`S01|...`) dibaca per baris; naskah tanpa prefix dipecah per kalimat
   dengan aturan yang sama seperti tahap 2.
4. Semua SID naskah tercakup minimal satu beat.
5. Beat pertama berperan Hook; beat terakhir berperan Loop/Penutup.
6. Objek di beat pertama muncul lagi di beat terakhir (loop visual).
7. Urutan beat tidak mundur; SID yang dipakai lebih dari satu beat dicatat.
8. Beat cukup detail secara kasar: kolom `Aksi` minimal 8 kata dan menyebut
   kamera/sudut. Ambang ini rendah dan hanya penanda; apakah shot-nya benar-
   benar terbayang tetap dinilai manusia di Gate 0.

Yang **tidak** dinilai: apakah detailnya masuk akal, komposisi, gerak, dan
rasa visual. Itu tetap milik manusia di Gate 0/Gate 2. Script ini juga tidak
membaca `scene.py`; rencana adalah kontrak kreatif, bukan kode render.

Contoh:

    python scripts/check_storyboard.py --production production/<slug>
    python scripts/check_storyboard.py --production production/<slug> --strict
    python scripts/check_storyboard.py --production production/<slug> --json

Exit 1 kalau ada FAIL. `--strict` juga menggagalkan WARN (mis. `storyboard.md`
hilang, SID naskah tidak tercakup, atau objek hook tidak kembali).

Skema tabel (sel detail, bukan placeholder):

    | SID | Objek | Aksi | Peran |
    |---|---|---|---|
    | S01 | rice cooker | Close-up tiga perempat dari kanan, rice cooker putih di meja kayu, tombol ditekan, lampu indikator menyala, kamera menahan | Hook |
    | S02–S06 | rice cooker, panel, mangkuk | Kamera turun ke panel bawah, tutup dibuka, mangkuk dalam terangkat pelan, uap tipis naik, latar meja tetap | Mekanisme |
    | S07 | rice cooker, panel | Kamera kembali ke posisi awal, panel menutup, rice cooker utuh seperti frame pertama | Loop |
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

try:  # diimpor sebagai `scripts.cek_adegan` (unit test)
    from scripts import check_narration, prodpaths
except ImportError:  # dijalankan langsung: python scripts/check_storyboard.py
    import check_narration
    import prodpaths

sys.path.insert(0, str(Path(__file__).resolve().parent))

COLUMN_REQUIRED = ("sid", "objek", "aksi", "peran")
ROLE_START = "hook"
ROLE_END = ("loop", "penutup")

# Ambang detail sengaja rendah: menangkap sel placeholder seperti "objek utuh",
# bukan menilai mutu rencana. Kamera wajib disebut karena setiap shot punya
# sudut pandang; tanpa itu manusia di Gate 0 tidak bisa membayangkan frame.
MIN_WORD_ACTION = 8
WORD_CAMERA_RE = re.compile(
    r"\b(kamera|shot|angle|close|medium|wide|makro|macro|overhead|pov|"
    r"dolly|orbit|pan|tilt|zoom|tracking|fokus|focus)\b",
    re.IGNORECASE,
)
# Scene loop butuh lebih dari objek yang sama: kamera/pose harus kembali ke
# frame pertama. Ini penanda teks; verifikasi sebenarnya di qa_scene/cek_loop.
WORD_LOOP_POSE_RE = re.compile(
    r"\b(kembali|sama|frame pertama|posisi awal|pose awal|"
    r"komposisi awal|seperti semula)\b",
    re.IGNORECASE,
)

# Sama dengan tahap 2: hanya `S01|...` yang dianggap prefix baris. `S01:`
# tidak diterima supaya SID di sini tidak berbeda dari SID di words.json.
PREFIX_RE = re.compile(r"^\s*(S\d{1,3})\s*\|\s*(.*)$")
SID_RE = re.compile(r"^S(\d{1,3})$", re.IGNORECASE)
RANGE_RE = re.compile(
    r"^(S\d{1,3})\s*(?:[–—-]|\.\.)\s*(S\d{1,3})$", re.IGNORECASE
)


def _check(cek_id: str, nama: str, status: str, detail: str) -> dict:
    return {"id": cek_id, "nama": nama, "status": status, "detail": detail}


def _cut(items: list[str], maks: int = 6) -> str:
    if len(items) <= maks:
        return ", ".join(items)
    return ", ".join(items[:maks]) + f", ... (+{len(items) - maks})"


def _norm_sid(token: str) -> str:
    token = token.strip()
    m = SID_RE.match(token)
    if not m:
        raise ValueError(token)
    return f"S{int(m.group(1)):02d}"


def parse_sid_cell(teks: str) -> tuple[list[str], list[str]]:
    """Pecah sel SID jadi daftar SID; rentang `S02–S05` diperluas."""
    hasil: list[str] = []
    salah: list[str] = []
    for bagian in re.split(r"[,;/]", teks):
        bagian = bagian.strip()
        if not bagian:
            continue
        m = RANGE_RE.match(bagian)
        if m:
            awal = int(SID_RE.match(m.group(1)).group(1))
            akhir = int(SID_RE.match(m.group(2)).group(1))
            if akhir < awal:
                salah.append(f"{bagian} (rentang terbalik)")
                continue
            hasil.extend(f"S{n:02d}" for n in range(awal, akhir + 1))
            continue
        try:
            hasil.append(_norm_sid(bagian))
        except ValueError:
            salah.append(bagian)
    return list(dict.fromkeys(hasil)), salah


def split_objects(teks: str) -> list[str]:
    """Pisahkan objek dengan koma/titik koma; spasi dirapikan."""
    hasil: list[str] = []
    for bagian in re.split(r"[,;/]", teks):
        nama = " ".join(bagian.split()).strip(" .")
        if nama:
            hasil.append(nama)
    return list(dict.fromkeys(hasil))


def _cell(sel: list[str], i: int) -> str:
    return sel[i].strip() if i < len(sel) else ""


def parse_table(teks: str) -> tuple[list[str] | None, dict[str, int] | None,
                                    list[tuple[int, list[str]]]]:
    """Ambil tabel pertama yang punya semua kolom wajib."""
    header: list[str] | None = None
    idx: dict[str, int] | None = None
    baris: list[tuple[int, list[str]]] = []

    for nomor, teks_baris in enumerate(teks.splitlines(), start=1):
        line = teks_baris.strip()
        if not line.startswith("|"):
            if header is not None and baris:
                break
            continue
        sel = [s.strip() for s in line.strip("|").split("|")]
        if header is None:
            nama = [s.casefold() for s in sel]
            if all(k in nama for k in COLUMN_REQUIRED):
                header = nama
                idx = {k: nama.index(k) for k in COLUMN_REQUIRED}
            continue
        if all(re.fullmatch(r":?-{2,}:?", s) for s in sel if s):
            continue
        baris.append((nomor, sel))

    return header, idx, baris


def read_narration_sids(path: Path) -> tuple[list[str], str | None]:
    """SID naskah sesuai aturan tahap 2; (daftar, pesan_error|None)."""
    if not path.is_file():
        return [], f"{path} tidak ada"
    baris = [
        b.strip() for b in path.read_text(encoding="utf-8-sig").splitlines()
        if b.strip() and not b.strip().startswith("#")
    ]
    if not baris:
        return [], f"{path} kosong"

    berprefix = [PREFIX_RE.match(b) is not None for b in baris]
    if all(berprefix):
        sids: list[str] = []
        for b in baris:
            m = PREFIX_RE.match(b)
            if not m.group(2).strip():
                return [], f"{path}: kalimat {m.group(1)} kosong"
            sids.append(f"S{int(m.group(1)[1:]):02d}")
        if len(set(sids)) != len(sids):
            return [], f"{path}: SID duplikat ({_cut(sids)})"
        return sids, None

    if any(berprefix):
        return [], (
            f"{path} mencampur baris ber-ID dan tanpa ID; "
            "pakai S01|... untuk semua baris atau tanpa ID sama sekali"
        )

    kalimat = check_narration.split_sentences(" ".join(baris))
    return [f"S{i:02d}" for i in range(1, len(kalimat) + 1)], None


def _report(production: Path, adegan_path: Path, naskah_path: Path,
             strict: bool, beats: list[dict], checks: list[dict]) -> dict:
    ringkasan = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
    for c in checks:
        ringkasan[c["status"]] = ringkasan.get(c["status"], 0) + 1
    gagal = ringkasan["fail"] > 0 or (strict and ringkasan["warn"] > 0)
    return {
        "production": str(production),
        "adegan_path": str(adegan_path),
        "naskah_path": str(naskah_path),
        "strict": strict,
        "jumlah_beat": len(beats),
        "checks": checks,
        "ringkasan": ringkasan,
        "verdict": "FAIL" if gagal else "PASS",
        "exit_code": 1 if gagal else 0,
    }


def lint_storyboard(production: Path, strict: bool = False) -> dict:
    """Periksa storyboard.md satu produksi. Tidak mencetak; dipakai unit test."""
    production = Path(production)
    adegan_path = production / "01-research" / "storyboard.md"
    naskah_path = production / "01-research" / "narration.txt"
    checks: list[dict] = []
    beats: list[dict] = []

    def warn_status() -> str:
        return "fail" if strict else "warn"

    if not adegan_path.is_file():
        # Mengikuti pola cek_label: hilang = WARN di mode normal, FAIL di
        # --strict. Produksi lama tetap bisa jalan; produksi baru wajib
        # mengisinya karena `run.py --new` menyalin template.
        checks.append(_check(
            "adegan_ada", "Rencana adegan", warn_status(),
            f"{adegan_path} tidak ada; salin dari "
            "template/01-research/storyboard.md.example lalu isi per beat",
        ))
        return _report(production, adegan_path, naskah_path, strict,
                        beats, checks)

    checks.append(_check("adegan_ada", "Rencana adegan", "ok",
                         str(adegan_path)))
    teks = adegan_path.read_text(encoding="utf-8-sig")
    header, idx, rows = parse_table(teks)

    if header is None or idx is None:
        checks.append(_check(
            "adegan_tabel", "Tabel adegan", "fail",
            "tabel dengan kolom SID, Objek, Aksi, Peran tidak ditemukan",
        ))
        return _report(production, adegan_path, naskah_path, strict,
                        beats, checks)
    checks.append(_check(
        "adegan_tabel", "Tabel adegan", "ok",
        f"{len(rows)} baris; kolom: " + ", ".join(
            k.capitalize() for k in COLUMN_REQUIRED
        ),
    ))

    if not rows:
        checks.append(_check(
            "adegan_baris", "Baris beat", "fail",
            "tabel ditemukan tetapi tidak ada baris beat",
        ))
        return _report(production, adegan_path, naskah_path, strict,
                        beats, checks)

    for nomor, sel in rows:
        sid_teks = _cell(sel, idx["sid"])
        objek_teks = _cell(sel, idx["objek"])
        sids, salah = parse_sid_cell(sid_teks)
        aksi = _cell(sel, idx["aksi"])
        # Kolom tambahan (mis. Kamera, Latar, Ilustrasi) dihitung sebagai
        # bagian deskripsi shot supaya penulis tidak dipaksa meringkas semuanya
        # ke satu sel.
        terpakai = set(idx.values())
        tambahan = [
            s for i, s in enumerate(sel) if i not in terpakai and s.strip()
        ]
        beats.append({
            "baris": nomor,
            "sid_teks": sid_teks,
            "sids": sids,
            "sid_salah": salah,
            "objek_teks": objek_teks,
            "objek": split_objects(objek_teks),
            "aksi": aksi,
            "detail": " ".join([aksi, *tambahan]).strip(),
            "peran": _cell(sel, idx["peran"]),
        })

    kurang = [
        f"baris {b['baris']}" for b in beats
        if not (b["sid_teks"] and b["objek_teks"] and b["aksi"] and b["peran"])
    ]
    if kurang:
        checks.append(_check(
            "beat_lengkap", "Kelengkapan beat", "fail",
            "SID/Objek/Aksi/Peran kosong di " + _cut(kurang),
        ))
    else:
        checks.append(_check(
            "beat_lengkap", "Kelengkapan beat", "ok",
            f"{len(beats)} beat mengisi SID, Objek, Aksi, dan Peran",
        ))

    # Detail kasar: penanda, bukan penilai mutu. Manusia di Gate 0 tetap yang
    # memutuskan apakah shot-nya sudah terbayang dari kalimatnya.
    summary_line = [
        f"baris {b['baris']} ({len(check_narration.word_list(b['detail']))} kata)"
        for b in beats
        if b["detail"] and len(check_narration.word_list(b["detail"])) < MIN_WORD_ACTION
    ]
    if summary_line:
        checks.append(_check(
            "beat_detail", "Detail aksi", warn_status(),
            f"deskripsi shot terlalu ringkas (<{MIN_WORD_ACTION} kata): "
            f"{_cut(summary_line)}. Tulis benda, gerakan, bagian yang bergerak, "
            "ilustrasi, kamera, dan objek sekitar",
        ))
    elif beats:
        checks.append(_check(
            "beat_detail", "Detail aksi", "ok",
            f"semua deskripsi shot ≥{MIN_WORD_ACTION} kata",
        ))

    tanpa_kamera = [
        f"baris {b['baris']}" for b in beats
        if b["detail"] and not WORD_CAMERA_RE.search(b["detail"])
    ]
    if tanpa_kamera:
        checks.append(_check(
            "beat_kamera", "Sudut kamera", warn_status(),
            "deskripsi shot belum menyebut kamera/sudut di "
            + _cut(tanpa_kamera)
            + "; tulis posisi kamera atau gerakannya (mis. close-up, "
            "overhead, orbit)",
        ))
    elif beats:
        checks.append(_check(
            "beat_kamera", "Sudut kamera", "ok",
            "setiap beat menyebut kamera/sudut",
        ))

    sids_naskah, err = read_narration_sids(naskah_path)
    if err:
        checks.append(_check("naskah_sid", "SID naskah", "fail", err))
    else:
        checks.append(_check(
            "naskah_sid", "SID naskah", "ok",
            f"{len(sids_naskah)} SID "
            f"({sids_naskah[0]}–{sids_naskah[-1]})",
        ))

    if sids_naskah:
        diketahui = set(sids_naskah)
        asing: list[str] = []
        for b in beats:
            for token in b["sid_salah"]:
                asing.append(f"baris {b['baris']}: {token!r} bukan SID")
            for sid in b["sids"]:
                if sid not in diketahui:
                    asing.append(f"baris {b['baris']}: {sid} tidak ada di naskah")
        if asing:
            checks.append(_check(
                "sid_beat", "SID beat vs naskah", "fail",
                _cut(asing),
            ))
        else:
            checks.append(_check(
                "sid_beat", "SID beat vs naskah", "ok",
                "semua SID beat ada di naskah",
            ))

        dipakai = {sid for b in beats for sid in b["sids"]}
        hilang = [sid for sid in sids_naskah if sid not in dipakai]
        if hilang:
            checks.append(_check(
                "sid_tercakup", "Cakupan SID", warn_status(),
                "SID naskah belum punya beat: " + _cut(hilang),
            ))
        else:
            checks.append(_check(
                "sid_tercakup", "Cakupan SID", "ok",
                "setiap SID naskah punya minimal satu beat",
            ))

        urut = {sid: i for i, sid in enumerate(sids_naskah)}
        posisi = [
            (b["baris"], urut[b["sids"][0]])
            for b in beats if b["sids"] and b["sids"][0] in urut
        ]
        mundur: list[str] = []
        for (baris_a, pos_a), (baris_b, pos_b) in zip(posisi, posisi[1:]):
            if pos_b < pos_a:
                mundur.append(
                    f"baris {baris_b} ({sids_naskah[pos_b]}) setelah "
                    f"baris {baris_a} ({sids_naskah[pos_a]})"
                )
        if mundur:
            checks.append(_check(
                "urutan_beat", "Urutan beat", warn_status(),
                "urutan SID mundur: " + _cut(mundur),
            ))
        else:
            checks.append(_check(
                "urutan_beat", "Urutan beat", "ok",
                "urutan SID beat tidak mundur",
            ))

        ganda = [
            f"{sid} ({n} beat)"
            for sid, n in Counter(sid for b in beats for sid in b["sids"]).items()
            if n > 1
        ]
        if ganda:
            checks.append(_check(
                "sid_ganda", "SID dipakai ulang", "info",
                _cut(ganda),
            ))

    if beats:
        peran_awal = beats[0]["peran"].casefold()
        if ROLE_START in peran_awal:
            checks.append(_check(
                "peran_awal", "Peran beat pertama", "ok",
                f"{beats[0]['peran']!r}",
            ))
        else:
            checks.append(_check(
                "peran_awal", "Peran beat pertama", warn_status(),
                f"beat pertama berperan {beats[0]['peran']!r}, bukan Hook",
            ))

        peran_akhir = beats[-1]["peran"].casefold()
        if any(k in peran_akhir for k in ROLE_END):
            checks.append(_check(
                "peran_akhir", "Peran beat terakhir", "ok",
                f"{beats[-1]['peran']!r}",
            ))
        else:
            checks.append(_check(
                "peran_akhir", "Peran beat terakhir", warn_status(),
                f"beat terakhir berperan {beats[-1]['peran']!r}; "
                "tandai Loop/Penutup",
            ))

        objek_awal = {o.casefold() for o in beats[0]["objek"]}
        objek_akhir = {o.casefold() for o in beats[-1]["objek"]}
        if objek_awal and objek_akhir:
            sama = sorted(objek_awal & objek_akhir)
            if sama:
                checks.append(_check(
                    "loop_visual", "Loop visual", "ok",
                    "objek hook kembali di beat terakhir: " + ", ".join(sama),
                ))
            else:
                checks.append(_check(
                    "loop_visual", "Loop visual", warn_status(),
                    f"objek beat pertama ({_cut(sorted(objek_awal))}) "
                    f"tidak muncul di beat terakhir "
                    f"({_cut(sorted(objek_akhir))})",
                ))
        else:
            checks.append(_check(
                "loop_visual", "Loop visual", warn_status(),
                "objek beat pertama/terakhir kosong; loop visual tidak bisa "
                "diperiksa",
            ))

        if WORD_LOOP_POSE_RE.search(beats[-1].get("detail", "")):
            checks.append(_check(
                "loop_pose", "Pose loop", "ok",
                "beat terakhir menyebut kembali ke frame/pose awal",
            ))
        else:
            checks.append(_check(
                "loop_pose", "Pose loop", warn_status(),
                "beat terakhir belum menyebut kamera/pose kembali ke frame "
                "pertama. Tulis mis. 'kamera kembali ke posisi awal, benda "
                "sama seperti frame pertama'; frame N+1 harus identik dengan "
                "frame 1",
            ))

    return _report(production, adegan_path, naskah_path, strict, beats, checks)


def print_human_report(laporan: dict) -> None:
    print(f"Produksi : {laporan['production']}")
    print(f"Adegan   : {laporan['adegan_path']}")
    print(f"Naskah   : {laporan['naskah_path']}")
    print(f"Mode     : {'strict' if laporan['strict'] else 'normal'}")
    print(f"Ukur     : {laporan['jumlah_beat']} beat")
    print()
    for c in laporan["checks"]:
        print(f"[{c['status']}]".ljust(7) + f"{c['nama']:<26} {c['detail']}")
    print()
    r = laporan["ringkasan"]
    print(f"Ringkasan: {r['ok']} ok, {r['warn']} warn, "
          f"{r['fail']} fail, {r['info']} info")
    if laporan["verdict"] == "FAIL":
        print("VERDICT: FAIL — perbaiki 01-research/storyboard.md sebelum TTS "
              f"(strict={laporan['strict']}).")
    elif r["warn"]:
        print(f"VERDICT: PASS — {r['warn']} peringatan "
              "(catat; pakai --strict untuk menggagalkan).")
    else:
        print("VERDICT: PASS — tidak ada peringatan")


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint rencana adegan 01-research/storyboard.md (Gate 0).",
    )
    parser.add_argument(
        "--production",
        help="Folder produksi, mis. production/<slug> (default: cari otomatis)",
    )
    parser.add_argument(
        "--strict", action="store_true",
        help="WARN juga menggagalkan (mis. storyboard.md hilang atau SID tidak tercakup)",
    )
    parser.add_argument("--json", action="store_true", help="Keluaran JSON")
    args = parser.parse_args(argv)

    production = resolve_production(args.production)
    laporan = lint_storyboard(production, strict=args.strict)

    if args.json:
        print(json.dumps(laporan, ensure_ascii=False, indent=2))
    else:
        print_human_report(laporan)
    return laporan["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
