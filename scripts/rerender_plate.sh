#!/usr/bin/env bash
# rerender_plate.sh — render ulang sebagian frame + cek control frame
#
# Pakai (dari folder produksi):
#   bash ../../scripts/rerender_plate.sh --range 420-480
#   bash ../../scripts/rerender_plate.sh --range 420-480 --range 900-930
#   bash ../../scripts/rerender_plate.sh --range 420-480 --dry-run
#
# Untuk setiap rentang A–B:
#   1. Salin frame A-1 dan B+1 (kalau ada) ke 03-plate.control/ sebagai
#      baseline LAMA.
#   2. Panggil 02_render_plate.sh --range A-B (frame di rentang diarsipkan
#      dulu ke 03-plate.old/).
#   3. Render ulang frame kontrol dengan scene yang sekarang, lalu bandingkan
#      dengan baseline. Kalau mean absolute difference > ambang (default 6),
#      scene berubah di luar rentang: frame lain di plate kemungkinan basi.
#
# Script ini TIDAK encode dan TIDAK menghapus frame kontrol. Control frame
# yang berubah tetap ditulis ke 03-plate supaya bisa dilihat; baseline lama
# ada di 03-plate.control/.
#
# Opsi:
#   --range A-B      Rentang yang dirender ulang. Boleh diulang.
#   --threshold N    Ambang MAD control frame, 0–255 (default 6).
#   --dry-run        Cetak rencana dan teruskan --dry-run ke 02; tidak render.
#   --force          Teruskan ke 02 (izinkan render penuh non-interaktif).
#   -h, --help       Bantuan.
#
# Exit: 0 control sama, 2 control berubah, 1 error input/render.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"
THRESHOLD="${CONTROL_THRESHOLD:-6}"
DRY_RUN=0
FORCE=0
RANGES=()

