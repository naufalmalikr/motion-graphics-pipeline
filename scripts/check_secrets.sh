#!/usr/bin/env bash
# check_secrets.sh — pemindai rahasia ringan untuk repo ini.
#
# Memindai file tracked (default), file staged (--staged), atau semua file di
# disk (--all). Tanpa dependensi Python/Node; memakai `rg`, lalu `git grep`,
# lalu `grep -R` sebagai fallback.
#
# Pemakaian:
#   bash scripts/check_secrets.sh
#   bash scripts/check_secrets.sh --staged
#   bash scripts/check_secrets.sh --all
#   bash scripts/check_secrets.sh --all --root /path/folder/lain
#   bash scripts/check_secrets.sh --help
#
# Exit: 0 = bersih, 1 = ada temuan, 2 = salah pemakaian.
#
# Pre-commit hook (OPSIONAL — TIDAK dipasang otomatis oleh script ini):
#   printf '%s\n' '#!/bin/sh' \
#     'exec bash scripts/check_secrets.sh --staged' > .git/hooks/pre-commit
#   chmod +x .git/hooks/pre-commit
# Hapus lagi dengan: rm .git/hooks/pre-commit
#
# Catatan:
# - `tts/openrouter/api-key` tidak pernah dipindai. Kalau ada, script hanya
#   memberitahu bahwa file itu ada dan (semoga) di-ignore; isinya tidak dicetak.
# - Temuan dicetak sebagai file:line + nama pola + 8 karakter pertama yang
#   disamarkan. Token penuh tidak pernah ditampilkan.
# - Placeholder yang di-allowlist: sk-contoh, xxxx, {...}, <...>, example,
#   dummy, test, heygen/..., nilai yang diawali `$` (referensi env), dan nilai
#   yang masih mengandung elipsis (`...`) seperti di dokumentasi.
# - Pencocokan allowlist memakai batas kata, jadi `sk-dummy0000...` TETAP
#   dilaporkan; hanya `dummy`/`example`/`test` yang berdiri sendiri yang
#   dianggap placeholder.
# - File lock, bundle minified pihak ketiga (*.min.js), dan biner dilewati.
#   File itu bukan tempat rahasia produksi, dan isinya bikin false positive.

set -uo pipefail

ROOT="$PWD"
ALL=0
STAGED=0

usage() {
  sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'
}

die() {
  echo "ERROR: $*" >&2
  exit 2
}

while [ $# -gt 0 ]; do
  case "$1" in
    --all)    ALL=1 ;;
    --staged) STAGED=1 ;;
    --root)
      shift
      [ $# -gt 0 ] || die "--root butuh argumen folder"
      ROOT="$1"
      ;;
    --root=*)
      ROOT="${1#--root=}"
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "argumen tidak dikenal: $1 (lihat --help)"
      ;;
  esac
  shift
done

[ -d "$ROOT" ] || die "folder tidak ditemukan: $ROOT"
ROOT="$(cd "$ROOT" && pwd)" || die "tidak bisa masuk ke $ROOT"
SELF="$(cd "$(dirname "$0")" && pwd)/$(basename "$0")"
SELF_REL=""
case "$SELF" in
  "$ROOT"/*) SELF_REL="${SELF#"$ROOT"/}" ;;
esac

IS_GIT=0
if git -C "$ROOT" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  IS_GIT=1
fi

if [ "$STAGED" -eq 1 ] && [ "$IS_GIT" -ne 1 ]; then
  die "--staged butuh folder git (pakai --all untuk folder biasa)"
fi
if [ "$STAGED" -eq 0 ] && [ "$ALL" -eq 0 ] && [ "$IS_GIT" -ne 1 ]; then
  die "bukan folder git; pakai --all untuk memindai semua file"
fi

# --- daftar file -----------------------------------------------------------

is_ignored() {
  local p="$1"

  case "$p" in
    .git|.git/*|*/.git|*/.git/*) return 0 ;;
    .venv|.venv/*|*/.venv|*/.venv/*) return 0 ;;
    node_modules|node_modules/*|*/node_modules/*) return 0 ;;
    dist|dist/*|*/dist/*) return 0 ;;
    production/*/06-output/*) return 0 ;;
    */05-overlay/.hyperframes/*) return 0 ;;
    improvement-plan.md|*/improvement-plan.md) return 0 ;;
    tts/openrouter/api-key) return 0 ;;
    *.mp4|*.wav|*.png|*.jpg|*.jpeg|*.blend|*.blend1) return 0 ;;
    *.mp3|*.webm|*.mov|*.gif|*.ico|*.woff|*.woff2|*.ttf|*.otf) return 0 ;;
    # Lock file dan bundle minified pihak ketiga: bukan sumber rahasia.
    *.lock|*.lock.*|package-lock.json|pnpm-lock.yaml|yarn.lock|*.min.js) return 0 ;;
  esac
  return 1
}

