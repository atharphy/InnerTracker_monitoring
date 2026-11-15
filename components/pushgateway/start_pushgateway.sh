#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

if [[ "${PUSHGATEWAY_ENABLED:-false}" != "true" ]]; then
  echo "Pushgateway disabled (PUSHGATEWAY_ENABLED is not 'true' in config/paths.conf). Skipping."
  exit 0
fi

BIN="${ROOT_DIR}/pushgateway"
STORAGE_PATH="${ROOT_DIR}/data/pushgateway.data"
LOG_FILE="${ROOT_DIR}/pushgateway.log"
PID_FILE="${ROOT_DIR}/pushgateway.pid"

if [[ ! -x "${BIN}" ]]; then
  echo "ERROR: ${BIN} not found. Run bin/bootstrap.sh first." >&2
  exit 1
fi

if [[ -f "${PID_FILE}" ]]; then
  EXISTING_PID="$(cat "${PID_FILE}")"
  if [[ "${EXISTING_PID}" =~ ^[0-9]+$ ]] && kill -0 "${EXISTING_PID}" 2>/dev/null; then
    echo "Pushgateway is already running with PID ${EXISTING_PID}."
    exit 0
  fi
  rm -f "${PID_FILE}"
fi

mkdir -p "$(dirname "${STORAGE_PATH}")"
cd "${ROOT_DIR}"
nohup "${BIN}" \
  --web.listen-address="${PUSHGATEWAY_LISTEN_ADDRESS}" \
  --persistence.file="${STORAGE_PATH}" \
  >> "${LOG_FILE}" 2>&1 < /dev/null &

PUSHGATEWAY_PID=$!
echo "${PUSHGATEWAY_PID}" > "${PID_FILE}"
sleep 2

if ! kill -0 "${PUSHGATEWAY_PID}" 2>/dev/null; then
  echo "ERROR: Pushgateway failed to start. Check ${LOG_FILE}." >&2
  rm -f "${PID_FILE}"
  exit 1
fi

echo "Pushgateway started in the background."
echo "PID: ${PUSHGATEWAY_PID}"
echo "Listen: ${PUSHGATEWAY_LISTEN_ADDRESS}"
