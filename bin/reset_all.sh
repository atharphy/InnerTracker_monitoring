#!/usr/bin/env bash
# Full restart without losing history: Prometheus TSDB data, Grafana's own
# db, and the exporter's CSV archive are all left alone. Use this after
# editing config/paths.conf.
set -euo pipefail

BIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"${BIN_DIR}/stop_all.sh"
"${BIN_DIR}/start_all.sh"