FILES=()
FILE_COUNT=0

add_file() {
  local f="$1"
  f="${f#./}"
  [ -n "$f" ] || return 0
  [ "$f" = "$SELF_REL" ] && return 0
  is_ignored "$f" && return 0
  [ -f "$ROOT/$f" ] || return 0
  FILES+=("$f")
  FILE_COUNT=$((FILE_COUNT + 1))
}

if [ "$STAGED" -eq 1 ]; then
  while IFS= read -r f; do
    add_file "$f"
  done < <(git -C "$ROOT" diff --cached --name-only --diff-filter=ACMR 2>/dev/null)
elif [ "$ALL" -eq 1 ]; then
  while IFS= read -r f; do
    add_file "$f"
  done < <(cd "$ROOT" && find . \
    \( -name .git -o -name .venv -o -name node_modules -o -name dist -o -name .hyperframes \) -prune -o \
    -type f -print 2>/dev/null)
else
  while IFS= read -r f; do
    add_file "$f"
  done < <(git -C "$ROOT" ls-files 2>/dev/null)
fi

# --- pola ------------------------------------------------------------------

LABELS=(
  "sk- (>=20 karakter)"
  "nilai OPENROUTER_API_KEY"
  "Authorization: Bearer"
  "api_key/api-key = nilai"
  "token panjang >=32 (non-lock)"
  "GitHub token ghp_"
  "AWS access key AKIA"
  "private key PEM"
)

REGEXES=(
  '(^|[^A-Za-z0-9_-])(sk-[A-Za-z0-9_-]{20,})'
  'OPENROUTER_API_KEY[[:space:]]*=[[:space:]]*([^[:space:]"'"'"']+)'
  'Authorization:[[:space:]]*Bearer[[:space:]]+([^[:space:]"'"'"']+)'
  'api[_-]?key[[:space:]]*[:=][[:space:]]*["'"'"']?([A-Za-z0-9_-]{16,})'
  '(^|[^A-Za-z0-9])([A-Za-z0-9]{32,})([^A-Za-z0-9]|$)'
  '(ghp_[A-Za-z0-9]{10,})'
  '(AKIA[A-Z0-9]{12,})'
  '(-----BEGIN [A-Z ]*PRIVATE KEY-----)'
)

# Grup tangkapan yang berisi nilai rahasia untuk tiap pola.
TOKEN_GROUPS=( 2 1 1 1 2 1 1 1 )

# --- allowlist -------------------------------------------------------------

