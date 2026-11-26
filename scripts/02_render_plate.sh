#!/usr/bin/env bash
# 02_render_plate.sh — render frame plat dari scene.blend
#
# Pakai (dari folder produksi):
#   bash ../../scripts/02_render_plate.sh                  # render penuh
#   bash ../../scripts/02_render_plate.sh --resume         # lanjutkan render terputus
#   bash ../../scripts/02_render_plate.sh --range 6-6      # render satu rentang saja
#   bash ../../scripts/02_render_plate.sh --dry-run ...    # cetak rencana, tidak render
#   bash ../../scripts/02_render_plate.sh 1 30             # cara lama = --range 1-30
#
# Opsi:
#   --resume      Lewati frame yang sudah ada, HANYA kalau manifest cocok:
#                 sha256 scene.blend + jumlah frame + fps + samples sama, dan
#                 plate tidak ditandai partial. Tanpa manifest = render penuh
#                 (dengan peringatan).
#   --range A-B   Render hanya frame A–B. Frame lama di rentang itu dipindah ke
#                 03-plate.old/<timestamp>/ sebelum render (tidak dihapus).
#   --dry-run     Cetak rencana: frame yang dirender, arsip, isi manifest.
#                 Tidak memindahkan frame, tidak merender, tidak menulis
#                 manifest. Metadata scene tetap dibaca lewat Blender.
#   --force       Izinkan render penuh non-interaktif saat hash scene berubah,
#                 dan izinkan --clean-old. Tanpa ini, perubahan hash di TTY
#                 minta konfirmasi; di non-TTY script berhenti dengan pesan.
#   --clean-old   Hapus frame lama, bukan arsipkan. Hanya berlaku bersama
#                 --force.
#   -h, --help    Bantuan.
#
# Manifest: 03-plate/manifest.json (ditulis atomik), berisi:
#   scene_sha256, frames, fps, samples, first, last, started_at, finished_at,
#   blender, mode ("full" | "range" | "resume"), partial, ranges.
#   partial=true berarti plate campuran (sebagian frame dari scene lama),
#   sehingga --resume berikutnya tidak boleh melompati frame.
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
POSITIONAL=()

usage() {
  sed -n '2,34p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --resume) RESUME=1; shift ;;
    --dry-run) DRY_RUN=1; shift ;;
    --force) FORCE=1; shift ;;
    --clean-old) CLEAN_OLD=1; shift ;;
    --range)
      [[ $# -ge 2 ]] || { echo "ERROR: --range butuh nilai A-B." >&2; exit 1; }
      RANGES+=("$2"); shift 2 ;;
    --range=*) RANGES+=("${1#--range=}"); shift ;;
    -h|--help) usage; exit 0 ;;
    --) shift; POSITIONAL+=("$@"); break ;;
    -*) echo "ERROR: opsi tidak dikenal: $1" >&2; exit 1 ;;
    *) POSITIONAL+=("$1"); shift ;;
  esac
done

