#!/usr/bin/env bash
# tests/selftest.sh — uji end-to-end pipeline di folder temp (P1-8).
#
# Membuat produksi 2 detik dari `template/`, mengisi fixture kecil, lalu
# menjalankan tahap 3–8: scene Blender 270×480, render plat, encode, overlay,
# HyperFrames (kalau cepat), dan finalisasi. Semua output masuk folder temp;
# `production/` tidak disentuh.
#
# Pakai:
#   bash tests/selftest.sh
#   bash tests/selftest.sh --verbose
#   SELFTEST_KEEP=1 bash tests/selftest.sh     # simpan folder temp
#
# Yang wajib ada: ffmpeg, ffprobe, blender. Kalau salah satunya tidak ada,
# skrip berhenti dengan pesan jelas (exit 3), bukan PASS diam-diam.
# HyperFrames opsional: kalau `npx hyperframes` gagal/timeout, langkah itu
# ditandai SKIP dan finalisasi memakai plat sebagai video senyap.
#
# Exit: 0 semua langkah wajib lulus, 1 ada kegagalan, 3 prasyarat kurang.

set -euo pipefail

# ---------------------------------------------------------------
# Lokasi repo (tanpa `dirname`, supaya prasyarat bisa dicek lebih dulu)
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
      echo "ERROR: argumen tidak dikenal: $arg" >&2
      echo "Pakai: bash tests/selftest.sh [--verbose]" >&2
      exit 2
      ;;
  esac
done

# ---------------------------------------------------------------
# Prasyarat
# ---------------------------------------------------------------
MISSING=()
for cmd in ffmpeg ffprobe blender; do
  command -v "$cmd" >/dev/null 2>&1 || MISSING+=("$cmd")
done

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
  echo "ERROR: prasyarat selftest tidak lengkap: ${MISSING[*]}" >&2
  echo "  ffmpeg/ffprobe/blender wajib ada (bukan SKIP)." >&2
  echo "  HyperFrames hanya opsional; pakai npx dari PATH kalau tersedia." >&2
  exit 3
fi

# ---------------------------------------------------------------
# Temp + trap
# ---------------------------------------------------------------
TMP_DIR="$(mktemp -d "${TMPDIR:-/tmp}/mgp-selftest.XXXXXX")"
LOG_DIR="$TMP_DIR/logs"
PROD="$TMP_DIR/production/selftest-2dtk"
FIXTURES="$REPO_ROOT/tests/fixtures/selftest"
KEEP="${SELFTEST_KEEP:-0}"

cleanup() {
  local rc=$?
  trap - EXIT
  if [[ "$KEEP" == "1" ]]; then
    echo ""
    echo "TMP disimpan (SELFTEST_KEEP=1): $TMP_DIR"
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
  local nama=$1 mulai=$2
  RESULTS+=("PASS|$nama|$((SECONDS - mulai))")
  printf '  %sPASS%s %s (%ss)\n' "$C_PASS" "$C_OFF" "$nama" "$((SECONDS - mulai))"
}

fail_step() {
  local nama=$1 mulai=$2
  RESULTS+=("FAIL|$nama|$((SECONDS - mulai))")
  FAILED=1
  printf '  %sFAIL%s %s (%ss)\n' "$C_FAIL" "$C_OFF" "$nama" "$((SECONDS - mulai))"
}

skip_step() {
  local nama=$1 alasan=$2 mulai=$3
  RESULTS+=("SKIP|$nama|$((SECONDS - mulai))")
  printf '  %sSKIP%s %s — %s (%ss)\n' "$C_SKIP" "$C_OFF" "$nama" "$alasan" "$((SECONDS - mulai))"
}

