#!/usr/bin/env python3
"""cek_naskah.py — lint naskah sebelum TTS (Gate 0).

Memeriksa naskah produksi terhadap aturan di AGENTS.md: jumlah kata, estimasi
durasi, suku kata, CTA, pembuka, kalimat panjang, angka vs fakta.md, pertanyaan,
label sumber, dan kata brand terlarang. Caption ikut diperiksa kalau
`BRAND_GUARD=1`. Loop TIDAK diperiksa otomatis; itu tugas manusia di Gate 4.

Contoh:
    python scripts/cek_naskah.py --production production/<slug>
    python scripts/cek_naskah.py --production production/<slug> --strict
    python scripts/cek_naskah.py --production production/<slug> --legacy
    python scripts/cek_naskah.py --production production/<slug> --json

Exit 1 kalau ada FAIL, 0 kalau PASS (termasuk WARN). `--legacy` hanya untuk
film lama saat migrasi: CTA, pembuka, dan angka dilonggarkan jadi info.

TAIL estimasi durasi dibaca dari `production/<slug>/job.env` lewat
`scripts/jobcfg.py` kalau `--tail` tidak diberikan, supaya angka di sini sama
dengan yang dipakai TTS/render. `--tail` eksplisit tetap menang.

Untuk angka: kata bilangan tanpa satuan (mis. "Satu", "Dua") dan digit
kecil/tahun tanpa satuan hanya dilaporkan sebagai info. Yang bisa jadi WARN
(dan FAIL di `--strict`) adalah angka bersatuan/kuantitatif atau digit yang
bukan angka kecil/tahun — itulah klaim fakta yang harus ada di `fakta.md`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:  # diimpor sebagai `scripts.cek_naskah` (unit test)
    from scripts import brand_guard, jobcfg, prodpaths
except ImportError:  # dijalankan langsung: python scripts/cek_naskah.py
    import brand_guard
    import jobcfg
    import prodpaths

# --- Batas aturan (satu tempat, gampang dicek) -----------------------------

TARGET_MIN_KATA = 150
TARGET_MAX_KATA = 158
WARN_MIN_KATA = 140
WARN_MAX_KATA = 165
FAIL_MAX_KATA = 165

# 2,57 kata/dtk = 154 WPM. Diukur dari edge-tts id-ID-ArdiNeural --rate +15%
# pada naskah contoh 150 kata: 58,34 dtk. Lihat
# prompts/GAYA_NASKAH.md.
DEFAULT_PACE = 2.57  # kata/detik
DEFAULT_TAIL = 0.4  # detik
DURASI_WARN_MIN = 58.0
DURASI_WARN_MAX = 62.0
DURASI_FAIL_MAX = 65.0

SUKU_KATA_WARN = 345
MAKS_KATA_KALIMAT = 18
PEMBUKA_KATA = 12

# --- Pola -----------------------------------------------------------------

# Prefix baris baru: "S01|Teks..." atau "S01: Teks..."
PREFIX_RE = re.compile(r"^\s*S\d{1,3}\s*[|:]\s*", re.IGNORECASE)

WORD_RE = re.compile(r"[\w’'-]+", re.UNICODE)
VOWEL_GROUP_RE = re.compile(r"[aiueo]+")

DIGIT_RE = re.compile(r"\d+(?:[.,]\d+)*")
NUMBER_WORD_RE = re.compile(
    r"\b(satu|dua|tiga|empat|lima|enam|tujuh|delapan|sembilan|sepuluh|"
    r"sebelas|belas|puluh|ratus|ribu|juta)\b",
    re.IGNORECASE,
)

CTA_PATTERNS = (
    (re.compile(r"\bfollow\b", re.IGNORECASE), "follow"),
    (re.compile(r"\blike\b", re.IGNORECASE), "like"),
    (re.compile(r"\bsubscribe\b", re.IGNORECASE), "subscribe"),
    (re.compile(r"\bshare\b", re.IGNORECASE), "share"),
    (re.compile(r"\bkomen\b", re.IGNORECASE), "komen"),
    (re.compile(r"\bcek\s+link\b", re.IGNORECASE), "cek link"),
    (re.compile(r"\bdi\s+bio\b", re.IGNORECASE), "di bio"),
    (re.compile(r"\bklik\s+link\b", re.IGNORECASE), "klik link"),
)

PEMBUKA_PATTERNS = (
    (re.compile(r"\bhai\s+guys\b", re.IGNORECASE), "hai guys"),
    (re.compile(r"\bhalo\s+guys\b", re.IGNORECASE), "halo guys"),
    (re.compile(r"\bjadi\s+gini\b", re.IGNORECASE), "jadi gini"),
    (re.compile(r"\boke\b", re.IGNORECASE), "oke"),
    (re.compile(r"\bnah\b", re.IGNORECASE), "nah"),
    (re.compile(r"\bselamat\s+datang\b", re.IGNORECASE), "selamat datang"),
)

# Singkatan yang titiknya bukan akhir kalimat.
ABBREVIATIONS = ("dll", "dsb", "No", "Dr", "vs", "dkk", "hlm", "Prof", "Sdr")

# Satuan yang dihitung "bersatuan" di mode strict.
UNIT_SUFFIX_RE = re.compile(
    r"^\s*(%|°|derajat\b|mm\b|cm\b|kg\b|g\b|dpi\b|ppi\b|kHz\b|Hz\b|"
    r"LUFS\b|dBTP\b|dB\b|nm\b|watt\b|W\b|V\b|fps\b|detik\b|menit\b|"
    r"jam\b|rupiah\b|Rp\b)",
    re.IGNORECASE,
)
UNIT_PREFIX_RE = re.compile(r"(?:\bRp\.?|\brupiah)\s*$", re.IGNORECASE)

LABEL_RE = re.compile(r"\b(RESMI|MEDIA|DIMODELKAN)\b", re.IGNORECASE)


# --- Baca dan hitung ------------------------------------------------------


def read_naskah(path: Path) -> tuple[str, bool]:
    """Baca naskah dari file."""
    return parse_naskah(path.read_text(encoding="utf-8-sig"))


def parse_naskah(raw: str) -> tuple[str, bool]:
    """Parse naskah. Dukung paragraf lama dan prefix `S01|...` per baris."""
    baris: list[str] = []
    pakai_prefix = False
    for line in raw.splitlines():
        teks = line.strip()
        if not teks:
            continue
        m = PREFIX_RE.match(teks)
        if m:
            pakai_prefix = True
            teks = teks[m.end():].strip()
        if teks:
            baris.append(teks)
    return " ".join(baris), pakai_prefix


def kata_list(text: str) -> list[str]:
    return [t for t in WORD_RE.findall(text) if any(c.isalnum() for c in t)]


def hitung_suku_kata(text: str) -> int:
    """Hitung grup vokal berturut-turut; angka tidak menghasilkan vokal."""
    return len(VOWEL_GROUP_RE.findall(text.casefold()))


def pecah_kalimat(text: str) -> list[str]:
    """Pecah per .?! tanpa memecah singkatan dan angka desimal/ribuan."""
    dilindungi = text
    for singkatan in ABBREVIATIONS:
        dilindungi = re.sub(
            rf"\b({re.escape(singkatan)})\.(?=\s|$)",
            r"\1<DOT>",
            dilindungi,
            flags=re.IGNORECASE,
        )
    # 1.920 dan 2,05 bukan akhir kalimat.
    dilindungi = re.sub(r"(?<=\d)\.(?=\d)", "<DOT>", dilindungi)
    potong = re.split(r"[.!?]+", dilindungi)
    hasil = []
    for bagian in potong:
        bagian = bagian.replace("<DOT>", ".").strip()
        if bagian:
            hasil.append(bagian)
    return hasil


def ekstrak_angka(text: str) -> list[dict]:
    """Ambil angka digit dan kata bilangan beserta posisi dan satuannya."""
    hasil: list[dict] = []
    for m in DIGIT_RE.finditer(text):
        token = m.group(0)
        hasil.append(
            {
                "teks": token,
                "jenis": "digit",
                "mulai": m.start(),
                "selesai": m.end(),
                "satuan": _satuan_sekitar(text, m.start(), m.end()),
            }
        )
    for m in NUMBER_WORD_RE.finditer(text):
        hasil.append(
            {
                "teks": m.group(0),
                "jenis": "kata",
                "mulai": m.start(),
                "selesai": m.end(),
                "satuan": _satuan_sekitar(text, m.start(), m.end()),
            }
        )
    hasil.sort(key=lambda n: n["mulai"])
    return hasil


def _satuan_sekitar(text: str, mulai: int, selesai: int) -> str | None:
    sesudah = text[selesai: selesai + 24]
    m = UNIT_SUFFIX_RE.match(sesudah)
    if m:
        return m.group(1)
    sebelum = text[max(0, mulai - 16):mulai]
    if UNIT_PREFIX_RE.search(sebelum):
        return "Rp"
    return None


def _nilai_angka(token: str) -> float | None:
    if not token or not token[0].isdigit():
        return None
    bersih = token.replace(".", "").replace(",", ".")
    try:
        return float(bersih)
    except ValueError:
        return None


def _angka_kecil_atau_tahun(token: str) -> bool:
    nilai = _nilai_angka(token)
    if nilai is None:
        return False
    if nilai.is_integer():
        bulat = int(nilai)
        if 0 <= bulat <= 10:
            return True
        if 1900 <= bulat <= 2100:
            return True
    return False


def _angka_ada_di_fakta(token: str, fakta: str, jenis: str) -> bool:
    if not fakta:
        return False
    if jenis == "digit":
        kandidat = {token, token.replace(".", "").replace(",", "")}
        for varian in kandidat:
            pola = rf"(?<![\d.,]){re.escape(varian)}(?![\d.,])"
            if re.search(pola, fakta):
                return True
        return False
    pola = rf"(?<!\w){re.escape(token.casefold())}(?!\w)"
    return re.search(pola, fakta.casefold()) is not None


def _angka_penting(n: dict) -> bool:
    """True kalau angka yang hilang layak jadi peringatan/fail.

    Kata bilangan tanpa satuan ("Satu piksel") sering bukan klaim fakta,
    begitu juga digit kecil/tahun tanpa satuan. Yang penting: angka dengan
    satuan/konteks kuantitatif ("500 watt", "60 detik") atau digit yang bukan
    angka kecil/tahun.
    """
    if n["satuan"]:
        return True
    return n["jenis"] == "digit" and not _angka_kecil_atau_tahun(n["teks"])


def cari_cta(text: str) -> list[str]:
    ketemu: list[str] = []
    for pola, nama in CTA_PATTERNS:
        if pola.search(text):
            ketemu.append(nama)
    return ketemu


def cari_pembuka(text: str) -> list[str]:
    awal = " ".join(kata_list(text)[:PEMBUKA_KATA])
    awal = re.sub(r"[^\w\s]", " ", awal)
    ketemu = []
    for pola, nama in PEMBUKA_PATTERNS:
        if pola.search(awal):
            ketemu.append(nama)
    return ketemu


# --- Pemeriksaan ----------------------------------------------------------


def _check(cek_id: str, nama: str, status: str, detail: str) -> dict:
    return {"id": cek_id, "nama": nama, "status": status, "detail": detail}


def _ringkasan(checks: list[dict]) -> dict:
    ringkasan = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
    for c in checks:
        ringkasan[c["status"]] = ringkasan.get(c["status"], 0) + 1
    return ringkasan


def _potong_daftar(items: list[str], maks: int = 8) -> str:
    if len(items) <= maks:
        return ", ".join(items)
    return ", ".join(items[:maks]) + f", ... (+{len(items) - maks})"


def _fmt_angka(nilai: float, digit: int = 1) -> str:
    return f"{nilai:.{digit}f}".replace(".", ",")


def lint_text(
    text: str,
    fakta: str = "",
    mode: str = "normal",
    pace: float = DEFAULT_PACE,
    tail: float = DEFAULT_TAIL,
    pakai_prefix: bool = False,
) -> dict:
    """Periksa teks naskah. Tidak membaca file; dipakai juga oleh unit test."""
    if mode not in ("normal", "strict", "legacy"):
        raise ValueError(f"mode tidak dikenal: {mode}")
    if pace <= 0:
        raise ValueError("pace harus > 0")

    kata = kata_list(text)
    jumlah_kata = len(kata)
    suku_kata = hitung_suku_kata(text)
    kalimat = pecah_kalimat(text)
    durasi = jumlah_kata / pace + tail
    pertanyaan = text.count("?")

    checks: list[dict] = []

    # 1. Jumlah kata
    if jumlah_kata > FAIL_MAX_KATA:
        status = "fail"
        detail = (
            f"{jumlah_kata} kata; hard fail >{FAIL_MAX_KATA} "
            f"(target {TARGET_MIN_KATA}-{TARGET_MAX_KATA})"
        )
    elif jumlah_kata < WARN_MIN_KATA or jumlah_kata > WARN_MAX_KATA:
        status = "warn"
        detail = (
            f"{jumlah_kata} kata; di luar toleransi "
            f"{WARN_MIN_KATA}-{WARN_MAX_KATA} "
            f"(target {TARGET_MIN_KATA}-{TARGET_MAX_KATA})"
        )
    elif TARGET_MIN_KATA <= jumlah_kata <= TARGET_MAX_KATA:
        status = "ok"
        detail = f"{jumlah_kata} kata (target {TARGET_MIN_KATA}-{TARGET_MAX_KATA})"
    else:
        status = "warn"
        detail = (
            f"{jumlah_kata} kata; di luar target "
            f"{TARGET_MIN_KATA}-{TARGET_MAX_KATA}, masih di bawah hard fail "
            f"{FAIL_MAX_KATA}"
        )
    checks.append(_check("jumlah_kata", "Jumlah kata", status, detail))

    # 2. Estimasi durasi
    if durasi > DURASI_FAIL_MAX:
        status = "fail"
        detail = (
            f"{_fmt_angka(durasi)} dtk (estimasi); hard fail "
            f">{_fmt_angka(DURASI_FAIL_MAX)} dtk"
        )
    elif durasi < DURASI_WARN_MIN or durasi > DURASI_WARN_MAX:
        status = "warn"
        detail = (
            f"{_fmt_angka(durasi)} dtk (estimasi); di luar "
            f"{_fmt_angka(DURASI_WARN_MIN)}-{_fmt_angka(DURASI_WARN_MAX)} dtk"
        )
    else:
        status = "ok"
        detail = (
            f"{_fmt_angka(durasi)} dtk (estimasi, bukan hasil render); "
            f"{_fmt_angka(pace, 2)} kata/dtk + tail {_fmt_angka(tail)} dtk"
        )
    checks.append(_check("estimasi_durasi", "Estimasi durasi", status, detail))

    # 3. Suku kata
    if suku_kata > SUKU_KATA_WARN:
        checks.append(
            _check(
                "suku_kata",
                "Suku kata",
                "warn",
                f"{suku_kata} suku kata; di atas {SUKU_KATA_WARN} "
                f"(kepadatan tinggi untuk ~60 dtk)",
            )
        )
    else:
        checks.append(
            _check("suku_kata", "Suku kata", "ok", f"{suku_kata} suku kata")
        )

    # 4. CTA
    cta = cari_cta(text)
    if cta:
        if mode == "strict":
            status = "fail"
            detail = f"CTA ditemukan: {_potong_daftar(cta)}"
        elif mode == "legacy":
            status = "info"
            detail = (
                f"mode legacy: CTA ditemukan ({_potong_daftar(cta)}), "
                "tidak digagalkan"
            )
        else:
            status = "warn"
            detail = f"CTA ditemukan: {_potong_daftar(cta)}"
    else:
        status = "ok"
        detail = "tidak ada CTA (follow/like/subscribe/share/komen/link)"
    checks.append(_check("cta", "CTA", status, detail))

    # 4b. Kata brand terlarang. Produksi baru (normal/strict) FAIL; mode
    # legacy hanya info supaya naskah film lama tidak dipaksa ditulis ulang.
    brand = brand_guard.temukan(text)
    if brand:
        status = "info" if mode == "legacy" else "fail"
        detail = (
            f"kata terlarang: {_potong_daftar(brand)}. "
            "Ganti dengan kata netral (mis. dibongkar, dibuka)."
        )
        if mode == "legacy":
            detail = "mode legacy: " + detail
        checks.append(
            _check("brand", "Kata brand terlarang", status, detail)
        )
    else:
        checks.append(
            _check("brand", "Kata brand terlarang", "ok",
                   "tidak ada kata 'bedah'")
        )

    # 5. Pembuka bukan hook
    pembuka = cari_pembuka(text)
    if pembuka:
        if mode == "strict":
            status = "fail"
            detail = f"pembuka bukan hook: {_potong_daftar(pembuka)}"
        elif mode == "legacy":
            status = "info"
            detail = (
                f"mode legacy: pembuka bukan hook ({_potong_daftar(pembuka)}), "
                "tidak digagalkan"
            )
        else:
            status = "warn"
            detail = f"pembuka bukan hook: {_potong_daftar(pembuka)}"
    else:
        status = "ok"
        detail = f"{PEMBUKA_KATA} kata pertama langsung, tanpa sapaan/pengisi"
    checks.append(_check("pembuka", "Pembuka bukan hook", status, detail))

    # 6. Kalimat panjang
    panjang = []
    for kal in kalimat:
        n = len(kata_list(kal))
        if n > MAKS_KATA_KALIMAT:
            potong = kal if len(kal) <= 70 else kal[:67] + "..."
            panjang.append(f"'{potong}' ({n} kata)")
    if panjang:
        checks.append(
            _check(
                "kalimat_panjang",
                "Kalimat panjang",
                "warn",
                f"{len(panjang)} kalimat >{MAKS_KATA_KALIMAT} kata: "
                f"{_potong_daftar(panjang, 3)}",
            )
        )
    else:
        checks.append(
            _check(
                "kalimat_panjang",
                "Kalimat panjang",
                "ok",
                f"tidak ada kalimat >{MAKS_KATA_KALIMAT} kata",
            )
        )

    # 7. Angka vs fakta.md
    angka = ekstrak_angka(text)
    hilang: list[dict] = []
    terlihat: set[tuple[str, str]] = set()
    for n in angka:
        kunci = (n["teks"].casefold(), n["jenis"])
        if kunci in terlihat:
            continue
        terlihat.add(kunci)
        if not _angka_ada_di_fakta(n["teks"], fakta, n["jenis"]):
            hilang.append(n)
    hilang_penting = [n for n in hilang if _angka_penting(n)]
    hilang_bersatuan = [
        n
        for n in hilang
        if n["satuan"] and not _angka_kecil_atau_tahun(n["teks"])
    ]
    teks_hilang = [n["teks"] for n in hilang]
    teks_penting = [n["teks"] for n in hilang_penting]
    teks_bersatuan = [n["teks"] for n in hilang_bersatuan]
    teks_diabaikan = [n["teks"] for n in hilang if not _angka_penting(n)]

    if not fakta:
        if mode == "strict" and hilang_penting:
            checks.append(
                _check(
                    "angka",
                    "Angka & fakta",
                    "fail",
                    "fakta.md tidak ditemukan; angka yang perlu sumber "
                    "tidak bisa diverifikasi: " + _potong_daftar(teks_penting),
                )
            )
        else:
            checks.append(
                _check(
                    "angka",
                    "Angka & fakta",
                    "warn",
                    "fakta.md tidak ditemukan; angka tidak bisa dicek",
                )
            )
    elif not angka:
        checks.append(
            _check("angka", "Angka & fakta", "ok", "tidak ada angka di naskah")
        )
    elif not hilang:
        checks.append(
            _check(
                "angka",
                "Angka & fakta",
                "ok",
                f"{len(terlihat)} angka unik, semua ditemukan di fakta.md",
            )
        )
    elif mode == "strict" and hilang_penting:
        checks.append(
            _check(
                "angka",
                "Angka & fakta",
                "fail",
                "angka bersatuan/kuantitatif tidak ada di fakta.md: "
                + _potong_daftar(teks_penting),
            )
        )
    elif mode == "legacy":
        checks.append(
            _check(
                "angka",
                "Angka & fakta",
                "info",
                "mode legacy: angka tidak ditemukan di fakta.md ("
                + _potong_daftar(teks_hilang)
                + "), tidak digagalkan",
            )
        )
    elif not hilang_penting:
        checks.append(
            _check(
                "angka",
                "Angka & fakta",
                "info",
                "angka tanpa satuan/konteks kuantitatif tidak dicek: "
                + _potong_daftar(teks_diabaikan),
            )
        )
    else:
        detail = (
            "angka tidak ditemukan di fakta.md: "
            + _potong_daftar(teks_penting)
        )
        if teks_diabaikan:
            detail += (
                f" ({len(teks_diabaikan)} kata bilangan/angka kecil tanpa "
                "satuan diabaikan)"
            )
        checks.append(_check("angka", "Angka & fakta", "warn", detail))

    # 8. Pertanyaan
    if pertanyaan == 0:
        checks.append(
            _check("pertanyaan", "Pertanyaan", "warn", "tidak ada tanda '?'")
        )
    else:
        checks.append(
            _check(
                "pertanyaan",
                "Pertanyaan",
                "ok",
                f"{pertanyaan} pertanyaan; minimal satu terpenuhi",
            )
        )

    # 9. Loop — sengaja tidak otomatis
    checks.append(
        _check(
            "loop",
            "Loop",
            "info",
            "loop dicek manusia di Gate 4 (tidak dinilai otomatis)",
        )
    )

    # 10. Label sumber di fakta.md
    baris_label = 0
    baris_tabel_label = 0
    for line in fakta.splitlines():
        if LABEL_RE.search(line):
            baris_label += 1
            if line.strip().startswith("|"):
                baris_tabel_label += 1
    ada_angka_fakta = bool(DIGIT_RE.search(fakta))
    if not fakta:
        checks.append(
            _check("label_sumber", "Label sumber", "warn", "fakta.md tidak ada")
        )
    elif ada_angka_fakta and baris_label == 0:
        checks.append(
            _check(
                "label_sumber",
                "Label sumber",
                "warn",
                "fakta.md berisi angka tetapi tidak ada label "
                "RESMI/MEDIA/DIMODELKAN",
            )
        )
    elif baris_label:
        checks.append(
            _check(
                "label_sumber",
                "Label sumber",
                "ok",
                f"{baris_label} baris berlabel "
                f"({baris_tabel_label} baris tabel) di fakta.md",
            )
        )
    else:
        checks.append(
            _check(
                "label_sumber",
                "Label sumber",
                "ok",
                "fakta.md tidak berisi angka yang perlu label",
            )
        )

    ringkasan = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
    for c in checks:
        ringkasan[c["status"]] = ringkasan.get(c["status"], 0) + 1

    return {
        "mode": mode,
        "prefix_baris": pakai_prefix,
        "metrik": {
            "kata": jumlah_kata,
            "suku_kata": suku_kata,
            "estimasi_detik": round(durasi, 2),
            "pace_kata_per_detik": pace,
            "tail_detik": tail,
            "kalimat": len(kalimat),
            "pertanyaan": pertanyaan,
            "angka_diperiksa": len(terlihat),
            "angka_hilang": len(hilang),
            "angka_penting_hilang": len(teks_penting),
            "angka_diabaikan": len(teks_diabaikan),
            "angka_bersatuan_hilang": len(teks_bersatuan),
            "kata_terpanjang": max((len(kata_list(k)) for k in kalimat), default=0),
        },
        "angka_hilang": teks_hilang,
        "angka_penting_hilang": teks_penting,
        "angka_diabaikan": teks_diabaikan,
        "angka_bersatuan_hilang": teks_bersatuan,
        "label_baris": baris_label,
        "checks": checks,
        "ringkasan": ringkasan,
        "verdict": "FAIL" if ringkasan["fail"] else "PASS",
        "exit_code": 1 if ringkasan["fail"] else 0,
    }


# --- Produksi -------------------------------------------------------------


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


def tail_dari_jobcfg(production: Path) -> float:
    """TAIL dari job.env lewat jobcfg; fallback DEFAULT_TAIL kalau gagal.

    Dipakai hanya kalau `--tail` tidak diberikan. Environment tetap menang
    atas file karena jobcfg membaca environment lebih dulu.
    """
    try:
        return float(jobcfg.muat(production)["TAIL"])
    except (Exception, SystemExit) as exc:
        pesan = str(exc).strip() or exc.__class__.__name__
        print(
            f"⚠️  jobcfg gagal membaca TAIL ({pesan}); memakai default "
            f"{_fmt_angka(DEFAULT_TAIL)} dtk.",
            file=sys.stderr,
        )
        return DEFAULT_TAIL


def analyze(
    production: Path,
    mode: str = "normal",
    pace: float = DEFAULT_PACE,
    tail: float = DEFAULT_TAIL,
) -> dict:
    naskah_path = production / "01-riset" / "naskah.txt"
    if not naskah_path.is_file():
        raise SystemExit(
            f"ERROR: naskah tidak ditemukan: {naskah_path}\n"
            "Tahap 1 manual: buat 01-riset/naskah.txt (dan fakta.md) dulu, "
            "atau cek --production production/<slug>."
        )
    fakta_path = production / "01-riset" / "fakta.md"
    fakta = ""
    if fakta_path.is_file():
        fakta = fakta_path.read_text(encoding="utf-8-sig")
    text, pakai_prefix = read_naskah(naskah_path)
    laporan = lint_text(
        text,
        fakta=fakta,
        mode=mode,
        pace=pace,
        tail=tail,
        pakai_prefix=pakai_prefix,
    )
    laporan["production"] = str(production)
    laporan["naskah_path"] = str(naskah_path)
    laporan["fakta_path"] = str(fakta_path) if fakta_path.is_file() else None

    # Caption posting juga diperiksa untuk produksi baru (BRAND_GUARD=1).
    # Produksi lama default 0 supaya caption lamanya tetap bisa diverifikasi
    # tanpa mengubah output yang sudah disetujui.
    try:
        brand_guard_aktif = jobcfg.muat(production).get("BRAND_GUARD", "0")
    except (Exception, SystemExit):
        brand_guard_aktif = "0"
    caption_path = production / "01-riset" / "caption.txt"
    if brand_guard_aktif == "1" and caption_path.is_file():
        caption = caption_path.read_text(encoding="utf-8-sig")
        brand = brand_guard.temukan(caption)
        laporan["checks"].append(
            _check(
                "brand_caption",
                "Kata brand di caption",
                "fail" if brand else "ok",
                ("kata terlarang: " + _potong_daftar(brand))
                if brand else "tidak ada kata 'bedah'",
            )
        )
        laporan["caption_path"] = str(caption_path)
        laporan["ringkasan"] = _ringkasan(laporan["checks"])
        laporan["verdict"] = (
            "FAIL" if laporan["ringkasan"]["fail"] else "PASS"
        )
        laporan["exit_code"] = 1 if laporan["ringkasan"]["fail"] else 0

    if mode == "legacy":
        laporan["catatan_mode"] = (
            "mode legacy: gate dilonggarkan, jangan dipakai untuk produksi baru"
        )
    return laporan


def cetak_manusia(laporan: dict) -> None:
    print(f"Produksi : {laporan['production']}")
    print(f"Naskah   : {laporan['naskah_path']}")
    fakta_path = laporan.get("fakta_path")
    print(f"Fakta    : {fakta_path if fakta_path else '(tidak ditemukan)'}")
    mode = laporan["mode"]
    print(f"Mode     : {mode}")
    if laporan.get("catatan_mode"):
        print(f"Catatan  : {laporan['catatan_mode']}")
    if laporan.get("prefix_baris"):
        print("Format   : prefix baris S01|... terdeteksi (diabaikan saat hitung kata)")
    m = laporan["metrik"]
    print(
        "Ukur     : "
        f"{m['kata']} kata | {m['suku_kata']} suku kata | "
        f"{_fmt_angka(m['estimasi_detik'])} dtk (estimasi) | "
        f"{m['angka_diperiksa']} angka | {m['pertanyaan']} pertanyaan"
    )
    print()
    for c in laporan["checks"]:
        print(f"[{c['status']}]".ljust(7) + f"{c['nama']:<22} {c['detail']}")
    print()
    r = laporan["ringkasan"]
    print(
        f"Ringkasan: {r['ok']} ok, {r['warn']} warn, "
        f"{r['fail']} fail, {r['info']} info"
    )
    if laporan["verdict"] == "FAIL":
        print(
            f"VERDICT: FAIL — {r['fail']} kegagalan. "
            "Perbaiki naskah; jangan lanjut ke TTS."
        )
    elif r["warn"]:
        print(f"VERDICT: PASS — {r['warn']} peringatan (boleh lanjut, catat di laporan)")
    else:
        print("VERDICT: PASS — tidak ada peringatan")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint naskah sebelum TTS (Gate 0)."
    )
    parser.add_argument(
        "--production",
        help="Folder produksi, mis. production/<slug> (default: cari otomatis)",
    )
    grup = parser.add_mutually_exclusive_group()
    grup.add_argument(
        "--strict",
        action="store_true",
        help="Produksi baru: CTA/pembuka/angka bersatuan tanpa sumber = FAIL",
    )
    grup.add_argument(
        "--legacy",
        action="store_true",
        help="Film lama saat migrasi: CTA/pembuka/angka jadi info",
    )
    parser.add_argument("--json", action="store_true", help="Keluaran JSON")
    parser.add_argument(
        "--pace",
        type=float,
        default=DEFAULT_PACE,
        help=f"Kecepatan bicara kata/detik (default {DEFAULT_PACE})",
    )
    parser.add_argument(
        "--tail",
        type=float,
        default=None,
        help=(
            "Tail audio detik (default: TAIL dari job.env lewat jobcfg.py; "
            f"fallback {DEFAULT_TAIL})"
        ),
    )
    args = parser.parse_args(argv)
    if args.pace <= 0:
        parser.error("--pace harus > 0")
    if args.tail is not None and args.tail < 0:
        parser.error("--tail tidak boleh negatif")

    mode = "strict" if args.strict else "legacy" if args.legacy else "normal"
    production = resolve_production(args.production)
    tail = args.tail
    if tail is None:
        tail = tail_dari_jobcfg(production)
    laporan = analyze(production, mode=mode, pace=args.pace, tail=tail)

    if args.json:
        print(json.dumps(laporan, ensure_ascii=False, indent=2))
    else:
        cetak_manusia(laporan)
    return laporan["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
