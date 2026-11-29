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