print_summary() {
  echo ""
  echo "=== Ringkasan selftest ==="
  local item status nama detik
  for item in "${RESULTS[@]}"; do
    IFS='|' read -r status nama detik <<<"$item"
    printf '  %-4s %-38s %3ss\n' "$status" "$nama" "$detik"
  done
  local total=$((SECONDS - START_ALL))
  echo "  ----"
  printf '  Total waktu: %ss (target <300s)\n' "$total"
  if (( total > 300 )); then
    echo "  ${C_SKIP}WARN${C_OFF} melewati target 5 menit."
  fi
  if [[ -n "${TMP_DIR:-}" && -d "$TMP_DIR/logs" && "$KEEP" != "1" ]]; then
    echo "  Log sementara dihapus; jalankan dengan --verbose atau SELFTEST_KEEP=1 untuk melihatnya."
  fi
}

# Jalankan perintah; output ke log. Saat gagal, cetak ekor log.
run_logged() {
  local nama=$1
  shift
  local log="$LOG_DIR/$nama.log"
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
    echo "--- ekor log: $log ---" >&2
    tail -n 30 "$log" >&2 || true
  fi
  return "$rc"
}

# ---------------------------------------------------------------
# 1. Siapkan produksi sementara dari template + fixture
# ---------------------------------------------------------------
echo "→ Temp: $TMP_DIR"
echo "→ Repo: $REPO_ROOT"
echo ""

S=$SECONDS
mkdir -p "$TMP_DIR/production"
cp -a "$REPO_ROOT/template" "$PROD"

# Rename *.example → nama sebenarnya (naskah, fakta, scene, overlay, job.env, ...)
# music.json.example sengaja tetap contoh: kalau di-rename, produksi langsung
# punya musik dengan aset yang tidak ada (lihat run.py --new, P2-3).
while IFS= read -r -d '' f; do
  case "$f" in
    */music.json.example) continue ;;
  esac
  mv -- "$f" "${f%.example}"
done < <(find "$PROD" -type f -name '*.example' -print0)

