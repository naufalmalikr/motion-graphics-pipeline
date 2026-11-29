#!/usr/bin/env bash
# 03_encode_plate.sh — gabung frame PNG jadi plate.mp4
#
# Pakai (dari folder produksi):
#   bash ../../scripts/03_encode_plate.sh
#
# Output: 05-overlay/assets/plate.mp4
#
# Scene merender N+1 frame: frame 1..N masuk video, frame N+1 adalah guard
# (harus sama dengan frame 1) dan TIDAK diencode. Video tetap N frame supaya
# durasinya cocok dengan narasi; frame N -> 1 adalah langkah gerak normal.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"
ROOT="$(production_root)"
SRC="$ROOT/03-plate"
MANIFEST="$SRC/manifest.json"
DEST_DIR="$ROOT/05-overlay/assets"
DEST="$DEST_DIR/plate.mp4"

# Angka dari job.env lewat scripts/jobcfg.py; jangan hardcode FPS di sini.
# Environment tetap menang karena jobcfg membaca environment lebih dulu.
PY="${PY:-python3}"
if [[ -x "$SCRIPT_DIR/../.venv/bin/python" ]]; then
  PY="$SCRIPT_DIR/../.venv/bin/python"
fi
FPS="$("$PY" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key FPS)"
FRAMES="$("$PY" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key FRAMES)"
RENDER_FRAMES="$("$PY" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key RENDER_FRAMES)"

if [[ ! -d "$SRC" ]]; then
  echo "ERROR: folder $SRC tidak ada." >&2
  exit 1
fi

COUNT=$(find "$SRC" -name 'f_*.png' | wc -l)
if [[ "$COUNT" -eq 0 ]]; then
  echo "ERROR: tidak ada frame f_*.png di $SRC" >&2
  echo "Jalankan dulu: bash ../../scripts/02_render_plate.sh" >&2
  exit 1
fi

GUARD_FILE="$SRC/$(printf 'f_%04d.png' "$RENDER_FRAMES")"
if [[ ! -f "$GUARD_FILE" ]]; then
  echo "ERROR: guard frame $GUARD_FILE tidak ada." >&2
  echo "       Scene wajib merender $RENDER_FRAMES frame: $FRAMES video + 1 guard." >&2
  exit 1
fi
if (( COUNT < RENDER_FRAMES )); then
  echo "ERROR: baru $COUNT/$RENDER_FRAMES frame di $SRC." >&2
  echo "       Jalankan ulang 02_render_plate.sh sampai guard frame ada." >&2
  exit 1
fi
if (( COUNT > RENDER_FRAMES )); then
  echo "⚠️  Ada $((COUNT - RENDER_FRAMES)) frame lama di luar guard; diabaikan." >&2
fi

# Manifest harus cocok: kalau scene berubah dari N ke N+1, render lama tidak
# boleh dicampur. Cek last frame sebelum encode.
if [[ -f "$MANIFEST" ]]; then
  LAST_MANIFEST="$("$PY" - "$MANIFEST" <<'PY'
import json, sys
try:
    print(json.load(open(sys.argv[1], encoding="utf-8")).get("last", ""))
except Exception:
    print("")
PY
)"
  if [[ -n "$LAST_MANIFEST" && "$LAST_MANIFEST" != "$RENDER_FRAMES" ]]; then
    echo "ERROR: manifest last=$LAST_MANIFEST, scene sekarang $RENDER_FRAMES." >&2
    echo "       Render ulang penuh; jangan encode plate campuran." >&2
    exit 1
  fi
fi

echo "→ $COUNT frame ditemukan; guard f_$(printf '%04d' "$RENDER_FRAMES") tidak diencode"
echo "→ Encode $FRAMES frame @ ${FPS}fps → $DEST"

mkdir -p "$DEST_DIR"
ffmpeg -y -v warning \
  -framerate "$FPS" \
  -i "$SRC/f_%04d.png" \
  -frames:v "$FRAMES" \
  -c:v libx264 \
  -preset slow \
  -crf 18 \
  -pix_fmt yuv420p \
  -movflags +faststart \
  "$DEST"

# Tidak ada still loop. Hapus aset lama supaya build overlay tidak memakai
# loop-frame.png dari produksi versi lama.
rm -f "$DEST_DIR/loop-frame.png"

SIZE=$(du -h "$DEST" | cut -f1)
echo ""
echo "✅ Plate: $DEST ($SIZE)"
echo ""
echo "Langkah berikutnya:"
if [[ -f "$ROOT/05-overlay/build.py" ]]; then
  echo "  python 05-overlay/build.py"
else
  echo "  ../../.venv/bin/python ../../scripts/05_build_overlay.py"
fi
