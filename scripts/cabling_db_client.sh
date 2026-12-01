#!/usr/bin/env bash
# Simple client for the cabling DB API (components/cabling_api) - add or
# remove a module, or export the DB, over HTTP with just an API key. No SSH
# login to the central instance needed.
#
# Reads CABLING_DB_API_URL and CABLING_DB_API_KEY from config/paths.conf.
#
# Usage:
#   cabling_db_client.sh add --section TBPX --layer 2 --ring 3 --ladder 5 \
#     --module-serial SERIAL --chip-efuse e0 e1 e2 e3
#   cabling_db_client.sh add --section TFPX --layer 2 --ring 3 --plus-z \
#     --module-serial SERIAL --chip-efuse e0 e1 e2 e3
#   cabling_db_client.sh remove --section TBPX --layer 2 --ring 3 --ladder 5
#   cabling_db_client.sh export [--section TBPX]   # all three if omitted
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/lib/common.sh"

require_var CABLING_DB_API_URL
require_var CABLING_DB_API_KEY

usage() {
  cat <<'EOF'
Usage:
  cabling_db_client.sh add --section S --layer L --ring R (--ladder N | --plus-z) \
    --module-serial SERIAL --chip-efuse E0 [E1 ...]
  cabling_db_client.sh remove --section S --layer L --ring R (--ladder N | --plus-z)
  cabling_db_client.sh export [--section S]
EOF
}

ACTION="${1:-}"
shift || true
[[ -n "${ACTION}" ]] || { usage >&2; exit 1; }

SECTION="" LAYER="" RING="" LADDER="" PLUS_Z=0 SERIAL="" EFUSES=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --section) SECTION="$2"; shift 2 ;;
    --layer) LAYER="$2"; shift 2 ;;
    --ring) RING="$2"; shift 2 ;;
    --ladder) LADDER="$2"; shift 2 ;;
    --plus-z) PLUS_Z=1; shift ;;
    --module-serial) SERIAL="$2"; shift 2 ;;
    --chip-efuse) shift; while [[ $# -gt 0 && "$1" != --* ]]; do EFUSES+=("$1"); shift; done ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 1 ;;
  esac
done

json_position() {
  local body="\"section\":\"${SECTION}\",\"layer\":${LAYER},\"ring\":${RING}"
  if [[ "${PLUS_Z}" == "1" ]]; then
    body="${body},\"plus_z\":true"
  else
    body="${body},\"ladder\":${LADDER}"
  fi
  echo "${body}"
}

case "${ACTION}" in
  add)
    [[ -n "${SECTION}" && -n "${LAYER}" && -n "${RING}" && -n "${SERIAL}" && ${#EFUSES[@]} -gt 0 ]] || { usage >&2; exit 1; }
    EFUSE_JSON="$(printf '"%s",' "${EFUSES[@]}")"; EFUSE_JSON="[${EFUSE_JSON%,}]"
    BODY="{$(json_position),\"module_serial\":\"${SERIAL}\",\"chip_efuses\":${EFUSE_JSON}}"
    curl -sS -X POST "${CABLING_DB_API_URL}/modules" \
      -H "X-API-Key: ${CABLING_DB_API_KEY}" -H "Content-Type: application/json" \
      -d "${BODY}"
    echo
    ;;
  remove)
    [[ -n "${SECTION}" && -n "${LAYER}" && -n "${RING}" ]] || { usage >&2; exit 1; }
    BODY="{$(json_position)}"
    curl -sS -X DELETE "${CABLING_DB_API_URL}/modules" \
      -H "X-API-Key: ${CABLING_DB_API_KEY}" -H "Content-Type: application/json" \
      -d "${BODY}"
    echo
    ;;
  export)
    QS=""
    [[ -n "${SECTION}" ]] && QS="?section=${SECTION}"
    curl -sS "${CABLING_DB_API_URL}/export${QS}" -H "X-API-Key: ${CABLING_DB_API_KEY}"
    echo
    ;;
  *)
    usage >&2
    exit 1
    ;;
esac
