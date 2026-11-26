#!/usr/bin/env bash
# 06_finalize.sh — mux audio (loudnorm dua pass + limiter), output ber-versi,
# cover, caption, dan satu baris riwayat.md
#
# Pakai (dari folder produksi):
#   bash ../../scripts/06_finalize.sh
#   VERSION=2 bash ../../scripts/06_finalize.sh   # finalisasi ulang versi 2
#
# Input:
#   06-output/film-silent.mp4   (render HyperFrames, belum ada audio)
#   06-output/film.mp4          (nama lama, masih didukung)
#   06-output/film-final.mp4    (untuk finalisasi ulang tanpa render)
#   04-audio/narasi-rapi.wav
#   04-audio/words.json         (jumlah kata untuk riwayat)
#
# Output:
#   06-output/film-final.mp4            (nama lama dipertahankan: QA + laporan)
#   06-output/<slug>-v<N>.mp4           hardlink/copy dari film-final, tanpa re-encode
#   06-output/<slug>-v<N>-phone.mp4     720×1280, H.264 CRF 23, AAC 128k, faststart
#   06-output/cover.jpg                 1080×1920
#   06-output/caption.txt               (draft, edit sebelum posting)
#   06-output/qa/loudness.txt           (ringkasan loudness: target, pass 1, hasil)
#   riwayat.md                          satu baris versi (production root)
#
# Versi (P2-1):
#   VERSION di job.env mematok nomor versi. Tanpa VERSION, nomor naik dari
#   versi terakhir di riwayat.md (mulai 1). VERSION eksplisit bersifat
#   idempoten: finalisasi ulang menimpa output versi itu dan memperbarui
#   baris riwayat yang sama, bukan menambah baris baru.
#
#   Env opsional:
#     RIWAYAT_CATATAN   isi kolom "Perubahan" (default: finalisasi)
#
# TODO (belum diimplementasikan):
#   - `--clean-master`: master tanpa caption/audio untuk arsip. Belum ada
#     sumber clean dari overlay, jadi jangan dibuat dulu.
#   - `<slug>-v<N>-nomusic.mp4`: hanya kalau ada musik (P2-3). Selama jalur
#     musik belum ada, file ini tidak dibuat dan itu bukan kegagalan.
#   - Musik/SFX belum masuk mix; jangan menambahkannya di sini.
#
# Loudness:
#   Pass 1  analisis: loudnorm print_format=json, baca measured_I/TP/LRA/thresh.
#   Pass 2  terapkan: loudnorm linear=true dengan nilai terukur + alimiter.
#   Setelah mux hasil diukur ulang dengan ebur128 (I dan true peak). Kalau di
#   luar toleransi, dicoba sekali lagi dengan limiter 0.79; kalau masih gagal,
#   skrip berhenti dengan ERROR (tidak pernah lolos diam-diam).
#
#   Catatan: loudnorm hanya benar-benar linear kalau gain yang dibutuhkan
#   masih muat di bawah TP target. Kalau measured_TP sumber sudah di atas
#   target (narasi ini ~0 dBTP), ffmpeg jatuh ke mode Dynamic dan limiter
#   alimiter yang menahan puncak. Mode yang dipakai dicatat di loudness.txt.
#
# Override lewat env (opsional):
#   LOUDNESS_I    target integrated loudness, LUFS   (default -16)
#   LOUDNESS_TP   target true peak, dBTP             (default -1.5)
#   LOUDNESS_LRA  target loudness range, LU          (default 11)
#   LIMITER       batas alimiter linear, 0..1        (default 0.84 ≈ -1.5 dBFS)
#
# Render senyap dihapus setelah mux berhasil supaya tidak ada video
# tanpa suara yang tertinggal dan dikira hasil final.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/lib.sh"
ROOT="$(production_root)"
OUT="$ROOT/06-output"
SILENT="$OUT/film-silent.mp4"
LEGACY="$OUT/film.mp4"
AUDIO="$ROOT/04-audio/narasi-rapi.wav"
FINAL="$OUT/film-final.mp4"
COVER="$OUT/cover.jpg"
CAPTION="$OUT/caption.txt"
NASKAH="$ROOT/01-riset/naskah.txt"
SLUG="$(basename "$ROOT")"