usage() {
  sed -n '2,29p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --range)
      [[ $# -ge 2 ]] || { echo "ERROR: --range butuh nilai A-B." >&2; exit 1; }
      RANGES+=("$2"); shift 2 ;;
    --range=*) RANGES+=("${1#--range=}"); shift ;;
    --threshold)
      [[ $# -ge 2 ]] || { echo "ERROR: --threshold butuh angka." >&2; exit 1; }
      THRESHOLD="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --force) FORCE=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "ERROR: opsi tidak dikenal: $1" >&2; exit 1 ;;
    *) echo "ERROR: argumen tidak dikenal: $1 (pakai --range A-B)" >&2; exit 1 ;;
  esac
done

if [[ ${#RANGES[@]} -eq 0 ]]; then
  echo "ERROR: butuh minimal satu --range A-B." >&2
  echo "Contoh: bash ../../scripts/rerender_plate.sh --range 420-480" >&2
  exit 1
fi
if [[ ! "$THRESHOLD" =~ ^[0-9]+([.][0-9]+)?$ ]]; then
  echo "ERROR: --threshold harus angka (mis. 6 atau 4.5)." >&2
  exit 1
fi

ROOT="$(production_root)"
OUT_DIR="$ROOT/03-plate"
CONTROL_DIR="$ROOT/03-plate.control"

if [[ ! -d "$OUT_DIR" ]]; then
  echo "ERROR: $OUT_DIR tidak ada. Render plat dulu." >&2
  exit 1
fi

PY="$SCRIPT_DIR/../.venv/bin/python"
[[ -x "$PY" ]] || PY="${PYTHON:-python3}"

frame_path() { printf '%s/f_%04d.png' "$OUT_DIR" "$1"; }
control_path() { printf '%s/f_%04d.before.png' "$CONTROL_DIR" "$1"; }

# Nomor frame minimum/maksimum yang ada di plate (untuk membatasi control).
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
  echo "ERROR: tidak ada frame f_*.png di $OUT_DIR" >&2
  exit 1
fi

# Validasi rentang dan kumpulkan control frame (unik, urut).
declare -A CONTROL_SEEN=()
CONTROL_FRAMES=()
for range in "${RANGES[@]}"; do
  if [[ ! "$range" =~ ^([0-9]+)-([0-9]+)$ ]]; then
    echo "ERROR: --range harus berbentuk A-B: $range" >&2
    exit 1
  fi
  a=$((10#${BASH_REMATCH[1]}))
  b=$((10#${BASH_REMATCH[2]}))
  if (( a < 1 || b < a )); then
    echo "ERROR: rentang tidak valid: $range" >&2
    exit 1
  fi
  for candidate in $((a - 1)) $((b + 1)); do
    if (( candidate < FIRST_ON_DISK || candidate > LAST_ON_DISK )); then
      echo "⚠️  Control f_$(printf '%04d' "$candidate") tidak ada (di luar plate $FIRST_ON_DISK–$LAST_ON_DISK), dilewati."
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
    echo "  [dry-run] render ulang $range"
  done
  echo "  [dry-run] control: ${CONTROL_FRAMES[*]:-(tidak ada)}"
  if (( ${#CONTROL_FRAMES[@]} > 0 )); then
    echo "  [dry-run] salin baseline ke $CONTROL_DIR/f_XXXX.before.png"
    echo "  [dry-run] setelah render, bandingkan MAD dengan ambang $THRESHOLD"
  fi
  for range in "${RANGES[@]}"; do
    MGP_PRODUCTION="$ROOT" bash "$SCRIPT_DIR/02_render_plate.sh" --range "$range" --dry-run
  done
  exit 0
fi

mkdir -p "$CONTROL_DIR"

# 1. Simpan baseline lama sebelum 02 menyentuh apa pun.
for num in "${CONTROL_FRAMES[@]}"; do
  src=$(frame_path "$num")
  if [[ ! -f "$src" ]]; then
    echo "⚠️  Control f_$(printf '%04d' "$num") tidak ada, dilewati."
    continue
  fi
  cp -f "$src" "$(control_path "$num")"
  echo "→ Baseline control: f_$(printf '%04d' "$num") → $(control_path "$num")"
done

# 2. Render rentang yang diminta.
for range in "${RANGES[@]}"; do
  echo ""
  echo "→ Memanggil 02_render_plate.sh --range $range"
  EXTRA=()
  (( FORCE )) && EXTRA+=(--force)
  MGP_PRODUCTION="$ROOT" bash "$SCRIPT_DIR/02_render_plate.sh" --range "$range" "${EXTRA[@]+"${EXTRA[@]}"}"
done

# 3. Render ulang control dengan scene sekarang, lalu bandingkan.
if (( ${#CONTROL_FRAMES[@]} == 0 )); then
  echo "→ Tidak ada control frame; tidak ada yang dibandingkan."
  exit 0
fi

BLEND="$ROOT/02-blender/scene.blend"
if [[ ! -f "$BLEND" ]]; then
  echo "ERROR: $BLEND tidak ada; tidak bisa render control." >&2
  exit 1
fi

echo ""
echo "→ Render control frame dengan scene sekarang"
for num in "${CONTROL_FRAMES[@]}"; do
  blender -b "$BLEND" -o "$OUT_DIR/f_####" -F PNG --enable-autoexec -f "$num" >/dev/null
done

CHANGED=0
for num in "${CONTROL_FRAMES[@]}"; do
  old=$(control_path "$num")
  new=$(frame_path "$num")
  if [[ ! -f "$old" || ! -f "$new" ]]; then
    echo "⚠️  Control f_$(printf '%04d' "$num"): file lama/baru tidak lengkap (lama=$( [[ -f $old ]] && echo ada || echo tidak ), baru=$( [[ -f $new ]] && echo ada || echo tidak ))"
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
except Exception as exc:  # noqa: BLE001 - laporkan, jangan sembunyikan
    print(f"ERROR: {exc}", file=sys.stderr)
    raise SystemExit(1)
PY
  ) || {
    echo "ERROR: gagal membandingkan f_$(printf '%04d' "$num")." >&2
    exit 1
  }
  verdict="sama"
  if awk -v a="$mad" -v b="$THRESHOLD" 'BEGIN { exit !(a > b) }'; then
    verdict="BERUBAH"
    CHANGED=1
  fi
  printf '   f_%04d  MAD %7s  (ambang %s)  %s\n' "$num" "$mad" "$THRESHOLD" "$verdict"
done

echo ""
if (( CHANGED )); then
  echo "PERINGATAN: control frame berubah." >&2
  echo "Scene sekarang tidak menghasilkan frame lama yang sama di luar rentang." >&2
  echo "Artinya frame lain di 03-plate kemungkinan basi — jangan encode sebelum" >&2
  echo "memeriksa 03-plate.control/ dan memutuskan render penuh." >&2
  exit 2
fi

echo "✅ Control frame sama (MAD ≤ $THRESHOLD). Partial rerender aman dilanjutkan."
echo "Langkah berikutnya: bash ../../scripts/03_encode_plate.sh"
exit 0
