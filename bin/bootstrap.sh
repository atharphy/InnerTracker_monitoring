#!/usr/bin/env bash
# One-time setup: downloads Prometheus, Pushgateway and Grafana at the
# pinned versions in config/paths.conf, installs the community plugin the
# dashboards need, and renders prometheus.yml + Grafana's provisioning files
# from the templates in this repo using the paths you set in paths.conf.
#
# Safe to re-run: it skips anything already installed. Use
# bin/update_stack.sh instead when you want to move to a newer pinned
# version later.
set -euo pipefail

BIN_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "${BIN_DIR}/../lib/common.sh"

OS="$(uname -s | tr '[:upper:]' '[:lower:]')"
ARCH_RAW="$(uname -m)"
case "${ARCH_RAW}" in
  x86_64|amd64) ARCH="amd64" ;;
  arm64|aarch64) ARCH="arm64" ;;
  *) echo "ERROR: unsupported architecture ${ARCH_RAW}" >&2; exit 1 ;;
esac

download_and_extract() {
  # download_and_extract <url> <dest-dir>
  local url="$1" dest="$2" tmp
  tmp="$(mktemp -d)"
  echo "Downloading ${url} ..."
  curl -fL --progress-bar -o "${tmp}/archive" "${url}"
  mkdir -p "${dest}"
  tar -xzf "${tmp}/archive" -C "${tmp}"
  # Every one of these release tarballs extracts to a single top-level dir.
  local extracted
  extracted="$(find "${tmp}" -mindepth 1 -maxdepth 1 -type d | head -1)"
  cp -R "${extracted}/." "${dest}/"
  rm -rf "${tmp}"
}

render_template() {
  # render_template <template-file> <output-file> VAR1=val1 VAR2=val2 ...
  local template="$1" output="$2"
  shift 2
  local sed_args=()
  for pair in "$@"; do
    local key="${pair%%=*}" value="${pair#*=}"
    sed_args+=(-e "s|__${key}__|${value}|g")
  done
  sed "${sed_args[@]}" "${template}" > "${output}"
}

echo "=== Prometheus ==="
PROM_DIR="${STACK_ROOT}/components/prometheus"
if [[ ! -x "${PROM_DIR}/prometheus" ]]; then
  PROM_URL="https://github.com/prometheus/prometheus/releases/download/v${PROMETHEUS_VERSION}/prometheus-${PROMETHEUS_VERSION}.${OS}-${ARCH}.tar.gz"
  download_and_extract "${PROM_URL}" "${PROM_DIR}"
else
  echo "Already installed at ${PROM_DIR}/prometheus"
fi
mkdir -p "${PROM_DIR}/data"
render_template "${PROM_DIR}/prometheus.yml.template" "${PROM_DIR}/prometheus.yml" \
  PROMETHEUS_SCRAPE_INTERVAL="${PROMETHEUS_SCRAPE_INTERVAL}" \
  PROMETHEUS_SCRAPE_TIMEOUT="${PROMETHEUS_SCRAPE_TIMEOUT}" \
  PROMETHEUS_EVALUATION_INTERVAL="${PROMETHEUS_EVALUATION_INTERVAL}" \
  EXPORTER_LISTEN_ADDRESS="${EXPORTER_LISTEN_ADDRESS}" \
  EXPORTER_PORT="${EXPORTER_PORT}"
# __REMOTE_WRITE_BLOCK__ is a multi-line YAML block, not a single value -
# sed can't safely substitute that, so fill it in with a small script
# instead. Empty whenever PROMETHEUS_REMOTE_WRITE_URL is unset, OR
# PROMETHEUS_REMOTE_WRITE_ENABLED is false: the local Prometheus just
# doesn't forward anywhere, either way. The toggle exists so switching
# forwarding off and back on doesn't mean deleting/retyping the URL -
# flip PROMETHEUS_REMOTE_WRITE_ENABLED, re-run bootstrap.sh, done.
python3 - "${PROM_DIR}/prometheus.yml" "${PROMETHEUS_REMOTE_WRITE_URL:-}" "${PROMETHEUS_REMOTE_WRITE_ENABLED:-true}" <<'PYEOF'
import sys
path, url, enabled = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(path).read()
block = 'remote_write:\n  - url: "%s"\n' % url if url and enabled.strip().lower() == "true" else ""
text = text.replace("__REMOTE_WRITE_BLOCK__\n", block)
open(path, "w").write(text)
PYEOF
echo "Rendered ${PROM_DIR}/prometheus.yml"