# Angka dari job.env lewat scripts/jobcfg.py. Jangan hardcode FPS/durasi
# di skrip ini: job.env adalah satu sumbernya.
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
echo "→ job.env: FPS ${CFG_FPS}, DUR ${CFG_DUR}s, ${CFG_FRAMES} frame"

# Versi untuk finalisasi ini: VERSION (env/job.env) atau riwayat terakhir + 1.
VERSI="$("$PYTHON" "$SCRIPT_DIR/jobcfg.py" --production "$ROOT" \
  --versi-berikut | tr -d '[:space:]')"
if [[ ! "$VERSI" =~ ^[1-9][0-9]*$ ]]; then
  echo "ERROR: versi tidak valid: '${VERSI}'. Cek VERSION di job.env." >&2
  exit 1
fi
MAIN_V="$OUT/${SLUG}-v${VERSI}.mp4"
PHONE="$OUT/${SLUG}-v${VERSI}-phone.mp4"
NOMUSIC="$OUT/${SLUG}-v${VERSI}-nomusic.mp4"
echo "→ versi: v${VERSI} (${SLUG}-v${VERSI}.mp4)"

TARGET_I="${LOUDNESS_I:--16}"
TARGET_TP="${LOUDNESS_TP:--1.5}"
TARGET_LRA="${LOUDNESS_LRA:-11}"
LIMITER="${LIMITER:-0.84}"
TOL_I=0.5

QA_DIR="$OUT/qa"
LOUDNESS_REPORT="$QA_DIR/loudness.txt"

# Nama lama (film.mp4) masih diterima supaya skrip tidak pecah.
CLEANUP_SOURCE=0
if [[ -f "$SILENT" ]]; then
  FILM="$SILENT"
  CLEANUP_SOURCE=1
elif [[ -f "$LEGACY" ]]; then
  FILM="$LEGACY"
  CLEANUP_SOURCE=1
  echo "ℹ️  Memakai nama lama: 06-output/film.mp4"
elif [[ -f "$FINAL" ]]; then
  # Finalisasi ulang (misal caption/cover berubah) tanpa render ulang.
  FILM="$FINAL"
  echo "ℹ️  Render senyap tidak ada — memakai video dari film-final.mp4."
else
  echo "ERROR: render HyperFrames belum ada di $OUT." >&2
  echo "Jalankan dulu: python run.py --only 7" >&2
  echo "atau: cd 05-overlay && npx hyperframes render -o ../06-output/film-silent.mp4" >&2
  exit 1
fi

# Selalu mux ke file sementara: kalau verifikasi loudness gagal, film-final.mp4
# lama (kalau ada) tidak tertimpa file yang belum lolos.
OUTPUT="$OUT/.film-final.tmp.mp4"
TMP_ANALYZE="$OUT/.loudnorm-pass1.log"
TMP_MUXLOG="$OUT/.loudnorm-mux.log"
TMP_EBUR="$OUT/.loudnorm-ebur128.log"
TMP_PHONE="$OUT/.${SLUG}-v${VERSI}-phone.tmp.mp4"
trap 'rm -f "$OUT/.film-final.tmp.mp4" "$TMP_ANALYZE" "$TMP_MUXLOG" "$TMP_EBUR" "$TMP_PHONE"' EXIT

# ------------------------------------------------------------
# Util parsing
# ------------------------------------------------------------

# Ambil blok JSON terakhir di log: dari '{' terakhir sampai '}' terakhir.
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

# Ambil nilai string dari JSON satu baris per key ("key" : "value").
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

# Ukur file dengan ebur128, tulis log, kembalikan "I LRA TP".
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

# Lulus kalau |I - target| <= 0.5 dan TP <= target.
loudness_ok() {
  awk -v i="$1" -v tp="$2" -v ti="$TARGET_I" -v ttp="$TARGET_TP" -v tol="$TOL_I" '
    BEGIN {
      d = i - ti; if (d < 0) d = -d
      exit !(d <= tol + 1e-9 && tp <= ttp + 1e-9)
    }'
}

