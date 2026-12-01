#!/usr/bin/env bash
# Pull the cabling DB export and regenerate the shared geometry YAML, on a
# timer. dashboards/shared_config/sync_dashboards.py (started by
# dashboards/shared_config/run_sync.sh) notices the YAML change on its own
# and republishes to all three dashboards plus the 3D panel - this script's
# only job is keeping the YAML current.
#
# Works in three modes, picked automatically from config/paths.conf, in
# this order of preference:
#   - CABLING_DB_API_URL + CABLING_DB_API_KEY set -> the cabling DB API
#     (components/cabling_api) on whichever machine hosts the cabling DB.
#     No SSH needed at all - just the shared key.
#   - CABLING_DB_HOST set    -> an SSH alias/hostname (passwordless, from
#     ~/.ssh/config) for a separate machine that hosts the cabling DB;
#     CABLING_DB_EXPORT_DIR is a path on THAT machine.
#   - neither set            -> the cabling DB and export.py tooling are on
#     this same machine (CABLING_DB_EXPORT_DIR is a local path).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

if [[ -z "${CABLING_DB_API_URL:-}" || -z "${CABLING_DB_API_KEY:-}" ]]; then
  require_var CABLING_DB_EXPORT_DIR
fi

GEOMETRY_SCRIPT="${STACK_ROOT}/dashboards/shared_config/geometry_from_cabling_db.py"
LOCK_FILE="${ROOT_DIR}/cabling_sync.lock"
LOG_FILE="${ROOT_DIR}/cabling_sync.log"
INTERVAL="${CABLING_SYNC_INTERVAL:-60}"

run_once_api() {
  for section in TBPX TFPX TEPX; do
    curl -sS -f "${CABLING_DB_API_URL}/export?section=${section}" \
      -H "X-API-Key: ${CABLING_DB_API_KEY}" \
      | python3 -c "import json,sys; sys.stdout.write(json.load(sys.stdin)['${section}'])" \
      > "${ROOT_DIR}/${section}_export.csv"
  done
  python3 "${GEOMETRY_SCRIPT}" \
    "${ROOT_DIR}/TBPX_export.csv" "${ROOT_DIR}/TFPX_export.csv" "${ROOT_DIR}/TEPX_export.csv"
}

run_once_local() {
  (cd "${CABLING_DB_EXPORT_DIR}" && \
    python3 export.py --section TBPX csv/TBPX_export.csv && \
    python3 export.py --section TFPX csv/TFPX_export.csv && \
    python3 export.py --section TEPX csv/TEPX_export.csv)
  python3 "${GEOMETRY_SCRIPT}" \
    "${CABLING_DB_EXPORT_DIR}/csv/TBPX_export.csv" \
    "${CABLING_DB_EXPORT_DIR}/csv/TFPX_export.csv" \
    "${CABLING_DB_EXPORT_DIR}/csv/TEPX_export.csv"
}

run_once_remote() {
  ssh "${CABLING_DB_HOST}" "cd '${CABLING_DB_EXPORT_DIR}' && \
    python3 export.py --section TBPX csv/TBPX_export.csv && \
    python3 export.py --section TFPX csv/TFPX_export.csv && \
    python3 export.py --section TEPX csv/TEPX_export.csv"
  scp -q \
    "${CABLING_DB_HOST}:${CABLING_DB_EXPORT_DIR}/csv/TBPX_export.csv" \
    "${CABLING_DB_HOST}:${CABLING_DB_EXPORT_DIR}/csv/TFPX_export.csv" \
    "${CABLING_DB_HOST}:${CABLING_DB_EXPORT_DIR}/csv/TEPX_export.csv" \
    "${ROOT_DIR}/"
  python3 "${GEOMETRY_SCRIPT}" \
    "${ROOT_DIR}/TBPX_export.csv" "${ROOT_DIR}/TFPX_export.csv" "${ROOT_DIR}/TEPX_export.csv"
}

run_once() {
  if [[ -n "${CABLING_DB_API_URL:-}" && -n "${CABLING_DB_API_KEY:-}" ]]; then
    run_once_api
  elif [[ -n "${CABLING_DB_HOST:-}" ]]; then
    run_once_remote
  else
    run_once_local
  fi
}

main_loop() {
  while true; do
    if ! run_once; then
      echo "Cabling DB sync failed; retrying next interval." >&2
    fi
    sleep "${INTERVAL}"
  done
}

if [[ "${1:-}" == "--once" ]]; then
  run_once
  exit 0
fi

command -v flock >/dev/null 2>&1 || { echo "ERROR: flock not found (install util-linux's flock, e.g. 'brew install flock' on macOS)." >&2; exit 1; }
exec flock -n "${LOCK_FILE}" bash -c "$(declare -f run_once_api run_once_local run_once_remote run_once main_loop); INTERVAL='${INTERVAL}'; ROOT_DIR='${ROOT_DIR}'; GEOMETRY_SCRIPT='${GEOMETRY_SCRIPT}'; CABLING_DB_HOST='${CABLING_DB_HOST:-}'; CABLING_DB_EXPORT_DIR='${CABLING_DB_EXPORT_DIR:-}'; CABLING_DB_API_URL='${CABLING_DB_API_URL:-}'; CABLING_DB_API_KEY='${CABLING_DB_API_KEY:-}'; main_loop" >> "${LOG_FILE}" 2>&1
