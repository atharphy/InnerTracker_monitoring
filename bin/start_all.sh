#!/usr/bin/env bash
# Starts the whole stack in dependency order: Prometheus, the CSV exporter,
# then Grafana (which also arms the dashboard-sync and cabling-DB-sync
# watchers). Run bin/bootstrap.sh first if you haven't already.
set -euo pipefail

BIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${BIN_DIR}/../lib/common.sh"

echo "--- Prometheus ---"
"${STACK_ROOT}/components/prometheus/start_prometheus.sh"

echo "--- CSV exporter ---"
"${STACK_ROOT}/components/exporter/start_exporter.sh"

echo "--- Grafana (also arms dashboard + cabling-DB sync watchers) ---"
"${STACK_ROOT}/components/grafana/start_grafana.sh"

echo
echo "All started. bin/status_all.sh to check, bin/stop_all.sh to stop."
