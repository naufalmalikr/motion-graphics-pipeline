#!/usr/bin/env bash
# 06_finalize.sh — mux audio, buat cover, siapkan caption
#
# Pakai (dari folder produksi):
#   bash ../../scripts/06_finalize.sh
#
# Input:
#   06-output/film-silent.mp4   (render HyperFrames, belum ada audio)
#   06-output/film.mp4          (nama lama, masih didukung)
#   04-audio/narasi-rapi.wav
#
# Output:
#   06-output/film-final.mp4    (dengan audio — ini file yang diposting)
#   06-output/cover.jpg
#   06-output/caption.txt       (draft, edit sebelum posting)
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

# Kalau sumbernya film-final.mp4, tulis ke file sementara dulu supaya
# ffmpeg tidak membaca dan menimpa file yang sama.
if [[ "$FILM" == "$FINAL" ]]; then
  OUTPUT="$OUT/.film-final.tmp.mp4"
else
  OUTPUT="$FINAL"
fi
trap 'rm -f "$OUT/.film-final.tmp.mp4"' EXIT

# ------------------------------------------------------------
# 1. Mux audio
# ------------------------------------------------------------
DUR_FILM=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$FILM")

if [[ -f "$AUDIO" ]]; then
  echo "→ Mux audio narasi"

  DUR_AUDIO=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$AUDIO")

  echo "  Film:  ${DUR_FILM}s"
  echo "  Audio: ${DUR_AUDIO}s"

  if awk -v f="$DUR_FILM" -v a="$DUR_AUDIO" \
       'BEGIN { d = f - a; if (d < 0) d = -d; exit !(d > 0.5) }'; then
    echo "  ⚠️  Selisih > 0.5s. Plat dan narasi seharusnya sama panjang."
    echo "      Render ulang plat setelah narasi final (tahap 2 → 3 → 4)."
  fi

  ffmpeg -y -v warning \
    -i "$FILM" \
    -i "$AUDIO" \
    -map 0:v:0 -map 1:a:0 \
    -c:v copy \
    -c:a aac -b:a 192k -ar 48000 \
    -af "loudnorm=I=-16:TP=-1.5:LRA=11,apad" \
    -shortest \
    "$OUTPUT"

  # Jangan pernah bilang selesai kalau audio-nya tidak benar-benar ada.
  if ! ffprobe -v error -select_streams a:0 \
       -show_entries stream=codec_name -of csv=p=0 "$OUTPUT" | grep -q .; then
    echo "ERROR: $OUTPUT tidak punya stream audio. Mux gagal." >&2
    exit 1
  fi

  if [[ "$OUTPUT" != "$FINAL" ]]; then
    mv -f "$OUTPUT" "$FINAL"
  fi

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
# 4. Laporan
# ------------------------------------------------------------
echo ""
echo "✅ Selesai — video bersuara:"
ls -lh "$FINAL" "$COVER" | awk '{print "   " $9 " — " $5}'
echo ""
echo "Cek sebelum posting:"
echo "   - Tonton sampai habis, dua kali"
echo "   - Pastikan tidak ada angka yang salah"
echo "   - Edit caption.txt (hook + CTA + hashtag)"
echo "   - Bandingkan dengan film sebelumnya di umur yang sama"
