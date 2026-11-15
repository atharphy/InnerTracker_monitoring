#!/usr/bin/env bash
# Stop the exporter, clear only its saved offsets/cached metrics/lock file,
# and start it again. Monitoring CSV files are never deleted. Use this after
# changing mappings or removing obsolete CSV files.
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

[[ -f "${CONFIG_FILE}" ]] || { echo "ERROR: Configuration not found: ${CONFIG_FILE}" >&2; exit 1; }

"${ROOT_DIR}/stop_exporter.sh"

if [[ -n "${CSV_DIRECTORY}" && -d "${CSV_DIRECTORY}" ]]; then
  STATE_FILE="$(awk -F= '/^[[:space:]]*csv_state_file[[:space:]]*=/{value=$2; sub(/^[[:space:]]+/, "", value); sub(/[[:space:]]+$/, "", value); print value; exit}' "${CONFIG_FILE}")"
  STATE_FILE="${STATE_FILE:-.csv_exporter_state.json}"
  [[ "${STATE_FILE}" = /* ]] || STATE_FILE="${CSV_DIRECTORY}/${STATE_FILE}"
  rm -f "${STATE_FILE}" "${STATE_FILE}.tmp" "${CSV_DIRECTORY}/.csv_exporter.lock"
fi

"${ROOT_DIR}/start_exporter.sh" "${CONFIG_FILE}" "${CSV_DIRECTORY}"