echo "=== Pushgateway ==="
if [[ "${PUSHGATEWAY_ENABLED:-false}" == "true" ]]; then
  PG_DIR="${STACK_ROOT}/components/pushgateway"
  if [[ ! -x "${PG_DIR}/pushgateway" ]]; then
    PG_URL="https://github.com/prometheus/pushgateway/releases/download/v${PUSHGATEWAY_VERSION}/pushgateway-${PUSHGATEWAY_VERSION}.${OS}-${ARCH}.tar.gz"
    download_and_extract "${PG_URL}" "${PG_DIR}"
  else
    echo "Already installed at ${PG_DIR}/pushgateway"
  fi
else
  echo "PUSHGATEWAY_ENABLED is not 'true' - skipping."
fi

echo "=== Grafana ==="
GRAFANA_DIR="${STACK_ROOT}/components/grafana"
if [[ ! -x "${GRAFANA_DIR}/bin/grafana" ]]; then
  GRAFANA_URL="https://dl.grafana.com/oss/release/grafana-${GRAFANA_VERSION}.linux-${ARCH}.tar.gz"
  [[ "${OS}" == "darwin" ]] && GRAFANA_URL="https://dl.grafana.com/oss/release/grafana-${GRAFANA_VERSION}.darwin-${ARCH}.tar.gz"
  TMP_GRAFANA="$(mktemp -d)"
  download_and_extract "${GRAFANA_URL}" "${TMP_GRAFANA}"
  # Copy everything except data/ and conf/provisioning - this repo already
  # ships our own plugins under data/plugins and our own provisioning
  # templates, and we don't want the stock tarball's samples to clobber them.
  for entry in "${TMP_GRAFANA}"/*; do
    name="$(basename "${entry}")"
    case "${name}" in
      data) continue ;;
      conf)
        mkdir -p "${GRAFANA_DIR}/conf"
        for conf_entry in "${entry}"/*; do
          conf_name="$(basename "${conf_entry}")"
          [[ "${conf_name}" == "provisioning" ]] && continue
          cp -R "${conf_entry}" "${GRAFANA_DIR}/conf/"
        done
        ;;
      *) cp -R "${entry}" "${GRAFANA_DIR}/" ;;
    esac
  done
  rm -rf "${TMP_GRAFANA}"
else
  echo "Already installed at ${GRAFANA_DIR}/bin/grafana"
fi

mkdir -p "${GRAFANA_DIR}/data/provisioned-dashboards"/{cmsit-parts,cmsit-interactive,cmsit-legacy,cmsit-register-dashboards,cmsit-inner-tracker-3d}
mkdir -p "${GRAFANA_DIR}/conf/provisioning/dashboards" "${GRAFANA_DIR}/conf/provisioning/datasources"

for name in cmsit-parts cmsit-interactive cmsit-legacy cmsit-register-dashboards cmsit-inner-tracker-3d; do
  render_template \
    "${GRAFANA_DIR}/provisioning/dashboards/${name}.yaml.template" \
    "${GRAFANA_DIR}/conf/provisioning/dashboards/${name}.yaml" \
    GRAFANA_HOME="${GRAFANA_DIR}"
done

PROM_HOST="${PROMETHEUS_LISTEN_ADDRESS%:*}"
PROM_PORT="${PROMETHEUS_LISTEN_ADDRESS##*:}"
[[ "${PROM_HOST}" == "0.0.0.0" || -z "${PROM_HOST}" ]] && PROM_HOST="localhost"
render_template \
  "${GRAFANA_DIR}/provisioning/datasources/cmsit-dashboards.yaml.template" \
  "${GRAFANA_DIR}/conf/provisioning/datasources/cmsit-dashboards.yaml" \
  PROMETHEUS_LISTEN_ADDRESS_HOST="${PROM_HOST}" \
  PROMETHEUS_LISTEN_ADDRESS_PORT="${PROM_PORT}"
echo "Rendered Grafana provisioning under ${GRAFANA_DIR}/conf/provisioning"

echo "=== Ph2_ACF monitoring config ==="
mkdir -p "${STACK_ROOT}/config/generated"
PROMETHEUS_SERVER_URL="http://${PROM_HOST}:${PROM_PORT}"
if [[ -n "${PROMETHEUS_SERVER_URL_EXTRA:-}" ]]; then
  PROMETHEUS_SERVER_URL="${PROMETHEUS_SERVER_URL},${PROMETHEUS_SERVER_URL_EXTRA}"
fi
render_template \
  "${STACK_ROOT}/settings/csvMonitoringSettings.conf.template" \
  "${STACK_ROOT}/config/generated/csvMonitoringSettings.conf" \
  EXPORTER_COMPONENT_DIR="${STACK_ROOT}/components/exporter" \
  EXPORTER_LISTEN_ADDRESS="${EXPORTER_LISTEN_ADDRESS}" \
  EXPORTER_PORT="${EXPORTER_PORT}" \
  EXPORTER_METRICS_PATH="${EXPORTER_METRICS_PATH}" \
  PROMETHEUS_PROMTOOL_PATH="${PROM_DIR}/promtool" \
  PROMETHEUS_SERVER_URL="${PROMETHEUS_SERVER_URL}"
echo "Rendered ${STACK_ROOT}/config/generated/csvMonitoringSettings.conf"

# If paths.conf points PH2ACF_MONITORING_CONFIG somewhere other than the file
# we just rendered (e.g. into Ph2_ACF's own settings/ directory, because that's
# the only place its own config loader looks by default), keep that location
# in sync with a symlink instead of a one-time copy - otherwise it silently
# goes stale the moment someone re-runs bootstrap.sh after changing paths.conf,
# with no error on either side to say so.
GENERATED_MONITORING_CONFIG="${STACK_ROOT}/config/generated/csvMonitoringSettings.conf"

# If paths.conf was left at its default (PH2ACF_MONITORING_CONFIG pointing at
# the file we just rendered) and this shell already has a Ph2_ACF sourced
# (PH2ACF_BASE_DIR set, exported by Ph2_ACF's own setup.sh), point at that
# Ph2_ACF's settings/ directory instead - that's the one place its own config
# loader looks by default, so this removes the one manual edit most installs
# would otherwise need. An explicit, non-default PH2ACF_MONITORING_CONFIG in
# paths.conf always wins; this only fills in the default case.
if [[ "${PH2ACF_MONITORING_CONFIG:-}" == "${GENERATED_MONITORING_CONFIG}" && -n "${PH2ACF_BASE_DIR:-}" ]]; then
  PH2ACF_MONITORING_CONFIG="${PH2ACF_BASE_DIR}/settings/csvMonitoringSettings.conf"
  echo "Detected a sourced Ph2_ACF (PH2ACF_BASE_DIR=${PH2ACF_BASE_DIR}) - using its settings/ directory for PH2ACF_MONITORING_CONFIG instead of the paths.conf default."
fi

if [[ -n "${PH2ACF_MONITORING_CONFIG:-}" && "${PH2ACF_MONITORING_CONFIG}" != "${GENERATED_MONITORING_CONFIG}" ]]; then
  mkdir -p "$(dirname "${PH2ACF_MONITORING_CONFIG}")"
  if [[ -e "${PH2ACF_MONITORING_CONFIG}" && ! -L "${PH2ACF_MONITORING_CONFIG}" ]]; then
    echo "Note: ${PH2ACF_MONITORING_CONFIG} was a plain file (not a symlink) - replacing it with a symlink to the generated config."
  fi
  ln -sf "${GENERATED_MONITORING_CONFIG}" "${PH2ACF_MONITORING_CONFIG}"
  echo "Symlinked ${PH2ACF_MONITORING_CONFIG} -> ${GENERATED_MONITORING_CONFIG}"
fi

# Seed the one dashboard JSON sync_dashboards.py can't create from scratch -
# it only ever edits an existing provisioned 3D panel, never creates one.
SEED_3D="${GRAFANA_DIR}/data/provisioned-dashboards/cmsit-inner-tracker-3d/cmsit-inner-tracker-3d.json"
if [[ ! -f "${SEED_3D}" ]]; then
  SEED_SOURCE="${STACK_ROOT}/dashboards/inner_tracker_3d_dashboard/seed/cmsit-inner-tracker-3d.json"
  if [[ -f "${SEED_SOURCE}" ]]; then
    cp "${SEED_SOURCE}" "${SEED_3D}"
    echo "Seeded ${SEED_3D}"
  else
    echo "WARNING: no seed 3D dashboard JSON found at ${SEED_SOURCE}." >&2
    echo "The first sync_dashboards.py run will fail with 'No provisioned 3D panel found' until one exists there." >&2
  fi
fi

if [[ -n "${CABLING_DB_HOST:-}" && ( -z "${CABLING_DB_API_URL:-}" || -z "${CABLING_DB_API_KEY:-}" ) ]]; then
  echo "=== Cabling DB connectivity ==="
  if ssh -o BatchMode=yes -o ConnectTimeout=5 "${CABLING_DB_HOST}" true 2>/dev/null; then
    echo "Passwordless SSH to ${CABLING_DB_HOST} already works - nothing to do."
  else
    echo "Passwordless SSH to ${CABLING_DB_HOST} doesn't work yet."
    KEY_FILE="${HOME}/.ssh/id_ed25519"
    if [[ ! -f "${KEY_FILE}" ]]; then
      echo "No SSH key found at ${KEY_FILE} - generating one (no passphrase, for"
      echo "unattended use by components/cabling_db/sync_cabling.sh)."
      ssh-keygen -t ed25519 -N "" -f "${KEY_FILE}" -q
    fi
    echo
    echo "This machine's public key still needs to be trusted on"
    echo "${CABLING_DB_HOST} before cabling-DB sync will work. Send this to"
    echo "whoever administers that machine, and have them run it THERE (this"
    echo "stack's own scripts/allow_ssh_key.sh does exactly this, if that"
    echo "machine is also running this repo):"
    echo
    echo "  scripts/allow_ssh_key.sh \"$(cat "${KEY_FILE}.pub")\" \"$(whoami)@$(hostname -s)\""
    echo
    echo "bin/start_all.sh will still work without this - cabling-DB sync just"
    echo "retries on its own interval until it succeeds."
  fi
fi

echo "=== volkovlabs-echarts-panel plugin ==="
if [[ ! -d "${GRAFANA_DIR}/data/plugins/volkovlabs-echarts-panel" ]]; then
  "${GRAFANA_DIR}/bin/grafana" cli \
    --homepath="${GRAFANA_DIR}" \
    --pluginsDir="${GRAFANA_DIR}/data/plugins" \
    plugins install volkovlabs-echarts-panel 7.2.5
else
  echo "Already installed."
fi

chmod +x "${STACK_ROOT}"/bin/*.sh \
  "${STACK_ROOT}"/components/*/*.sh \
  "${STACK_ROOT}"/dashboards/shared_config/*.sh \
  "${STACK_ROOT}"/dashboards/shared_config/*.py 2>/dev/null || true

echo
echo "Bootstrap complete. Custom plugins already bundled in this repo:"
ls "${GRAFANA_DIR}/data/plugins"
echo
echo "Next: bin/start_all.sh"
