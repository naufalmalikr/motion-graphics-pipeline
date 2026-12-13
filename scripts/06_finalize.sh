#!/usr/bin/env bash
# 06_finalize.sh — mux audio (two-pass loudnorm + limiter), versioned output,
# cover, caption, and one history.md row.
#
# Usage (from the production folder):
#   bash ../../scripts/06_finalize.sh
#   VERSION=2 bash ../../scripts/06_finalize.sh   # re-finalize version 2
#
# Input:
#   06-output/film-silent.mp4   (HyperFrames render, no audio yet)
#   06-output/film-final.mp4    (for re-finalizing without a re-render)
#   04-audio/narration-clean.wav
#   04-audio/words.json         (word count + SFX anchors + ducking intervals)
#   01-research/models.json        (optional: open-source 3D models + licenses)
#   05-overlay/music.json       (optional, P2-3: music bed + SFX)
#   05-overlay/assets/{music,sfx}/*  (licensed assets; not committed)
#
# Output:
#   06-output/film-final.mp4            (canonical name for QA + report)
#   06-output/<slug>-v<N>.mp4           hardlink/copy of film-final, no re-encode
#   06-output/<slug>-v<N>-phone.mp4     720×1280, H.264 CRF 23, AAC 128k, faststart
#   06-output/<slug>-v<N>-nomusic.mp4   only when a music bed exists (narration + SFX)
#   06-output/cover.jpg                 1080×1920
#   06-output/caption.txt               (draft + 3D model credit, edit before posting)
#   06-output/model-credits.txt          (audit copy of the 3D model credit)
#   06-output/qa/loudness.txt           (loudness summary: target, pass 1, result)
#   06-output/qa/loudness-nomusic.txt   (when -nomusic is created)
#   history.md                          one version row (production root)
#
# Versions (P2-1):
#   VERSION in job.env pins the version number. Without VERSION, the number
#   rises from the last version in history.md (starting at 1). An explicit
#   VERSION is idempotent: re-finalizing overwrites that version's output and
#   updates the same history row instead of adding a new one.
#
#   Optional env:
#     RIWAYAT_CATATAN   fills the "changes" column (default: finalize)
#
# Music/SFX (P2-3):
#   `05-overlay/music.json` defines the music bed (file, gain_db, ducking_db,
#   fade, loop) and SFX cues (`at` absolute seconds or `anchor` "SID word").
#   This script calls `scripts/music.py` for validation + filter_complex,
#   renders the mix to a temporary wav, then runs two-pass loudnorm on that
#   mix (not on the narration alone).
#   - Music bed present → film-final + <slug>-v<N> (with music) and
#     <slug>-v<N>-nomusic (narration + SFX). The two must differ.
#   - SFX only         → the mix is still used, -nomusic is not created.
#   - No music.json + SFX_DEFAULT=1 → default cues (label tick + punchline
#     thump) are written first by scripts/sfx_default.py.
#   - No music.json + SFX_DEFAULT=0 → narration only, no -nomusic.
#   Ducking uses volume automation from the sentence intervals, not
#   sidechaincompress (see the scripts/music.py docstring).
#   Audio assets are NOT committed: the license must be recorded in report.md.
#
# TODO (not implemented):
#   - `--clean-master`: a caption/audio-free master for archiving. There is no
#     clean source from the overlay yet, so do not build it yet.
#
# Loudness:
#   Pass 1  analyse: loudnorm print_format=json, read measured_I/TP/LRA/thresh.
#   Pass 2  apply: loudnorm linear=true with the measured values + alimiter.
#   After mux the result is measured again with ebur128 (I and true peak). If
#   it is out of tolerance, one more try with limiter 0.79; if it still fails,
#   the script stops with ERROR (it never passes silently).
#
#   Note: loudnorm is only truly linear when the required gain still fits under
#   the target TP. If the source measured_TP is already above the target (this
#   narration is ~0 dBTP), ffmpeg falls back to Dynamic mode and the alimiter
#   holds the peaks. The mode used is recorded in loudness.txt.
#
# Env overrides (optional):
#   LOUDNESS_I    target integrated loudness, LUFS   (default -16)
#   LOUDNESS_TP   target true peak, dBTP             (default -1.5)
#   LOUDNESS_LRA  target loudness range, LU          (default 11)
#   LIMITER       alimiter linear limit, 0..1        (default 0.84 ≈ -1.5 dBFS)
#
# The silent render is deleted after a successful mux so no soundless video is
# left behind and mistaken for the final result.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"
ROOT="$(production_root)"
OUT="$ROOT/06-output"
SILENT="$OUT/film-silent.mp4"
AUDIO="$ROOT/04-audio/narration-clean.wav"
FINAL="$OUT/film-final.mp4"
COVER="$OUT/cover.jpg"
CAPTION="$OUT/caption.txt"
NARRATION="$ROOT/01-research/narration.txt"
SLUG="$(basename "$ROOT")"

