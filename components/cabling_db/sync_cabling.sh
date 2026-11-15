#!/usr/bin/env bash
# Pull the cabling DB export and regenerate the shared geometry YAML, on a
# timer. dashboards/shared_config/sync_dashboards.py (started by
# dashboards/shared_config/run_sync.sh) notices the YAML change on its own
# and republishes to all three dashboards plus the 3D panel - this script's
# only job is keeping the YAML current.
#
# Works in two modes, picked automatically from config/paths.conf:
#   - CABLING_DB_HOST empty  -> the cabling DB and export.py tooling are on
#     this same machine (CABLING_DB_EXPORT_DIR is a local path).
#   - CABLING_DB_HOST set    -> an SSH alias/hostname (passwordless, from
#     ~/.ssh/config) for a separate machine that hosts the cabling DB;
#     CABLING_DB_EXPORT_DIR is a path on THAT machine.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

require_var CABLING_DB_EXPORT_DIR

GEOMETRY_SCRIPT="${STACK_ROOT}/dashboards/shared_config/geometry_from_cabling_db.py"
LOCK_FILE="${ROOT_DIR}/cabling_sync.lock"
LOG_FILE="${ROOT_DIR}/cabling_sync.log"
INTERVAL="${CABLING_SYNC_INTERVAL:-60}"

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
  if [[ -n "${CABLING_DB_HOST:-}" ]]; then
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
exec flock -n "${LOCK_FILE}" bash -c "$(declare -f run_once_local run_once_remote run_once main_loop); INTERVAL='${INTERVAL}'; ROOT_DIR='${ROOT_DIR}'; GEOMETRY_SCRIPT='${GEOMETRY_SCRIPT}'; CABLING_DB_HOST='${CABLING_DB_HOST:-}'; CABLING_DB_EXPORT_DIR='${CABLING_DB_EXPORT_DIR}'; main_loop" >> "${LOG_FILE}" 2>&1