is_placeholder() {
  local v="$1"
  local low

  [ -n "$v" ] || return 0
  low="$(printf '%s' "$v" | tr '[:upper:]' '[:lower:]')"

  # Referensi environment, template, atau nilai yang belum diisi.
  case "$low" in
    '$'*) return 0 ;;
    *xxxx*) return 0 ;;
    *'...'*|*"…"*) return 0 ;;
    *'{'*|*'}'*|*'<'*|*'>'*) return 0 ;;
    *heygen/*) return 0 ;;
    sk-contoh|sk-contoh[-_]*) return 0 ;;
  esac

  # example/dummy/test/contoh/placeholder sebagai kata utuh, bukan awalan token.
  if printf '%s' "$low" | grep -Eq '(^|[^a-z0-9])(example|dummy|test|contoh|placeholder)([^a-z0-9]|$)'; then
    return 0
  fi

  return 1
}

# --- mesin pencari ---------------------------------------------------------

USE_GIT_GREP=0
if [ "$IS_GIT" -eq 1 ] && { [ "$ALL" -eq 0 ]; }; then
  USE_GIT_GREP=1
fi

search() {
  local re="$1"

  [ "$FILE_COUNT" -gt 0 ] || return 0

  if command -v rg >/dev/null 2>&1; then
    ( cd "$ROOT" && rg -n --no-heading --with-filename --color never \
        --no-messages -e "$re" -- "${FILES[@]}" 2>/dev/null )
  elif [ "$USE_GIT_GREP" -eq 1 ]; then
    git -C "$ROOT" grep -n -I -E -e "$re" -- "${FILES[@]}" 2>/dev/null
  else
    ( cd "$ROOT" && grep -HnEI -e "$re" -- "${FILES[@]}" 2>/dev/null )
  fi
}

# --- pemindaian ------------------------------------------------------------

FINDINGS=0
HIT_FILES=0
SEEN=""
SEENFILES=""

if [ "$FILE_COUNT" -eq 0 ]; then
  echo "Bersih: tidak ada file untuk dipindai."
  exit 0
fi

mask() {
  local v="$1"
  if [ "${#v}" -le 8 ]; then
    printf '***'
  else
    printf '%s***' "${v:0:8}"
  fi
}

for i in "${!LABELS[@]}"; do
  label="${LABELS[$i]}"
  re="${REGEXES[$i]}"
  grp="${TOKEN_GROUPS[$i]}"

  while IFS= read -r hit; do
    [ -n "$hit" ] || continue
    file="${hit%%:*}"
    rest="${hit#*:}"
    lineno="${rest%%:*}"
    content="${rest#*:}"

    # Cek ulang di shell untuk mengambil nilai yang cocok.
    [[ $content =~ $re ]] || continue
    tok="${BASH_REMATCH[$grp]}"
    [ -n "$tok" ] || continue

    # Token panjang: buang identifier CamelCase (mis. nama skema OpenAPI),
    # lalu minta campuran huruf+angka atau huruf kecil semua (hex/base32).
    if [ "$label" = "token panjang >=32 (non-lock)" ]; then
      [[ $tok =~ ^[A-Z][a-z]+([A-Z][a-z0-9]+)+$ ]] && continue
      [[ $tok =~ [A-Za-z] ]] || continue
      if [[ ! $tok =~ [0-9] ]]; then
        [[ $tok =~ ^[a-z]+$ ]] || continue
      fi
    fi

    is_placeholder "$tok" && continue

    key="|$file:$lineno:$tok|"
    case "$SEEN" in *"$key"*) continue ;; esac
    SEEN="$SEEN$key"

    FINDINGS=$((FINDINGS + 1))
    case "$SEENFILES" in
      *"|$file|"*) ;;
      *) SEENFILES="$SEENFILES|$file|"; HIT_FILES=$((HIT_FILES + 1)) ;;
    esac

    printf 'TEMUAN  %s:%s  [%s]  %s (%d karakter)\n' \
      "$file" "$lineno" "$label" "$(mask "$tok")" "${#tok}"
  done < <(search "$re")
done

# --- file key lokal --------------------------------------------------------

KEYFILE="tts/openrouter/api-key"
if [ -f "$ROOT/$KEYFILE" ]; then
  if [ "$IS_GIT" -eq 1 ] && git -C "$ROOT" check-ignore -q "$KEYFILE" 2>/dev/null; then
    echo "INFO: $KEYFILE ada dan di-ignore (isi tidak dipindai)." >&2
  else
    echo "PERINGATAN: $KEYFILE ada dan TIDAK di-ignore; jangan commit file ini." >&2
  fi
fi

# --- ringkasan -------------------------------------------------------------

if [ "$FINDINGS" -gt 0 ]; then
  echo ""
  echo "GAGAL: $FINDINGS temuan di $HIT_FILES file. Hapus rahasia dari file itu,"
  echo "ganti dengan placeholder, dan jangan commit nilainya."
  exit 1
fi

echo "Bersih: tidak ada rahasia terdeteksi ($FILE_COUNT file diperiksa)."
exit 0
