#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

BIN="${ROOT_DIR}/prometheus"
CONFIG_FILE="${ROOT_DIR}/prometheus.yml"
STORAGE_PATH="${ROOT_DIR}/data"
LOG_FILE="${ROOT_DIR}/prometheus.log"
PID_FILE="${ROOT_DIR}/prometheus.pid"

if [[ ! -x "${BIN}" ]]; then
  echo "ERROR: ${BIN} not found. Run bin/bootstrap.sh first." >&2
  exit 1
fi
if [[ ! -f "${CONFIG_FILE}" ]]; then
  echo "ERROR: ${CONFIG_FILE} not found. Run bin/bootstrap.sh (or bin/update_stack.sh) to render it." >&2
  exit 1
fi

if [[ -f "${PID_FILE}" ]]; then
  EXISTING_PID="$(cat "${PID_FILE}")"
  if [[ "${EXISTING_PID}" =~ ^[0-9]+$ ]] && kill -0 "${EXISTING_PID}" 2>/dev/null; then
    echo "Prometheus is already running with PID ${EXISTING_PID}."
    echo "Log: ${LOG_FILE}"
    exit 0
  fi
  rm -f "${PID_FILE}"
fi

cd "${ROOT_DIR}"
nohup "${BIN}" \
  --config.file="${CONFIG_FILE}" \
  --storage.tsdb.path="${STORAGE_PATH}" \
  --web.listen-address="${PROMETHEUS_LISTEN_ADDRESS}" \
  --web.enable-lifecycle \
  --web.enable-remote-write-receiver \
  --query.lookback-delta="${PROMETHEUS_LOOKBACK_DELTA}" \
  >> "${LOG_FILE}" 2>&1 < /dev/null &

PROMETHEUS_PID=$!
echo "${PROMETHEUS_PID}" > "${PID_FILE}"
sleep 2

if ! kill -0 "${PROMETHEUS_PID}" 2>/dev/null; then
  echo "ERROR: Prometheus failed to start. Check ${LOG_FILE}." >&2
  rm -f "${PID_FILE}"
  exit 1
fi

echo "Prometheus started in the background."
echo "PID: ${PROMETHEUS_PID}"
echo "Listen: ${PROMETHEUS_LISTEN_ADDRESS}"
echo "Lookback delta: ${PROMETHEUS_LOOKBACK_DELTA}"
echo "Log: ${LOG_FILE}"
