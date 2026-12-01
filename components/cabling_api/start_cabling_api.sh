#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

if [[ "${CABLING_DB_API_ENABLED:-false}" != "true" ]]; then
  echo "Cabling DB API disabled (CABLING_DB_API_ENABLED is not 'true' in config/paths.conf). Skipping."
  exit 0
fi

require_var CABLING_DB_API_KEY
require_var CABLING_DB_POPULATE_DIR
require_var CABLING_DB_EXPORT_DIR

LOG_FILE="${ROOT_DIR}/cabling_api.log"
PID_FILE="${ROOT_DIR}/cabling_api.pid"

if [[ -f "${PID_FILE}" ]]; then
  EXISTING_PID="$(cat "${PID_FILE}")"
  if [[ "${EXISTING_PID}" =~ ^[0-9]+$ ]] && kill -0 "${EXISTING_PID}" 2>/dev/null; then
    echo "Cabling DB API is already running with PID ${EXISTING_PID}."
    exit 0
  fi
  rm -f "${PID_FILE}"
fi

cd "${ROOT_DIR}"
CABLING_DB_API_PORT="${CABLING_DB_API_PORT:-9097}" \
CABLING_DB_API_KEY="${CABLING_DB_API_KEY}" \
CABLING_DB_POPULATE_DIR="${CABLING_DB_POPULATE_DIR}" \
CABLING_DB_EXPORT_DIR="${CABLING_DB_EXPORT_DIR}" \
  nohup python3 "${ROOT_DIR}/server.py" >> "${LOG_FILE}" 2>&1 < /dev/null &

CABLING_API_PID=$!
echo "${CABLING_API_PID}" > "${PID_FILE}"
sleep 1

if ! kill -0 "${CABLING_API_PID}" 2>/dev/null; then
  echo "ERROR: Cabling DB API failed to start. Check ${LOG_FILE}." >&2
  rm -f "${PID_FILE}"
  exit 1
fi

echo "Cabling DB API started in the background."
echo "PID: ${CABLING_API_PID}"
echo "Listen: 0.0.0.0:${CABLING_DB_API_PORT:-9097}"
