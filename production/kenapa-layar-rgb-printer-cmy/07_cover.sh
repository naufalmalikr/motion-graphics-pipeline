#!/usr/bin/env bash
# 07_cover.sh — cover vertikal dari frame wide shot + judul kuning.
#
# Script ini spesifik untuk produksi ini (judulnya hardcoded).
# Pakai dari folder produksi:
#   bash 07_cover.sh
#   bash 07_cover.sh 03-plate/f_1650.png 06-output/cover.jpg
#
# Dibuat terpisah dari 06_finalize.sh supaya judul cover bisa diatur
# tanpa mengubah video.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAME="${1:-$ROOT/03-plate/f_1650.png}"
OUT="${2:-$ROOT/06-output/cover.jpg}"
FONT_BLACK="/usr/share/fonts/truetype/lato/Lato-Black.ttf"
FONT_BOLD="/usr/share/fonts/truetype/lato/Lato-Bold.ttf"

if [[ ! -f "$FRAME" ]]; then
  echo "ERROR: frame tidak ada: $FRAME" >&2
  exit 1
fi
if [[ ! -f "$FONT_BLACK" || ! -f "$FONT_BOLD" ]]; then
  echo "ERROR: font Lato tidak ditemukan di /usr/share/fonts/truetype/lato/" >&2
  exit 1
fi

mkdir -p "$(dirname "$OUT")"

ffmpeg -y -v error -i "$FRAME" -vf "\
drawtext=fontfile=${FONT_BLACK}:text='KENAPA LAYAR RGB,':fontcolor=0xffd84d:fontsize=88:borderw=8:bordercolor=black:x=(w-text_w)/2:y=130,\
drawtext=fontfile=${FONT_BLACK}:text='PRINTER CMY?':fontcolor=0xffd84d:fontsize=88:borderw=8:bordercolor=black:x=(w-text_w)/2:y=235,\
drawtext=fontfile=${FONT_BOLD}:text='CAHAYA vs TINTA':fontcolor=0x1a1a1a:fontsize=38:x=(w-text_w)/2:y=370,\
drawtext=fontfile=${FONT_BLACK}:text='3 SEL DI MATAMU':fontcolor=0x1a1a1a:fontsize=40:box=1:boxcolor=0xffd84d:boxborderw=20:x=(w-text_w)/2:y=1540,\
drawtext=fontfile=${FONT_BOLD}:text='BEDAH WARNA · 60 DETIK':fontcolor=0x1a1a1a@0.45:fontsize=22:x=(w-text_w)/2:y=1700" \
  -q:v 2 "$OUT"

SIZE=$(du -h "$OUT" | cut -f1)
echo "✅ Cover: $OUT ($SIZE)"
