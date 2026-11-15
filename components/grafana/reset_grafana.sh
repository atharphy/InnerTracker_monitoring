#!/usr/bin/env bash
# Stop Grafana, make sure the required community plugin is installed, then
# start it again (which also re-arms the sync watchers). Does not touch
# Grafana's data/db - use this after a paths.conf or plugin change, not for
# wiping state.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

REQUIRED_PLUGINS=(
  "volkovlabs-echarts-panel 7.2.5"
)

"${ROOT_DIR}/stop_grafana.sh"

for entry in "${REQUIRED_PLUGINS[@]}"; do
  read -r PLUGIN_ID PLUGIN_VERSION <<< "${entry}"
  echo "Ensuring plugin ${PLUGIN_ID}@${PLUGIN_VERSION} is installed..."
  "${ROOT_DIR}/bin/grafana" cli \
    --homepath="${ROOT_DIR}" \
    --pluginsDir="${ROOT_DIR}/data/plugins" \
    plugins install "${PLUGIN_ID}" "${PLUGIN_VERSION}"
done

"${ROOT_DIR}/start_grafana.sh"
