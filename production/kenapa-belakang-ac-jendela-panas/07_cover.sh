#!/usr/bin/env bash
# Custom cover for "Kenapa belakang AC jendela panas?".
#
# The generic cover takes a frame from film-final.mp4, which still carries the
# karaoke caption. A cover should be clean: the plate at t=1.5 s (no overlay)
# plus a short title in the top safe margin. Writes 06-output/cover.jpg and
# exits non-zero on failure, so 06_finalize.sh keeps the generic cover.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="$ROOT/06-output"
PLATE="$ROOT/05-overlay/assets/plate.mp4"
FONT="/usr/share/fonts/truetype/lato/Lato-Black.ttf"
[[ -f "$FONT" ]] || FONT="/usr/share/fonts/truetype/lato/Lato-Bold.ttf"
[[ -f "$FONT" ]] || FONT="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
[[ -f "$PLATE" ]] || { echo "ERROR: plate.mp4 missing" >&2; exit 1; }

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# 1) clean plate frame, no overlay, no caption
ffmpeg -y -v error -ss 1.5 -i "$PLATE" -frames:v 1 "$TMP/base.png"

# 2) title + subtitle. Keep it inside the top 10% safe margin and away from
#    the platform UI: two lines at y=150 and y=250.
ffmpeg -y -v error -i "$TMP/base.png" -vf "\
drawtext=fontfile=${FONT}:text='KENAPA BELAKANG':fontcolor=0x17181c:fontsize=84:x=70:y=150,\
drawtext=fontfile=${FONT}:text='AC PANAS?':fontcolor=0x17181c:fontsize=84:x=70:y=250,\
drawbox=x=70:y=360:w=250:h=12:color=0xe8b923@1:t=fill" \
  -frames:v 1 -q:v 2 "$OUT/cover.jpg"

[[ -s "$OUT/cover.jpg" ]] || { echo "ERROR: cover.jpg was not written" >&2; exit 1; }
echo "  cover: $OUT/cover.jpg"
