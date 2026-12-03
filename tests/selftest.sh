#!/usr/bin/env bash
# tests/selftest.sh — end-to-end pipeline test in a temp folder (P1-8).
#
# Builds a 2-second production from `template/`, fills in a small fixture, then
# runs stages 3–8: Blender scene 270×480, plate render, encode, overlay,
# HyperFrames (when fast enough), and finalization. All output goes to the temp
# folder; `production/` is not touched.
#
# Usage:
#   bash tests/selftest.sh
#   bash tests/selftest.sh --verbose
#   SELFTEST_KEEP=1 bash tests/selftest.sh     # keep the temp folder
#
# Required: ffmpeg, ffprobe, blender. If any is missing the script stops with a
# clear message (exit 3), never a silent PASS.
# HyperFrames is optional: if `npx hyperframes` fails/times out, that step is
# marked SKIP and finalization uses the plate as the silent video.
#
# Exit: 0 all required steps pass, 1 a failure occurred, 3 prerequisites missing.

set -euo pipefail

# ---------------------------------------------------------------
# Repo location (no `dirname`, so prerequisites can be checked first)
# ---------------------------------------------------------------
SELF="${BASH_SOURCE[0]}"
SELF_DIR="${SELF%/*}"
[[ "$SELF_DIR" == "$SELF" ]] && SELF_DIR="."
REPO_ROOT="$(cd "$SELF_DIR/.." && pwd)"

VERBOSE=0
for arg in "$@"; do
  case "$arg" in
    -v|--verbose) VERBOSE=1 ;;
    -h|--help)
      sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "ERROR: unknown argument: $arg" >&2
      echo "Usage: bash tests/selftest.sh [--verbose]" >&2
      exit 2
      ;;
  esac
done

# ---------------------------------------------------------------
# Prerequisites
# ---------------------------------------------------------------
MISSING=()
for cmd in ffmpeg ffprobe blender node; do
  command -v "$cmd" >/dev/null 2>&1 || MISSING+=("$cmd")
done
if ! command -v google-chrome >/dev/null 2>&1 \
   && ! command -v chromium >/dev/null 2>&1; then
  MISSING+=("google-chrome")
fi

PY="$REPO_ROOT/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    PY="$(command -v python3)"
  else
    MISSING+=("python3")
  fi
fi

for cmd in mktemp cp mv mkdir find ln rm cat awk tail grep wc timeout sed; do
  command -v "$cmd" >/dev/null 2>&1 || MISSING+=("$cmd")
done

