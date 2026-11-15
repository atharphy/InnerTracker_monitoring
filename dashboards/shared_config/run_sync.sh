#!/usr/bin/env bash
# Watches shared_config/{barrel,forward,endcap}_geometry.yaml and republishes
# all three Grafana dashboards plus the 3D panel whenever they change.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STACK_ROOT="$(cd "${ROOT_DIR}/../.." && pwd)"
# shellcheck disable=SC1091
source "${STACK_ROOT}/lib/common.sh"

command -v flock >/dev/null 2>&1 || { echo "ERROR: flock not found (install util-linux's flock, e.g. 'brew install flock' on macOS)." >&2; exit 1; }
exec flock -n "${ROOT_DIR}/sync.lock" python3 "${ROOT_DIR}/sync_dashboards.py" \
  --root "${STACK_ROOT}/dashboards" \
  --grafana "${STACK_ROOT}/components/grafana" \
  >> "${ROOT_DIR}/sync.log" 2>&1