# Numbers come from job.env via scripts/jobcfg.py. Do not hardcode FPS/duration
# in this script: job.env is the single source.
PYTHON="${PYTHON:-python3}"
if [[ -x "$SCRIPT_DIR/../.venv/bin/python" ]]; then
  PYTHON="$SCRIPT_DIR/../.venv/bin/python"
fi
jobcfg_key() {
  "$PYTHON" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" --key "$1"
}
CFG_FPS="$(jobcfg_key FPS)"
CFG_DUR="$(jobcfg_key DUR)"
CFG_FRAMES="$(jobcfg_key FRAMES)"
CFG_BRAND_GUARD="$(jobcfg_key BRAND_GUARD)"
CFG_SFX_DEFAULT="$(jobcfg_key SFX_DEFAULT)"
echo "→ job.env: FPS ${CFG_FPS}, DUR ${CFG_DUR}s, ${CFG_FRAMES} frames"

# Version for this finalization: VERSION (env/job.env) or last history + 1.
VERSION_NUM="$("$PYTHON" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" \
  --next-version | tr -d '[:space:]')"
if [[ ! "$VERSION_NUM" =~ ^[1-9][0-9]*$ ]]; then
  echo "ERROR: invalid version: '${VERSION_NUM}'. Check VERSION in job.env." >&2
  exit 1
fi
MAIN_V="$OUT/${SLUG}-v${VERSION_NUM}.mp4"
PHONE="$OUT/${SLUG}-v${VERSION_NUM}-phone.mp4"
NOMUSIC="$OUT/${SLUG}-v${VERSION_NUM}-nomusic.mp4"
echo "→ version: v${VERSION_NUM} (${SLUG}-v${VERSION_NUM}.mp4)"

TARGET_I="${LOUDNESS_I:--16}"
TARGET_TP="${LOUDNESS_TP:--1.5}"
TARGET_LRA="${LOUDNESS_LRA:-11}"
LIMITER="${LIMITER:-0.84}"
TOL_I=0.5

QA_DIR="$OUT/qa"
LOUDNESS_REPORT="$QA_DIR/loudness.txt"

CLEANUP_SOURCE=0
if [[ -f "$SILENT" ]]; then
  FILM="$SILENT"
  CLEANUP_SOURCE=1
elif [[ -f "$FINAL" ]]; then
  # Re-finalize (e.g. caption/cover changed) without a re-render.
  FILM="$FINAL"
  echo "ℹ️  No silent render — using the video from film-final.mp4."
else
  echo "ERROR: no HyperFrames render in $OUT." >&2
  echo "Run first: python run.py --only 7" >&2
  echo "or: cd 05-overlay && npx hyperframes render -o ../06-output/film-silent.mp4" >&2
  exit 1
fi

# Always mux to a temporary file: if loudness verification fails, the old
# film-final.mp4 (if any) is not overwritten by a file that has not passed.
OUTPUT="$OUT/.film-final.tmp.mp4"
TMP_ANALYZE="$OUT/.loudnorm-pass1.log"
TMP_MUXLOG="$OUT/.loudnorm-mux.log"
TMP_EBUR="$OUT/.loudnorm-ebur128.log"
TMP_PHONE="$OUT/.${SLUG}-v${VERSION_NUM}-phone.tmp.mp4"
# Music/SFX mix (P2-3): full wav + filter_complex + -nomusic master.
TMP_MIX_MAIN="$OUT/.mix-main.wav"
TMP_MIX_NOMUSIC="$OUT/.mix-nomusic.wav"
TMP_GRAPH_MAIN="$OUT/.mix-main.filter"
TMP_GRAPH_NOMUSIC="$OUT/.mix-nomusic.filter"
TMP_NOMUSIC_MASTER="$OUT/.nomusic-master.tmp.mp4"
trap 'rm -f "$OUT/.film-final.tmp.mp4" "$TMP_ANALYZE" "$TMP_MUXLOG" "$TMP_EBUR" "$TMP_PHONE" "$TMP_MIX_MAIN" "$TMP_MIX_NOMUSIC" "$TMP_GRAPH_MAIN" "$TMP_GRAPH_NOMUSIC" "$TMP_NOMUSIC_MASTER"' EXIT

