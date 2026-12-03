#!/usr/bin/env bash
# 02_render_plate.sh — render plate frames with Chrome headless + Three.js
#
# Usage (from the production folder):
#   bash ../../scripts/02_render_plate.sh                  # full render
#   bash ../../scripts/02_render_plate.sh --resume         # continue an interrupted render
#   bash ../../scripts/02_render_plate.sh --range 6-6      # render one range only
#   bash ../../scripts/02_render_plate.sh --dry-run        # print the plan, do not render
#
# Options:
#   --resume      Skip frames that already exist, ONLY when the manifest matches:
#                 scene hash + frame count + fps + supersample equal, and the
#                 plate is not marked partial. No manifest = full render.
#   --range A-B   Render only frames A–B. Frames already in that range are
#                 archived to 03-plate.old/<utc>/ first (not deleted). Run
#                 check_loop.py afterwards. The plate stays encodable when the
#                 existing manifest matches this scene (a repair of the same
#                 scene); it is marked partial only when it would mix scenes,
#                 in which case a full render is required.
#   --dry-run     Print the plan: frames, size, disk, renderer, archive plan,
#                 manifest keys. It does not launch Chrome or write frames.
#   --force       Allow a non-interactive full render when the manifest does
#                 not match, and allow --clean-old. Without this, a mismatch on
#                 a TTY asks for confirmation; on a non-TTY the script stops.
#   --clean-old   Delete the previous frames instead of archiving. Only valid
#                 together with --force.
#   -h, --help    Help.
#
# The actual rendering is delegated to `scripts/three/render.mjs` (one Chrome
# page, one screenshot per frame). This script owns the operational concerns:
# GPU preflight, the static server, the archive decision, and a readable log.
#
# Manifest: 03-plate/manifest.json (written by render.mjs, atomically):
#   scene_sha256, frames, video_frames, guard_frame, fps, samples (supersample),
#   antialias, first, last, renderer: "three", three, chrome, gpu, mode,
#   partial, ranges, started_at, finished_at, width, height.
#   partial=true means frames from two different scenes are mixed, so a later
#   --resume must not skip them and the encoder must not run. A --range repair
#   of the same scene is not partial (see render.mjs).
#
# The scene hash is computed by `render.mjs` (`--dry-run` for the comparison,
# a real render for the manifest), so there is exactly one implementation and
# it cannot drift from `--resume`. The shell reads the hash back from that
# dry-run and compares it with the manifest's `scene_sha256`; it never walks
# the scene files itself.
#
# Output: 03-plate/f_0001.png, f_0002.png, …

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

REPO="$SCRIPT_DIR/.."
PY="$SCRIPT_DIR/../.venv/bin/python"
[[ -x "$PY" ]] || PY="${PYTHON:-python3}"

RESUME=0
FORCE=0
CLEAN_OLD=0
DRY_RUN=0
RANGES=()

