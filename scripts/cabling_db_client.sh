#!/usr/bin/env bash
# Simple client for the cabling DB API (components/cabling_api) - add or
# remove a module, or export the DB, over HTTP with just an API key. No SSH
# login to the central instance needed.
#
# Reads CABLING_DB_API_URL and CABLING_DB_API_KEY from config/paths.conf.
#
# Usage:
#   cabling_db_client.sh                                     # interactive, same prompts as add_module.sh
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
  cabling_db_client.sh                                                        # interactive
  cabling_db_client.sh add --section S --layer L --ring R (--ladder N | --plus-z) \
    --module-serial SERIAL --chip-efuse E0 [E1 ...]
  cabling_db_client.sh remove --section S --layer L --ring R (--ladder N | --plus-z)
  cabling_db_client.sh export [--section S]
EOF
}

json_position() {
  # json_position <section> <layer> <ring> <ladder-or-empty> <plus_z 0/1>
  local body="\"section\":\"$1\",\"layer\":$2,\"ring\":$3"
  if [[ "$5" == "1" ]]; then
    body="${body},\"plus_z\":true"
  else
    body="${body},\"ladder\":$4"
  fi
  echo "${body}"
}

json_get() {
  # json_get <field> - reads a JSON object from stdin
  python3 -c "import json,sys; v=json.load(sys.stdin).get('$1'); print('' if v is None else v)"
}

print_result() {
  # print_result - reads an add/remove JSON response from stdin, prints it
  # readably instead of as one escaped JSON line
  python3 -c '
import json, sys
d = json.load(sys.stdin)
if "error" in d:
    print("Error:", d["error"])
    sys.exit(1)
print("Done." if d.get("ok") else "Failed.")
if d.get("stdout", "").strip():
    print()
    print(d["stdout"].rstrip())
if d.get("stderr", "").strip():
    print()
    print("--- stderr ---")
    print(d["stderr"].rstrip())
sys.exit(0 if d.get("ok") else 1)
'
}

lookup_position() {
  # lookup_position <section> <layer> <ring> <ladder-or-empty> <plus_z 0/1>
  local qs="section=$1&layer=$2&ring=$3"
  if [[ "$5" == "1" ]]; then qs="${qs}&plus_z=true"; else qs="${qs}&ladder=$4"; fi
  curl -sS "${CABLING_DB_API_URL}/position?${qs}" -H "X-API-Key: ${CABLING_DB_API_KEY}"
}

interactive() {
  echo "=== Observed module tool ==="
  echo

  local action
  read -rp "Add or remove an observed module? [add/remove]: " action
  while [[ "${action}" != "add" && "${action}" != "remove" ]]; do
    read -rp "  Please type 'add' or 'remove': " action
  done

  local section
  read -rp "Section (TBPX/TFPX/TEPX): " section
  section="${section^^}"
  while [[ "${section}" != "TBPX" && "${section}" != "TFPX" && "${section}" != "TEPX" ]]; do
    echo "  Must be TBPX, TFPX, or TEPX."
    read -rp "Section (TBPX/TFPX/TEPX): " section
    section="${section^^}"
  done

  local layer_label="Layer"
  [[ "${section}" == "TBPX" ]] || layer_label="Disk"
  local layer ring ladder="" plus_z=0
  read -rp "${layer_label} number: " layer
  read -rp "Ring number: " ring

  if [[ "${section}" == "TBPX" ]]; then
    read -rp "Ladder (phi/rod position): " ladder
  else
    local end
    read -rp "Which end? (+z/-z): " end
    [[ "${end}" == +* ]] && plus_z=1
  fi

  local position
  position="$(lookup_position "${section}" "${layer}" "${ring}" "${ladder}" "${plus_z}")"
  local placement_key exists
  placement_key="$(echo "${position}" | json_get placement_key)"
  exists="$(echo "${position}" | json_get exists)"
  echo
  echo "  Computed placement_key: ${placement_key}"

  if [[ "${exists}" != "True" ]]; then
    echo "  No theoretical device exists at that position."
    exit 1
  fi
  local device_type chip_count
  device_type="$(echo "${position}" | json_get device_type)"
  chip_count="$(echo "${position}" | json_get chip_count)"
  echo "  Found: ${device_type} (${chip_count} chip$([[ "${chip_count}" != "1" ]] && echo s))"
  echo

  if [[ "${action}" == "add" ]]; then
    local serial efuses=()
    read -rp "Module serial number: " serial
    for ((i = 0; i < chip_count; i++)); do
      local efuse
      read -rp "  chip${i} efuse: " efuse
      efuses+=("${efuse}")
    done

    echo
    echo "About to add:"
    echo "  placement_key : ${placement_key}"
    echo "  module_serial : ${serial}"
    for i in "${!efuses[@]}"; do
      echo "  chip${i} efuse   : ${efuses[$i]}"
    done
    local confirm
    read -rp $'\nCommit this? [y/n]: ' confirm
    [[ "${confirm}" == "y" ]] || { echo "Aborted, nothing written."; exit 1; }

    local efuse_json
    efuse_json="$(printf '"%s",' "${efuses[@]}")"; efuse_json="[${efuse_json%,}]"
    local body="{$(json_position "${section}" "${layer}" "${ring}" "${ladder}" "${plus_z}"),\"module_serial\":\"${serial}\",\"chip_efuses\":${efuse_json}}"
    echo
    curl -sS -X POST "${CABLING_DB_API_URL}/modules" \
      -H "X-API-Key: ${CABLING_DB_API_KEY}" -H "Content-Type: application/json" -d "${body}" | print_result
  else
    local confirm
    read -rp "Remove this? [y/n]: " confirm
    [[ "${confirm}" == "y" ]] || { echo "Aborted, nothing removed."; exit 1; }
    local body="{$(json_position "${section}" "${layer}" "${ring}" "${ladder}" "${plus_z}")}"
    echo
    curl -sS -X DELETE "${CABLING_DB_API_URL}/modules" \
      -H "X-API-Key: ${CABLING_DB_API_KEY}" -H "Content-Type: application/json" -d "${body}" | print_result
  fi
}

if [[ $# -eq 0 ]]; then
  interactive
  exit 0
fi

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

case "${ACTION}" in
  add)
    [[ -n "${SECTION}" && -n "${LAYER}" && -n "${RING}" && -n "${SERIAL}" && ${#EFUSES[@]} -gt 0 ]] || { usage >&2; exit 1; }
    EFUSE_JSON="$(printf '"%s",' "${EFUSES[@]}")"; EFUSE_JSON="[${EFUSE_JSON%,}]"
    BODY="{$(json_position "${SECTION}" "${LAYER}" "${RING}" "${LADDER}" "${PLUS_Z}"),\"module_serial\":\"${SERIAL}\",\"chip_efuses\":${EFUSE_JSON}}"
    curl -sS -X POST "${CABLING_DB_API_URL}/modules" \
      -H "X-API-Key: ${CABLING_DB_API_KEY}" -H "Content-Type: application/json" \
      -d "${BODY}" | print_result
    ;;
  remove)
    [[ -n "${SECTION}" && -n "${LAYER}" && -n "${RING}" ]] || { usage >&2; exit 1; }
    BODY="{$(json_position "${SECTION}" "${LAYER}" "${RING}" "${LADDER}" "${PLUS_Z}")}"
    curl -sS -X DELETE "${CABLING_DB_API_URL}/modules" \
      -H "X-API-Key: ${CABLING_DB_API_KEY}" -H "Content-Type: application/json" \
      -d "${BODY}" | print_result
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
