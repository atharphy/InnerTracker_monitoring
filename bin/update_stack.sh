#!/usr/bin/env bash
# Upgrades Prometheus, Pushgateway and/or Grafana to whatever version is
# currently pinned in config/paths.conf (bump PROMETHEUS_VERSION /
# PUSHGATEWAY_VERSION / GRAFANA_VERSION there first), and re-renders
# config/provisioning from the templates. Also the place to drop in a newer
# build of a custom plugin (atharphy-cmsitinnertracker3d-panel,
# atharphy-cmsitqueryassistant-app) via --plugin.
#
# Usage:
#   bin/update_stack.sh                     # upgrade pinned binaries only
#   bin/update_stack.sh --plugin /path/to/built/plugin-id-dir
#
# Stops the stack first and restarts it at the end. Data (Prometheus TSDB,
# Grafana db, exporter CSV archive) is never touched.
set -euo pipefail

BIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${BIN_DIR}/../lib/common.sh"

PLUGIN_SRC=""
if [[ "${1:-}" == "--plugin" ]]; then
  PLUGIN_SRC="${2:?Usage: $0 --plugin /path/to/built/plugin-id-dir}"
fi

echo "Stopping stack..."
"${BIN_DIR}/stop_all.sh" || true

if [[ -n "${PLUGIN_SRC}" ]]; then
  PLUGIN_ID="$(basename "${PLUGIN_SRC}")"
  DEST="${STACK_ROOT}/components/grafana/data/plugins/${PLUGIN_ID}"
  if [[ -d "${DEST}" ]]; then
    mv "${DEST}" "${DEST}.bak-$(date +%Y%m%d%H%M%S)"
  fi
  cp -R "${PLUGIN_SRC}" "${DEST}"
  echo "Installed updated plugin build: ${PLUGIN_ID}"
fi

PROM_DIR="${STACK_ROOT}/components/prometheus"
echo "Re-checking Prometheus (pinned: ${PROMETHEUS_VERSION})..."
rm -f "${PROM_DIR}/prometheus" "${PROM_DIR}/promtool"

if [[ "${PUSHGATEWAY_ENABLED:-false}" == "true" ]]; then
  echo "Re-checking Pushgateway (pinned: ${PUSHGATEWAY_VERSION})..."
  rm -f "${STACK_ROOT}/components/pushgateway/pushgateway"
fi

GRAFANA_DIR="${STACK_ROOT}/components/grafana"
echo "Re-checking Grafana (pinned: ${GRAFANA_VERSION})..."
# Force bootstrap.sh to re-download and re-merge; data/ (plugins, db,
# provisioned dashboards) and conf/provisioning are never removed.
rm -rf "${GRAFANA_DIR}/bin" "${GRAFANA_DIR}/public" "${GRAFANA_DIR}/packaging" \
       "${GRAFANA_DIR}/plugins-bundled" "${GRAFANA_DIR}/tools" "${GRAFANA_DIR}/docs"
find "${GRAFANA_DIR}/conf" -maxdepth 1 -type f -delete 2>/dev/null || true

"${BIN_DIR}/bootstrap.sh"

echo
echo "Starting stack..."
"${BIN_DIR}/start_all.sh"