if (( ${#MISSING[@]} )); then
  echo "ERROR: selftest prerequisites are incomplete: ${MISSING[*]}" >&2
  echo "  ffmpeg/ffprobe/blender/node/google-chrome are required (not SKIP)." >&2
  echo "  HyperFrames is optional only; use npx from PATH when available." >&2
  exit 3
fi

# ---------------------------------------------------------------
# Temp + trap
# ---------------------------------------------------------------
# The temp production must live INSIDE the repo: the WebGL server serves the
# repo root only (absolute importmap paths + containment check in
# scripts/three/server.mjs), so a scene outside the tree cannot be rendered.
# The placeholder is gitignored as `.selftest.*`.
TMP_DIR="$(mktemp -d "$REPO_ROOT/.selftest.XXXXXX")"
LOG_DIR="$TMP_DIR/logs"
PROD="$TMP_DIR/production/selftest-2dtk"
FIXTURES="$REPO_ROOT/tests/fixtures/selftest"
KEEP="${SELFTEST_KEEP:-0}"

cleanup() {
  local rc=$?
  trap - EXIT
  if [[ "$KEEP" == "1" ]]; then
    echo ""
    echo "TMP kept (SELFTEST_KEEP=1): $TMP_DIR"
  else
    rm -rf -- "$TMP_DIR"
  fi
  exit "$rc"
}
trap cleanup EXIT

if [[ -t 1 ]]; then
  C_PASS=$'\033[32m'; C_FAIL=$'\033[31m'; C_SKIP=$'\033[33m'; C_OFF=$'\033[0m'
else
  C_PASS=""; C_FAIL=""; C_SKIP=""; C_OFF=""
fi

RESULTS=()
FAILED=0
START_ALL=$SECONDS

pass_step() {
  local name=$1 start=$2
  RESULTS+=("PASS|$name|$((SECONDS - start))")
  printf '  %sPASS%s %s (%ss)\n' "$C_PASS" "$C_OFF" "$name" "$((SECONDS - start))"
}

fail_step() {
  local name=$1 start=$2
  RESULTS+=("FAIL|$name|$((SECONDS - start))")
  FAILED=1
  printf '  %sFAIL%s %s (%ss)\n' "$C_FAIL" "$C_OFF" "$name" "$((SECONDS - start))"
}

skip_step() {
  local name=$1 reason=$2 start=$3
  RESULTS+=("SKIP|$name|$((SECONDS - start))")
  printf '  %sSKIP%s %s — %s (%ss)\n' "$C_SKIP" "$C_OFF" "$name" "$reason" "$((SECONDS - start))"
}

print_summary() {
  echo ""
  echo "=== Selftest summary ==="
  local item status name seconds
  for item in "${RESULTS[@]}"; do
    IFS='|' read -r status name seconds <<<"$item"
    printf '  %-4s %-38s %3ss\n' "$status" "$name" "$seconds"
  done
  local total=$((SECONDS - START_ALL))
  echo "  ----"
  printf '  Total time: %ss (target <300s)\n' "$total"
  if (( total > 300 )); then
    echo "  ${C_SKIP}WARN${C_OFF} over the 5-minute target."
  fi
  if [[ -n "${TMP_DIR:-}" && -d "$TMP_DIR/logs" && "$KEEP" != "1" ]]; then
    echo "  Temporary logs removed; run with --verbose or SELFTEST_KEEP=1 to see them."
  fi
}

# Run a command; output to a log. On failure, print the tail of the log.
run_logged() {
  local name=$1
  shift
  local log="$LOG_DIR/$name.log"
  mkdir -p "$LOG_DIR"
  if (( VERBOSE )); then
    set +e
    "$@" 2>&1 | tee "$log"
    local rc=$?
    set -e
  else
    set +e
    "$@" >"$log" 2>&1
    local rc=$?
    set -e
  fi
  if (( rc != 0 )); then
    echo "--- log tail: $log ---" >&2
    tail -n 30 "$log" >&2 || true
  fi
  return "$rc"
}

# ---------------------------------------------------------------
# 1. Prepare a temporary production from template + fixture
# ---------------------------------------------------------------
echo "→ Temp: $TMP_DIR"
echo "→ Repo: $REPO_ROOT"
echo ""

S=$SECONDS
mkdir -p "$TMP_DIR/production"
cp -a "$REPO_ROOT/template" "$PROD"

# Rename *.example → real name (narration, facts, scene, overlay, job.env, ...)
# music.json.example intentionally stays an example: renaming it would give the
# production music with assets that do not exist (see run.py --new, P2-3).
while IFS= read -r -d '' f; do
  case "$f" in
    */music.json.example) continue ;;
  esac
  mv -- "$f" "${f%.example}"
done < <(find "$PROD" -type f -name '*.example' -print0)

# author.py/scene.js find the repo by walking up until they find
# scripts/jobcfg.py. The temp folder is outside the repo, so provide a scripts/
# symlink.
if [[ "$TMP_DIR" != "$REPO_ROOT"/* ]]; then
  ln -s "$REPO_ROOT/scripts" "$TMP_DIR/scripts"
fi

cp -a "$FIXTURES/01-research/." "$PROD/01-research/"
cp -a "$FIXTURES/04-audio/." "$PROD/04-audio/"
cp -f "$FIXTURES/job.env" "$PROD/job.env"

export MGP_PRODUCTION="$PROD"
export PLATE_WIDTH=270
export PLATE_HEIGHT=480

# Audio fixture 2.0 s (no TTS/ASR/network). Sine 440 Hz; finalization loudnorm
# raises it to target, so no precise loudness is needed here.
if ! run_logged audio ffmpeg -y -v error \
  -f lavfi -i "sine=frequency=440:sample_rate=48000:duration=2.0" \
  -ac 1 -c:a pcm_s16le "$PROD/04-audio/narration-clean.wav"; then
  fail_step "prepare production + audio fixture" "$S"
  print_summary
  exit 1
fi

if [[ ! -s "$PROD/04-audio/narration-clean.wav" ]]; then
  fail_step "prepare production + audio fixture" "$S"
  echo "ERROR: narration-clean.wav fixture was not created." >&2
  print_summary
  exit 1
fi
pass_step "prepare production + audio fixture" "$S"

# ---------------------------------------------------------------
# 2. jobcfg: DUR/FRAMES from words.json + job.env
# ---------------------------------------------------------------
S=$SECONDS
if ! run_logged jobcfg "$PY" "$REPO_ROOT/scripts/jobcfg.py" --production "$PROD"; then
  fail_step "jobcfg (DUR/FRAMES)" "$S"
  print_summary
  exit 1
fi

DUR=$("$PY" - "$LOG_DIR/jobcfg.log" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["DUR"])
PY
)
FRAMES=$("$PY" - "$LOG_DIR/jobcfg.log" <<'PY'
import json, sys
print(json.load(open(sys.argv[1]))["FRAMES"])
PY
)

if awk -v d="$DUR" 'BEGIN { exit !(d >= 2.15 && d <= 2.25) }' \
   && [[ "$FRAMES" == "66" ]]; then
  pass_step "jobcfg: DUR ${DUR}s, FRAMES ${FRAMES}" "$S"
else
  fail_step "jobcfg: DUR ${DUR}s, FRAMES ${FRAMES} (expected 2.2s / 66)" "$S"
  print_summary
  exit 1
fi

# ---------------------------------------------------------------
# 3. Author 3D: Blender builds one GLB + parts.json (no render)
# ---------------------------------------------------------------
S=$SECONDS
if ! run_logged author timeout 180 blender -b --python "$PROD/02-blender/author.py"; then
  fail_step "author 3D (Blender GLB export)" "$S"
  print_summary
  exit 1
fi

if [[ ! -s "$PROD/02-three/assets/scene.glb" || ! -s "$PROD/02-three/parts.json" ]]; then
  fail_step "author 3D: scene.glb/parts.json" "$S"
  print_summary
  exit 1
fi

if ! run_logged check_parts timeout 60 "$PY" "$REPO_ROOT/scripts/check_parts.py" \
  --production "$PROD"; then
  fail_step "check_parts (parts.json vs GLB)" "$S"
  print_summary
  exit 1
fi

# beats.json for the fixture's 2 SIDs, then words.json + beats.json -> timeline
cat > "$PROD/02-three/beats.json" <<'JSON'
{ "schema": 1, "beats": [ { "shot": "s1", "sids": ["S01", "S02"] } ] }
JSON
if ! run_logged timeline timeout 60 "$PY" "$REPO_ROOT/scripts/three_timeline.py" \
  --production "$PROD"; then
  fail_step "three_timeline (words.json + beats.json)" "$S"
  print_summary
  exit 1
fi
if [[ ! -s "$PROD/02-three/timeline.json" ]]; then
  fail_step "three_timeline: timeline.json missing" "$S"
  print_summary
  exit 1
fi
pass_step "author 3D + parts + timeline (270×480 plate contract)" "$S"

# ---------------------------------------------------------------
# 4. Render plate (~67 frames: 66 video + 1 guard) + encode
# ---------------------------------------------------------------
S=$SECONDS
if ! run_logged render timeout 240 bash "$REPO_ROOT/scripts/02_render_plate.sh"; then
  fail_step "render plate" "$S"
  print_summary
  exit 1
fi

PLATE_COUNT=$(find "$PROD/03-plate" -maxdepth 1 -name 'f_*.png' | wc -l)
if [[ "$PLATE_COUNT" != "67" ]]; then
  fail_step "render plate: ${PLATE_COUNT} frames (expected 67 = 66 video + guard)" "$S"
  print_summary
  exit 1
fi
if [[ ! -s "$PROD/03-plate/f_0067.png" ]]; then
  fail_step "render plate: guard f_0067.png missing" "$S"
  print_summary
  exit 1
fi

PLATE_FRAME_DIM=$(ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height -of csv=p=0 "$PROD/03-plate/f_0001.png")
if [[ "$PLATE_FRAME_DIM" != "270,480" ]]; then
  fail_step "plate frame ${PLATE_FRAME_DIM} (expected 270,480)" "$S"
  print_summary
  exit 1
fi
pass_step "render plate: 67 frames (66 video + guard) 270×480" "$S"

S=$SECONDS
if ! run_logged qa_frames timeout 120 "$PY" "$REPO_ROOT/scripts/qa_frames.py" \
  --production "$PROD"; then
  fail_step "qa_frames" "$S"
  print_summary
  exit 1
fi

S=$SECONDS
if ! run_logged check_loop timeout 120 "$PY" "$REPO_ROOT/scripts/check_loop.py" \
  --production "$PROD"; then
  fail_step "check_loop: frame 1 vs guard f_0067" "$S"
  print_summary
  exit 1
fi
pass_step "check_loop: frame 1 vs guard f_0067" "$S"

S=$SECONDS
if ! run_logged encode timeout 120 bash "$REPO_ROOT/scripts/03_encode_plate.sh"; then
  fail_step "encode plate" "$S"
  print_summary
  exit 1
fi

PLATE="$PROD/05-overlay/assets/plate.mp4"
PLATE_W=$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=p=0 "$PLATE")
PLATE_H=$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$PLATE")
PLATE_FPS=$(ffprobe -v error -select_streams v:0 -show_entries stream=avg_frame_rate -of csv=p=0 "$PLATE")
PLATE_DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$PLATE")
PLATE_N=$(ffprobe -v error -select_streams v:0 -count_frames \
  -show_entries stream=nb_read_frames -of csv=p=0 "$PLATE")
if [[ "$PLATE_W" == "270" && "$PLATE_H" == "480" && "$PLATE_FPS" == "30/1" \
      && "$PLATE_N" == "$FRAMES" ]] \
   && awk -v d="$PLATE_DUR" 'BEGIN { exit !(d >= 2.1 && d <= 2.3) }'; then
  pass_step "encode plate: ${PLATE_W}×${PLATE_H} ${PLATE_FPS} ${PLATE_N} frames ${PLATE_DUR}s" "$S"
else
  fail_step "encode plate: ${PLATE_W}×${PLATE_H} ${PLATE_FPS} ${PLATE_N:-?} frames (expected ${FRAMES}) ${PLATE_DUR}s" "$S"
  print_summary
  exit 1
fi

# ---------------------------------------------------------------
# 5. Build overlay
# ---------------------------------------------------------------
S=$SECONDS
if ! run_logged overlay "$PY" "$REPO_ROOT/scripts/05_build_overlay.py" \
  --production "$PROD"; then
  fail_step "build overlay" "$S"
  print_summary
  exit 1
fi

INDEX="$PROD/05-overlay/index.html"
if [[ ! -s "$INDEX" ]] || ! grep -q 'data-composition-id="main"' "$INDEX"; then
  fail_step "build overlay: index.html is not valid" "$S"
  print_summary
  exit 1
fi
pass_step "build overlay: index.html" "$S"

# ---------------------------------------------------------------
# 6. Render HyperFrames (optional, time-boxed)
# ---------------------------------------------------------------
S=$SECONDS
SILENT="$PROD/06-output/film-silent.mp4"
mkdir -p "$PROD/06-output"
HYPER_OK=0
if command -v npx >/dev/null 2>&1; then
  if (cd "$PROD/05-overlay" && timeout 120 npx --no-install hyperframes render \
        --quiet -o ../06-output/film-silent.mp4) >"$LOG_DIR/hyperframes.log" 2>&1; then
    if [[ -s "$SILENT" ]]; then
      HYPER_OK=1
    fi
  fi
fi

if (( HYPER_OK )); then
  # The overlay contract stays 1080×1920 (not the 270×480 plate). To test the
  # pipeline at a small resolution, scale the HyperFrames result down to the
  # plate resolution. This is a test-artifact adjustment, not the production
  # flow.
  HF_W=$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=p=0 "$SILENT")
  HF_H=$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$SILENT")
  if [[ "$HF_W" != "270" || "$HF_H" != "480" ]]; then
    if run_logged scale ffmpeg -y -v error -i "$SILENT" \
      -vf "scale=270:480" -r 30 -c:v libx264 -preset fast -crf 18 \
      -pix_fmt yuv420p -an "$TMP_DIR/film-scaled.mp4"; then
      mv -f "$TMP_DIR/film-scaled.mp4" "$SILENT"
    else
      rm -f "$SILENT"
      HYPER_OK=0
    fi
  fi
fi

if (( HYPER_OK )); then
  pass_step "HyperFrames render" "$S"
else
  skip_step "HyperFrames render" "npx failed/missing/timeout" "$S"
  cp -f "$PLATE" "$SILENT"
  echo "  → Finalization uses the plate as the silent video (overlay not rendered)."
fi

# ---------------------------------------------------------------
# 7. Finalization (mux audio, cover, caption, loudness)
# ---------------------------------------------------------------
S=$SECONDS
if ! run_logged finalize timeout 120 bash "$REPO_ROOT/scripts/06_finalize.sh"; then
  fail_step "finalization" "$S"
  print_summary
  exit 1
fi

FINAL="$PROD/06-output/film-final.mp4"
COVER="$PROD/06-output/cover.jpg"
CAPTION="$PROD/06-output/caption.txt"
if [[ ! -s "$FINAL" || ! -s "$COVER" || ! -s "$CAPTION" ]]; then
  fail_step "finalization: film-final/cover/caption" "$S"
  print_summary
  exit 1
fi
pass_step "finalization: film-final + cover + caption" "$S"

# ---------------------------------------------------------------
# 8. Assert size, fps, duration, audio
# ---------------------------------------------------------------
S=$SECONDS
FINAL_W=$(ffprobe -v error -select_streams v:0 -show_entries stream=width -of csv=p=0 "$FINAL")
FINAL_H=$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$FINAL")
FINAL_FPS=$(ffprobe -v error -select_streams v:0 -show_entries stream=avg_frame_rate -of csv=p=0 "$FINAL")
FINAL_DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$FINAL")
FINAL_AUDIO=$(ffprobe -v error -select_streams a:0 -show_entries stream=codec_name -of csv=p=0 "$FINAL" || true)

FINAL_OK=1
[[ "$FINAL_W" == "270" && "$FINAL_H" == "480" ]] || FINAL_OK=0
[[ "$FINAL_FPS" == "30/1" ]] || FINAL_OK=0
[[ "$FINAL_AUDIO" == "aac" ]] || FINAL_OK=0
awk -v d="$FINAL_DUR" 'BEGIN { exit !(d >= 1.8 && d <= 3.0) }' || FINAL_OK=0

if (( FINAL_OK )); then
  pass_step "ffprobe: 270×480, 30fps, ${FINAL_DUR}s, audio ${FINAL_AUDIO}" "$S"
else
  fail_step "ffprobe: ${FINAL_W}×${FINAL_H}, fps ${FINAL_FPS}, ${FINAL_DUR}s, audio ${FINAL_AUDIO:-none}" "$S"
fi

# ---------------------------------------------------------------
# 9. Loudness (I -16 ±1 LUFS, true peak ≤ -1.5 dBTP)
# ---------------------------------------------------------------
S=$SECONDS
LOUD=$(ffmpeg -hide_banner -nostats -i "$FINAL" -map 0:a:0 \
  -af ebur128=peak=true -f null - 2>&1 | awk '
    /Integrated loudness:/ { sec = "i" }
    /Loudness range:/      { sec = "lra" }
    /True peak:/           { sec = "tp" }
    sec == "i"   && /^[[:space:]]*I:/    { i = $2 }
    sec == "lra" && /^[[:space:]]*LRA:/  { lra = $2 }
    sec == "tp"  && /^[[:space:]]*Peak:/ { tp = $2 }
    END { print i, lra, tp }
  ')

read -r LOUD_I LOUD_LRA LOUD_TP <<<"$LOUD"
LOUD_OK=1
awk -v i="$LOUD_I" 'BEGIN { d = i + 16; if (d < 0) d = -d; exit !(d <= 1.0) }' || LOUD_OK=0
awk -v tp="$LOUD_TP" 'BEGIN { exit !(tp <= -1.5) }' || LOUD_OK=0

if (( LOUD_OK )); then
  pass_step "loudness: I ${LOUD_I} LUFS, TP ${LOUD_TP} dBTP" "$S"
else
  fail_step "loudness: I ${LOUD_I:-?} LUFS (target -16 ±1), TP ${LOUD_TP:-?} dBTP (max -1.5)" "$S"
fi

# ---------------------------------------------------------------
# 10. qa_final: contact sheet artifact + JSON
# ---------------------------------------------------------------
S=$SECONDS
QA_DIR="$PROD/06-output/qa"
QA_RC=0
run_logged qa_final "$PY" "$REPO_ROOT/scripts/qa_final.py" \
  --production "$PROD" --skip heavy >/dev/null 2>&1 || QA_RC=$?

QA_VERDICT="?"
if [[ -s "$QA_DIR/qa-final.json" ]]; then
  QA_VERDICT=$("$PY" - "$QA_DIR/qa-final.json" <<'PY'
import json, sys
print(json.load(open(sys.argv[1])).get("verdict", "?"))
PY
  )
fi

QA_OK=0
if [[ -s "$QA_DIR/contact-sheet.jpg" && -s "$QA_DIR/qa-final.json" ]]; then
  if "$PY" - "$QA_DIR/qa-final.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["checks"]["contact_sheet"]["status"] == "ok", d["checks"]["contact_sheet"]
PY
  then
    QA_OK=1
  fi
fi

if (( QA_OK )); then
  # 270×480 is outside the 1080×1920 contract, so the format check may FAIL.
  # What is tested here: qa_final really produces the contact-sheet + JSON.
  if [[ "$QA_VERDICT" == "FAIL" ]]; then
    echo "  → FAIL verdict from qa_final is expected: the test size is 270×480,"
    echo "    while the contract is 1080×1920. The QA artifacts were checked."
  fi
  pass_step "qa_final: contact-sheet.jpg (verdict ${QA_VERDICT}, rc ${QA_RC})" "$S"
else
  fail_step "qa_final: contact-sheet/JSON not created (rc ${QA_RC})" "$S"
fi

# ---------------------------------------------------------------
# 11. words.json: schema, monotonic, word count
# ---------------------------------------------------------------
S=$SECONDS
if "$PY" - "$PROD" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
data = json.loads((root / "04-audio" / "words.json").read_text(encoding="utf-8"))

assert isinstance(data, dict), "words.json must be an object (new schema)"
for key in ("dur", "offset", "tail", "sentences", "words"):
    assert key in data, f"key {key!r} missing"

words = data["words"]
sentences = data["sentences"]
assert len(sentences) == 2, f"expected 2 sentences, got {len(sentences)}"
assert [s["sid"] for s in sentences] == ["S01", "S02"]
assert abs(data["dur"] - 2.0) < 1e-6, data["dur"]
assert data["offset"] == 0.0 and abs(data["tail"] - 0.2) < 1e-6

narration_words = []
for line in (root / "01-research" / "narration.txt").read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    if "|" in line:
        line = line.split("|", 1)[1].strip()
    narration_words.extend(line.split())

assert len(words) == len(narration_words), (len(words), len(narration_words))
assert len(words) == 13, len(words)

prev_start = prev_end = -1.0
for i, w in enumerate(words):
    for key in ("sid", "word", "start", "end"):
        assert key in w, f"word {i} has no {key!r}"
    assert w["start"] >= prev_start - 1e-9, f"start not monotonic at {i}"
    assert w["end"] >= prev_end - 1e-9, f"end not monotonic at {i}"
    assert w["end"] > w["start"], f"word duration {i} <= 0"
    assert w["start"] >= prev_end - 1e-9, f"word {i} overlaps"
    assert w["sid"] in ("S01", "S02"), w["sid"]
    prev_start, prev_end = w["start"], w["end"]

assert prev_end <= data["dur"] + 1e-9, "last word past dur"
for s in sentences:
    assert s["start"] <= s["end"], s["sid"]
    assert s["start"] >= 0 and s["end"] <= data["dur"] + 1e-9, s["sid"]
print(f"words.json: {len(words)} words, {len(sentences)} sentences, dur {data['dur']}s")
PY
then
  pass_step "words.json: new schema, monotonic, 13 words" "$S"
else
  fail_step "words.json is not valid" "$S"
fi

# ---------------------------------------------------------------
# 12. check_narration: accept a good narration, reject CTA with --strict
# ---------------------------------------------------------------
S=$SECONDS
if run_logged check_narration "$PY" "$REPO_ROOT/scripts/check_narration.py" \
  --production "$PROD" --strict >/dev/null 2>&1; then
  pass_step "check_narration: good narration accepted (--strict)" "$S"
else
  # The fixture is intentionally short (13 words), so normal mode is used for
  # the good narration; what matters is that there is no FAIL.
  if run_logged check_narration "$PY" "$REPO_ROOT/scripts/check_narration.py" \
    --production "$PROD"; then
    pass_step "check_narration: good narration accepted (normal, short warning)" "$S"
  else
    fail_step "check_narration rejected a good narration" "$S"
  fi
fi

S=$SECONDS
CTA_DIR="$TMP_DIR/cta-production"
mkdir -p "$CTA_DIR/01-research" "$CTA_DIR/05-overlay"
cp -f "$PROD/01-research/facts.md" "$CTA_DIR/01-research/facts.md"
{
  cat "$PROD/01-research/narration.txt"
  echo "S03|Follow akun ini sekarang."
} > "$CTA_DIR/01-research/narration.txt"

CTA_RC=0
MGP_PRODUCTION="$CTA_DIR" "$PY" "$REPO_ROOT/scripts/check_narration.py" \
  --production "$CTA_DIR" --strict >"$LOG_DIR/check_narration_cta.log" 2>&1 || CTA_RC=$?

if (( CTA_RC == 1 )) && grep -qi 'CTA' "$LOG_DIR/check_narration_cta.log"; then
  pass_step "check_narration: CTA 'follow' rejected (--strict)" "$S"
else
  fail_step "check_narration did not reject CTA (rc ${CTA_RC})" "$S"
  tail -n 15 "$LOG_DIR/check_narration_cta.log" >&2 || true
fi

# ---------------------------------------------------------------
# 13. check_labels (label fixture) + check_storyboard + qa_three
# ---------------------------------------------------------------
S=$SECONDS
if run_logged check_storyboard "$PY" "$REPO_ROOT/scripts/check_storyboard.py" \
  --production "$PROD" --strict; then
  pass_step "check_storyboard: 2 beats, hook object returns" "$S"
else
  fail_step "check_storyboard rejected the storyboard.md fixture" "$S"
fi

S=$SECONDS
if run_logged check_labels "$PY" "$REPO_ROOT/scripts/check_labels.py" \
  --production "$PROD" --strict; then
  pass_step "check_labels: 1 valid anchor label" "$S"
else
  fail_step "check_labels rejected the labels.json fixture" "$S"
fi

S=$SECONDS
QA3_RC=0
run_logged qa_three timeout 240 "$PY" "$REPO_ROOT/scripts/qa_three.py" \
  --production "$PROD" >/dev/null 2>&1 || QA3_RC=$?
if (( QA3_RC == 0 )) && [[ -s "$PROD/06-output/qa/qa-three.json" ]]; then
  pass_step "qa_three: exit 0, qa-three.json + contact sheet" "$S"
elif (( QA3_RC == 2 )); then
  fail_step "qa_three: exit 2 — Chrome/still.mjs failed" "$S"
else
  fail_step "qa_three: exit ${QA3_RC} (critical still / JSON not created)" "$S"
fi

# ---------------------------------------------------------------
# Summary
# ---------------------------------------------------------------
print_summary

if (( FAILED )); then
  echo ""
  echo "SELFTEST FAILED — do not treat the pipeline as healthy."
  exit 1
fi

echo ""
echo "SELFTEST PASSED — the 2-second pipeline runs end-to-end."
exit 0