# Cara lama: `02_render_plate.sh 1 30`.
if [[ ${#POSITIONAL[@]} -ge 2 ]]; then
  RANGES+=("${POSITIONAL[0]}-${POSITIONAL[1]}")
elif [[ ${#POSITIONAL[@]} -eq 1 ]]; then
  echo "ERROR: argumen posisi harus dua angka: START END." >&2
  exit 1
fi

if [[ ${#RANGES[@]} -gt 1 ]]; then
  echo "ERROR: hanya satu --range per pemanggilan." >&2
  echo "Untuk beberapa rentang sekaligus pakai: bash ../../scripts/rerender_plate.sh --range A-B --range C-D" >&2
  exit 1
fi
if [[ ${#RANGES[@]} -eq 1 && $RESUME -eq 1 ]]; then
  echo "ERROR: --range dan --resume tidak bisa dipakai bersama." >&2
  exit 1
fi

RANGE_A=""
RANGE_B=""
if [[ ${#RANGES[@]} -eq 1 ]]; then
  if [[ ! ${RANGES[0]} =~ ^([0-9]+)-([0-9]+)$ ]]; then
    echo "ERROR: --range harus berbentuk A-B, mis. 6-6 atau 120-240." >&2
    exit 1
  fi
  RANGE_A=$((10#${BASH_REMATCH[1]}))
  RANGE_B=$((10#${BASH_REMATCH[2]}))
  if (( RANGE_A < 1 || RANGE_B < RANGE_A )); then
    echo "ERROR: rentang tidak valid: $RANGE_A-$RANGE_B." >&2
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
    echo "⚠️  $BLEND tidak ada — dry-run lanjut tanpa metadata scene." >&2
  else
    echo "ERROR: $BLEND tidak ada." >&2
    echo "Jalankan dulu: blender -b --python ../../scripts/01_scene_template.py" >&2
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

# Baca first/last/fps/samples dari scene.blend lewat satu load Blender.
# Mengembalikan 1 kalau metadata tidak bisa dibaca.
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

# Manifest cocok kalau hash, frame count, fps, dan samples sama, dan plate
# tidak ditandai campuran.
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

# Pindahkan (bukan hapus) frame di rentang a–b ke folder arsip baru.
# a=0,b=999999999 berarti semua frame.
archive_range() {
  local a=$1 b=$2 dest moved=0 f name num
  dest=$(next_archive_dir)
  if (( DRY_RUN )); then
    echo "  [dry-run] arsipkan frame $a–$b ke $dest/"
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
    echo "→ $moved frame lama diarsipkan ke $dest/"
  fi
}

delete_range() {
  local a=$1 b=$2 f name num deleted=0
  if (( DRY_RUN )); then
    echo "  [dry-run] hapus frame $a–$b (--clean-old)"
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
    echo "→ $deleted frame lama dihapus (--clean-old --force)"
  fi
}

confirm_or_die() {
  local pesan=$1 jawab
  if (( FORCE )); then
    return 0
  fi
  if [[ -t 0 ]]; then
    read -r -p "$pesan [y/N] " jawab
    if [[ "$jawab" == "y" || "$jawab" == "Y" ]]; then
      return 0
    fi
    echo "Dibatalkan." >&2
    exit 1
  fi
  echo "ERROR: $pesan" >&2
  echo "Jalankan ulang dengan --force untuk melanjutkan tanpa prompt," >&2
  echo "atau pakai --range A-B kalau hanya ingin merender sebagian." >&2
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
    echo "  [dry-run] tulis $MANIFEST:"
    echo "    scene_sha256=$SCENE_SHA frames=$FRAMES fps=$FPS samples=$SAMPLES"
    echo "    first=$FIRST last=$LAST mode=$mode partial=$partial"
    return 0
  fi
  cat >"$MANIFEST_TMP" <<JSON
{
  "scene_sha256": "$SCENE_SHA",
  "frames": $FRAMES,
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
  echo "→ Render semua frame ($FIRST–$LAST, ${FRAMES} frame, ${FPS}fps, ${SAMPLES} samples)"
  if (( ! DRY_RUN )); then
    blender -b "$BLEND" -o "$OUT_DIR/f_####" -F PNG --enable-autoexec -a
  else
    echo "  [dry-run] blender -b scene.blend -o 03-plate/f_#### -F PNG -a"
  fi
  write_manifest "full" "false" "$started"
}

render_one_range() {
  local a=$1 b=$2 started=$3
  echo "→ Render frame $a–$b"
  if (( ! DRY_RUN )); then
    blender -b "$BLEND" -o "$OUT_DIR/f_####" -F PNG --enable-autoexec -s "$a" -e "$b" -a
  else
    echo "  [dry-run] blender -b scene.blend -o 03-plate/f_#### -F PNG -s $a -e $b -a"
  fi
  echo "  (manifest ditulis setelah render selesai)"
}

# ---------------------------------------------------------------
# Metadata scene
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
  echo "⚠️  Metadata scene tidak terbaca; memakai nilai manifest lama." >&2
else
  echo "⚠️  Metadata scene tidak terbaca (blender/scene.blend tidak tersedia)." >&2
  echo "    Nilai frame/fps/samples di manifest akan 0/30/0." >&2
fi

if ! [[ "$FIRST" =~ ^[0-9]+$ && "$LAST" =~ ^[0-9]+$ && "$FPS" =~ ^[0-9]+$ ]]; then
  echo "ERROR: metadata scene tidak valid (first=$FIRST last=$LAST fps=$FPS)." >&2
  exit 1
fi
FRAMES=$((LAST - FIRST + 1))
(( FRAMES > 0 )) || FRAMES=0

EXISTING=$(count_existing)
echo "→ Scene: ${FRAMES} frame (${FIRST}–${LAST}), ${FPS}fps, ${SAMPLES} samples"
echo "   sha256: ${SCENE_SHA:-'(tidak ada)'}"
echo "   frame di 03-plate: $EXISTING"

# ---------------------------------------------------------------
# Mode: range
# ---------------------------------------------------------------
if [[ -n "$RANGE_A" ]]; then
  if (( FRAMES > 0 && (RANGE_A < FIRST || RANGE_B > LAST) )); then
    echo "⚠️  Rentang $RANGE_A–$RANGE_B di luar frame scene ($FIRST–$LAST)." >&2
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
    echo "   Frame lama di rentang akan dihapus (--clean-old --force)."
  else
    echo "   Frame lama di rentang diarsipkan ke 03-plate.old/ dulu."
  fi
  if (( CLEAN_OLD )); then
    if (( ! FORCE )); then
      echo "ERROR: --clean-old butuh --force (supaya tidak ada penghapusan tak sengaja)." >&2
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
    echo "⚠️  Plate jadi campuran: frame di luar $RANGE_A–$RANGE_B berasal dari scene lama." >&2
    echo "    Jangan encode sebelum render penuh kalau scene memang berubah." >&2
  fi

  write_manifest "range" "$PARTIAL" "$STARTED" "[[$RANGE_A, $RANGE_B]]"

  if (( ! DRY_RUN )); then
    COUNT=$(count_existing)
    echo ""
    echo "✅ Selesai. $COUNT frame di $OUT_DIR"
    echo "Langkah berikutnya:"
    echo "  bash ../../scripts/rerender_plate.sh --range $RANGE_A-$RANGE_B   # kalau perlu kontrol"
    echo "  bash ../../scripts/03_encode_plate.sh"
  fi
  exit 0
fi

# ---------------------------------------------------------------
# Mode: resume
# ---------------------------------------------------------------
if (( RESUME )); then
  if [[ ! -f "$MANIFEST" ]]; then
    echo "⚠️  --resume: manifest tidak ada di $MANIFEST." >&2
    echo "    Tidak bisa memastikan frame lama cocok; render penuh." >&2
    STARTED=$(now_iso)
    if (( EXISTING > 0 )); then
      archive_range 0 999999999
    fi
    render_full "$STARTED"
    if (( ! DRY_RUN )); then
      echo ""
      echo "✅ Selesai. $(count_existing) frame di $OUT_DIR"
    fi
    exit 0
  fi

  if ! manifest_matches; then
    MH=$(manifest_get scene_sha256 || true)
    echo "⚠️  --resume tidak bisa dipakai: manifest tidak cocok." >&2
    echo "    manifest : sha=${MH:0:12} frames=$(manifest_get frames || true) fps=$(manifest_get fps || true) samples=$(manifest_get samples || true) partial=$(manifest_get partial || true)" >&2
    echo "    sekarang : sha=${SCENE_SHA:0:12} frames=$FRAMES fps=$FPS samples=$SAMPLES" >&2
    if [[ "$MH" != "$SCENE_SHA" ]]; then
      confirm_or_die "Scene berubah (hash berbeda). Render penuh dan arsipkan frame lama?"
    fi
    STARTED=$(now_iso)
    if (( EXISTING > 0 )); then
      archive_range 0 999999999
    fi
    render_full "$STARTED"
    if (( ! DRY_RUN )); then
      echo ""
      echo "✅ Selesai. $(count_existing) frame di $OUT_DIR"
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
    echo "✅ Resume: semua $FRAMES frame sudah ada dan manifest cocok. Tidak ada yang dirender."
    if (( ! DRY_RUN )); then
      # Segarkan finished_at supaya jelas kapan terakhir diperiksa.
      write_manifest "resume" "false" "$STARTED"
    fi
    exit 0
  fi

  echo "→ Mode: resume — ${#MISSING[@]} frame hilang dari $FRAMES"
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
  echo "   rentang yang dirender: ${RUNS[*]}"

  for run in "${RUNS[@]}"; do
    a=${run%-*}
    b=${run#*-}
    render_one_range "$a" "$b" "$STARTED"
  done

  if (( ! DRY_RUN )); then
    COUNT=$(count_existing)
    if (( COUNT < FRAMES )); then
      echo "⚠️  Masih ada frame hilang: $COUNT/$FRAMES. Jalankan --resume lagi." >&2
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
# Mode: render penuh
# ---------------------------------------------------------------
echo "→ Mode: render penuh"
if (( EXISTING > 0 )); then
  if (( CLEAN_OLD )) && (( ! FORCE )); then
    echo "ERROR: --clean-old butuh --force (supaya tidak ada penghapusan tak sengaja)." >&2
    exit 1
  fi
  if (( CLEAN_OLD )); then
    AKSI_LAMA="dihapus (--clean-old --force)"
  else
    AKSI_LAMA="diarsipkan ke 03-plate.old/ (tidak dihapus)"
  fi
  if [[ -f "$MANIFEST" ]]; then
    MH=$(manifest_get scene_sha256 || true)
    if [[ "$MH" != "$SCENE_SHA" ]]; then
      echo "⚠️  scene.blend berubah sejak render terakhir." >&2
      echo "    lama: ${MH:0:12}…  baru: ${SCENE_SHA:0:12}…" >&2
      echo "    Frame lama akan $AKSI_LAMA." >&2
      confirm_or_die "Render penuh ulang? $EXISTING frame lama akan $AKSI_LAMA."
    else
      echo "→ Hash scene sama dengan manifest; frame lama tetap diarsipkan sebelum render."
    fi
  else
    echo "⚠️  Manifest tidak ada; status frame lama tidak diketahui." >&2
    echo "    Frame lama akan $AKSI_LAMA." >&2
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
  echo "✅ Selesai. $COUNT frame di $OUT_DIR"
  echo ""
  echo "Langkah berikutnya:"
  echo "  .venv/bin/python ../../scripts/qa_frames.py --production ."
  echo "  bash ../../scripts/03_encode_plate.sh"
fi
