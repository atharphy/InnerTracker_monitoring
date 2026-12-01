#!/usr/bin/env bash
set -euo pipefail

if [[ $# -gt 2 ]]; then
  echo "Usage: $0 [/path/to/monitoring_settings.conf] [/path/to/monitoring_csv]" >&2
  exit 1
fi

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

CONFIG_FILE="${1:-${PH2ACF_MONITORING_CONFIG:-}}"
CSV_DIRECTORY="${2:-${PH2ACF_MONITORING_CSV:-}}"

if [[ -z "${CONFIG_FILE}" ]]; then
  echo "ERROR: PH2ACF_MONITORING_CONFIG is not set in config/paths.conf and no config was given on the command line." >&2
  exit 1
fi
if [[ ! -f "${CONFIG_FILE}" ]]; then
  echo "ERROR: Monitoring configuration does not exist: ${CONFIG_FILE}" >&2
  exit 1
fi

if [[ -z "${CSV_DIRECTORY}" ]]; then
  echo "ERROR: PH2ACF_MONITORING_CSV is not set in config/paths.conf and no CSV directory was given on the command line." >&2
  echo "This must be the absolute path Ph2_ACF actually writes monitoring CSVs to - the exporter cannot safely guess" >&2
  echo "it from csv_output_directory in the config above, because that value is resolved by Ph2_ACF relative to the" >&2
  echo "hardware XML's own directory, which this exporter has no way to know. Guessing wrong fails silently: the" >&2
  echo "exporter starts fine and serves metrics with zero samples, with nothing to say why - set PH2ACF_MONITORING_CSV" >&2
  echo "explicitly instead." >&2
  exit 1
fi
if [[ ! -d "${CSV_DIRECTORY}" ]]; then
  echo "ERROR: CSV directory does not exist: ${CSV_DIRECTORY}" >&2
  exit 1
fi
CSV_ARGUMENTS=(--csv-directory "${CSV_DIRECTORY}")

PYTHON_EXECUTABLE="${PYTHON_EXECUTABLE:-python3}"
LOG_FILE="${ROOT_DIR}/csv_exporter.log"
PID_FILE="${ROOT_DIR}/csv_exporter.pid"

if [[ -f "${PID_FILE}" ]]; then
  EXISTING_PID="$(cat "${PID_FILE}")"
  if [[ "${EXISTING_PID}" =~ ^[0-9]+$ ]] && kill -0 "${EXISTING_PID}" 2>/dev/null; then
    echo "CSV exporter is already running with PID ${EXISTING_PID}."
    echo "Log: ${LOG_FILE}"
    exit 0
  fi
  rm -f "${PID_FILE}"
fi

nohup "${PYTHON_EXECUTABLE}" -u "${ROOT_DIR}/csv_exporter.py" \
  --config "${CONFIG_FILE}" \
  "${CSV_ARGUMENTS[@]}" \
  >> "${LOG_FILE}" 2>&1 < /dev/null &

EXPORTER_PID=$!
echo "${EXPORTER_PID}" > "${PID_FILE}"
sleep 1

if ! kill -0 "${EXPORTER_PID}" 2>/dev/null; then
  echo "ERROR: CSV exporter failed to start. Check ${LOG_FILE}." >&2
  rm -f "${PID_FILE}"
  exit 1
fi

echo "CSV exporter started in the background."
echo "PID: ${EXPORTER_PID}"
echo "Listening: ${EXPORTER_LISTEN_ADDRESS}:${EXPORTER_PORT}${EXPORTER_METRICS_PATH}"
echo "Log: ${LOG_FILE}"
