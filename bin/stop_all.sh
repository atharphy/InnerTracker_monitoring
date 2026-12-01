#!/usr/bin/env bash
# Stops everything: Grafana, the sync watchers, the CSV exporter, Prometheus
# and (if enabled) Pushgateway. Order is the reverse of start_all.sh.
set -euo pipefail

BIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${BIN_DIR}/../lib/common.sh"

echo "--- Grafana ---"
"${STACK_ROOT}/components/grafana/stop_grafana.sh"

echo "--- Sync watchers ---"
pkill -f "${STACK_ROOT}/dashboards/shared_config/sync_dashboards.py" 2>/dev/null && echo "dashboard sync watcher stopped." || echo "dashboard sync watcher was not running."
pkill -f "${STACK_ROOT}/components/cabling_db" 2>/dev/null && echo "cabling-DB sync watcher stopped." || echo "cabling-DB sync watcher was not running."

echo "--- CSV exporter ---"
"${STACK_ROOT}/components/exporter/stop_exporter.sh"

echo "--- Prometheus ---"
"${STACK_ROOT}/components/prometheus/stop_prometheus.sh"

if [[ "${PUSHGATEWAY_ENABLED:-false}" == "true" ]]; then
  echo "--- Pushgateway ---"
  "${STACK_ROOT}/components/pushgateway/stop_pushgateway.sh"
fi

if [[ "${CABLING_DB_API_ENABLED:-false}" == "true" ]]; then
  echo "--- Cabling DB API ---"
  "${STACK_ROOT}/components/cabling_api/stop_cabling_api.sh"
fi

echo
echo "All stopped."
