#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${ROOT_DIR}/../../lib/common.sh"

stop_pidfile "${ROOT_DIR}/prometheus.pid" "${ROOT_DIR}/prometheus --config.file" "Prometheus"
