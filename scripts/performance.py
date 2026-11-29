#!/usr/bin/env python3
"""performance.py — ranking analytics produksi dari `production/*/performance.md`.

Prompt pemilihan topik membaca performance.md bila ada; lihat improvement-plan P2-2.

Pakai:
    python3 scripts/performance.py
    python3 scripts/performance.py --root tests/fixtures/performance
    python3 scripts/performance.py --json
    python3 scripts/performance.py --min-views 1000
    python3 scripts/performance.py --today 2026-11-27

Yang dibaca: satu baris tabel = satu platform untuk satu produksi. Urutan
kolom bebas selama nama header dikenali. Angka boleh ditulis `1.2k`,
`12,3k`, `1,5jt`, `12,3%`, `3.400`, atau `-`.

Asumsi parsing:
- Pemisah ribuan gaya Indonesia/Inggris dikenali untuk kolom hitungan:
  `1.234`, `1,234`, `1.2k`, `1,5jt`, `2M`.
- Kolom persen memakai koma atau titik sebagai desimal: `12,3%` = 12,3.
- Avg watch tanpa satuan dianggap **detik**. Pakai `%` kalau maksudnya
  persen. `1:30` dianggap 90 detik, `1,5 menit` dianggap 90 detik.
- Durasi film diambil dari `job.env` (`DUR`, lalu `OFFSET` + `words.json` +
  `TAIL`, lalu `TARGET_DUR`), atau dari akhir kata terakhir `words.json`.
  Tanpa durasi, avg watch hanya ditampilkan apa adanya dan tidak dipakai
  membandingkan persen.
- `Tayang` dan `Diperbarui` menerima `YYYY-MM-DD`, `DD/MM/YYYY`,
  `DD-MM-YYYY`, atau `27 Nov 2026`. Tanggal `DD/MM` dianggap hari/bulan.
- Tabel tanpa header yang dikenali dilewati dengan peringatan; script tidak
  menebak arti kolom.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO_ROOT / "production"

BUCKET_ORDER = ["24 jam", "7 hari", "30 hari", "tidak diketahui"]
BUCKET_VIEW_FIELD = {
    "24 jam": "views_24h",
    "7 hari": "views_7d",
    "30 hari": "views_30d",
}

MONTHS = {
    "jan": 1, "januari": 1,
    "feb": 2, "februari": 2, "peb": 2,
    "mar": 3, "maret": 3,
    "apr": 4, "april": 4,
    "mei": 5, "may": 5,
    "jun": 6, "juni": 6,
    "jul": 7, "juli": 7,
    "agu": 8, "agt": 8, "aug": 8, "agustus": 8,
    "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oct": 10, "oktober": 10,
    "nov": 11, "nop": 11, "november": 11,
    "des": 12, "dec": 12, "desember": 12,
}

MISSING = {"", "-", "--", "–", "—", "n/a", "na", "n.a.", "belum", "belum ada", "?", "?"}

HEADER_ALIASES = {
    "platform": "platform",
    "platfrom": "platform",
    "tayang": "tayang",
    "tanggal tayang": "tayang",
    "tanggal": "tayang",
    "tanggal upload": "tayang",
    "upload": "tayang",
    "published": "tayang",
    "publish": "tayang",
    "views 24h": "views_24h",
    "views 24 h": "views_24h",
    "views24h": "views_24h",
    "24h": "views_24h",
    "views 24 jam": "views_24h",
    "views hari 1": "views_24h",
    "views 7d": "views_7d",
    "views 7 d": "views_7d",
    "views7d": "views_7d",
    "7d": "views_7d",
    "views 7 hari": "views_7d",
    "views minggu 1": "views_7d",
    "views 30d": "views_30d",
    "views 30 d": "views_30d",
    "views30d": "views_30d",
    "30d": "views_30d",
    "views 30 hari": "views_30d",
    "views bulan 1": "views_30d",
    "avg watch": "avg_watch",
    "avg watch time": "avg_watch",
    "avg watch detik": "avg_watch",
    "avg watch s": "avg_watch",
    "avg watch sec": "avg_watch",
    "avg watch persen": "avg_watch",
    "average watch": "avg_watch",
    "avg view duration": "avg_watch",
    "rata rata tonton": "avg_watch",
    "durasi tonton": "avg_watch",
    "waktu tonton": "avg_watch",
    "retensi": "retention",
    "retensi persen": "retention",
    "retention": "retention",
    "retention rate": "retention",
    "simpan": "saves",
    "saves": "saves",
    "save": "saves",
    "disimpan": "saves",
    "share": "shares",
    "shares": "shares",
    "bagikan": "shares",
    "dibagikan": "shares",
    "komentar": "comments",
    "comments": "comments",
    "comment": "comments",
    "catatan": "notes",
    "notes": "notes",
    "note": "notes",
    "keterangan": "notes",
}


# ------------------------------------------------------------
# Parsing sel dan angka
# ------------------------------------------------------------
def clean_cell(value) -> str:
    """Buang spasi, penebalan markdown, dan backtick di sekitar sel."""
    text = str(value).replace("\u00a0", " ").strip()
    text = re.sub(r"^\*\*(.*?)\*\*$", r"\1", text).strip()
    text = re.sub(r"^__(.*?)__$", r"\1", text).strip()
    text = text.strip("`").strip()
    return text


def is_missing(value) -> bool:
    return clean_cell(value).lower() in MISSING


def parse_count(value) -> int | None:
    """Angka hitungan: `1.2k`, `12,3k`, `1,5jt`, `3.400`, `-`."""
    if value is None:
        return None
    text = clean_cell(value).lower()
    if text in MISSING:
        return None
    text = text.replace(" ", "").replace("±", "").replace("~", "")
    text = text.replace(">", "").replace("<", "").replace("≈", "")
    text = text.replace("%", "")

    multiplier = 1.0
    suffix = re.search(r"(ribu|rb|juta|jt|k|m)$", text)
    if suffix:
        token = suffix.group(1)
        multiplier = 1_000_000.0 if token in {"juta", "jt", "m"} else 1_000.0
        text = text[: suffix.start()].rstrip(".,")

    # 1.234 / 1,234 = pemisah ribuan, bukan desimal.
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", text):
        text = re.sub(r"[.,]", "", text)
    else:
        text = text.replace(",", ".")

    try:
        return int(round(float(text) * multiplier))
    except ValueError:
        return None


def parse_percent(value) -> float | None:
    """Angka persen; koma atau titik sama-sama desimal."""
    if value is None:
        return None
    text = clean_cell(value).lower()
    if text in MISSING:
        return None
    text = text.replace(" ", "").replace("%", "").replace("±", "").replace("~", "")
    text = text.replace(">", "").replace("<", "").replace("≈", "")
    if "." in text and "," in text:
        text = text.replace(".", "").replace(",", ".")
    else:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


def parse_seconds(value) -> float | None:
    """Waktu tonton dalam detik; `1:30` dan `1,5 menit` ikut didukung."""
    if value is None:
        return None
    text = clean_cell(value).lower()
    if text in MISSING:
        return None
    text = text.replace("±", "").replace("~", "").replace("≈", "")

    clock = re.fullmatch(r"(\d{1,3}):(\d{1,2})", text)
    if clock:
        return int(clock.group(1)) * 60 + int(clock.group(2))

    match = re.search(r"\d+(?:[.,]\d+)?", text)
    if not match:
        return None
    number_data = float(match.group(0).replace(",", "."))
    if re.search(r"\b(menit|mnt|min)\b", text):
        number_data *= 60
    return number_data


def parse_avg_watch(value) -> tuple[float | None, float | None]:
    """Kembalikan (persen, detik). Satuan eksplisit menang atas tebakan."""
    if value is None:
        return None, None
    text = clean_cell(value)
    if text.lower() in MISSING:
        return None, None
    if "%" in text:
        return parse_percent(text), None
    if re.search(r"(?:dtk|detik|sec|det|menit|mnt|min|\bs\b|:)", text, re.IGNORECASE):
        return None, parse_seconds(text)
    # Angka tanpa satuan dianggap detik; persen wajib memakai `%`.
    return None, parse_seconds(text)


def parse_date(value) -> date | None:
    """Terima beberapa format tanggal yang wajar ditulis manusia."""
    if value is None:
        return None
    text = clean_cell(value).lower()
    if text in MISSING:
        return None

    match = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if match:
        year, month, day = (int(x) for x in match.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None

    match = re.search(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})", text)
    if match:
        day, month, year = (int(x) for x in match.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None

    match = re.search(r"(\d{1,2})-(\d{1,2})-(\d{4})", text)
    if match:
        day, month, year = (int(x) for x in match.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None

    match = re.search(r"(\d{1,2})\s+([a-z]+)\s+(\d{4})", text)
    if match:
        day = int(match.group(1))
        month = MONTHS.get(match.group(2))
        year = int(match.group(3))
        if month:
            try:
                return date(year, month, day)
            except ValueError:
                return None

    return None


# ------------------------------------------------------------
# Tabel markdown
# ------------------------------------------------------------
def split_row(line: str) -> list[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [clean_cell(cell) for cell in text.split("|")]


def is_separator(cells: list[str]) -> bool:
    if not cells:
        return False
    return all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def normalize_header(value: str) -> str:
    text = clean_cell(value).lower()
    text = re.sub(r"[*_`]", "", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def iter_tables(text: str):
    """Hasilkan (header, rows) untuk setiap tabel markdown di teks."""
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index].strip()
        if (
            line.startswith("|")
            and index + 1 < len(lines)
            and lines[index + 1].strip().startswith("|")
            and is_separator(split_row(lines[index + 1]))
        ):
            header = split_row(lines[index])
            rows: list[list[str]] = []
            index += 2
            while index < len(lines) and lines[index].strip().startswith("|"):
                cells = split_row(lines[index])
                index += 1
                if is_separator(cells):
                    continue
                rows.append(cells)
            yield header, rows
        else:
            index += 1


def map_headers(header: list[str]) -> tuple[dict[int, str], list[str]]:
    fields: dict[int, str] = {}
    unknown: list[str] = []
    for position, name in enumerate(header):
        key = HEADER_ALIASES.get(normalize_header(name))
        if key is None:
            if clean_cell(name):
                unknown.append(clean_cell(name))
            continue
        if key not in fields.values():
            fields[position] = key
    return fields, unknown


# ------------------------------------------------------------
# Durasi film
# ------------------------------------------------------------
def read_job_env(production_dir: Path) -> dict[str, str]:
    path = production_dir / "job.env"
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.split("#", 1)[0].strip().strip('"').strip("'")
        values[key.strip()] = value
    return values


def last_word_end(production_dir: Path) -> float | None:
    path = production_dir / "04-audio" / "words.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

    if isinstance(data, dict):
        words = data.get("words")
        if not isinstance(words, list):
            words = None
        if words is None and isinstance(data.get("duration"), (int, float)):
            return float(data["duration"])
    elif isinstance(data, list):
        words = data
    else:
        return None

    if not isinstance(words, list):
        return None
    ends = []
    for word_data in words:
        if isinstance(word_data, dict):
            try:
                ends.append(float(word_data["end"]))
            except (KeyError, TypeError, ValueError):
                continue
    return max(ends) if ends else None


def _float_env(values: dict[str, str], key: str) -> float | None:
    raw = values.get(key)
    if raw is None:
        return None
    try:
        return float(raw)
    except ValueError:
        return None


def film_duration(production_dir: Path) -> tuple[float | None, str | None]:
    """Durasi film (detik) dan sumbernya, kalau bisa ditemukan."""
    job = read_job_env(production_dir)

    explicit = _float_env(job, "DUR")
    if explicit and explicit > 0:
        return explicit, "job.env:DUR"

    word_end = last_word_end(production_dir)
    if word_end is not None:
        offset = _float_env(job, "OFFSET")
        tail = _float_env(job, "TAIL")
        if offset is not None or tail is not None:
            return (offset or 0.0) + word_end + (tail or 0.0), "job.env+words.json"
        return word_end, "words.json"

    target = _float_env(job, "TARGET_DUR")
    if target and target > 0:
        return target, "job.env:TARGET_DUR"

    return None, None


# ------------------------------------------------------------
# Analisis
# ------------------------------------------------------------
def find_performance_files(root: Path) -> list[tuple[str, Path]]:
    if not root.is_dir():
        return []
    found: list[tuple[str, Path]] = []
    for child in sorted(root.iterdir(), key=lambda p: p.name.lower()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        path = child / "performance.md"
        if path.is_file():
            found.append((child.name, path))
    return found


def observation_date(text: str, fallback: date) -> date:
    for line in text.splitlines():
        match = re.match(
            r"\s*(?:diperbarui|data per|data hingga|update terakhir)\s*:\s*(.+)",
            line,
            re.IGNORECASE,
        )
        if match:
            parsed = parse_date(match.group(1))
            if parsed:
                return parsed
    return fallback


def decide_bucket(days: int | None, views: dict[str, int | None]) -> str:
    if views["views_30d"] is not None and (days is None or days >= 30):
        return "30 hari"
    if views["views_7d"] is not None and (days is None or days >= 7):
        return "7 hari"
    if views["views_24h"] is not None:
        return "24 jam"
    if days is not None:
        if days >= 30:
            return "30 hari"
        if days >= 7:
            return "7 hari"
        return "24 jam"
    return "tidak diketahui"


def make_record(
    slug: str,
    source: Path,
    fields: dict[int, str],
    row: list[str],
    observed: date,
    duration: float | None,
    duration_source: str | None,
) -> dict | None:
    values: dict[str, str] = {}
    for position, key in fields.items():
        values[key] = row[position] if position < len(row) else ""

    metrics = [
        "views_24h", "views_7d", "views_30d", "avg_watch", "retention",
        "saves", "shares", "comments",
    ]
    if all(is_missing(values.get(key, "")) for key in metrics):
        return None

    views = {
        "views_24h": parse_count(values.get("views_24h")),
        "views_7d": parse_count(values.get("views_7d")),
        "views_30d": parse_count(values.get("views_30d")),
    }
    retention = parse_percent(values.get("retention"))
    avg_pct, avg_sec = parse_avg_watch(values.get("avg_watch"))

    if avg_pct is not None and duration:
        avg_sec = avg_pct / 100.0 * duration
    elif avg_sec is not None and duration:
        avg_pct = avg_sec / duration * 100.0

    published = parse_date(values.get("tayang"))
    age_days = (observed - published).days if published else None

    warnings: list[str] = []
    label = clean_cell(values.get("platform", "")) or "(tanpa platform)"
    if published and age_days is not None and age_days < 0:
        warnings.append(
            f"{slug} / {label}: Tayang ({published.isoformat()}) setelah "
            f"Diperbarui ({observed.isoformat()})."
        )
        age_days = 0

    bucket = decide_bucket(age_days, views)
    bucket_field = BUCKET_VIEW_FIELD.get(bucket)
    if bucket_field and views[bucket_field] is None:
        warnings.append(
            f"{slug} / {label}: umur data {bucket}, tetapi {bucket_field.replace('_', ' ')} kosong."
        )

    return {
        "slug": slug,
        "platform": label,
        "file": str(source),
        "tayang_raw": values.get("tayang", ""),
        "tayang": published.isoformat() if published else None,
        "observed": observed.isoformat(),
        "age_days": age_days,
        "age_bucket": bucket,
        "views_24h_raw": values.get("views_24h", ""),
        "views_7d_raw": values.get("views_7d", ""),
        "views_30d_raw": values.get("views_30d", ""),
        "views_24h": views["views_24h"],
        "views_7d": views["views_7d"],
        "views_30d": views["views_30d"],
        "avg_watch_raw": values.get("avg_watch", ""),
        "avg_watch_pct": round(avg_pct, 2) if avg_pct is not None else None,
        "avg_watch_sec": round(avg_sec, 2) if avg_sec is not None else None,
        "retention_raw": values.get("retention", ""),
        "retention": round(retention, 2) if retention is not None else None,
        "saves_raw": values.get("saves", ""),
        "saves": parse_count(values.get("saves")),
        "shares_raw": values.get("shares", ""),
        "shares": parse_count(values.get("shares")),
        "comments_raw": values.get("comments", ""),
        "comments": parse_count(values.get("comments")),
        "notes": clean_cell(values.get("notes", "")),
        "duration_sec": round(duration, 3) if duration else None,
        "duration_source": duration_source,
        "warnings": warnings,
    }


def load_records(root: Path, today: date) -> tuple[list[dict], list[str], int]:
    files = find_performance_files(root)
    records: list[dict] = []
    warnings: list[str] = []

    for slug, path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            warnings.append(f"{slug}: gagal membaca performance.md ({exc}).")
            continue

        observed = observation_date(text, today)
        duration, duration_source = film_duration(path.parent)
        tables = list(iter_tables(text))
        if not tables:
            warnings.append(f"{slug}: tidak ada tabel markdown yang dikenali.")
            continue

        before = len(records)
        for header, rows in tables:
            fields, unknown = map_headers(header)
            recognized = set(fields.values())
            if "platform" not in recognized and not recognized.intersection(
                {"views_24h", "views_7d", "views_30d", "avg_watch", "retention"}
            ):
                if unknown:
                    warnings.append(
                        f"{slug}: tabel dengan header tidak dikenal dilewati "
                        f"({', '.join(unknown)})."
                    )
                continue
            if "platform" not in recognized:
                warnings.append(f"{slug}: tabel tanpa kolom Platform; baris tetap dibaca.")

            for row in rows:
                record = make_record(
                    slug, path, fields, row, observed, duration, duration_source
                )
                if record is not None:
                    records.append(record)

        if len(records) == before:
            warnings.append(f"{slug}: tabel ditemukan, tetapi tidak ada baris berisi data.")

    return records, warnings, len(files)


def rank_key(record: dict):
    ret = record["retention"]
    avg = record["avg_watch_pct"]
    return (
        ret is not None,
        ret if ret is not None else float("-inf"),
        avg is not None,
        avg if avg is not None else float("-inf"),
    )


def reference_views(record: dict) -> int | None:
    field = BUCKET_VIEW_FIELD.get(record["age_bucket"])
    if field and record.get(field) is not None:
        return record[field]
    available = [
        record[key] for key in ("views_30d", "views_7d", "views_24h")
        if record.get(key) is not None
    ]
    return max(available) if available else None


def analyze(root: Path, today: date, min_views: int = 0) -> dict:
    records, warnings, file_count = load_records(root, today)

    excluded: list[dict] = []
    if min_views > 0:
        kept = []
        for record in records:
            views = reference_views(record)
            if views is not None and views >= min_views:
                kept.append(record)
            else:
                excluded.append({
                    "slug": record["slug"],
                    "platform": record["platform"],
                    "age_bucket": record["age_bucket"],
                    "reference_views": views,
                })
        records = kept

    for record in records:
        warnings.extend(record["warnings"])

    by_bucket: dict[str, list[dict]] = {}
    for record in records:
        by_bucket.setdefault(record["age_bucket"], []).append(record)

    buckets = sorted(
        by_bucket,
        key=lambda b: BUCKET_ORDER.index(b) if b in BUCKET_ORDER else len(BUCKET_ORDER),
    )
    if len(buckets) > 1:
        detail = ", ".join(f"{bucket}: {len(by_bucket[bucket])}" for bucket in buckets)
        warnings.insert(
            0,
            "Umur data berbeda "
            f"({detail}). Ranking dipisah per umur; jangan bandingkan lintas bagian.",
        )

    rankings = []
    for bucket in buckets:
        rows = sorted(by_bucket[bucket], key=rank_key, reverse=True)
        for position, record in enumerate(rows, start=1):
            record["rank"] = position
        rankings.append({"bucket": bucket, "rows": rows})

    if records:
        records = [record for ranking in rankings for record in ranking["rows"]]
        message = None
    elif excluded:
        message = "Tidak ada baris yang lolos --min-views."
    else:
        message = "Belum ada data kinerja."

    return {
        "root": str(root),
        "today": today.isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "message": message,
        "file_count": file_count,
        "record_count": len(records),
        "records": records,
        "rankings": rankings,
        "warnings": warnings,
        "excluded_by_min_views": excluded,
        "min_views": min_views,
    }


# ------------------------------------------------------------
# Output teks
# ------------------------------------------------------------
def format_number(value) -> str:
    if value is None:
        return "-"
    text = f"{value:,}".replace(",", ".")
    return text


def format_percent(value) -> str:
    if value is None:
        return "-"
    text = f"{value:.1f}".replace(".", ",")
    return f"{text}%"


def format_avg(record: dict) -> str:
    if record["avg_watch_pct"] is not None:
        return format_percent(record["avg_watch_pct"])
    if record["avg_watch_sec"] is not None:
        seconds = f"{record['avg_watch_sec']:.1f}".replace(".", ",")
        return f"{seconds} dtk"
    return "-"


def fit(value, width: int) -> str:
    text = str(value)
    if len(text) > width:
        text = text[: width - 1] + "…"
    return text.ljust(width + 2)


def render_text(result: dict) -> str:
    records = result["records"]
    if not records:
        if result["excluded_by_min_views"]:
            lines = [
                f"Tidak ada baris yang lolos --min-views "
                f"{format_number(result['min_views'])}.",
                f"{len(result['excluded_by_min_views'])} baris tersembunyi oleh filter.",
            ]
        else:
            lines = ["Belum ada data kinerja."]
            if result["file_count"]:
                lines.append(
                    f"Ditemukan {result['file_count']} file performance.md, tetapi tidak ada baris data."
                )
            else:
                lines.append(f"Tidak ada {result['root']}/*/performance.md.")
            lines.append(
                "Isi production/<slug>/performance.md setelah film tayang; "
                "contoh ada di template/performance.md.example."
            )
        if result["warnings"]:
            lines.append("")
            lines.append("Peringatan:")
            lines.extend(f"- {warning}" for warning in result["warnings"])
        return "\n".join(lines)

    lines = [
        f"Kinerja produksi — {result['root']}",
        f"{result['record_count']} baris dari {result['file_count']} produksi; "
        f"acuan umur {result['today']}.",
    ]
    if result["min_views"]:
        lines.append(f"Filter --min-views: {format_number(result['min_views'])} views.")

    warnings = result["warnings"]
    if warnings:
        lines.append("")
        for warning in warnings:
            if warning.startswith("Umur data berbeda"):
                lines.append(f"PERINGATAN: {warning}")
            else:
                lines.append(f"Catatan data: {warning}")

    lines.append("")
    lines.append(
        "Ranking diurutkan retensi menurun, lalu avg watch. "
        "Baris tanpa retensi tetap ditampilkan di bawah."
    )

    widths = {
        "rank": 4,
        "slug": 22,
        "platform": 16,
        "bucket": 9,
        "views_24h": 10,
        "views_7d": 10,
        "views_30d": 10,
        "retention": 8,
        "avg": 9,
        "saves": 8,
        "shares": 7,
        "comments": 8,
        "notes": 28,
    }
    header = (
        fit("#", widths["rank"])
        + fit("Slug", widths["slug"])
        + fit("Platform", widths["platform"])
        + fit("Umur", widths["bucket"])
        + fit("Views 24h", widths["views_24h"])
        + fit("Views 7d", widths["views_7d"])
        + fit("Views 30d", widths["views_30d"])
        + fit("Retensi", widths["retention"])
        + fit("Avg watch", widths["avg"])
        + fit("Simpan", widths["saves"])
        + fit("Share", widths["shares"])
        + fit("Komentar", widths["comments"])
        + "Catatan"
    )

    for ranking in result["rankings"]:
        bucket = ranking["bucket"]
        lines.append("")
        lines.append(f"== Umur data {bucket} — {len(ranking['rows'])} baris ==")
        lines.append(header)
        lines.append("-" * len(header))
        for record in ranking["rows"]:
            row = (
                fit(record.get("rank", "-"), widths["rank"])
                + fit(record["slug"], widths["slug"])
                + fit(record["platform"], widths["platform"])
                + fit(record["age_bucket"], widths["bucket"])
                + fit(record["views_24h_raw"] or "-", widths["views_24h"])
                + fit(record["views_7d_raw"] or "-", widths["views_7d"])
                + fit(record["views_30d_raw"] or "-", widths["views_30d"])
                + fit(format_percent(record["retention"]), widths["retention"])
                + fit(format_avg(record), widths["avg"])
                + fit(record["saves_raw"] or "-", widths["saves"])
                + fit(record["shares_raw"] or "-", widths["shares"])
                + fit(record["comments_raw"] or "-", widths["comments"])
                + fit(record["notes"] or "-", widths["notes"])
            )
            lines.append(row.rstrip())

    if result["excluded_by_min_views"]:
        lines.append("")
        lines.append(
            f"{len(result['excluded_by_min_views'])} baris disembunyikan oleh "
            f"--min-views {format_number(result['min_views'])}:"
        )
        for record in result["excluded_by_min_views"]:
            views = record["reference_views"]
            lines.append(
                f"- {record['slug']} / {record['platform']} "
                f"({record['age_bucket']}, {format_number(views)} views)."
            )

    if any(record["retention"] is not None and record["retention"] > 100 for record in records):
        lines.append("")
        lines.append("Retensi >100% berarti penonton mengulang (loop); bukan error.")

    if any(
        record["avg_watch_sec"] is not None and record["avg_watch_pct"] is None
        for record in records
    ):
        lines.append(
            "Avg watch tanpa durasi film hanya ditampilkan dalam detik dan tidak "
            "dipakai membandingkan persen."
        )

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ranking retensi dan avg watch dari production/*/performance.md."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="folder produksi yang berisi <slug>/performance.md (default: production/)",
    )
    parser.add_argument("--json", action="store_true", help="cetak JSON, bukan tabel teks")
    parser.add_argument(
        "--min-views",
        type=int,
        default=0,
        metavar="N",
        help="sembunyikan baris dengan views di bawah N pada umur datanya",
    )
    parser.add_argument(
        "--today",
        metavar="YYYY-MM-DD",
        help="tanggal acuan umur data (default: hari ini)",
    )
    args = parser.parse_args()

    root = args.root.expanduser()
    if not root.is_absolute():
        root = (Path.cwd() / root).resolve()
    if not root.is_dir():
        print(f"ERROR: folder tidak ditemukan: {root}", file=sys.stderr)
        return 2

    if args.today:
        today = parse_date(args.today)
        if today is None:
            print(f"ERROR: --today tidak valid: {args.today}", file=sys.stderr)
            return 2
    else:
        today = date.today()

    if args.min_views < 0:
        print("ERROR: --min-views tidak boleh negatif.", file=sys.stderr)
        return 2

    result = analyze(root, today, args.min_views)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(render_text(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
