#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

LOG_FILE="${ROOT_DIR}/grafana_process.log"
PID_FILE="${ROOT_DIR}/grafana_process.pid"

if [[ ! -x "${ROOT_DIR}/bin/grafana" ]]; then
  echo "ERROR: ${ROOT_DIR}/bin/grafana not found. Run bin/bootstrap.sh first." >&2
  exit 1
fi

# Make sure the dashboard sync watcher and the cabling-DB sync watcher are
# running, whether or not Grafana itself needed (re)starting below. Both are
# flock -n protected, so launching them while already running is a
# harmless no-op.
"${STACK_ROOT}/dashboards/shared_config/run_sync.sh" >/dev/null 2>&1 &
disown
"${STACK_ROOT}/components/cabling_db/sync_cabling.sh" >/dev/null 2>&1 &
disown

if [[ "${PUSHGATEWAY_ENABLED:-false}" == "true" ]]; then
  "${STACK_ROOT}/components/pushgateway/start_pushgateway.sh" || true
fi

if [[ "${CABLING_DB_API_ENABLED:-false}" == "true" ]]; then
  "${STACK_ROOT}/components/cabling_api/start_cabling_api.sh" || true
fi

if [[ -f "${PID_FILE}" ]]; then
  EXISTING_PID="$(cat "${PID_FILE}")"
  if [[ "${EXISTING_PID}" =~ ^[0-9]+$ ]] && kill -0 "${EXISTING_PID}" 2>/dev/null; then
    echo "Grafana is already running with PID ${EXISTING_PID}."
    echo "Log: ${LOG_FILE}"
    exit 0
  fi
  rm -f "${PID_FILE}"
fi

nohup "${ROOT_DIR}/bin/grafana" server --homepath="${ROOT_DIR}" \
  "cfg:server.http_port=${GRAFANA_HTTP_PORT}" \
  "cfg:plugins.allow_loading_unsigned_plugins=${GRAFANA_UNSIGNED_PLUGINS}" \
  "cfg:panels.disable_sanitize_html=true" \
  >> "${LOG_FILE}" 2>&1 < /dev/null &

GRAFANA_PID=$!
echo "${GRAFANA_PID}" > "${PID_FILE}"
sleep 3

if ! kill -0 "${GRAFANA_PID}" 2>/dev/null; then
  echo "ERROR: Grafana failed to start. Check ${LOG_FILE}." >&2
  rm -f "${PID_FILE}"
  exit 1
fi

echo "Grafana started in the background."
echo "PID: ${GRAFANA_PID}"
echo "Port: ${GRAFANA_HTTP_PORT}"
echo "Log: ${LOG_FILE}"
