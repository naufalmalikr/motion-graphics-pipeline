#!/usr/bin/env bash
# rerender_plate.sh — re-render part of the frames + check control frames
#
# Usage (from the production folder):
#   bash ../../scripts/rerender_plate.sh --range 420-480
#   bash ../../scripts/rerender_plate.sh --range 420-480 --range 900-930
#   bash ../../scripts/rerender_plate.sh --range 420-480 --dry-run
#
# For each range A–B:
#   1. Copy frames A-1 and B+1 (when present) to 03-plate.control/ as the OLD
#      baseline.
#   2. Call 02_render_plate.sh --range A-B (frames in the range are archived to
#      03-plate.old/ first).
#   3. Re-render the control frames with the current scene, then compare against
#      the baseline. If the mean absolute difference > threshold (default 6),
#      the scene changed outside the range: other frames in the plate are
#      probably stale.
#
# This script does NOT encode and does NOT delete control frames. A changed
# control frame is still written to 03-plate so it can be inspected; the old
# baseline lives in 03-plate.control/.
#
# Options:
#   --range A-B      Range to re-render. May be repeated.
#   --threshold N    Control-frame MAD threshold, 0–255 (default 6).
#   --dry-run        Print the plan and pass --dry-run to 02; no render.
#   --force          Pass through to 02 (allow a non-interactive full render).
#   -h, --help       Help.
#
# Exit: 0 controls equal, 2 a control changed, 1 input/render error.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"
THRESHOLD="${CONTROL_THRESHOLD:-6}"
DRY_RUN=0
FORCE=0
RANGES=()

