#!/usr/bin/env bash
# 02_render_plate.sh — render plate frames from scene.blend
#
# Usage (from the production folder):
#   bash ../../scripts/02_render_plate.sh                  # full render
#   bash ../../scripts/02_render_plate.sh --resume         # continue an interrupted render
#   bash ../../scripts/02_render_plate.sh --range 6-6      # render one range only
#   bash ../../scripts/02_render_plate.sh --dry-run ...    # print the plan, do not render
#
# Options:
#   --resume      Skip frames that already exist, ONLY when the manifest matches:
#                 sha256 of scene.blend + frame count + fps + samples equal, and
#                 the plate is not marked partial. No manifest = full render
#                 (with a warning).
#   --range A-B   Render only frames A–B. Earlier frames in that range are moved
#                 to 03-plate.old/<timestamp>/ before rendering (not deleted).
#   --dry-run     Print the plan: frames rendered, archive, manifest contents.
#                 It does not move frames, does not render, does not write the
#                 manifest. Scene metadata is still read through Blender.
#   --force       Allow a non-interactive full render when the scene hash
#                 changed, and allow --clean-old. Without this, a hash change on
#                 a TTY asks for confirmation; on a non-TTY the script stops.
#   --clean-old   Delete the previous frames instead of archiving. Only valid
#                 together with --force.
#   -h, --help    Help.
#
# Manifest: 03-plate/manifest.json (written atomically), containing:
#   scene_sha256, frames, fps, samples, first, last, started_at, finished_at,
#   blender, mode ("full" | "range" | "resume"), partial, ranges.
#   partial=true means a mixed plate (some frames from the previous scene), so a
#   later --resume must not skip frames.
#
# Output: 03-plate/f_0001.png, f_0002.png, ...

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

PY="$SCRIPT_DIR/../.venv/bin/python"
[[ -x "$PY" ]] || PY="${PYTHON:-python3}"

RESUME=0
FORCE=0
CLEAN_OLD=0
DRY_RUN=0
RANGES=()

