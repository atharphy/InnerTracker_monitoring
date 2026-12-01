#!/usr/bin/env bash
set -uo pipefail

BIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${BIN_DIR}/../lib/common.sh"

status_pidfile "${STACK_ROOT}/components/prometheus/prometheus.pid" "Prometheus"
status_pidfile "${STACK_ROOT}/components/exporter/csv_exporter.pid" "CSV exporter"
status_pidfile "${STACK_ROOT}/components/grafana/grafana_process.pid" "Grafana"
if [[ "${PUSHGATEWAY_ENABLED:-false}" == "true" ]]; then
  status_pidfile "${STACK_ROOT}/components/pushgateway/pushgateway.pid" "Pushgateway"
fi
if [[ "${CABLING_DB_API_ENABLED:-false}" == "true" ]]; then
  status_pidfile "${STACK_ROOT}/components/cabling_api/cabling_api.pid" "Cabling DB API"
fi

if pgrep -f "${STACK_ROOT}/dashboards/shared_config/sync_dashboards.py" >/dev/null 2>&1; then
  printf '%-22s running\n' "Dashboard sync watcher"
else
  printf '%-22s stopped\n' "Dashboard sync watcher"
fi

if pgrep -f "${STACK_ROOT}/components/cabling_db" >/dev/null 2>&1; then
  printf '%-22s running\n' "Cabling-DB sync watcher"
else
  printf '%-22s stopped\n' "Cabling-DB sync watcher"
fi

exit 0
