# lib.sh — util bersama untuk script shell pipeline.
#
# Script dijalankan dari folder produksi (run.py melakukan ini), atau dengan
# MGP_PRODUCTION=production/<judul>.

production_root() {
  local p="${MGP_PRODUCTION:-$PWD}"

  if [[ ! -d "$p/01-research" || ! -d "$p/05-overlay" ]]; then
    echo "ERROR: folder produksi tidak ditemukan di $p" >&2
    echo "Jalankan dari production/<judul>, atau set MGP_PRODUCTION." >&2
    return 1
  fi

  (cd "$p" && pwd)
}
