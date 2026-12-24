#!/usr/bin/env bash
# check_secrets.sh — lightweight secret scanner for this repo.
#
# Scans tracked files (default), staged files (--staged), or every file on
# disk (--all). No Python/Node dependencies; uses `rg`, then `git grep`,
# then `grep -R` as fallback.
#
# Usage:
#   bash scripts/check_secrets.sh
#   bash scripts/check_secrets.sh --staged
#   bash scripts/check_secrets.sh --all
#   bash scripts/check_secrets.sh --all --root /path/other/folder
#   bash scripts/check_secrets.sh --help
#
# Exit: 0 = clean, 1 = findings, 2 = misuse.
#
# Pre-commit hook (OPTIONAL — NOT installed automatically by this script):
#   printf '%s\n' '#!/bin/sh' \
#     'exec bash scripts/check_secrets.sh --staged' > .git/hooks/pre-commit
#   chmod +x .git/hooks/pre-commit
# Remove it again with: rm .git/hooks/pre-commit
#
# Notes:
# - `.env` (global TTS/machine config) is never scanned; only reported as an
#   ignored file when it exists. `.env.example` is scanned (it must not hold a
#   real key).
# - `tts/openrouter/api-key` is legacy, no longer used by the pipeline. It is
#   never scanned; if it exists, the script only reports that the file exists
#   and is (hopefully) ignored; its contents are not printed.
# - Findings are printed as file:line + pattern name + first 8 masked
#   characters. The full token is never shown.
# - Allowlisted placeholders: sk-contoh, xxxx, {...}, <...>, example,
#   dummy, test, heygen/..., the public Fish Audio Toren voice ID, values
#   starting with `$` (env reference), and values that still contain an
#   ellipsis (`...`) as in documentation.
# - Allowlist matching uses word boundaries, so `sk-dummy0000...` IS still
#   reported; only standalone `dummy`/`example`/`test` are treated as
#   placeholders.
# - Lock files, third-party minified bundles (*.min.js), and binaries are
#   skipped. Those are not places for production secrets, and their contents
#   cause false positives.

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
      [ $# -gt 0 ] || die "--root needs a folder argument"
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
      die "unknown argument: $1 (see --help)"
      ;;
  esac
  shift
done

[ -d "$ROOT" ] || die "folder not found: $ROOT"
ROOT="$(cd "$ROOT" && pwd)" || die "cannot enter $ROOT"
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
  die "--staged needs a git folder (use --all for a plain folder)"
fi
if [ "$STAGED" -eq 0 ] && [ "$ALL" -eq 0 ] && [ "$IS_GIT" -ne 1 ]; then
  die "not a git folder; use --all to scan every file"
fi

# --- file list -------------------------------------------------------------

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
    .env|*/.env) return 0 ;;
    tts/openrouter/api-key) return 0 ;;
    *.mp4|*.wav|*.png|*.jpg|*.jpeg|*.blend|*.blend1) return 0 ;;
    *.mp3|*.webm|*.mov|*.gif|*.ico|*.woff|*.woff2|*.ttf|*.otf) return 0 ;;
    # Lock files and third-party minified bundles: not a source of secrets.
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

# --- patterns --------------------------------------------------------------

LABELS=(
  "sk- (>=20 characters)"
  "OPENROUTER_API_KEY value"
  "Authorization: Bearer"
  "api_key/api-key = value"
  "long token >=32 (non-lock)"
  "GitHub token ghp_"
  "AWS access key AKIA"
  "PEM private key"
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

# Capture group holding the secret value for each pattern.
TOKEN_GROUPS=( 2 1 1 1 2 1 1 1 )

# --- allowlist -------------------------------------------------------------

is_placeholder() {
  local v="$1"
  local low

  [ -n "$v" ] || return 0
  low="$(printf '%s' "$v" | tr '[:upper:]' '[:lower:]')"

  # Environment reference, template, or value not filled in yet.
  case "$low" in
    '$'*) return 0 ;;
    *xxxx*) return 0 ;;
    *'...'*|*"…"*) return 0 ;;
    *'{'*|*'}'*|*'<'*|*'>'*) return 0 ;;
    *heygen/*) return 0 ;;
    *248cf6d6ff744c2ba09d379de5c118ae*) return 0 ;;
    sk-contoh|sk-contoh[-_]*) return 0 ;;
  esac

  # example/dummy/test/contoh/placeholder as whole words, not token prefixes.
  if printf '%s' "$low" | grep -Eq '(^|[^a-z0-9])(example|dummy|test|contoh|placeholder)([^a-z0-9]|$)'; then
    return 0
  fi

  return 1
}

# --- search engine ---------------------------------------------------------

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

# --- scan ------------------------------------------------------------------

FINDINGS=0
HIT_FILES=0
SEEN=""
SEENFILES=""

if [ "$FILE_COUNT" -eq 0 ]; then
  echo "Clean: no files to scan."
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

    # Re-check in the shell to pull out the matching value.
    [[ $content =~ $re ]] || continue
    tok="${BASH_REMATCH[$grp]}"
    [ -n "$tok" ] || continue

    # Long tokens: drop CamelCase identifiers (e.g. OpenAPI schema names),
    # then require a mix of letters+digits or all lowercase (hex/base32).
    if [ "$label" = "long token >=32 (non-lock)" ]; then
      [[ $tok =~ ^[A-Z][a-z]+([A-Z][a-z0-9]+)+$ ]] && continue
      [[ $tok =~ [A-Za-z] ]] || continue
      if [[ ! $tok =~ [0-9] ]]; then
        [[ $tok =~ ^[a-z]+$ ]] || continue
      fi
      # A bare checksum (32/40/64 hex chars) is an integrity value, not a
      # credential. models.json and the SFX manifest store these on purpose.
      [[ $tok =~ ^[0-9a-f]{32}$ || $tok =~ ^[0-9a-f]{40}$ \
         || $tok =~ ^[0-9a-f]{64}$ ]] && continue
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

    printf 'FINDING  %s:%s  [%s]  %s (%d characters)\n' \
      "$file" "$lineno" "$label" "$(mask "$tok")" "${#tok}"
  done < <(search "$re")
done

# --- local env files -------------------------------------------------------

ENVFILE=".env"
if [ -f "$ROOT/$ENVFILE" ]; then
  if [ "$IS_GIT" -eq 1 ] && git -C "$ROOT" check-ignore -q "$ENVFILE" 2>/dev/null; then
    echo "INFO: $ENVFILE exists and is ignored (contents not scanned)." >&2
  else
    echo "WARNING: $ENVFILE exists and is NOT ignored; do not commit this file." >&2
  fi
fi

# --- local key file (legacy) ------------------------------------------------

KEYFILE="tts/openrouter/api-key"
if [ -f "$ROOT/$KEYFILE" ]; then
  if [ "$IS_GIT" -eq 1 ] && git -C "$ROOT" check-ignore -q "$KEYFILE" 2>/dev/null; then
    echo "INFO: $KEYFILE exists and is ignored (legacy, no longer used by the pipeline; contents not scanned)." >&2
  else
    echo "WARNING: $KEYFILE exists and is NOT ignored; do not commit this file." >&2
  fi
fi

# --- summary ---------------------------------------------------------------

if [ "$FINDINGS" -gt 0 ]; then
  echo ""
  echo "FAIL: $FINDINGS findings in $HIT_FILES files. Remove the secret from those files,"
  echo "replace it with a placeholder, and do not commit the value."
  exit 1
fi

echo "Clean: no secrets detected ($FILE_COUNT files checked)."
exit 0
