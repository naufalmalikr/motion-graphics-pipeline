#!/usr/bin/env bash
# 03_encode_plate.sh — gabung frame PNG jadi plate.mp4
#
# Pakai (dari folder produksi):
#   bash ../../scripts/03_encode_plate.sh
#
# Output: 05-overlay/assets/plate.mp4
#        05-overlay/assets/loop-frame.png (frame pertama, untuk loop akhir)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"
ROOT="$(production_root)"
SRC="$ROOT/03-plate"
DEST_DIR="$ROOT/05-overlay/assets"
DEST="$DEST_DIR/plate.mp4"

# Angka dari job.env lewat scripts/jobcfg.py; jangan hardcode FPS di sini.
# Environment tetap menang karena jobcfg membaca environment lebih dulu.
PY="${PY:-python3}"
if [[ -x "$SCRIPT_DIR/../.venv/bin/python" ]]; then
  PY="$SCRIPT_DIR/../.venv/bin/python"
fi
FPS="$("$PY" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key FPS)"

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

echo "→ $COUNT frame ditemukan"
echo "→ Encode @ ${FPS}fps → $DEST"

mkdir -p "$DEST_DIR"
ffmpeg -y -v warning \
  -framerate "$FPS" \
  -i "$SRC/f_%04d.png" \
  -c:v libx264 \
  -preset slow \
  -crf 18 \
  -pix_fmt yuv420p \
  -movflags +faststart \
  "$DEST"

# Frame pertama dari plate TERENKODE dipakai overlay sebagai loop di frame
# terakhir. Ambil dari video, bukan PNG sumber, supaya warna/kompresi loop
# sama dengan frame 0 yang dilihat pemutar.
if [[ -f "$DEST" ]]; then
  ffmpeg -y -v error -i "$DEST" -frames:v 1 -update 1 \
    "$DEST_DIR/loop-frame.png"
  echo "→ Loop frame: $DEST_DIR/loop-frame.png (dari plate terenkode)"
fi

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
