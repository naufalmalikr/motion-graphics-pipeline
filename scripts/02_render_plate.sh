#!/usr/bin/env bash
# 02_render_plate.sh — render frame plat dari scene.blend
#
# Pakai (dari folder produksi):
#   bash ../../scripts/02_render_plate.sh          # render semua frame
#   bash ../../scripts/02_render_plate.sh 1 30     # render frame 1-30
#
# Output: 03-plate/f_0001.png, f_0002.png, ...

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"
ROOT="$(production_root)"
BLEND="$ROOT/02-blender/scene.blend"
OUT_DIR="$ROOT/03-plate"

if [[ ! -f "$BLEND" ]]; then
  echo "ERROR: $BLEND tidak ada." >&2
  echo "Jalankan dulu: blender -b --python ../../scripts/01_scene_template.py" >&2
  exit 1
fi

mkdir -p "$OUT_DIR"

START="${1:-}"
END="${2:-}"

ARGS=(-b "$BLEND" -o "$OUT_DIR/f_####" -F PNG --enable-autoexec)

if [[ -n "$START" && -n "$END" ]]; then
  ARGS+=(-s "$START" -e "$END")
  echo "→ Render frame $START–$END (mode tes)"
else
  # Frame lama harus dibuang: kalau durasi narasi berubah, sisa frame
  # dari render sebelumnya bisa ikut ter-encode dan bikin film kepanjangan.
  LAMA=$(find "$OUT_DIR" -name 'f_*.png' | wc -l)
  if [[ "$LAMA" -gt 0 ]]; then
    echo "→ Hapus $LAMA frame lama di $OUT_DIR"
    find "$OUT_DIR" -name 'f_*.png' -delete
  fi
  echo "→ Render semua frame"
  echo "  Tips: Ctrl+C lalu catat 'Time:' per frame untuk hitung proyeksi."
fi

# shellcheck disable=SC2086
blender "${ARGS[@]}" -a

COUNT=$(find "$OUT_DIR" -name 'f_*.png' | wc -l)
echo ""
echo "✅ Selesai. $COUNT frame di $OUT_DIR"
echo ""
echo "Langkah berikutnya:"
echo "  bash ../../scripts/03_encode_plate.sh"
