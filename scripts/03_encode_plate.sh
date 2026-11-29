#!/usr/bin/env bash
# 03_encode_plate.sh — combine PNG frames into plate.mp4
#
# Usage (from the production folder):
#   bash ../../scripts/03_encode_plate.sh
#
# Output: 05-overlay/assets/plate.mp4
#
# The scene renders N+1 frames: frames 1..N go into the video, frame N+1 is the
# guard (must equal frame 1) and is NOT encoded. The video stays N frames so its
# duration matches the narration; frame N -> 1 is a normal motion step.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"
ROOT="$(production_root)"
SRC="$ROOT/03-plate"
MANIFEST="$SRC/manifest.json"
DEST_DIR="$ROOT/05-overlay/assets"
DEST="$DEST_DIR/plate.mp4"

# Numbers come from job.env via scripts/jobcfg.py; do not hardcode FPS here.
# The environment still wins because jobcfg reads the environment first.
PY="${PY:-python3}"
if [[ -x "$SCRIPT_DIR/../.venv/bin/python" ]]; then
  PY="$SCRIPT_DIR/../.venv/bin/python"
fi
FPS="$("$PY" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key FPS)"
FRAMES="$("$PY" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key FRAMES)"
RENDER_FRAMES="$("$PY" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key RENDER_FRAMES)"

if [[ ! -d "$SRC" ]]; then
  echo "ERROR: folder $SRC is missing." >&2
  exit 1
fi

COUNT=$(find "$SRC" -name 'f_*.png' | wc -l)
if [[ "$COUNT" -eq 0 ]]; then
  echo "ERROR: no f_*.png frames in $SRC" >&2
  echo "Run first: bash ../../scripts/02_render_plate.sh" >&2
  exit 1
fi

GUARD_FILE="$SRC/$(printf 'f_%04d.png' "$RENDER_FRAMES")"
if [[ ! -f "$GUARD_FILE" ]]; then
  echo "ERROR: guard frame $GUARD_FILE is missing." >&2
  echo "       The scene must render $RENDER_FRAMES frames: $FRAMES video + 1 guard." >&2
  exit 1
fi
if (( COUNT < RENDER_FRAMES )); then
  echo "ERROR: only $COUNT/$RENDER_FRAMES frames in $SRC." >&2
  echo "       Re-run 02_render_plate.sh until the guard frame exists." >&2
  exit 1
fi
if (( COUNT > RENDER_FRAMES )); then
  echo "⚠️  There are $((COUNT - RENDER_FRAMES)) old frames past the guard; ignored." >&2
fi

# The manifest must match: if the scene changed from N to N+1, the old render
# must not be mixed in. Check the last frame before encoding.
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
    echo "ERROR: manifest last=$LAST_MANIFEST, current scene $RENDER_FRAMES." >&2
    echo "       Do a full re-render; do not encode a mixed plate." >&2
    exit 1
  fi
fi

echo "→ $COUNT frames found; guard f_$(printf '%04d' "$RENDER_FRAMES") is not encoded"
echo "→ Encode $FRAMES frames @ ${FPS}fps → $DEST"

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

# No still loop. Remove the old asset so the overlay build does not pick up a
# loop-frame.png from an older production version.
rm -f "$DEST_DIR/loop-frame.png"

SIZE=$(du -h "$DEST" | cut -f1)
echo ""
echo "✅ Plate: $DEST ($SIZE)"
echo ""
echo "Next step:"
if [[ -f "$ROOT/05-overlay/build.py" ]]; then
  echo "  python 05-overlay/build.py"
else
  echo "  ../../.venv/bin/python ../../scripts/05_build_overlay.py"
fi
