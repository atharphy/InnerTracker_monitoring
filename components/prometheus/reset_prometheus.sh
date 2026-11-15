#!/usr/bin/env bash
# Restart Prometheus without removing stored history (TSDB data is untouched).
# A YAML-only reload cannot change command-line flags like
# --query.lookback-delta, so use this instead of `kill -HUP` when paths.conf
# changed.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

"${ROOT_DIR}/stop_prometheus.sh"
"${ROOT_DIR}/start_prometheus.sh"