# Tulis ringkasan loudness (dipakai untuk LULUS maupun GAGAL).
# Membaca: PASS2_NOTE, NORM_TYPE, RES_I, RES_LRA, RES_TP.
write_loudness_report() {
  local verdict="$1"
  mkdir -p "$QA_DIR"
  {
    echo "# Loudness — film-final.mp4"
    echo "tanggal: $(date -Iseconds)"
    echo "target: I=${TARGET_I} LUFS (±${TOL_I}), TP<=${TARGET_TP} dBTP, LRA=${TARGET_LRA}"
    echo "pass1: measured_I=${MEASURED_I:-?} measured_TP=${MEASURED_TP:-?} measured_LRA=${MEASURED_LRA:-?} measured_thresh=${MEASURED_THRESH:-?} offset=${OFFSET:-?}"
    echo "pass2: ${PASS2_NOTE} / mode=${NORM_TYPE}"
    echo "hasil akhir: I=${RES_I} LUFS, TP=${RES_TP} dBTP, LRA=${RES_LRA} LU"
    echo "verdict: ${verdict}"
  } > "$LOUDNESS_REPORT"
}

# ------------------------------------------------------------
# 1. Mux audio: loudnorm dua pass + limiter + verifikasi
# ------------------------------------------------------------
DUR_FILM=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$FILM")

# Peringatan (bukan kegagalan): film dan job.env seharusnya sama panjang.
if awk -v f="$DUR_FILM" -v d="$CFG_DUR" \
     'BEGIN { x = f - d; if (x < 0) x = -x; exit !(x > 0.5) }'; then
  echo "  ⚠️  Durasi film ${DUR_FILM}s beda >0.5s dari job.env DUR ${CFG_DUR}s."
  echo "      Cek words.json dan plate; jangan menambal dengan asumsi."
fi