usage() {
  sed -n '2,33p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --range)
      [[ $# -ge 2 ]] || { echo "ERROR: --range needs an A-B value." >&2; exit 1; }
      RANGES+=("$2"); shift 2 ;;
    --range=*) RANGES+=("${1#--range=}"); shift ;;
    --threshold)
      [[ $# -ge 2 ]] || { echo "ERROR: --threshold needs a number." >&2; exit 1; }
      THRESHOLD="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --force) FORCE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "ERROR: unknown option: $1" >&2; exit 1 ;;
    *) echo "ERROR: unknown argument: $1 (use --range A-B)" >&2; exit 1 ;;
  esac
done

if [[ ${#RANGES[@]} -eq 0 ]]; then
  echo "ERROR: at least one --range A-B is required." >&2
  echo "Example: bash ../../scripts/rerender_plate.sh --range 420-480" >&2
  exit 1
fi
if [[ ! "$THRESHOLD" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
  echo "ERROR: --threshold must be a number (e.g. 6 or 4.5)." >&2
  exit 1
fi

ROOT="$(production_root)"
OUT_DIR="$ROOT/03-plate"
CONTROL_DIR="$ROOT/03-plate.control"

if [[ ! -d "$OUT_DIR" ]]; then
  echo "ERROR: $OUT_DIR is missing. Render the plate first." >&2
  exit 1
fi

PY="$SCRIPT_DIR/../.venv/bin/python"
[[ -x "$PY" ]] || PY="${PYTHON:-python3}"

frame_path() { printf '%s/f_%04d.png' "$OUT_DIR" "$1"; }
control_path() { printf '%s/f_%04d.before.png' "$CONTROL_DIR" "$1"; }

# Minimum/maximum frame number present in the plate (to bound the controls).
FIRST_ON_DISK=""
LAST_ON_DISK=""
for f in "$OUT_DIR"/f_*.png; do
  [[ -e "$f" ]] || continue
  name=$(basename "$f" .png)
  num=${name#f_}
  [[ "$num" =~ ^[0-9]+$ ]] || continue
  num=$((10#$num))
  if [[ -z "$FIRST_ON_DISK" ]] || (( num < FIRST_ON_DISK )); then FIRST_ON_DISK=$num; fi
  if [[ -z "$LAST_ON_DISK" ]] || (( num > LAST_ON_DISK )); then LAST_ON_DISK=$num; fi
done

if [[ -z "$FIRST_ON_DISK" ]]; then
  echo "ERROR: no f_*.png frames in $OUT_DIR" >&2
  exit 1
fi

# Validate the ranges and collect control frames (unique, ordered).
declare -A CONTROL_SEEN=()
CONTROL_FRAMES=()
for range in "${RANGES[@]}"; do
  if [[ ! "$range" =~ ^([0-9]+)-([0-9]+)$ ]]; then
    echo "ERROR: --range must be shaped A-B: $range" >&2
    exit 1
  fi
  a=$((10#${BASH_REMATCH[1]}))
  b=$((10#${BASH_REMATCH[2]}))
  if (( a < 1 || b < a )); then
    echo "ERROR: invalid range: $range" >&2
    exit 1
  fi
  for candidate in $((a - 1)) $((b + 1)); do
    if (( candidate < FIRST_ON_DISK || candidate > LAST_ON_DISK )); then
      echo "⚠️  Control f_$(printf '%04d' "$candidate") is missing (outside the plate $FIRST_ON_DISK–$LAST_ON_DISK), skipped."
      continue
    fi
    if [[ -z "${CONTROL_SEEN[$candidate]:-}" ]]; then
      CONTROL_SEEN[$candidate]=1
      CONTROL_FRAMES+=("$candidate")
    fi
  done
done

if (( DRY_RUN )); then
  echo "→ Mode: dry-run"
  for range in "${RANGES[@]}"; do
    echo "  [dry-run] re-render $range"
  done
  echo "  [dry-run] controls: ${CONTROL_FRAMES[*]:-(none)}"
  if (( ${#CONTROL_FRAMES[@]} > 0 )); then
    echo "  [dry-run] copy the baseline to $CONTROL_DIR/f_XXXX.before.png"
    echo "  [dry-run] after rendering, compare MAD against threshold $THRESHOLD"
  fi
  for range in "${RANGES[@]}"; do
    MGP_PRODUCTION="$ROOT" bash "$SCRIPT_DIR/02_render_plate.sh" --range "$range" --dry-run
  done
  exit 0
fi

mkdir -p "$CONTROL_DIR"

# 1. Save the old baseline before 02 touches anything.
for num in "${CONTROL_FRAMES[@]}"; do
  src=$(frame_path "$num")
  if [[ ! -f "$src" ]]; then
    echo "⚠️  Control f_$(printf '%04d' "$num") is missing, skipped."
    continue
  fi
  cp -f "$src" "$(control_path "$num")"
  echo "→ Control baseline: f_$(printf '%04d' "$num") → $(control_path "$num")"
done

# 2. Render the requested ranges.
for range in "${RANGES[@]}"; do
  echo ""
  echo "→ Calling 02_render_plate.sh --range $range"
  EXTRA=()
  (( FORCE )) && EXTRA+=(--force)
  MGP_PRODUCTION="$ROOT" bash "$SCRIPT_DIR/02_render_plate.sh" --range "$range" "${EXTRA[@]+"${EXTRA[@]}"}"
done

# 3. Re-render the controls with the current scene, then compare.
if (( ${#CONTROL_FRAMES[@]} == 0 )); then
  echo "→ No control frames; nothing to compare."
  exit 0
fi

BLEND="$ROOT/02-blender/scene.blend"
if [[ ! -f "$BLEND" ]]; then
  echo "ERROR: $BLEND is missing; cannot render the controls." >&2
  exit 1
fi

echo ""
echo "→ Render control frames with the current scene"
for num in "${CONTROL_FRAMES[@]}"; do
  blender -b "$BLEND" -o "$OUT_DIR/f_####" -F PNG --enable-autoexec -f "$num" >/dev/null
done

CHANGED=0
for num in "${CONTROL_FRAMES[@]}"; do
  old=$(control_path "$num")
  new=$(frame_path "$num")
  if [[ ! -f "$old" || ! -f "$new" ]]; then
    echo "⚠️  Control f_$(printf '%04d' "$num"): old/new file incomplete (old=$( [[ -f $old ]] && echo present || echo missing ), new=$( [[ -f $new ]] && echo present || echo missing ))"
    CHANGED=1
    continue
  fi
  mad=$("$PY" - "$old" "$new" <<'PY'
import sys
from PIL import Image, ImageChops, ImageStat

def load(path):
    with Image.open(path) as image:
        return image.convert("L").resize((135, 240), Image.Resampling.BOX)

try:
    diff = ImageChops.difference(load(sys.argv[1]), load(sys.argv[2]))
    print(f"{ImageStat.Stat(diff).mean[0]:.3f}")
except Exception as exc:  # noqa: BLE001 - report it, never hide it
    print(f"ERROR: {exc}", file=sys.stderr)
    raise SystemExit(1)
PY
  ) || {
    echo "ERROR: failed to compare f_$(printf '%04d' "$num")." >&2
    exit 1
  }
  verdict="same"
  if awk -v a="$mad" -v b="$THRESHOLD" 'BEGIN { exit !(a > b) }'; then
    verdict="CHANGED"
    CHANGED=1
  fi
  printf '   f_%04d  MAD %7s  (threshold %s)  %s\n' "$num" "$mad" "$THRESHOLD" "$verdict"
done

echo ""
if (( CHANGED )); then
  echo "WARNING: control frames changed." >&2
  echo "The current scene no longer produces the old frames outside the range." >&2
  echo "That means other frames in 03-plate are probably stale — do not encode before" >&2
  echo "checking 03-plate.control/ and deciding on a full render." >&2
  exit 2
fi

echo "✅ Control frames identical (MAD ≤ $THRESHOLD). The partial re-render is safe to continue."
echo "Next step: bash ../../scripts/03_encode_plate.sh"
exit 0
