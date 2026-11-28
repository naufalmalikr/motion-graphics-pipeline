#!/usr/bin/env python3
"""sfx_default.py — cue SFX default untuk produksi baru (tanpa musik).

Kebijakan default sengaja konservatif dan terikat ke visual:

- satu tick halus saat setiap label overlay muncul (`01-riset/labels.json`);
- satu thump rendah di awal kalimat terakhir (punchline).

Tidak ada whoosh/pop otomatis: tanpa melihat cut visual, bunyi transisi
mudah salah tempat. Aset lain di `05-overlay/assets/sfx/` tetap tersedia
untuk cue manual di `musik.json`.

Skrip ini hanya menulis `05-overlay/musik.json` kalau file itu belum ada.
File yang sudah diedit manusia tidak pernah ditimpa tanpa `--force`.
Kalau `words.json` atau aset belum ada, skrip keluar 0 dengan peringatan:
finalisasi tetap bisa jalan sebagai narasi saja, bukan gagal karena SFX.

CLI:

    python scripts/sfx_default.py --production production/<slug>
    python scripts/sfx_default.py --production production/<slug> --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import cues as cue_mod  # noqa: E402
import musik  # noqa: E402
from prodpaths import production_root  # noqa: E402

TICK_FILE = "assets/sfx/tick-label.wav"
THUMP_FILE = "assets/sfx/thump-punch.wav"
TICK_GAIN_DB = -16.0
THUMP_GAIN_DB = -14.0
THUMP_OFFSET = 0.02
MAKS_TICK = 12
JARAK_THUMP = 0.30
_SID_RE = re.compile(r"^(S\d+)(?:\s+(.+))?$", re.IGNORECASE)


def _muat_labels(root: Path) -> list[dict]:
    path = root / "01-riset" / "labels.json"
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        print(f"⚠️  sfx default: {path} tidak bisa dibaca ({e}); "
              "label tick dilewati.", file=sys.stderr)
        return []
    labels = data.get("labels") if isinstance(data, dict) else data
    if not isinstance(labels, list):
        print(f"⚠️  sfx default: {path}: 'labels' bukan list; "
              "label tick dilewati.", file=sys.stderr)
        return []
    return [x for x in labels if isinstance(x, dict)]


def _label_cue(lab: dict, C: cue_mod.Cues) -> dict | None:
    """Satu cue tick dari satu label; None kalau anchor tidak bisa dipakai."""
    teks = str(lab.get("text", "")).strip()
    anchor = str(lab.get("anchor", "")).strip()
    if not anchor or anchor.upper() in ("END", "TOTAL", "$END"):
        return None
    try:
        offset = float(lab.get("offset", 0.0))
    except (TypeError, ValueError):
        print(f"⚠️  sfx default: label {teks!r}: offset bukan angka; dilewati.",
              file=sys.stderr)
        return None

    m = _SID_RE.match(anchor)
    if m:
        sid = m.group(1).upper()
        kata = (m.group(2) or "").strip() or None
        try:
            waktu = C.T(sid, kata) if kata else C.sentence(sid)
        except (KeyError, SystemExit, ValueError) as e:
            print(f"⚠️  sfx default: label {teks!r}: anchor {anchor!r} "
                  f"tidak ditemukan ({e}); dilewati.", file=sys.stderr)
            return None
        waktu_abs = float(waktu) + offset
        if waktu_abs < 0:
            waktu_abs = 0.0
            offset = 0.0
        cue = {"file": TICK_FILE}
        if kata:
            cue["anchor"] = f"{sid} {kata}"
        else:
            cue["anchor"] = sid
        cue["offset"] = round(offset, 3)
        cue["_waktu"] = waktu_abs
    else:
        # Frasa lintas SID / teks bebas: resolusi ke detik absolut.
        try:
            waktu = C.phrase(anchor)
        except (KeyError, SystemExit, ValueError) as e:
            print(f"⚠️  sfx default: label {teks!r}: frasa {anchor!r} "
                  f"tidak ditemukan ({e}); dilewati.", file=sys.stderr)
            return None
        waktu_abs = max(0.0, float(waktu) + offset)
        cue = {
            "file": TICK_FILE,
            "at": round(waktu_abs, 3),
            "gain_db": TICK_GAIN_DB,
            "_waktu": waktu_abs,
        }

    return cue


def buat_cue(root: Path) -> list[dict] | None:
    """Daftar cue siap tulis, atau None kalau tidak ada yang bisa dibuat."""
    overlay = root / "05-overlay"
    for rel in (TICK_FILE, THUMP_FILE):
        if not (overlay / rel).is_file():
            print(f"⚠️  sfx default: {overlay / rel} tidak ada; "
                  "SFX default dilewati. Salin kit dari template/05-overlay/"
                  "assets/sfx/ atau set SFX_DEFAULT=0.", file=sys.stderr)
            return None

    words = root / "04-audio" / "words.json"
    if not words.is_file():
        print("⚠️  sfx default: 04-audio/words.json belum ada; "
              "SFX default dilewati.", file=sys.stderr)
        return None
    script = root / "04-audio" / "script.json"
    try:
        C = cue_mod.Cues(
            words_path=words,
            script_path=script if script.is_file() else None,
            allow_fallback=False,
        )
    except (KeyError, SystemExit, ValueError, OSError) as e:
        print(f"⚠️  sfx default: words.json tidak siap ({e}); "
              "SFX default dilewati.", file=sys.stderr)
        return None

    labels = _muat_labels(root)
    tick: list[dict] = []
    terpakai: set[int] = set()
    for lab in labels:
        cue = _label_cue(lab, C)
        if cue is None:
            continue
        kunci = round(cue["_waktu"] * 1000)
        if kunci in terpakai:
            continue
        terpakai.add(kunci)
        tick.append(cue)

    if len(tick) > MAKS_TICK:
        print(f"⚠️  sfx default: {len(tick)} label; hanya {MAKS_TICK} tick "
              "pertama yang dipakai.", file=sys.stderr)
        tick = tick[:MAKS_TICK]

    # Punchline: awal kalimat terakhir.
    thump = None
    if C.sentences:
        sid_akhir = max(C.sentences,
                        key=lambda s: float(C.sentences[s]["start"]))
        thump = {
            "file": THUMP_FILE,
            "anchor": sid_akhir,
            "offset": THUMP_OFFSET,
            "gain_db": THUMP_GAIN_DB,
            "_waktu": float(C.sentence(sid_akhir)) + THUMP_OFFSET,
        }
        # Jangan menumpuk tick dan thump di titik yang sama.
        batas = thump["_waktu"]
        tick = [c for c in tick
                if abs(float(c.get("_waktu", -99)) - batas) > JARAK_THUMP]

    for c in tick:
        c.pop("_waktu", None)
        c.pop("_teks", None)
        c.setdefault("gain_db", TICK_GAIN_DB)
    if thump is not None:
        thump.pop("_waktu", None)

    hasil = tick + ([thump] if thump else [])
    if not hasil:
        print("⚠️  sfx default: tidak ada label/kalimat untuk diberi SFX; "
              "dilewati.", file=sys.stderr)
        return None

    # Validasi schema + resolusi anchor sebelum menulis apa pun.
    data = {"sfx": hasil}
    try:
        norm = musik.validasi(data, root)
        musik.resolusi_sfx(norm, C, durasi=C.dur)
    except (musik.MusikError, KeyError, SystemExit) as e:
        print(f"⚠️  sfx default: cue tidak valid ({e}); tidak ditulis.",
              file=sys.stderr)
        return None
    return hasil


def tulis(root: Path, cue: list[dict], *, force: bool = False,
          dry_run: bool = False) -> bool:
    path = root / "05-overlay" / "musik.json"
    if path.exists() and not force:
        print(f"i️  SFX default: {path} sudah ada; tidak diubah.")
        return False
    teks = json.dumps({"sfx": cue}, indent=2, ensure_ascii=False) + "\n"
    if dry_run:
        print(teks, end="")
        return True
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(teks, encoding="utf-8")
    print(f"→ SFX default: {len(cue)} cue ditulis ke {path} "
          "(tick label + thump punchline).")
    return True


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Buat musik.json default: tick label + thump punchline.")
    parser.add_argument("--production", metavar="DIR",
                        help="Folder produksi (default: folder aktif)")
    parser.add_argument("--force", action="store_true",
                        help="timpa musik.json yang sudah ada")
    parser.add_argument("--dry-run", action="store_true",
                        help="cetak JSON, jangan tulis file")
    args = parser.parse_args(argv)

    root = Path(args.production).resolve() if args.production \
        else production_root()
    cue = buat_cue(root)
    if cue is None:
        return 0
    tulis(root, cue, force=args.force, dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