# scene.py/build.py mencari repo dengan naik ke atas sampai menemukan
# scripts/jobcfg.py. Folder temp ada di luar repo, jadi beri symlink scripts/.
if [[ "$TMP_DIR" != "$REPO_ROOT"/* ]]; then
  ln -s "$REPO_ROOT/scripts" "$TMP_DIR/scripts"
fi

cp -a "$FIXTURES/01-research/." "$PROD/01-research/"
cp -a "$FIXTURES/04-audio/." "$PROD/04-audio/"
cp -f "$FIXTURES/job.env" "$PROD/job.env"

export MGP_PRODUCTION="$PROD"
export PLATE_WIDTH=270
export PLATE_HEIGHT=480

# Audio fixture 2,0 dtk (tanpa TTS/ASR/network). Sine 440 Hz; loudnorm
# finalisasi yang menaikkan ke target, jadi tidak perlu loudness presisi di sini.
if ! run_logged audio ffmpeg -y -v error \
  -f lavfi -i "sine=frequency=440:sample_rate=48000:duration=2.0" \
  -ac 1 -c:a pcm_s16le "$PROD/04-audio/narration-clean.wav"; then
  fail_step "siapkan produksi + audio fixture" "$S"
  print_summary
  exit 1
fi

if [[ ! -s "$PROD/04-audio/narration-clean.wav" ]]; then
  fail_step "siapkan produksi + audio fixture" "$S"
  echo "ERROR: narration-clean.wav fixture tidak terbentuk." >&2
  print_summary
  exit 1
fi
pass_step "siapkan produksi + audio fixture" "$S"

# ---------------------------------------------------------------
# 2. jobcfg: DUR/FRAMES dari words.json + job.env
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
  fail_step "jobcfg: DUR ${DUR}s, FRAMES ${FRAMES} (harap 2.2s / 66)" "$S"
  print_summary
  exit 1
fi

# ---------------------------------------------------------------
# 3. Scene Blender 270×480, 4 samples
# ---------------------------------------------------------------
S=$SECONDS
if ! run_logged scene timeout 180 blender -b --python "$PROD/02-blender/scene.py"; then
  fail_step "scene Blender" "$S"
  print_summary
  exit 1
fi

if [[ ! -s "$PROD/02-blender/scene.blend" || ! -s "$PROD/02-blender/preview.png" ]]; then
  fail_step "scene Blender: scene.blend/preview.png" "$S"
  print_summary
  exit 1
fi

PREVIEW_DIM=$(ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height -of csv=p=0 \
  "$PROD/02-blender/preview.png")
if [[ "$PREVIEW_DIM" != "270,480" ]]; then
  fail_step "scene preview ${PREVIEW_DIM} (harap 270,480)" "$S"
  print_summary
  exit 1
fi
pass_step "scene Blender 270×480, 4 samples" "$S"

# ---------------------------------------------------------------
# 4. Render plat (~67 frame: 66 video + 1 guard) + encode
# ---------------------------------------------------------------
S=$SECONDS
if ! run_logged render timeout 240 bash "$REPO_ROOT/scripts/02_render_plate.sh"; then
  fail_step "render plat" "$S"
  print_summary
  exit 1
fi

PLATE_COUNT=$(find "$PROD/03-plate" -maxdepth 1 -name 'f_*.png' | wc -l)
if [[ "$PLATE_COUNT" != "67" ]]; then
  fail_step "render plat: ${PLATE_COUNT} frame (harap 67 = 66 video + guard)" "$S"
  print_summary
  exit 1
fi
if [[ ! -s "$PROD/03-plate/f_0067.png" ]]; then
  fail_step "render plat: guard f_0067.png tidak ada" "$S"
  print_summary
  exit 1
fi

PLATE_FRAME_DIM=$(ffprobe -v error -select_streams v:0 \
  -show_entries stream=width,height -of csv=p=0 "$PROD/03-plate/f_0001.png")
if [[ "$PLATE_FRAME_DIM" != "270,480" ]]; then
  fail_step "frame plat ${PLATE_FRAME_DIM} (harap 270,480)" "$S"
  print_summary
  exit 1
fi
pass_step "render plat: 67 frame (66 video + guard) 270×480" "$S"

S=$SECONDS
if ! run_logged qa_frames timeout 120 "$PY" "$REPO_ROOT/scripts/qa_frames.py" \
  --production "$PROD"; then
  fail_step "qa_frames" "$S"
  print_summary
  exit 1
fi

S=$SECONDS
if ! run_logged cek_loop timeout 120 "$PY" "$REPO_ROOT/scripts/check_loop.py" \
  --production "$PROD"; then
  fail_step "cek_loop: frame 1 vs guard f_0067" "$S"
  print_summary
  exit 1
fi
pass_step "cek_loop: frame 1 vs guard f_0067" "$S"

S=$SECONDS
if ! run_logged encode timeout 120 bash "$REPO_ROOT/scripts/03_encode_plate.sh"; then
  fail_step "encode plat" "$S"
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
  pass_step "encode plat: ${PLATE_W}×${PLATE_H} ${PLATE_FPS} ${PLATE_N} frame ${PLATE_DUR}s" "$S"
else
  fail_step "encode plat: ${PLATE_W}×${PLATE_H} ${PLATE_FPS} ${PLATE_N:-?} frame (harap ${FRAMES}) ${PLATE_DUR}s" "$S"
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
  fail_step "build overlay: index.html tidak valid" "$S"
  print_summary
  exit 1
fi
pass_step "build overlay: index.html" "$S"

# ---------------------------------------------------------------
# 6. Render HyperFrames (opsional, dibatasi waktu)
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
  # Kontrak overlay tetap 1080×1920 (bukan mengikuti plat 270×480). Untuk
  # menguji pipeline pada resolusi kecil, turunkan hasil HyperFrames ke
  # resolusi plat. Ini hanya penyesuaian artefak uji, bukan alur produksi.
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
  skip_step "HyperFrames render" "npx gagal/tidak ada/timeout" "$S"
  cp -f "$PLATE" "$SILENT"
  echo "  → Finalisasi memakai plat sebagai video senyap (overlay tidak dirender)."
fi

# ---------------------------------------------------------------
# 7. Finalisasi (mux audio, cover, caption, loudness)
# ---------------------------------------------------------------
S=$SECONDS
if ! run_logged finalize timeout 120 bash "$REPO_ROOT/scripts/06_finalize.sh"; then
  fail_step "finalisasi" "$S"
  print_summary
  exit 1
fi

FINAL="$PROD/06-output/film-final.mp4"
COVER="$PROD/06-output/cover.jpg"
CAPTION="$PROD/06-output/caption.txt"
if [[ ! -s "$FINAL" || ! -s "$COVER" || ! -s "$CAPTION" ]]; then
  fail_step "finalisasi: film-final/cover/caption" "$S"
  print_summary
  exit 1
fi
pass_step "finalisasi: film-final + cover + caption" "$S"

# ---------------------------------------------------------------
# 8. Assert ukuran, fps, durasi, audio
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
  fail_step "loudness: I ${LOUD_I:-?} LUFS (target -16 ±1), TP ${LOUD_TP:-?} dBTP (maks -1.5)" "$S"
fi

# ---------------------------------------------------------------
# 10. qa_final: artefak contact sheet + JSON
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
  # 270×480 memang di luar kontrak 1080×1920, jadi format check boleh FAIL.
  # Yang diuji di sini: qa_final benar-benar membuat contact-sheet + JSON.
  if [[ "$QA_VERDICT" == "FAIL" ]]; then
    echo "  → verdict FAIL dari qa_final diharapkan: ukuran uji 270×480,"
    echo "    sedangkan kontraknya 1080×1920. Artefak QA sudah diperiksa."
  fi
  pass_step "qa_final: contact-sheet.jpg (verdict ${QA_VERDICT}, rc ${QA_RC})" "$S"
else
  fail_step "qa_final: contact-sheet/JSON tidak terbentuk (rc ${QA_RC})" "$S"
fi

# ---------------------------------------------------------------
# 11. words.json: schema, monoton, jumlah kata
# ---------------------------------------------------------------
S=$SECONDS
if "$PY" - "$PROD" <<'PY'
import json
import sys
from pathlib import Path

root = Path(sys.argv[1])
data = json.loads((root / "04-audio" / "words.json").read_text(encoding="utf-8"))

assert isinstance(data, dict), "words.json harus objek (schema baru)"
for key in ("dur", "offset", "tail", "sentences", "words"):
    assert key in data, f"kunci {key!r} hilang"

words = data["words"]
sentences = data["sentences"]
assert len(sentences) == 2, f"harap 2 kalimat, dapat {len(sentences)}"
assert [s["sid"] for s in sentences] == ["S01", "S02"]
assert abs(data["dur"] - 2.0) < 1e-6, data["dur"]
assert data["offset"] == 0.0 and abs(data["tail"] - 0.2) < 1e-6

naskah_kata = []
for line in (root / "01-research" / "narration.txt").read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    if "|" in line:
        line = line.split("|", 1)[1].strip()
    naskah_kata.extend(line.split())

assert len(words) == len(naskah_kata), (len(words), len(naskah_kata))
assert len(words) == 13, len(words)

prev_start = prev_end = -1.0
for i, w in enumerate(words):
    for key in ("sid", "word", "start", "end"):
        assert key in w, f"kata {i} tidak punya {key!r}"
    assert w["start"] >= prev_start - 1e-9, f"start tidak monoton di {i}"
    assert w["end"] >= prev_end - 1e-9, f"end tidak monoton di {i}"
    assert w["end"] > w["start"], f"durasi kata {i} <= 0"
    assert w["start"] >= prev_end - 1e-9, f"kata {i} tumpang tindih"
    assert w["sid"] in ("S01", "S02"), w["sid"]
    prev_start, prev_end = w["start"], w["end"]

assert prev_end <= data["dur"] + 1e-9, "kata terakhir melewati dur"
for s in sentences:
    assert s["start"] <= s["end"], s["sid"]
    assert s["start"] >= 0 and s["end"] <= data["dur"] + 1e-9, s["sid"]
print(f"words.json: {len(words)} kata, {len(sentences)} kalimat, dur {data['dur']}s")
PY
then
  pass_step "words.json: schema baru, monoton, 13 kata" "$S"
else
  fail_step "words.json tidak valid" "$S"
fi

# ---------------------------------------------------------------
# 12. cek_naskah: terima naskah bagus, tolak CTA di --strict
# ---------------------------------------------------------------
S=$SECONDS
if run_logged cek_naskah "$PY" "$REPO_ROOT/scripts/check_narration.py" \
  --production "$PROD" --strict >/dev/null 2>&1; then
  pass_step "cek_naskah: naskah bagus diterima (--strict)" "$S"
else
  # Fixture memang pendek (13 kata), jadi normal mode yang dipakai untuk
  # naskah bagus; yang penting tidak ada FAIL.
  if run_logged cek_naskah "$PY" "$REPO_ROOT/scripts/check_narration.py" \
    --production "$PROD"; then
    pass_step "cek_naskah: naskah bagus diterima (normal, warning pendek)" "$S"
  else
    fail_step "cek_naskah menolak naskah bagus" "$S"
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
  --production "$CTA_DIR" --strict >"$LOG_DIR/cek_naskah_cta.log" 2>&1 || CTA_RC=$?

if (( CTA_RC == 1 )) && grep -qi 'CTA' "$LOG_DIR/cek_naskah_cta.log"; then
  pass_step "cek_naskah: CTA 'follow' ditolak (--strict)" "$S"
else
  fail_step "cek_naskah tidak menolak CTA (rc ${CTA_RC})" "$S"
  tail -n 15 "$LOG_DIR/cek_naskah_cta.log" >&2 || true
fi

# ---------------------------------------------------------------
# 13. cek_label (fixture label) + cek_adegan + qa_scene
# ---------------------------------------------------------------
S=$SECONDS
if run_logged cek_adegan "$PY" "$REPO_ROOT/scripts/check_storyboard.py" \
  --production "$PROD" --strict; then
  pass_step "cek_adegan: 2 beat, objek hook kembali" "$S"
else
  fail_step "cek_adegan menolak storyboard.md fixture" "$S"
fi

S=$SECONDS
if run_logged cek_label "$PY" "$REPO_ROOT/scripts/check_labels.py" \
  --production "$PROD" --strict; then
  pass_step "cek_label: 1 label anchor valid" "$S"
else
  fail_step "cek_label menolak labels.json fixture" "$S"
fi

S=$SECONDS
SCENE_RC=0
run_logged qa_scene timeout 180 "$PY" "$REPO_ROOT/scripts/qa_scene.py" \
  --production "$PROD" >/dev/null 2>&1 || SCENE_RC=$?
if (( SCENE_RC == 0 )) && [[ -s "$PROD/06-output/qa/qa-scene.json" ]]; then
  pass_step "qa_scene: exit 0, qa-scene.json" "$S"
elif (( SCENE_RC == 2 )); then
  fail_step "qa_scene: exit 2 — Blender gagal menjalankan scene" "$S"
else
  fail_step "qa_scene: exit ${SCENE_RC} (defect/JSON tidak terbentuk)" "$S"
fi

# ---------------------------------------------------------------
# Ringkasan
# ---------------------------------------------------------------
print_summary

if (( FAILED )); then
  echo ""
  echo "SELFTEST GAGAL — jangan anggap pipeline sehat."
  exit 1
fi

echo ""
echo "SELFTEST LULUS — pipeline 2 detik berjalan end-to-end."
exit 0
