# Ph2_ACF monitoring stack

A complete, clone-and-go monitoring stack for Ph2_ACF: the CSV-to-Prometheus
exporter, Prometheus itself, Grafana with the three InnerTracker dashboards
(parts, interactive, 3D) plus the custom panel plugins, and the cabling-DB ->
geometry-YAML sync that keeps the 3D view in step with the cabling database.
Every path is kept in one file; every service has its own start/stop script
plus a single script that drives all of them together.

## Layout

```
config/paths.conf.example   single file with every path/port/setting - copy to paths.conf
bin/                         start_all.sh, stop_all.sh, status_all.sh, reset_all.sh,
                              bootstrap.sh (one-time install), update_stack.sh
components/
  exporter/                  components/exporter/csv_exporter.py + start/stop/reset
  prometheus/                binary (fetched by bootstrap.sh) + start/stop/reset
  pushgateway/                binary (fetched by bootstrap.sh, optional) + start/stop
  grafana/                   binary (fetched by bootstrap.sh) + start/stop/reset,
                              custom plugins already bundled under data/plugins/,
                              provisioning templates
  cabling_db/                sync_cabling.sh - cabling DB -> geometry YAML, on a timer
dashboards/                  inner_tracker_dashboard_parts/interactive/3d,
                              shared_config/ (the geometry YAMLs + sync_dashboards.py)
settings/                    csvMonitoringSettings.conf.template - the Ph2_ACF-side config,
                              rendered by bin/bootstrap.sh into config/generated/
docs/                        PROMETHEUS_TIMING.md and this stack's other notes
```

## First-time setup

```bash
cd Ph2_ACF_monitoring_stack
cp config/paths.conf.example config/paths.conf
$EDITOR config/paths.conf          # the one file to edit - see below
bin/bootstrap.sh                   # downloads Prometheus/Grafana/Pushgateway,
                                    # installs the echarts plugin, renders
                                    # every other config file from paths.conf
bin/start_all.sh
```

Then open `http://localhost:<GRAFANA_HTTP_PORT>` (default 3000).

`bin/bootstrap.sh` is safe to re-run - it skips anything already installed,
but always re-renders config from the current `paths.conf`, so re-run it
after any edit to that file. The custom Grafana panels (the 3D inner-tracker
panel and the query-assistant app) are already checked into this repo under
`components/grafana/data/plugins/`; nothing to build or download for those.

### `config/paths.conf` is the one file you edit

Every other config file in this repo - Prometheus's `prometheus.yml`,
Grafana's datasource/dashboard provisioning YAMLs, and Ph2_ACF's own
`csvMonitoringSettings.conf` - is a `.template` somewhere in this repo
(`components/*/*.template`, `settings/csvMonitoringSettings.conf.template`)
with `__PLACEHOLDER__` markers in it. `bin/bootstrap.sh` fills every one of
them in from `config/paths.conf` and writes the real, usable file next to its
template (or under `config/generated/` for the Ph2_ACF-side one). You never
hand-edit a rendered file or a `.template` file for a normal path/port
change - change `paths.conf`, re-run `bin/bootstrap.sh`, done. The only
reason to open a `.template` file is to change what gets generated for
*every* install (e.g. adding a new scrape target), not to configure your own.

### If Ph2_ACF and this stack run on different machines

Point `config/paths.conf`'s `CABLING_DB_HOST` at an SSH alias (configured in
`~/.ssh/config`, passwordless) for whichever machine hosts the cabling DB and
its `export.py` tooling, and set `CABLING_DB_EXPORT_DIR` to the path on *that*
machine. Leave `CABLING_DB_HOST` empty when the cabling DB is local to this
same machine - `components/cabling_db/sync_cabling.sh` picks the right mode
automatically. Either way it also works as a one-shot: `sync_cabling.sh --once`.

### Sending data to a remote or central Prometheus

Prometheus is pull-based: nothing here ever "pushes" metrics on its own
except through one of the two mechanisms below. Both are already wired into
`config/paths.conf` - pick whichever matches your topology.