# ------------------------------------------------------------
# Parsing utilities
# ------------------------------------------------------------

# Take the last JSON block in the log: from the last '{' to the last '}'.
extract_loudnorm_json() {
  awk '
    { buf = buf $0 "\n" }
    END {
      start = 0; stop = 0
      for (i = 1; i <= length(buf); i++) {
        c = substr(buf, i, 1)
        if (c == "{") start = i
        if (c == "}") stop = i
      }
      if (start > 0 && stop > start) print substr(buf, start, stop - start + 1)
    }
  ' "$1"
}

# Take a string value from JSON, one line per key ("key" : "value").
json_field() {
  local json="$1" key="$2"
  printf '%s\n' "$json" | awk -v key="$key" '
    index($0, "\"" key "\"") {
      line = $0
      sub(/^[^:]*:[[:space:]]*/, "", line)
      sub(/^"/, "", line)
      sub(/".*$/, "", line)
      gsub(/[[:space:]]/, "", line)
      print line
    }' | tail -n 1
}

is_number() {
  [[ "${1:-}" =~ ^-?[0-9]+([.][0-9]+)?$ ]]
}

# Measure a file with ebur128, write the log, return "I LRA TP".
measure_ebur128() {
  local file="$1"
  ffmpeg -hide_banner -nostats -i "$file" -map 0:a:0 \
    -af ebur128=peak=true -f null - > /dev/null 2>"$TMP_EBUR"
  awk '
    /Integrated loudness:/ { sec = "i" }
    /Loudness range:/      { sec = "lra" }
    /True peak:/           { sec = "tp" }
    sec == "i"   && /^[[:space:]]*I:/    { i = $2 }
    sec == "lra" && /^[[:space:]]*LRA:/  { lra = $2 }
    sec == "tp"  && /^[[:space:]]*Peak:/ { tp = $2 }
    END { print i, lra, tp }
  ' "$TMP_EBUR"
}

# Pass when |I - target| <= 0.5 and TP <= target.
loudness_ok() {
  awk -v i="$1" -v tp="$2" -v ti="$TARGET_I" -v ttp="$TARGET_TP" -v tol="$TOL_I" '
    BEGIN {
      d = i - ti; if (d < 0) d = -d
      exit !(d <= tol + 1e-9 && tp <= ttp + 1e-9)
    }'
}

# Write the loudness summary (used for both PASS and FAIL).
# Reads: PASS2_NOTE, NORM_TYPE, RES_I, RES_LRA, RES_TP.
# $1 report path, $2 title (e.g. nomusic master), $3 verdict.
write_loudness_report() {
  local report_path="${1:-$LOUDNESS_REPORT}"
  local title="${2:-film-final.mp4}"
  local verdict="$3"
  mkdir -p "$QA_DIR"
  {
    echo "# Loudness — ${title}"
    echo "date: $(date -Iseconds)"
    echo "target: I=${TARGET_I} LUFS (±${TOL_I}), TP<=${TARGET_TP} dBTP, LRA=${TARGET_LRA}"
    echo "pass1: measured_I=${MEASURED_I:-?} measured_TP=${MEASURED_TP:-?} measured_LRA=${MEASURED_LRA:-?} measured_thresh=${MEASURED_THRESH:-?} offset=${OFFSET:-?}"
    echo "pass2: ${PASS2_NOTE} / mode=${NORM_TYPE}"
    echo "final result: I=${RES_I} LUFS, TP=${RES_TP} dBTP, LRA=${RES_LRA} LU"
    echo "verdict: ${verdict}"
  } > "$report_path"
}

# ------------------------------------------------------------
# 1. Mix music/SFX + mux audio: two-pass loudnorm + limiter
# ------------------------------------------------------------
DUR_FILM=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$FILM")

# Warning (not a failure): the film and job.env should be the same length.
if awk -v f="$DUR_FILM" -v d="$CFG_DUR" \
     'BEGIN { x = f - d; if (x < 0) x = -x; exit !(x > 0.5) }'; then
  echo "  ⚠️  Film duration ${DUR_FILM}s differs >0.5s from job.env DUR ${CFG_DUR}s."
  echo "      Check words.json and the plate; do not patch it on assumption."
fi

if [[ ! -f "$AUDIO" ]]; then
  echo "ERROR: $AUDIO is missing — cannot build a video with sound." >&2
  echo "Run first: python run.py --only 2 --skip-tts" >&2
  exit 1
fi

# Music/SFX (P2-3): one data file at 05-overlay/music.json. `music_present()`
# in scripts/music.py is the single definition of "a music bed exists"; mode
# `sfx` means SFX only, so -nomusic is not created (the main version already
# has no music). Every production (SFX_DEFAULT=1) gets default label tick +
# punchline thump cues when music.json does not exist yet. With no music.json
# and no default SFX, the path below is unchanged: narration only.
MUSIK_JSON="$ROOT/05-overlay/music.json"
if [[ "$CFG_SFX_DEFAULT" == "1" && ! -f "$MUSIK_JSON" ]]; then
  if ! "$PYTHON" "$SCRIPT_DIR/sfx_default.py" --production "$ROOT"; then
    echo "⚠️  Could not create default SFX; continuing without SFX." >&2
  fi
fi
MUSIC_MODE="none"
if [[ -f "$MUSIK_JSON" ]]; then
  MUSIC_MODE="$("$PYTHON" "$SCRIPT_DIR/music.py" mode --production "$ROOT" | tr -d '[:space:]')"
fi

# Build the mix into a full wav (48 kHz stereo PCM); loudnorm then works on
# that mix, not the narration alone. Returns 1 when there is nothing to mix
# (e.g. --nomusic while SFX is empty).
siapkan_mix() {
  local nomusic="$1" wav="$2" graph="$3"
  local output
  MIX_ADA=0
  MIX_INPUTS=()
  MIX_LABEL="mix"
  if ! output=$("$PYTHON" "$SCRIPT_DIR/music.py" graph \
    --production "$ROOT" --duration "$DUR_FILM" \
    ${nomusic:+"$nomusic"} \
    --graph-out "$graph"); then
    echo "ERROR: music.py graph failed; the mix cannot be built." >&2
    exit 1
  fi
  eval "$output"
  if [[ "${MIX_ADA:-0}" != "1" ]]; then
    return 1
  fi
  if ! ffmpeg -y -v error -nostdin -i "$AUDIO" "${MIX_INPUTS[@]}" \
    -filter_complex_script "$graph" -map "[$MIX_LABEL]" \
    -c:a pcm_s16le -ar 48000 -ac 2 "$wav"; then
    echo "ERROR: failed to build the audio mix ($wav)." >&2
    exit 1
  fi
  return 0
}

AUDIO_SRC="$AUDIO"
if [[ "$MUSIC_MODE" == "music" ]]; then
  echo "→ Mix music: narration + music + SFX"
  if ! siapkan_mix "" "$TMP_MIX_MAIN" "$TMP_GRAPH_MAIN"; then
    echo "ERROR: music.json produced no mix at all." >&2
    exit 1
  fi
  AUDIO_SRC="$TMP_MIX_MAIN"
elif [[ "$MUSIC_MODE" == "sfx" ]]; then
  echo "→ Mix SFX: narration + SFX (no music bed)"
  if siapkan_mix "" "$TMP_MIX_MAIN" "$TMP_GRAPH_MAIN"; then
    AUDIO_SRC="$TMP_MIX_MAIN"
  fi
fi

if [[ "$AUDIO_SRC" == "$AUDIO" ]]; then
  echo "→ Mux narration audio (two-pass loudnorm)"
else
  echo "→ Mux mixed audio (two-pass loudnorm)"
fi

# One loudnorm path for both the main master and the -nomusic master. Fills
# RES_I/RES_LRA/RES_TP and writes the report; failure → exit 1.
master_audio() {
  local SRC="$1" DEST="$2" REPORT="$3" TITLE="$4"
  local DUR_SRC

  DUR_SRC=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$SRC")

  echo "  Film:  ${DUR_FILM}s"
  echo "  Audio: ${DUR_SRC}s"

  if awk -v f="$DUR_FILM" -v a="$DUR_SRC" \
       'BEGIN { d = f - a; if (d < 0) d = -d; exit !(d > 0.5) }'; then
    echo "  ⚠️  Difference > 0.5s. The plate and audio should be the same length."
    echo "      Re-render the plate after the narration is final (stage 2 → 3 → 4)."
  fi

  # ---- Pass 1: analisis ----
  echo "  → Pass 1: loudnorm analysis"
  if ! ffmpeg -hide_banner -nostats -i "$SRC" \
    -af "loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=${TARGET_LRA}:print_format=json" \
    -f null - > /dev/null 2>"$TMP_ANALYZE"; then
    echo "  ⚠️  loudnorm pass 1 analysis failed — falling back to one pass + limiter." >&2
    tail -n 5 "$TMP_ANALYZE" >&2 || true
  fi

  LOUD_JSON=$(extract_loudnorm_json "$TMP_ANALYZE")

  MEASURED_I=""
  MEASURED_TP=""
  MEASURED_LRA=""
  MEASURED_THRESH=""
  OFFSET=""
  if [[ -n "$LOUD_JSON" ]]; then
    MEASURED_I=$(json_field "$LOUD_JSON" "measured_I")
    [[ -z "$MEASURED_I" ]] && MEASURED_I=$(json_field "$LOUD_JSON" "input_i")
    MEASURED_TP=$(json_field "$LOUD_JSON" "measured_TP")
    [[ -z "$MEASURED_TP" ]] && MEASURED_TP=$(json_field "$LOUD_JSON" "input_tp")
    MEASURED_LRA=$(json_field "$LOUD_JSON" "measured_LRA")
    [[ -z "$MEASURED_LRA" ]] && MEASURED_LRA=$(json_field "$LOUD_JSON" "input_lra")
    MEASURED_THRESH=$(json_field "$LOUD_JSON" "measured_thresh")
    [[ -z "$MEASURED_THRESH" ]] && MEASURED_THRESH=$(json_field "$LOUD_JSON" "input_thresh")
    OFFSET=$(json_field "$LOUD_JSON" "offset")
    [[ -z "$OFFSET" ]] && OFFSET=$(json_field "$LOUD_JSON" "target_offset")
  fi

  ANALYZE_OK=1
  for v in "$MEASURED_I" "$MEASURED_TP" "$MEASURED_LRA" "$MEASURED_THRESH" "$OFFSET"; do
    if ! is_number "$v"; then
      ANALYZE_OK=0
      break
    fi
  done

  if [[ "$ANALYZE_OK" == "1" ]]; then
    echo "    measured I ${MEASURED_I} / TP ${MEASURED_TP} / LRA ${MEASURED_LRA} / offset ${OFFSET}"
  else
    MEASURED_I=""; MEASURED_TP=""; MEASURED_LRA=""; MEASURED_THRESH=""; OFFSET=""
    echo "  ⚠️  pass 1 JSON is incomplete — falling back to one-pass loudnorm + limiter." >&2
  fi

  # ---- Pass 2: apply ----
  build_filter() {
    local limiter="$1" vol_db="${2:-}"
    # Downmix to the mono contract BEFORE loudnorm. With `-ac 1` on the encoder
    # only, loudnorm measured stereo and the later downmix pushed true peak up
    # by ~3 dB, which read as a loudness failure.
    local ln="aformat=sample_rates=48000:channel_layouts=mono"
    local sep=","
    local ln_body
    if [[ -n "$MEASURED_I" ]]; then
      ln_body="loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=${TARGET_LRA}"
      ln_body+=":measured_I=${MEASURED_I}:measured_TP=${MEASURED_TP}"
      ln_body+=":measured_LRA=${MEASURED_LRA}:measured_thresh=${MEASURED_THRESH}"
      ln_body+=":offset=${OFFSET}:linear=true:print_format=summary"
    else
      ln_body="loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=${TARGET_LRA}:print_format=summary"
    fi
    ln+="${sep}${ln_body}"
    if [[ -n "$vol_db" ]]; then
      ln+=",volume=${vol_db}dB"
    fi
    # level=false: do not raise the gain again after limiting.
    ln+=",alimiter=limit=${limiter}:attack=5:release=50:level=false,apad"
    printf '%s' "$ln"
  }

  mux_audio() {
    local src="$1" dest="$2" filter="$3"
    if ! ffmpeg -y -v info \
      -i "$FILM" \
      -i "$src" \
      -map 0:v:0 -map 1:a:0 \
      -c:v copy \
      -c:a aac -b:a 192k -ar 48000 -ac 1 \
      -af "$filter" \
      -shortest \
      "$dest" 2>"$TMP_MUXLOG"; then
      echo "ERROR: ffmpeg failed to mux audio. Last log:" >&2
      tail -n 20 "$TMP_MUXLOG" >&2
      exit 1
    fi
  }

  FILTER=$(build_filter "$LIMITER")
  PASS2_NOTE="attempt 1: limiter ${LIMITER}"

  echo "  → Pass 2: apply loudnorm + limiter ${LIMITER}"
  mux_audio "$SRC" "$DEST" "$FILTER"

  # Never claim success if the audio is not really there.
  if ! ffprobe -v error -select_streams a:0 \
       -show_entries stream=codec_name -of csv=p=0 "$DEST" | grep -q .; then
    echo "ERROR: $DEST has no audio stream. Mux failed." >&2
    exit 1
  fi

  read -r RES_I RES_LRA RES_TP < <(measure_ebur128 "$DEST")
  NORM_TYPE=$(grep -i "Normalization Type:" "$TMP_MUXLOG" | tail -n 1 | sed 's/.*: *//' || true)
  [[ -z "$NORM_TYPE" ]] && NORM_TYPE="unknown"

  echo "    result I ${RES_I} LUFS / TP ${RES_TP} dBTP"

  # ---- Retry once if out of tolerance ----
  if ! loudness_ok "$RES_I" "$RES_TP"; then
    echo "  ⚠️  Out of tolerance (target I ${TARGET_I} ±${TOL_I}, TP ≤ ${TARGET_TP})."
    echo "      Retrying with limiter 0.79 + a small offset."

    # Small correction toward target I, limited to ±(0.5 up / 2.0 down).
    VOL_DB=$(awk -v m="$RES_I" -v t="$TARGET_I" '
      BEGIN {
        d = t - m
        if (d > 0.5) d = 0.5
        if (d < -2.0) d = -2.0
        if (d < 0.05 && d > -0.05) d = 0
        printf "%.2f", d
      }')
    VOL_ARG=""
    if awk -v d="$VOL_DB" 'BEGIN { exit !(d != 0) }'; then
      VOL_ARG="$VOL_DB"
    fi

    FILTER=$(build_filter 0.79 "$VOL_ARG")
    mux_audio "$SRC" "$DEST" "$FILTER"

    read -r RES_I RES_LRA RES_TP < <(measure_ebur128 "$DEST")
    NORM_TYPE=$(grep -i "Normalization Type:" "$TMP_MUXLOG" | tail -n 1 | sed 's/.*: *//' || true)
    [[ -z "$NORM_TYPE" ]] && NORM_TYPE="unknown"
    PASS2_NOTE="attempt 1: limiter ${LIMITER}; attempt 2: limiter 0.79, volume ${VOL_ARG:-0} dB"

    echo "    result I ${RES_I} LUFS / TP ${RES_TP} dBTP"

    if ! loudness_ok "$RES_I" "$RES_TP"; then
      write_loudness_report "$REPORT" "$TITLE" "FAIL"
      echo "ERROR: loudness is still out of target after 2 attempts." >&2
      echo "  I=${RES_I} LUFS (target ${TARGET_I} ±${TOL_I})" >&2
      echo "  TP=${RES_TP} dBTP (target ≤ ${TARGET_TP})" >&2
      echo "  Detail: $REPORT" >&2
      exit 1
    fi
  fi

  VERDICT="PASS"

  # ---- Loudness summary ----
  write_loudness_report "$REPORT" "$TITLE" "$VERDICT"

  echo "  Target: I ${TARGET_I} ±${TOL_I} LUFS, TP ≤ ${TARGET_TP} dBTP"
  echo "  Result: I ${RES_I} LUFS, TP ${RES_TP} dBTP, LRA ${RES_LRA} LU — ${VERDICT}"
  echo "  Summary: $REPORT"
}

master_audio "$AUDIO_SRC" "$OUTPUT" "$LOUDNESS_REPORT" "film-final.mp4"
mv -f "$OUTPUT" "$FINAL"
MAIN_I="$RES_I"
MAIN_TP="$RES_TP"

# ---- -nomusic version: narration + SFX, no music bed ----
# Only created when a music bed really exists. `music_present()` in
# scripts/music.py is the definition; mode `sfx` does not need this file.
NOMUSIC_CREATED=0
if [[ "$MUSIC_MODE" == "music" ]]; then
  echo "→ -nomusic version (narration + SFX, no music)"
  NOMUSIC_SRC="$AUDIO"
  if siapkan_mix "--nomusic" "$TMP_MIX_NOMUSIC" "$TMP_GRAPH_NOMUSIC"; then
    NOMUSIC_SRC="$TMP_MIX_NOMUSIC"
  fi
  # Loudness is measured again on the -nomusic master; it is never assumed to
  # match the music version.
  master_audio "$NOMUSIC_SRC" "$TMP_NOMUSIC_MASTER" \
    "$QA_DIR/loudness-nomusic.txt" "nomusic master (narration + SFX)"
  if ln -f "$TMP_NOMUSIC_MASTER" "$NOMUSIC" 2>/dev/null; then
    echo "  hardlink: $(basename "$NOMUSIC")"
  else
    cp -p "$TMP_NOMUSIC_MASTER" "$NOMUSIC"
    echo "  ⚠️  hardlink failed; a copy was made (no re-encode)"
  fi
  rm -f "$TMP_NOMUSIC_MASTER"

  # The main version and -nomusic must really differ. If they are identical,
  # the music was not mixed in and the fake "nomusic" file must not pass.
  if cmp -s "$FINAL" "$NOMUSIC"; then
    echo "ERROR: $(basename "$NOMUSIC") is identical to film-final.mp4 — the music was not mixed in." >&2
    exit 1
  fi
  NOMUSIC_CREATED=1
fi

# Delete the silent render so no soundless file is left in the output folder.
# Done after -nomusic is rendered, because its source ($FILM) is used there.
if [[ "$CLEANUP_SOURCE" == "1" && "${KEEP_SILENT:-0}" != "1" ]]; then
  rm -f "$SILENT"
fi

# ------------------------------------------------------------
# 2. Cover
# ------------------------------------------------------------
FRAME_TIME="${COVER_TIME:-1.5}"
# A short film (test mode) has no 1.5 s frame; take the midpoint.
if awk -v f="$DUR_FILM" -v t="$FRAME_TIME" 'BEGIN { exit !(f < t) }'; then
  FRAME_TIME=$(awk -v f="$DUR_FILM" 'BEGIN { printf "%.3f", f / 2 }')
fi

echo "→ Cover from frame @ ${FRAME_TIME}s"
ffmpeg -y -v error \
  -ss "$FRAME_TIME" -i "$FINAL" \
  -frames:v 1 -q:v 2 \
  "$COVER"

# Per-production custom cover (e.g. yellow title + RGB outline). If this
# script fails (missing source frame/missing font), the generic cover above is
# kept so finalization never produces output without a cover.
if [[ -f "$ROOT/07_cover.sh" ]]; then
  echo "→ Cover custom: 07_cover.sh"
  if ! bash "$ROOT/07_cover.sh"; then
    echo "⚠️  07_cover.sh failed; using the generic cover at $COVER" >&2
  fi
fi
if [[ ! -s "$COVER" ]]; then
  echo "ERROR: cover was not created: $COVER" >&2
  exit 1
fi

# ------------------------------------------------------------
# 3. Caption draft
# ------------------------------------------------------------
CAPTION_SRC="$ROOT/01-research/caption.txt"
if [[ -f "$CAPTION_SRC" ]]; then
  cp "$CAPTION_SRC" "$CAPTION"
  echo "→ Caption from 01-research/caption.txt"
elif [[ -f "$NARRATION" ]]; then
  {
    # narration.txt may carry inline TTS tags and S01| prefixes; neither is
    # spoken text for a posting caption.
    "$PYTHON" "$SCRIPT_DIR/narration_tags.py" --file "$NARRATION" --plain
    echo
    echo
    echo "What else should we cover? 👇"
    echo
    echo "#fyp"
  } > "$CAPTION"
  echo "→ Caption draft: $CAPTION (edit before posting)"
fi

# Open-source 3D model credit. Metadata is in 01-research/models.json; the
# credit block is inserted before the hashtags so hashtags stay at the end.
if ! "$PYTHON" "$SCRIPT_DIR/model_kit.py" --production "$ROOT" \
     credit --caption "$CAPTION"; then
  echo "ERROR: failed to write the 3D model credit to the caption." >&2
  exit 1
fi

# The final caption rejects forbidden brand words when BRAND_GUARD=1.
if [[ "$CFG_BRAND_GUARD" == "1" ]]; then
  if ! "$PYTHON" "$SCRIPT_DIR/check_brand.py" --production "$ROOT" \
       --caption "$CAPTION"; then
    echo "ERROR: caption/content contains a forbidden brand word." >&2
    exit 1
  fi
fi

# ------------------------------------------------------------
# 4. Versioned output + history
# ------------------------------------------------------------
DUR_FINAL=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$FINAL")

echo "→ Main version: $(basename "$MAIN_V")"
if ln -f "$FINAL" "$MAIN_V" 2>/dev/null; then
  echo "  hardlink of film-final (no re-encode)"
else
  cp -p "$FINAL" "$MAIN_V"
  echo "  ⚠️  hardlink failed; a copy was made (no re-encode)"
fi

echo "→ Phone 720×1280 (H.264 CRF 23, AAC 128k, faststart)"
if ! ffmpeg -y -v error -nostdin \
  -i "$FINAL" \
  -map 0:v:0 -map 0:a:0 \
  -vf "scale=720:1280:flags=lanczos" \
  -c:v libx264 -preset medium -crf 23 -profile:v high -pix_fmt yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 128k -ac 1 \
  -movflags +faststart \
  "$TMP_PHONE"; then
  echo "ERROR: phone transcode failed." >&2
  exit 1
fi
mv -f "$TMP_PHONE" "$PHONE"

DUR_PHONE=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$PHONE")
if awk -v a="$DUR_FINAL" -v b="$DUR_PHONE" \
     'BEGIN { d = a - b; if (d < 0) d = -d; exit !(d > 0.10) }'; then
  echo "  ⚠️  Phone duration ${DUR_PHONE}s differs >0.10s from final ${DUR_FINAL}s."
fi

# History records whether this version uses music (P2-3). The definition of
# "has music" is `music_present()` in scripts/music.py — not a copied bash
# function, so there are never two definitions that can drift.
OUTPUT_LIST="film-final.mp4, $(basename "$MAIN_V"), $(basename "$PHONE"), cover.jpg, caption.txt"
CATATAN="I=${MAIN_I:-$RES_I} LUFS, TP=${MAIN_TP:-$RES_TP} dBTP"
if [[ "$NOMUSIC_CREATED" == "1" ]]; then
  OUTPUT_LIST="$OUTPUT_LIST, $(basename "$NOMUSIC")"
  CATATAN="$CATATAN; music: yes"
else
  CATATAN="$CATATAN; music: no"
fi
if [[ "$MUSIC_MODE" == "none" ]]; then
  echo "i️  No music: $(basename "$NOMUSIC") is not applicable."
elif [[ "$MUSIC_MODE" == "sfx" ]]; then
  echo "i️  SFX only (no music bed): $(basename "$NOMUSIC") is not applicable."
fi
CATATAN="$CATATAN; phone 720x1280"

echo "→ History v${VERSION_NUM}"
"$PYTHON" "$SCRIPT_DIR/history.py" \
  --production "$ROOT" \
  --version "$VERSION_NUM" \
  --duration "$DUR_FINAL" \
  --changes "${RIWAYAT_CATATAN:-finalize}" \
  --output "$OUTPUT_LIST" \
  --notes "$CATATAN" \
  --template "$SCRIPT_DIR/../template/history.md.example"

# ------------------------------------------------------------
# 5. Report
# ------------------------------------------------------------
echo ""
echo "✅ Done — film version v${VERSION_NUM}:"
ls -lh "$FINAL" "$MAIN_V" "$PHONE" "$COVER" | awk '{print "   " $9 " — " $5}'
echo ""
echo "Check before posting:"
echo "   - Watch all the way through, twice"
echo "   - Make sure no number is wrong"
echo "   - Edit caption.txt (hook + question + hashtags)"
echo "   - Compare with the previous film at the same age"