if [[ -f "$AUDIO" ]]; then
  echo "→ Mux audio narasi (loudnorm dua pass)"

  DUR_AUDIO=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$AUDIO")

  echo "  Film:  ${DUR_FILM}s"
  echo "  Audio: ${DUR_AUDIO}s"

  if awk -v f="$DUR_FILM" -v a="$DUR_AUDIO" \
       'BEGIN { d = f - a; if (d < 0) d = -d; exit !(d > 0.5) }'; then
    echo "  ⚠️  Selisih > 0.5s. Plat dan narasi seharusnya sama panjang."
    echo "      Render ulang plat setelah narasi final (tahap 2 → 3 → 4)."
  fi

  # ---- Pass 1: analisis ----
  echo "  → Pass 1: analisis loudnorm"
  if ! ffmpeg -hide_banner -nostats -i "$AUDIO" \
    -af "loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=${TARGET_LRA}:print_format=json" \
    -f null - > /dev/null 2>"$TMP_ANALYZE"; then
    echo "  ⚠️  Analisis loudnorm pass 1 gagal — fallback satu pass + limiter." >&2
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
    echo "  ⚠️  JSON pass 1 tidak lengkap — fallback loudnorm satu pass + limiter." >&2
  fi

  # ---- Pass 2: terapkan ----
  build_filter() {
    local limiter="$1" vol_db="${2:-}"
    local ln
    if [[ -n "$MEASURED_I" ]]; then
      ln="loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=${TARGET_LRA}"
      ln+=":measured_I=${MEASURED_I}:measured_TP=${MEASURED_TP}"
      ln+=":measured_LRA=${MEASURED_LRA}:measured_thresh=${MEASURED_THRESH}"
      ln+=":offset=${OFFSET}:linear=true:print_format=summary"
    else
      ln="loudnorm=I=${TARGET_I}:TP=${TARGET_TP}:LRA=${TARGET_LRA}:print_format=summary"
    fi
    if [[ -n "$vol_db" ]]; then
      ln+=",volume=${vol_db}dB"
    fi
    # level=false: jangan naikkan lagi gain setelah limiting.
    ln+=",alimiter=limit=${limiter}:attack=5:release=50:level=false,apad"
    printf '%s' "$ln"
  }

  mux_audio() {
    local filter="$1"
    if ! ffmpeg -y -v info \
      -i "$FILM" \
      -i "$AUDIO" \
      -map 0:v:0 -map 1:a:0 \
      -c:v copy \
      -c:a aac -b:a 192k -ar 48000 \
      -af "$filter" \
      -shortest \
      "$OUTPUT" 2>"$TMP_MUXLOG"; then
      echo "ERROR: ffmpeg gagal mux audio. Log terakhir:" >&2
      tail -n 20 "$TMP_MUXLOG" >&2
      exit 1
    fi
  }

  FILTER=$(build_filter "$LIMITER")
  PASS2_NOTE="percobaan 1: limiter ${LIMITER}"

  echo "  → Pass 2: terapkan loudnorm + limiter ${LIMITER}"
  mux_audio "$FILTER"

  # Jangan pernah bilang selesai kalau audio-nya tidak benar-benar ada.
  if ! ffprobe -v error -select_streams a:0 \
       -show_entries stream=codec_name -of csv=p=0 "$OUTPUT" | grep -q .; then
    echo "ERROR: $OUTPUT tidak punya stream audio. Mux gagal." >&2
    exit 1
  fi

  read -r RES_I RES_LRA RES_TP < <(measure_ebur128 "$OUTPUT")
  NORM_TYPE=$(grep -i "Normalization Type:" "$TMP_MUXLOG" | tail -n 1 | sed 's/.*: *//' || true)
  [[ -z "$NORM_TYPE" ]] && NORM_TYPE="tidak diketahui"

  echo "    hasil I ${RES_I} LUFS / TP ${RES_TP} dBTP"

  # ---- Retry sekali kalau di luar toleransi ----
  if ! loudness_ok "$RES_I" "$RES_TP"; then
    echo "  ⚠️  Di luar toleransi (target I ${TARGET_I} ±${TOL_I}, TP ≤ ${TARGET_TP})."
    echo "      Coba ulang dengan limiter 0.79 + offset kecil."

    # Koreksi kecil ke target I, dibatasi ±(0.5 naik / 2.0 turun).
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
    mux_audio "$FILTER"

    read -r RES_I RES_LRA RES_TP < <(measure_ebur128 "$OUTPUT")
    NORM_TYPE=$(grep -i "Normalization Type:" "$TMP_MUXLOG" | tail -n 1 | sed 's/.*: *//' || true)
    [[ -z "$NORM_TYPE" ]] && NORM_TYPE="tidak diketahui"
    PASS2_NOTE="percobaan 1: limiter ${LIMITER}; percobaan 2: limiter 0.79, volume ${VOL_ARG:-0} dB"

    echo "    hasil I ${RES_I} LUFS / TP ${RES_TP} dBTP"

    if ! loudness_ok "$RES_I" "$RES_TP"; then
      write_loudness_report "GAGAL"
      echo "ERROR: loudness masih di luar target setelah 2 percobaan." >&2
      echo "  I=${RES_I} LUFS (target ${TARGET_I} ±${TOL_I})" >&2
      echo "  TP=${RES_TP} dBTP (target ≤ ${TARGET_TP})" >&2
      echo "  Detail: $LOUDNESS_REPORT" >&2
      exit 1
    fi
  fi

  VERDICT="LULUS"

  # ---- Ringkasan loudness ----
  write_loudness_report "$VERDICT"

  echo "  Target: I ${TARGET_I} ±${TOL_I} LUFS, TP ≤ ${TARGET_TP} dBTP"
  echo "  Hasil : I ${RES_I} LUFS, TP ${RES_TP} dBTP, LRA ${RES_LRA} LU — ${VERDICT}"
  echo "  Ringkasan: $LOUDNESS_REPORT"

  mv -f "$OUTPUT" "$FINAL"

  # Hapus render senyap supaya tidak ada file tanpa suara di folder output.
  if [[ "$CLEANUP_SOURCE" == "1" && "${KEEP_SILENT:-0}" != "1" ]]; then
    rm -f "$SILENT" "$LEGACY"
  fi
else
  echo "ERROR: $AUDIO tidak ada — tidak bisa membuat video bersuara." >&2
  echo "Jalankan dulu: python run.py --only 2 --skip-tts" >&2
  exit 1
fi

# ------------------------------------------------------------
# 2. Cover
# ------------------------------------------------------------
FRAME_TIME="${COVER_TIME:-1.5}"
# Film pendek (mode tes) tidak punya detik 1.5; ambil tengahnya.
if awk -v f="$DUR_FILM" -v t="$FRAME_TIME" 'BEGIN { exit !(f < t) }'; then
  FRAME_TIME=$(awk -v f="$DUR_FILM" 'BEGIN { printf "%.3f", f / 2 }')
fi

echo "→ Cover dari frame @ ${FRAME_TIME}s"
ffmpeg -y -v error \
  -ss "$FRAME_TIME" -i "$FINAL" \
  -frames:v 1 -q:v 2 \
  "$COVER"

# ------------------------------------------------------------
# 3. Caption draft
# ------------------------------------------------------------
CAPTION_SRC="$ROOT/01-riset/caption.txt"
if [[ -f "$CAPTION_SRC" ]]; then
  cp "$CAPTION_SRC" "$CAPTION"
  echo "→ Caption dari 01-riset/caption.txt"
