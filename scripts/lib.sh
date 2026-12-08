# lib.sh — shared helpers for the pipeline shell scripts.
#
# Scripts run from the production folder (run.py does this), or with
# MGP_PRODUCTION=production/<slug>.

production_root() {
  local p="${MGP_PRODUCTION:-$PWD}"

  if [[ ! -d "$p/01-research" || ! -d "$p/05-overlay" ]]; then
    echo "ERROR: production folder not found at $p" >&2
    echo "Run from production/<slug>, or set MGP_PRODUCTION." >&2
    return 1
  fi

  (cd "$p" && pwd)
}

# load_machine_env — copy CHROME and PORT from the repo-root `.env`.
#
# Only those two machine keys are loaded, and only when the variable is not
# already set in the environment (a shell value wins). Empty values are
# ignored so `CHROME=` in a copied `.env.example` cannot erase a real path.
# TTS keys are intentionally not loaded into shell stages.
load_machine_env() {
  local root file line key value
  root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
  file="$root/.env"
  [[ -f "$file" ]] || return 0

  while IFS= read -r line || [[ -n "$line" ]]; do
    line="${line%$'\r'}"
    # Trim leading whitespace; skip blanks and comments.
    line="${line#"${line%%[![:space:]]*}"}"
    [[ -z "$line" || "$line" == \#* ]] && continue
    [[ "$line" == export[[:space:]]* ]] && line="${line#export }"
    [[ "$line" == *=* ]] || continue

    key="${line%%=*}"
    value="${line#*=}"
    key="${key//[[:space:]]/}"
    case "$key" in
      CHROME|PORT) ;;
      *) continue ;;
    esac

    # Trim whitespace around the value, then matching quotes.
    value="${value#"${value%%[![:space:]]*}"}"
    value="${value%"${value##*[![:space:]]}"}"
    if [[ ${#value} -ge 2 && ${value:0:1} == "${value: -1}" \
          && ( ${value:0:1} == '"' || ${value:0:1} == "'" ) ]]; then
      value="${value:1:${#value}-2}"
    fi
    [[ -n "$value" ]] || continue

    if [[ -z "${!key:-}" ]]; then
      export "$key=$value"
    fi
  done < "$file"
}

load_machine_env