usage() {
  sed -n '2,37p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --resume) RESUME=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --force) FORCE=1; shift ;;
    --clean-old) CLEAN_OLD=1; shift ;;
    --range)
      [[ $# -ge 2 ]] || { echo "ERROR: --range needs an A-B value." >&2; exit 1; }
      RANGES+=("$2"); shift 2 ;;
    --range=*) RANGES+=("${1#--range=}"); shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "ERROR: unknown argument/option: $1" >&2; exit 1 ;;
  esac
done

if [[ ${#RANGES[@]} -gt 1 ]]; then
  echo "ERROR: only one --range per invocation." >&2
  echo "For several ranges at once use: bash ../../scripts/rerender_plate.sh --range A-B --range C-D" >&2
  exit 1
fi
if [[ ${#RANGES[@]} -eq 1 && $RESUME -eq 1 ]]; then
  echo "ERROR: --range and --resume cannot be used together." >&2
  exit 1
fi

RANGE_A=""
RANGE_B=""
if [[ ${#RANGES[@]} -eq 1 ]]; then
  if [[ ! ${RANGES[0]} =~ ^([0-9]+)-([0-9]+)$ ]]; then
    echo "ERROR: --range must be shaped A-B, e.g. 6-6 or 120-240." >&2
    exit 1
  fi
  RANGE_A=$((10#${BASH_REMATCH[1]}))
  RANGE_B=$((10#${BASH_REMATCH[2]}))
  if (( RANGE_A < 1 || RANGE_B < RANGE_A )); then
    echo "ERROR: invalid range: $RANGE_A-$RANGE_B." >&2
    exit 1
  fi
fi

ROOT="$(production_root)"
BLEND="$ROOT/02-blender/scene.blend"
OUT_DIR="$ROOT/03-plate"
MANIFEST="$OUT_DIR/manifest.json"
ARCHIVE_ROOT="$ROOT/03-plate.old"

if [[ ! -f "$BLEND" ]]; then
  if (( DRY_RUN )); then
    echo "⚠️  $BLEND is missing — dry-run continues without scene metadata." >&2
  else
    echo "ERROR: $BLEND is missing." >&2
    echo "Run first: blender -b --python 02-blender/scene.py" >&2
    exit 1
  fi
fi

mkdir -p "$OUT_DIR"
MANIFEST_TMP="$MANIFEST.tmp.$$"
cleanup() { rm -f "$MANIFEST_TMP"; }
trap cleanup EXIT

now_iso() { date -u +%Y-%m-%dT%H:%M:%SZ; }

scene_sha() {
  if [[ -f "$BLEND" ]]; then
    sha256sum "$BLEND" | awk '{print $1}'
  else
    echo ""
  fi
}

blender_version() {
  if command -v blender >/dev/null 2>&1; then
    blender --version 2>/dev/null | head -n 1 || true
  fi
}

# Read first/last/fps/samples from scene.blend with a single Blender load.
# Returns 1 when the metadata cannot be read.
detect_meta() {
  command -v blender >/dev/null 2>&1 || return 1
  [[ -f "$BLEND" ]] || return 1
  local raw
  raw=$(blender -b "$BLEND" --python-expr \
    'import bpy; s=bpy.context.scene; print("MGP_META", s.frame_start, s.frame_end, s.render.fps, getattr(s.eevee, "taa_render_samples", 0))' \
    2>/dev/null | awk '/^MGP_META /{print $2, $3, $4, $5}' | tail -n 1) || true
  [[ -n "$raw" ]] || return 1
  read -r META_FIRST META_LAST META_FPS META_SAMPLES <<<"$raw"
  [[ "$META_FIRST" =~ ^[0-9]+$ && "$META_LAST" =~ ^[0-9]+$ ]] || return 1
}

manifest_get() {
  [[ -f "$MANIFEST" ]] || return 1
  "$PY" - "$MANIFEST" "$1" <<'PY'
import json
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as fh:
        data = json.load(fh)
except Exception:
    raise SystemExit(1)

value = data.get(sys.argv[2], "")
if isinstance(value, bool):
    print("true" if value else "false")
elif value is None:
    print("")
else:
    print(value)
PY
}

# The manifest matches when hash, frame count, fps, and samples are equal and
# the plate is not marked mixed.
manifest_matches() {
  [[ -f "$MANIFEST" ]] || return 1
  local mh mf mfp ms mp
  mh=$(manifest_get scene_sha256 || true)
  mf=$(manifest_get frames || true)
  mfp=$(manifest_get fps || true)
  ms=$(manifest_get samples || true)
  mp=$(manifest_get partial || true)
  [[ "$mh" == "$SCENE_SHA" ]] || return 1
  [[ "$mf" == "$FRAMES" ]] || return 1
  [[ "$mfp" == "$FPS" ]] || return 1
  [[ "$ms" == "$SAMPLES" ]] || return 1
  [[ "$mp" != "true" ]] || return 1
  return 0
}

count_existing() {
  find "$OUT_DIR" -maxdepth 1 -name 'f_*.png' | wc -l
}

frame_path() { printf '%s/f_%04d.png' "$OUT_DIR" "$1"; }

next_archive_dir() {
  local stamp dest n=1
  stamp=$(date -u +%Y%m%dT%H%M%SZ)
  dest="$ARCHIVE_ROOT/$stamp"
  while [[ -e "$dest" ]]; do
    dest="$ARCHIVE_ROOT/${stamp}-$n"
    n=$((n + 1))
  done
  echo "$dest"
}

# Move (not delete) frames in range a–b to a new archive folder.
# a=0,b=999999999 means every frame.
archive_range() {
  local a=$1 b=$2 dest moved=0 f name num
  dest=$(next_archive_dir)
  if (( DRY_RUN )); then
    echo "  [dry-run] archive frames $a–$b to $dest/"
    return 0
  fi
  for f in "$OUT_DIR"/f_*.png; do
    [[ -e "$f" ]] || continue
    name=$(basename "$f" .png)
    num=${name#f_}
    [[ "$num" =~ ^[0-9]+$ ]] || continue
    num=$((10#$num))
    if (( num >= a && num <= b )); then
      mkdir -p "$dest"
      mv -f "$f" "$dest/"
      moved=$((moved + 1))
    fi
  done
  if (( moved > 0 )); then
    echo "→ $moved previous frames archived to $dest/"
  fi
}

delete_range() {
  local a=$1 b=$2 f name num deleted=0
  if (( DRY_RUN )); then
    echo "  [dry-run] delete frames $a–$b (--clean-old)"
    return 0
  fi
  for f in "$OUT_DIR"/f_*.png; do
    [[ -e "$f" ]] || continue
    name=$(basename "$f" .png)
    num=${name#f_}
    [[ "$num" =~ ^[0-9]+$ ]] || continue
    num=$((10#$num))
    if (( num >= a && num <= b )); then
      rm -f "$f"
      deleted=$((deleted + 1))
    fi
  done
  if (( deleted > 0 )); then
    echo "→ $deleted previous frames deleted (--clean-old --force)"
  fi
}

confirm_or_die() {
  local message=$1 answer
  if (( FORCE )); then
    return 0
  fi
  if [[ -t 0 ]]; then
    read -r -p "$message [y/N] " answer
    if [[ "$answer" == "y" || "$answer" == "Y" ]]; then
      return 0
    fi
    echo "Cancelled." >&2
    exit 1
  fi
  echo "ERROR: $message" >&2
  echo "Re-run with --force to continue without a prompt," >&2
  echo "or use --range A-B if you only want to render part of it." >&2
  exit 1
}

write_manifest() {
  local mode=$1 partial=$2 started=$3 ranges_json=${4:-"[]"}
  local finished
  finished=$(now_iso)
  local ver
  ver=$(blender_version)
  ver=${ver//\"/}
  if (( DRY_RUN )); then
    echo "  [dry-run] write $MANIFEST:"
    echo "    scene_sha256=$SCENE_SHA frames=$FRAMES fps=$FPS samples=$SAMPLES"
    echo "    first=$FIRST last=$LAST video=$((FRAMES - 1)) guard=$LAST mode=$mode partial=$partial"
    return 0
  fi
  cat >"$MANIFEST_TMP" <<JSON
{
  "scene_sha256": "$SCENE_SHA",
  "frames": $FRAMES,
  "video_frames": $((FRAMES - 1)),
  "guard_frame": $LAST,
  "fps": $FPS,
  "samples": $SAMPLES,
  "first": $FIRST,
  "last": $LAST,
  "started_at": "$started",
  "finished_at": "$finished",
  "blender": "$ver",
  "mode": "$mode",
  "partial": $partial,
  "ranges": $ranges_json
}
JSON
  mv -f "$MANIFEST_TMP" "$MANIFEST"
  echo "→ Manifest: $MANIFEST"
}

render_full() {
  local started=$1
  echo "→ Render every frame ($FIRST–$LAST, ${FRAMES} frames, ${FPS}fps, ${SAMPLES} samples)"
  if (( ! DRY_RUN )); then
    blender -b "$BLEND" -o "$OUT_DIR/f_####" -F PNG --enable-autoexec -a
  else
    echo "  [dry-run] blender -b scene.blend -o 03-plate/f_#### -F PNG -a"
  fi
  write_manifest "full" "false" "$started"
}

render_one_range() {
  local a=$1 b=$2 started=$3
  echo "→ Render frames $a–$b"
  if (( ! DRY_RUN )); then
    blender -b "$BLEND" -o "$OUT_DIR/f_####" -F PNG --enable-autoexec -s "$a" -e "$b" -a
  else
    echo "  [dry-run] blender -b scene.blend -o 03-plate/f_#### -F PNG -s $a -e $b -a"
  fi
  echo "  (manifest written after the render finishes)"
}

# ---------------------------------------------------------------
# Scene metadata
# ---------------------------------------------------------------
SCENE_SHA=$(scene_sha)
FIRST=1
LAST=0
FPS=30
SAMPLES=0

if detect_meta; then
  FIRST=$META_FIRST
  LAST=$META_LAST
  FPS=$META_FPS
  SAMPLES=$META_SAMPLES
elif [[ -f "$MANIFEST" ]]; then
  FIRST=$(manifest_get first || echo 1)
  LAST=$(manifest_get last || echo 0)
  FPS=$(manifest_get fps || echo 30)
  SAMPLES=$(manifest_get samples || echo 0)
  echo "⚠️  Scene metadata unreadable; using the old manifest values." >&2
else
  echo "⚠️  Scene metadata unreadable (blender/scene.blend unavailable)." >&2
  echo "    The frame/fps/samples values in the manifest will be 0/30/0." >&2
fi

if ! [[ "$FIRST" =~ ^[0-9]+$ && "$LAST" =~ ^[0-9]+$ && "$FPS" =~ ^[0-9]+$ ]]; then
  echo "ERROR: invalid scene metadata (first=$FIRST last=$LAST fps=$FPS)." >&2
  exit 1
fi
FRAMES=$((LAST - FIRST + 1))
(( FRAMES > 0 )) || FRAMES=0

EXISTING=$(count_existing)
echo "→ Scene: ${FRAMES} frames (${FIRST}–${LAST}), ${FPS}fps, ${SAMPLES} samples"
echo "   sha256: ${SCENE_SHA:-'(none)'}"
echo "   frames in 03-plate: $EXISTING"

# ---------------------------------------------------------------
# Mode: range
# ---------------------------------------------------------------
if [[ -n "$RANGE_A" ]]; then
  if (( FRAMES > 0 && (RANGE_A < FIRST || RANGE_B > LAST) )); then
    echo "⚠️  Range $RANGE_A–$RANGE_B is outside the scene frames ($FIRST–$LAST)." >&2
  fi

  HASH_MATCH=0
  if [[ -f "$MANIFEST" ]]; then
    MH=$(manifest_get scene_sha256 || true)
    MF=$(manifest_get frames || true)
    MFP=$(manifest_get fps || true)
    MS=$(manifest_get samples || true)
    if [[ "$MH" == "$SCENE_SHA" && "$MF" == "$FRAMES" && "$MFP" == "$FPS" && "$MS" == "$SAMPLES" ]]; then
      HASH_MATCH=1
    fi
  fi

  echo "→ Mode: range $RANGE_A–$RANGE_B"
  if (( CLEAN_OLD )); then
    echo "   Previous frames in the range will be deleted (--clean-old --force)."
  else
    echo "   Previous frames in the range are archived to 03-plate.old/ first."
  fi
  if (( CLEAN_OLD )); then
    if (( ! FORCE )); then
      echo "ERROR: --clean-old needs --force (so nothing is deleted by accident)." >&2
      exit 1
    fi
    delete_range "$RANGE_A" "$RANGE_B"
  else
    archive_range "$RANGE_A" "$RANGE_B"
  fi

  STARTED=$(now_iso)
  render_one_range "$RANGE_A" "$RANGE_B" "$STARTED"

  if (( HASH_MATCH )) && (( ! (RANGE_A <= FIRST && RANGE_B >= LAST) )); then
    PARTIAL="false"
  elif (( RANGE_A <= FIRST && RANGE_B >= LAST )); then
    PARTIAL="false"
  else
    PARTIAL="true"
    echo "⚠️  The plate becomes mixed: frames outside $RANGE_A–$RANGE_B come from the previous scene." >&2
    echo "    Do not encode before a full render if the scene really changed." >&2
  fi

  write_manifest "range" "$PARTIAL" "$STARTED" "[[$RANGE_A, $RANGE_B]]"

  if (( ! DRY_RUN )); then
    COUNT=$(count_existing)
    echo ""
    echo "✅ Done. $COUNT frames in $OUT_DIR"
    echo "Next step:"
    echo "  bash ../../scripts/rerender_plate.sh --range $RANGE_A-$RANGE_B   # when a control frame is needed"
    echo "  bash ../../scripts/03_encode_plate.sh"
  fi
  exit 0
fi

# ---------------------------------------------------------------
# Mode: resume
# ---------------------------------------------------------------
if (( RESUME )); then
  if [[ ! -f "$MANIFEST" ]]; then
    echo "⚠️  --resume: no manifest at $MANIFEST." >&2
    echo "    Cannot confirm the previous frames match; full render." >&2
    STARTED=$(now_iso)
    if (( EXISTING > 0 )); then
      archive_range 0 999999999
    fi
    render_full "$STARTED"
    if (( ! DRY_RUN )); then
      echo ""
      echo "✅ Done. $(count_existing) frames in $OUT_DIR"
    fi
    exit 0
  fi

  if ! manifest_matches; then
    MH=$(manifest_get scene_sha256 || true)
    echo "⚠️  --resume cannot be used: the manifest does not match." >&2
    echo "    manifest : sha=${MH:0:12} frames=$(manifest_get frames || true) fps=$(manifest_get fps || true) samples=$(manifest_get samples || true) partial=$(manifest_get partial || true)" >&2
    echo "    now      : sha=${SCENE_SHA:0:12} frames=$FRAMES fps=$FPS samples=$SAMPLES" >&2
    if [[ "$MH" != "$SCENE_SHA" ]]; then
      confirm_or_die "The scene changed (different hash). Full render and archive the previous frames?"
    fi
    STARTED=$(now_iso)
    if (( EXISTING > 0 )); then
      archive_range 0 999999999
    fi
    render_full "$STARTED"
    if (( ! DRY_RUN )); then
      echo ""
      echo "✅ Done. $(count_existing) frames in $OUT_DIR"
    fi
    exit 0
  fi

  STARTED=$(manifest_get started_at || true)
  [[ -n "$STARTED" ]] || STARTED=$(now_iso)

  MISSING=()
  if (( FRAMES > 0 )); then
    for ((n = FIRST; n <= LAST; n++)); do
      [[ -f "$(frame_path "$n")" ]] || MISSING+=("$n")
    done
  fi

  if (( ${#MISSING[@]} == 0 )); then
    echo "✅ Resume: all $FRAMES frames exist and the manifest matches. Nothing rendered."
    if (( ! DRY_RUN )); then
      # Refresh finished_at so it is clear when it was last checked.
      write_manifest "resume" "false" "$STARTED"
    fi
    exit 0
  fi

  echo "→ Mode: resume — ${#MISSING[@]} missing of $FRAMES frames"
  RUNS=()
  i=0
  while (( i < ${#MISSING[@]} )); do
    run_start=${MISSING[i]}
    run_end=$run_start
    i=$((i + 1))
    while (( i < ${#MISSING[@]} && MISSING[i] == run_end + 1 )); do
      run_end=${MISSING[i]}
      i=$((i + 1))
    done
    RUNS+=("$run_start-$run_end")
  done
  echo "   ranges to render: ${RUNS[*]}"

  for run in "${RUNS[@]}"; do
    a=${run%-*}
    b=${run#*-}
    render_one_range "$a" "$b" "$STARTED"
  done

  if (( ! DRY_RUN )); then
    COUNT=$(count_existing)
    if (( COUNT < FRAMES )); then
      echo "⚠️  Frames still missing: $COUNT/$FRAMES. Run --resume again." >&2
    fi
  fi
  write_manifest "resume" "false" "$STARTED"
  if (( ! DRY_RUN )); then
    echo ""
    echo "✅ Selesai. $(count_existing) frame di $OUT_DIR"
  fi
  exit 0
fi

# ---------------------------------------------------------------
# Mode: full render
# ---------------------------------------------------------------
echo "→ Mode: full render"
if (( EXISTING > 0 )); then
  if (( CLEAN_OLD )) && (( ! FORCE )); then
    echo "ERROR: --clean-old butuh --force (supaya tidak ada penghapusan tak sengaja)." >&2
    exit 1
  fi
  if (( CLEAN_OLD )); then
    FRAME_ACTION="deleted (--clean-old --force)"
  else
    FRAME_ACTION="archived to 03-plate.old/ (not deleted)"
  fi
  if [[ -f "$MANIFEST" ]]; then
    MH=$(manifest_get scene_sha256 || true)
    if [[ "$MH" != "$SCENE_SHA" ]]; then
      echo "⚠️  scene.blend changed since the last render." >&2
      echo "    previous: ${MH:0:12}…  new: ${SCENE_SHA:0:12}…" >&2
      echo "    Previous frames will be $FRAME_ACTION." >&2
      confirm_or_die "Full re-render? $EXISTING previous frames will be $FRAME_ACTION."
    else
      echo "→ Scene hash matches the manifest; previous frames are still archived before rendering."
    fi
  else
    echo "⚠️  No manifest; the state of the previous frames is unknown." >&2
    echo "    Previous frames will be $FRAME_ACTION." >&2
  fi

  if (( CLEAN_OLD )); then
    delete_range 0 999999999
  else
    archive_range 0 999999999
  fi
fi

STARTED=$(now_iso)
render_full "$STARTED"

if (( ! DRY_RUN )); then
  COUNT=$(count_existing)
  echo ""
  echo "✅ Done. $COUNT frames in $OUT_DIR"
  echo ""
  echo "Next step:"
  echo "  .venv/bin/python ../../scripts/qa_frames.py --production ."
  echo "  bash ../../scripts/03_encode_plate.sh"
fi