**A. Forward everything this Prometheus scrapes to a central Prometheus**
(this is the real pattern already running between a remote test setup and
`cmx-trk-prometheus`: the remote site's local Prometheus `remote_write`s into
the central one, which accepts it because it's started with
`--web.enable-remote-write-receiver` - this stack's own
`components/prometheus/start_prometheus.sh` already passes that flag too, so
it can equally be the *receiving* end for someone else).

```
# config/paths.conf
PROMETHEUS_REMOTE_WRITE_URL=http://<central-host>:<port>/api/v1/write
```

Re-run `bin/bootstrap.sh` to render it into `prometheus.yml`. Leave this
blank to not forward anywhere - the local Prometheus still works standalone.

**B. Let a remote Prometheus scrape this exporter directly instead** (no
local Prometheus forwarding involved):

```
# config/paths.conf
EXPORTER_LISTEN_ADDRESS=0.0.0.0          # not localhost - must accept remote connections
PROMETHEUS_SERVER_URL_EXTRA=http://<remote-prometheus-host>:<port>
```
Re-run `bin/bootstrap.sh`, then add this machine as a `static_configs` target
in the remote Prometheus's own `prometheus.yml`.

**Either way, open the firewall** for the receiving port, scoped to the
specific sending machine's IP - this is exactly how `cmx-trk-prometheus`
allowlists the setup that writes into it:

```bash
firewall-cmd --permanent --add-rich-rule='rule family="ipv4" source address="<sender-ip>" port port="<port>" protocol="tcp" accept'
firewall-cmd --reload
```

## Day to day

```bash
bin/start_all.sh      # Prometheus -> CSV exporter -> Grafana (+ sync watchers)
bin/stop_all.sh       # reverse order
bin/status_all.sh     # what's running right now
bin/reset_all.sh      # stop + start, no data lost - use after editing paths.conf
```

Each component also has its own start/stop/reset under `components/<name>/`,
for when you only need to bounce one piece (e.g. `components/exporter/reset_exporter.sh`
after changing CSV mappings, or `components/prometheus/reset_prometheus.sh`
after changing a timing setting in paths.conf - a YAML reload alone cannot
change a command-line flag like `--query.lookback-delta`).

## Updating

```bash
# Bump PROMETHEUS_VERSION / PUSHGATEWAY_VERSION / GRAFANA_VERSION in
# config/paths.conf first, then:
bin/update_stack.sh

# Drop in a newer build of a custom plugin:
bin/update_stack.sh --plugin /path/to/freshly-built/atharphy-cmsitinnertracker3d-panel
```

`update_stack.sh` stops the stack, re-fetches whichever pinned binaries
changed, re-renders provisioning from the templates, and restarts. Prometheus
TSDB data, Grafana's own database, and the exporter's CSV archive are never
touched by an update.

## Timing standard

See `docs/PROMETHEUS_TIMING.md`. In short: 1s scrape/evaluation everywhere,
3s query lookback-delta, 10s exporter-side staleness - already the defaults
in `config/paths.conf.example`.

## Where things actually live once running

- Exporter metrics: `http://<EXPORTER_LISTEN_ADDRESS>:<EXPORTER_PORT><EXPORTER_METRICS_PATH>` (default `localhost:9101/metrics`)
- Prometheus: `http://localhost:<port from PROMETHEUS_LISTEN_ADDRESS>` (default 9090)
- Grafana: `http://localhost:<GRAFANA_HTTP_PORT>` (default 3000), dashboards under the "InnerTracker" folder
- Shared geometry YAMLs: `dashboards/shared_config/{barrel,forward,endcap}_geometry.yaml` - edit these by hand for modules not yet in the cabling DB, or let `components/cabling_db/sync_cabling.sh` populate them; either way `dashboards/shared_config/sync_dashboards.py` (started via `dashboards/shared_config/run_sync.sh`, armed automatically by `components/grafana/start_grafana.sh`) republishes all three dashboards plus the 3D panel within its 10s poll.