elif [[ -f "$NASKAH" ]]; then
  {
    cat "$NASKAH"
    echo
    echo
    echo "Mau dibedah apa lagi? 👇"
    echo
    echo "#kitabedah #bedahproduk #fyp"
  } > "$CAPTION"
  echo "→ Caption draft: $CAPTION (edit dulu sebelum posting)"
fi

# ------------------------------------------------------------
# 4. Output ber-versi + riwayat
# ------------------------------------------------------------
DUR_FINAL=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$FINAL")

echo "→ Versi utama: $(basename "$MAIN_V")"
if ln -f "$FINAL" "$MAIN_V" 2>/dev/null; then
  echo "  hardlink dari film-final (tanpa re-encode)"
else
  cp -p "$FINAL" "$MAIN_V"
  echo "  ⚠️  hardlink gagal; salinan dibuat (tanpa re-encode)"
fi

echo "→ Phone 720×1280 (H.264 CRF 23, AAC 128k, faststart)"
if ! ffmpeg -y -v error -nostdin \
  -i "$FINAL" \
  -map 0:v:0 -map 0:a:0 \
  -vf "scale=720:1280:flags=lanczos" \
  -c:v libx264 -preset medium -crf 23 -profile:v high -pix_fmt yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:a aac -b:a 128k \
  -movflags +faststart \
  "$TMP_PHONE"; then
  echo "ERROR: transcode phone gagal." >&2
  exit 1
fi
mv -f "$TMP_PHONE" "$PHONE"

DUR_PHONE=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$PHONE")
if awk -v a="$DUR_FINAL" -v b="$DUR_PHONE" \
     'BEGIN { d = a - b; if (d < 0) d = -d; exit !(d > 0.10) }'; then
  echo "  ⚠️  Durasi phone ${DUR_PHONE}s beda >0.10s dari final ${DUR_FINAL}s."
fi

# -nomusic hanya berlaku kalau ada musik. Jalur musik belum ada (P2-3),
# jadi jangan membuat file palsu yang isinya sama dengan versi utama.
musik_ada() {
  local dir="$ROOT/05-overlay/assets/music"
  [[ -f "$ROOT/05-overlay/assets/musik.json" ]] && return 0
  [[ -d "$dir" ]] || return 1
  compgen -G "$dir/*.mp3" > /dev/null && return 0
  compgen -G "$dir/*.wav" > /dev/null && return 0
  compgen -G "$dir/*.m4a" > /dev/null && return 0
  compgen -G "$dir/*.flac" > /dev/null && return 0
  compgen -G "$dir/*.ogg" > /dev/null && return 0
  return 1
}
OUTPUT_LIST="film-final.mp4, $(basename "$MAIN_V"), $(basename "$PHONE"), cover.jpg, caption.txt"
if musik_ada; then
  echo "i️  Musik terdeteksi, tetapi pemisahan -nomusic belum ada (P2-3)."
  echo "    File $(basename "$NOMUSIC") tidak dibuat."
else
  echo "i️  Tanpa musik: $(basename "$NOMUSIC") tidak applicable."
fi

echo "→ Riwayat v${VERSI}"
"$PYTHON" "$SCRIPT_DIR/riwayat.py" \
  --production "$ROOT" \
  --versi "$VERSI" \
  --durasi "$DUR_FINAL" \
  --perubahan "${RIWAYAT_CATATAN:-finalisasi}" \
  --output "$OUTPUT_LIST" \
  --catatan "I=${RES_I} LUFS, TP=${RES_TP} dBTP; phone 720x1280" \
  --template "$SCRIPT_DIR/../template/riwayat.md.example"

# ------------------------------------------------------------
# 5. Laporan
# ------------------------------------------------------------
echo ""
echo "✅ Selesai — film versi v${VERSI}:"
ls -lh "$FINAL" "$MAIN_V" "$PHONE" "$COVER" | awk '{print "   " $9 " — " $5}'
echo ""
echo "Cek sebelum posting:"
echo "   - Tonton sampai habis, dua kali"
echo "   - Pastikan tidak ada angka yang salah"
echo "   - Edit caption.txt (hook + CTA + hashtag)"
echo "   - Bandingkan dengan film sebelumnya di umur yang sama"