usage() {
  sed -n '2,43p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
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
  echo "Run the script again for another range; each run marks the plate partial." >&2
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
SCENE_DIR="$ROOT/02-three"
OUT_DIR="$ROOT/03-plate"
MANIFEST="$OUT_DIR/manifest.json"
ARCHIVE_ROOT="$ROOT/03-plate.old"
LOG_DIR="$ROOT/06-output/logs"
SERVER_LOG="$LOG_DIR/server.log"

for key in FPS FRAMES RENDER_FRAMES PLATE_WIDTH PLATE_HEIGHT SUPERSAMPLE ANTIALIAS; do
  eval "$key=\$("$PY" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key "$key")"
done

for f in "$SCENE_DIR/index.html" "$SCENE_DIR/scene.js" "$SCENE_DIR/timeline.json" \
         "$SCENE_DIR/parts.json"; do
  if [[ ! -f "$f" ]]; then
    echo "ERROR: $f is missing." >&2
    echo "       Run stage 3 first: blender -b --python 02-blender/author.py" >&2
    echo "       then: .venv/bin/python scripts/three_timeline.py --production \"$ROOT\"" >&2
    exit 1
  fi
done
if [[ ! -f "$SCENE_DIR/assets/scene.glb" ]]; then
  echo "ERROR: $SCENE_DIR/assets/scene.glb is missing (Blender export)." >&2
  exit 1
fi

mkdir -p "$OUT_DIR" "$LOG_DIR"

now_iso() { date -u +%Y-%m-%dT%H:%M:%SZ; }

human_bytes() {
  local n=$1
  if (( n >= 1000000000 )); then
    awk -v n="$n" 'BEGIN { printf "%.2f GB", n/1e9 }'
  elif (( n >= 1000000 )); then
    awk -v n="$n" 'BEGIN { printf "%.1f MB", n/1e6 }'
  else
    awk -v n="$n" 'BEGIN { printf "%.0f kB", n/1e3 }'
  fi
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

manifest_matches() {
  [[ -f "$MANIFEST" ]] || return 1
  [[ "$(manifest_get renderer || true)" == "three" ]] || return 1
  [[ "$(manifest_get frames || true)" == "$RENDER_FRAMES" ]] || return 1
  [[ "$(manifest_get fps || true)" == "$FPS" ]] || return 1
  [[ "$(manifest_get samples || true)" == "$SUPERSAMPLE" ]] || return 1
  [[ "$(manifest_get partial || true)" != "true" ]] || return 1
  # The hash must be identical to what render.mjs writes, otherwise the shell
  # would hand --resume a plate it is about to reject.
  [[ -n "$SCENE_SHA" ]] || return 1
  [[ "$(manifest_get scene_sha256 || true)" == "$SCENE_SHA" ]] || return 1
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
# a=0,b=999999999 means every frame. Frames are MOVED, never copied, so a
# 2.7 GB plate does not need a second 2.7 GB while archiving.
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
  else
    rmdir "$dest" 2>/dev/null || true
  fi
  ARCHIVE_DEST="$dest"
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

# ---------------------------------------------------------------
# Preflight: a software renderer must fail here, not after an hour
# ---------------------------------------------------------------
preflight() {
  if ! command -v node >/dev/null 2>&1; then
    echo "ERROR: node is not on PATH (the plate renderer runs scripts/three/render.mjs)." >&2
    exit 1
  fi
  if (( DRY_RUN )); then
    echo "  [dry-run] preflight skipped (probe.mjs launches Chrome)"
    return 0
  fi

  echo "→ Preflight: Chrome + WebGL2 GPU"
  local probe_args=()
  [[ -n "${CHROME:-}" ]] && probe_args+=(--chrome "$CHROME")
  if ! node "$SCRIPT_DIR/three/probe.mjs" "${probe_args[@]}"; then
    echo "" >&2
    echo "❌ Preflight failed: Chrome fell back to a SOFTWARE renderer." >&2
    echo "   SwiftShader/llvmpipe renders 10–50× slower than the GPU (a" >&2
    echo "   60–90 minute film becomes many hours), so this render is refused." >&2
    echo "   Fix the GPU/driver or the Chrome flags (--use-angle=gl-egl), then" >&2
    echo "   run: node scripts/three/probe.mjs" >&2
    exit 1
  fi
}

# ---------------------------------------------------------------
# Server: reuse only OUR loader, never a stale POC on the same port
# ---------------------------------------------------------------
SERVER_PID=""
PORT=""
STARTED_SERVER=0

stop_server() {
  if (( STARTED_SERVER )) && [[ -n "$SERVER_PID" ]] \
     && kill -0 "$SERVER_PID" 2>/dev/null; then
    kill "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
    echo "→ Server stopped (pid $SERVER_PID)"
  fi
}
trap 'stop_server' EXIT

server_ok() {
  local port=$1
  node "$SCRIPT_DIR/three/server.mjs" --check --port "$port" >/dev/null 2>&1 || return 1
  # A server can answer on the port and still be a different project (a stale
  # POC). The shared loader has a stable sentence in its header; require it.
  curl -sf "http://127.0.0.1:$port/scripts/three/index.html" 2>/dev/null \
    | grep -qi "thin plate loader"
}

port_answers() {
  local port=$1
  if command -v timeout >/dev/null 2>&1 && command -v bash >/dev/null 2>&1; then
    timeout 1 bash -c "exec 3<>/dev/tcp/127.0.0.1/$port" 2>/dev/null
    return $?
  fi
  # No timeout available: fall back to the server check (may miss a foreign
  # HTTP service, but never hangs).
  node "$SCRIPT_DIR/three/server.mjs" --check --port "$port" >/dev/null 2>&1
}

find_port() {
  local candidate base=${PORT:-8787}
  (( base < 1 || base > 65535 )) && base=8787
  for candidate in $(seq "$base" $((base + 10))); do
    if (( candidate > 65535 )); then
      break
    fi
    if server_ok "$candidate"; then
      PORT=$candidate
      echo "→ Reusing the server already on port $PORT (this repo's loader)"
      return 0
    fi
    # Anything that accepts a connection but is not our loader is somebody
    # else's server (a stale POC, an API proxy). Never share its port.
    if port_answers "$candidate"; then
      echo "⚠️  Port $candidate is answered by a server that is not this repo's loader; trying $((candidate + 1))" >&2
      continue
    fi
    PORT=$candidate
    return 0
  done
  echo "ERROR: no free port in ${base}–$((base + 10)); set PORT to a free port." >&2
  exit 1
}


start_server() {
  if (( DRY_RUN )); then
    echo "  [dry-run] server would listen on port ${PORT:-8787} (not started)"
    PORT="${PORT:-8787}"
    return 0
  fi
  find_port
  echo "→ Server: http://127.0.0.1:$PORT (log: ${SERVER_LOG#"$ROOT"/})"
  node "$SCRIPT_DIR/three/server.mjs" --port "$PORT" >>"$SERVER_LOG" 2>&1 &
  SERVER_PID=$!
  STARTED_SERVER=1

  local wait_s=0
  while (( wait_s < 50 )); do
    if server_ok "$PORT"; then
      return 0
    fi
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then
      echo "ERROR: server.mjs exited at startup; see $SERVER_LOG" >&2
      tail -n 20 "$SERVER_LOG" >&2 || true
      exit 1
    fi
    sleep 0.1
    wait_s=$((wait_s + 1))
  done
  echo "ERROR: server on port $PORT did not answer within 5 s; see $SERVER_LOG" >&2
  exit 1
}

# ---------------------------------------------------------------
# Render plan
# ---------------------------------------------------------------
# One invocation definition for every mode: the numbers always come from
# jobcfg, and extras (--resume / --range) are appended per mode.
render_three() {
  node "$SCRIPT_DIR/three/render.mjs" \
    --scene "$SCENE_DIR" --out "$OUT_DIR" \
    --first 1 --last "$RENDER_FRAMES" --fps "$FPS" \
    --width "$PLATE_WIDTH" --height "$PLATE_HEIGHT" \
    --supersample "$SUPERSAMPLE" --antialias "$ANTIALIAS" \
    --port "$PORT" "$@"
}

EXISTING=$(count_existing)
PLANNED_FRAMES=$RENDER_FRAMES
if [[ -n "$RANGE_A" ]]; then
  PLANNED_FRAMES=$((RANGE_B - RANGE_A + 1))
fi
EST_BYTES=$((PLANNED_FRAMES * PLATE_WIDTH * PLATE_HEIGHT * 3))

# Scene hash: `render.mjs --dry-run` computes it with the exact same function
# it uses for the manifest and for --resume, so the shell never re-implements
# the walk. It launches no Chrome and writes nothing. If it fails, leave the
# hash empty so manifest_matches() reports a mismatch instead of guessing.
SCENE_SHA=""
if (( ! DRY_RUN )); then
  SCENE_SHA=$(node "$SCRIPT_DIR/three/render.mjs" \
    --scene "$SCENE_DIR" --out "$OUT_DIR" \
    --first 1 --last "$RENDER_FRAMES" --fps "$FPS" \
    --width "$PLATE_WIDTH" --height "$PLATE_HEIGHT" \
    --supersample "$SUPERSAMPLE" --antialias "$ANTIALIAS" \
    --port "${PORT:-8787}" --dry-run 2>/dev/null \
    | sed -n 's/^ *scene sha *//p' | tail -n 1) || SCENE_SHA=""
fi

echo "→ Plate: ${PLANNED_FRAMES} frames, ${PLATE_WIDTH}×${PLATE_HEIGHT} @ ${FPS}fps"
echo "   renderer: Chrome headless + Three.js WebGL2 (supersample ${SUPERSAMPLE}, antialias ${ANTIALIAS})"
echo "   guard: f_$(printf '%04d' "$RENDER_FRAMES") (not encoded); frames in 03-plate: $EXISTING"
[[ -n "$SCENE_SHA" ]] && echo "   scene sha256: ${SCENE_SHA:0:12}…"

MODE="full"
if [[ -n "$RANGE_A" ]]; then
  MODE="range"
elif (( RESUME )); then
  MODE="resume"
fi

HASHMATCH=0
if manifest_matches; then
  HASHMATCH=1
fi

archive_plan() {
  if (( CLEAN_OLD )); then
    echo "   previous frames: deleted (--clean-old --force)"
  else
    echo "   previous frames: archived to 03-plate.old/<utc>/ (not deleted)"
  fi
}

# ---------------------------------------------------------------
# Dry run: print everything, touch nothing
# ---------------------------------------------------------------
if (( DRY_RUN )); then
  echo "→ Mode: dry-run"
  echo "   frames      ${PLANNED_FRAMES}"
  if [[ -n "$RANGE_A" ]]; then
    echo "   range       $RANGE_A–$RANGE_B"
  else
    echo "   range       1–$RENDER_FRAMES (${FRAMES} video + 1 guard)"
  fi
  echo "   size        ${PLATE_WIDTH}×${PLATE_HEIGHT} px"
  echo "   disk        ~$(human_bytes "$EST_BYTES") raw (${EST_BYTES} bytes: frames × W × H × 3)"
  echo "   renderer    three (Chrome/WebGL2), ss=${SUPERSAMPLE}, aa=${ANTIALIAS}"
  if (( EXISTING > 0 )); then
    archive_plan
  else
    echo "   archive     nothing (03-plate is empty)"
  fi
  echo "   manifest    keys: scene_sha256, frames, video_frames, guard_frame,"
  echo "               fps, samples, antialias, first, last, renderer, three,"
  echo "               chrome, gpu, mode, partial, ranges, started_at,"
  echo "               finished_at, width, height"
  echo ""
  echo "   [dry-run] nothing rendered, no frames written, Chrome not launched."
  exit 0
fi

# ---------------------------------------------------------------
# Preflight + server (both modes need them)
# ---------------------------------------------------------------
preflight

if [[ -n "$RANGE_A" ]]; then
  if (( RANGE_A < 1 || RANGE_B > RENDER_FRAMES )); then
    echo "⚠️  Range $RANGE_A–$RANGE_B is outside the scene frames (1–$RENDER_FRAMES)." >&2
  fi
fi

# A resume with nothing left to do must not launch Chrome or a server.
if (( RESUME )) && (( HASHMATCH )) && (( EXISTING >= RENDER_FRAMES )); then
  MISSING=0
  for ((n = 1; n <= RENDER_FRAMES; n++)); do
    [[ -f "$(frame_path "$n")" ]] || MISSING=$((MISSING + 1))
  done
  if (( MISSING == 0 )); then
    echo "✅ Resume: all $RENDER_FRAMES frames exist and the manifest matches. Nothing rendered."
    exit 0
  fi
fi

start_server

# ---------------------------------------------------------------
# Mode: range
# ---------------------------------------------------------------
if [[ -n "$RANGE_A" ]]; then
  echo "→ Mode: range $RANGE_A–$RANGE_B"
  if (( CLEAN_OLD )) && (( ! FORCE )); then
    echo "ERROR: --clean-old needs --force (so nothing is deleted by accident)." >&2
    exit 1
  fi
  if (( CLEAN_OLD )); then
    delete_range "$RANGE_A" "$RANGE_B"
  else
    archive_range "$RANGE_A" "$RANGE_B"
  fi

  START=$SECONDS
  render_three --range "$RANGE_A-$RANGE_B"
  WALL=$((SECONDS - START))

  COUNT=$(count_existing)
  PARTIAL=$(manifest_get partial || true)
  echo ""
  echo "✅ Range done. $COUNT frames in 03-plate ($WALL s)."
  if [[ "$PARTIAL" == "true" ]]; then
    echo "⚠️  manifest partial=true: frames outside $RANGE_A–$RANGE_B come from a different scene."
    echo "    A full render is required before encoding."
  else
    echo "   Same scene: the rest of the plate is still valid."
  fi
  echo ""
  echo "Next step:"
  echo "  .venv/bin/python ../../scripts/check_loop.py --production ."
  if [[ "$PARTIAL" == "true" ]]; then
    echo "  bash ../../scripts/02_render_plate.sh --force   # full render"
  else
    echo "  bash ../../scripts/03_encode_plate.sh          # then re-encode"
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
    if (( EXISTING > 0 )); then
      archive_range 0 999999999
    fi
    START=$SECONDS
    render_three
    WALL=$((SECONDS - START))
    echo ""
    echo "✅ Done. $(count_existing) frames in 03-plate ($WALL s)."
    exit 0
  fi

  if (( ! HASHMATCH )); then
    echo "⚠️  --resume cannot be used: the manifest does not match." >&2
    echo "    manifest : frames=$(manifest_get frames || true) fps=$(manifest_get fps || true) samples=$(manifest_get samples || true) partial=$(manifest_get partial || true) renderer=$(manifest_get renderer || true)" >&2
    echo "    now      : frames=$RENDER_FRAMES fps=$FPS samples=$SUPERSAMPLE renderer=three" >&2
    confirm_or_die "The scene/config changed. Full render and archive the previous frames?"
    if (( EXISTING > 0 )); then
      archive_range 0 999999999
    fi
    START=$SECONDS
    render_three
    WALL=$((SECONDS - START))
    echo ""
    echo "✅ Done. $(count_existing) frames in 03-plate ($WALL s)."
    exit 0
  fi

  echo "→ Mode: resume"
  START=$SECONDS
  render_three --resume
  WALL=$((SECONDS - START))

  COUNT=$(count_existing)
  if (( COUNT < RENDER_FRAMES )) || [[ "$(manifest_get partial || true)" == "true" ]]; then
    echo ""
    echo "❌ Resume incomplete: $COUNT/$RENDER_FRAMES frames, partial=$(manifest_get partial || true)." >&2
    echo "   Run --resume again; do not encode this plate." >&2
    exit 1
  fi
  echo ""
  echo "✅ Done. $COUNT frames in 03-plate ($WALL s)."
  echo ""
  echo "Next step:"
  echo "  .venv/bin/python ../../scripts/qa_frames.py --production ."
  echo "  .venv/bin/python ../../scripts/check_loop.py --production ."
  echo "  bash ../../scripts/03_encode_plate.sh"
  exit 0
fi

# ---------------------------------------------------------------
# Mode: full render
# ---------------------------------------------------------------
echo "→ Mode: full render"
if (( EXISTING > 0 )); then
  if (( CLEAN_OLD )) && (( ! FORCE )); then
    echo "ERROR: --clean-old needs --force (so nothing is deleted by accident)." >&2
    exit 1
  fi
  if (( ! HASHMATCH )); then
    if [[ -f "$MANIFEST" ]]; then
      echo "⚠️  02-three changed since the last render, or the manifest is from the old Blender renderer." >&2
    else
      echo "⚠️  No manifest; the state of the previous frames is unknown." >&2
    fi
    if (( ! FORCE )); then
      echo "    $EXISTING previous frames will be $( (( CLEAN_OLD )) && echo 'deleted' || echo 'archived to 03-plate.old/ (not deleted)' )." >&2
    fi
    confirm_or_die "Full re-render? $EXISTING previous frames will be replaced."
  else
    echo "→ Scene/config matches the manifest; previous frames are still archived before rendering."
  fi

  if (( CLEAN_OLD )); then
    delete_range 0 999999999
  else
    archive_range 0 999999999
  fi
fi

START=$SECONDS
render_three
WALL=$((SECONDS - START))

COUNT=$(count_existing)
PARTIAL=$(manifest_get partial || true)
LAST=$(manifest_get last || true)
if (( COUNT < RENDER_FRAMES )) || [[ "$PARTIAL" == "true" ]]; then
  echo ""
  echo "❌ Full render did not finish cleanly: $COUNT/$RENDER_FRAMES frames, partial=$PARTIAL." >&2
  echo "   Run --resume before encoding." >&2
  exit 1
fi

echo ""
echo "✅ Done. $COUNT frames in 03-plate"
echo "   wall time: ${WALL} s"
echo "   frames:    1–$LAST (${FPS}fps, ${PLATE_WIDTH}×${PLATE_HEIGHT}, ss=${SUPERSAMPLE}, aa=${ANTIALIAS})"
echo ""
echo "Next step:"
echo "  .venv/bin/python ../../scripts/qa_frames.py --production ."
echo "  .venv/bin/python ../../scripts/check_loop.py --production ."
echo "  bash ../../scripts/03_encode_plate.sh"
