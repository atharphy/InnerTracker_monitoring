# Ph2_ACF monitoring stack

A complete, clone-and-go monitoring stack for Ph2_ACF: the CSV-to-Prometheus
exporter, Prometheus itself, Grafana with the three InnerTracker dashboards
(parts, interactive, 3D) plus the custom panel plugins, and the cabling-DB ->
geometry-YAML sync that keeps the 3D view in step with the cabling database.
Every path is kept in one file; every service has its own start/stop script
plus a single script that drives all of them together.

New to all of this? [`docs/GETTING_STARTED_FROM_SCRATCH.md`](docs/GETTING_STARTED_FROM_SCRATCH.md)
walks through the whole path from a bare machine - cloning Ph2_ACF and
DCAquery4IT, adding your module to the cabling DB, turning on CSV monitoring,
and running this stack - to live Grafana dashboards.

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
dashboards/                  inner_tracker_dashboard_parts/interactive (the Parts/Interactive
                              dashboards themselves, plus each one's own Chip Details
                              generator), inner_tracker_3d_dashboard (the 3D panel plugin's
                              own dashboard), inner_tracker_dashboard_3d (just the 3D-sourced
                              Chip Details generator - no main dashboard of its own),
                              shared_config/ (the geometry YAMLs + sync_dashboards.py, which
                              also drives all three Chip Details generators on a timer)
settings/                    csvMonitoringSettings.conf.template - the Ph2_ACF-side config,
                              rendered by bin/bootstrap.sh into config/generated/
docs/                        PROMETHEUS_TIMING.md and this stack's other notes
scripts/                     allow_client.sh - run on a central/receiving instance to
                              allowlist a new sending machine's IP (see "Sending data
                              to the central instance" below)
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

Then open `http://localhost:<GRAFANA_HTTP_PORT>` (default 3333).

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

### The one thing you actually have to set by hand: `PH2ACF_MONITORING_CSV`

`PH2ACF_MONITORING_CONFIG` - where Ph2_ACF's config loader looks for its
monitoring config (its own `settings/csvMonitoringSettings.conf` by
default, unless `CMSIT_MONITORING_CONFIG` is set in Ph2_ACF's own
environment) - does **not** need setting by hand on a normal install.
`bin/bootstrap.sh` detects it for you: if you run it from a shell where
Ph2_ACF's own `setup.sh` has already been sourced (so `PH2ACF_BASE_DIR` is
set) and you've left `PH2ACF_MONITORING_CONFIG` at its default in
`paths.conf`, it automatically symlinks
`${PH2ACF_BASE_DIR}/settings/csvMonitoringSettings.conf` to the rendered
config - and keeps that symlink in sync on every re-run. Only override it
by hand for something unusual (Ph2_ACF and this stack on different
machines, or you're setting `$CMSIT_MONITORING_CONFIG` yourself to point
somewhere else).

`PH2ACF_MONITORING_CSV` can't be auto-detected the same way, and is worth
understanding why: it needs the absolute path Ph2_ACF actually writes
monitoring CSVs to - i.e. `csv_output_directory` in
`settings/csvMonitoringSettings.conf`, resolved against the directory
*your hardware XML* lives in. Ph2_ACF resolves that path relative to the
XML it's run with, which varies per run and isn't something any
environment variable records - so there's no `PH2ACF_BASE_DIR`-style
signal for the exporter to read instead. This is the one field you set
once per run directory. `components/exporter/start_exporter.sh` refuses to
start if it's unset, rather than silently watching a guessed-wrong
directory and serving metrics with zero samples forever with nothing to
say why.

### The cabling DB API

Adding/removing a module or exporting the DB all go through
`components/cabling_api` - a small HTTP API running on whichever machine
hosts the cabling DB (the VM), authenticated with a single shared
`CABLING_DB_API_KEY`. Nothing to request from an administrator per machine,
no firewall rule per machine, no SSH key to generate or get trusted - every
machine just needs the same `CABLING_DB_API_URL` (already defaults to the
VM) and `CABLING_DB_API_KEY` (ask whoever runs the central instance for it)
in its own `paths.conf`.

- `scripts/cabling_db_client.sh` (interactive, or with `add`/`remove`/
  `export` and flags) is how you add/remove a module or pull the current
  CSV export - see `docs/GETTING_STARTED_FROM_SCRATCH.md` step 5 for the
  exact prompts.
- `components/cabling_db/sync_cabling.sh` (the background watcher that
  keeps the geometry YAMLs, and so the 3D/location dashboards, up to date)
  uses this same API automatically whenever `CABLING_DB_API_URL`/
  `CABLING_DB_API_KEY` are set - verified to produce byte-for-byte
  identical YAML output to the older SSH-based path.
- Only the machine actually hosting the cabling DB sets
  `CABLING_DB_API_ENABLED=true` and runs the API itself (via
  `bin/start_all.sh`/`components/grafana/start_grafana.sh`, which starts it
  automatically when enabled) - never set this on a normal client machine.

This key isn't tied to any one machine - anyone holding it can add/remove
modules or export the DB, so treat it like a password and generate it with
something like `openssl rand -hex 24` rather than typing something
memorable.

The API's port is only reachable from CERN's own network (not exposed to
the open internet), so the key only needs to stop a random CERN machine
from guessing it, not the entire internet - a meaningfully smaller exposure
than it would be if this port were open publicly. Still worth rotating the
key (see above) if it's ever shared more widely than intended.

**Where the key actually lives:** whoever runs the central instance sets it
once in that machine's own `config/paths.conf` as `CABLING_DB_API_KEY`, and
hands that same value out to anyone setting up a new machine, to put in
their own `paths.conf`.

<details>
<summary>Fallback: SSH instead of the API</summary>

If the API isn't available, `CABLING_DB_HOST`/`CABLING_DB_EXPORT_DIR` in
`paths.conf.example` still work as before - `sync_cabling.sh` falls back to
SSH+`export.py` automatically whenever the API vars aren't set. This needs
passwordless SSH to `CABLING_DB_HOST`, which `bin/bootstrap.sh` checks for
automatically (only when the API isn't configured) and, if it doesn't work
yet, generates a key and prints the exact `scripts/allow_ssh_key.sh
"<your public key>" "<label>"` command for whoever administers that host
to run there. Adding a module this way means logging into that host
yourself to run `add_module.sh`.
</details>

### Sending data to the central instance

There's a real, already-running central instance:
`cmx-trk-prometheus-instance.cern.ch`, Prometheus on port `9095` (it always
starts with `--web.enable-remote-write-receiver` - see
`components/prometheus/start_prometheus.sh`), Grafana on port `3333`. It's
a second copy of this same stack, just running only Prometheus + Grafana
(no local exporter - there's no Ph2_ACF to tail there), kept up
continuously by whoever administers that machine. You never need to touch
that machine yourself for this - only the one-time firewall step below,
which has to be run there by whoever administers it.

**On your own machine** (the one actually running Ph2_ACF): `paths.conf.example`
already defaults `PROMETHEUS_REMOTE_WRITE_URL` to that central instance and
`PROMETHEUS_REMOTE_WRITE_ENABLED` to `true`, so a fresh `cp` + `bin/bootstrap.sh`
sends there automatically - there's nothing to add for this to work, only
the one-time firewall step below before data actually arrives.

```ini
# config/paths.conf - already the default, shown here for reference
PROMETHEUS_REMOTE_WRITE_URL=http://cmx-trk-prometheus-instance.cern.ch:9095/api/v1/write
PROMETHEUS_REMOTE_WRITE_ENABLED=true
```

To stop sending there - for a local-only test, say - flip the toggle
rather than clearing the URL, so turning it back on later doesn't mean
retyping it:

```ini
PROMETHEUS_REMOTE_WRITE_ENABLED=false
```

Either way, re-run:

```bash
bin/bootstrap.sh   # re-renders prometheus.yml to match
bin/reset_all.sh   # or bin/start_all.sh if the stack isn't running yet
```

Your local Prometheus and all your local dashboards keep working
standalone regardless of this setting - it only controls whether a second
copy of everything also goes to the central instance.

**One-time, on the central instance itself** (`cmx-trk-prometheus-instance.cern.ch`,
run by whoever administers it - not something you do from your own
machine): your machine's IP needs to be allowlisted, once, with
`scripts/allow_client.sh`:

```bash
ssh cabling-vm   # or whatever your own SSH alias for that host is
cd /root/software/InnerTracker_monitoring
scripts/allow_client.sh <your-machine-ip> 9095 "<a label, e.g. your hostname>"
```

It's idempotent (safe to re-run, does nothing if that IP is already
allowlisted) and prints the full current allowlist for that port
afterward, so it's easy to confirm. Find your own machine's real,
routable IP with `hostname -I` or `ip -4 addr show` (not `127.0.0.1` or a
private Docker/bridge address - typically the one in a `12X.14X.x.x`-style
range on a CERN machine).

Once both sides are done, check `http://cmx-trk-prometheus-instance.cern.ch:3333`
(the central Grafana) for your data alongside everyone else's - same
dashboards, same "InnerTracker" and "register_dashboards" folders, just
fed from however many machines have been allowlisted so far.

#### If you'd rather be scraped than push (uncommon)

The other direction also works, if your setup can't push outbound for some
reason: `EXPORTER_LISTEN_ADDRESS=0.0.0.0` (not `localhost`) plus
`PROMETHEUS_SERVER_URL_EXTRA=http://<remote-prometheus-host>:<port>` in
your own `paths.conf`, then add your machine as a `static_configs` target
in the remote Prometheus's own `prometheus.yml` by hand - this needs an
edit on the receiving side for every new machine, which is exactly what
the push-based approach above avoids, so prefer that unless you have a
specific reason not to.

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

- Exporter metrics: `http://<EXPORTER_LISTEN_ADDRESS>:<EXPORTER_PORT><EXPORTER_METRICS_PATH>` (default `localhost:9191/metrics`)
- Prometheus: `http://localhost:<port from PROMETHEUS_LISTEN_ADDRESS>` (default 9199)
- Grafana: `http://localhost:<GRAFANA_HTTP_PORT>` (default 3333) - Parts, Interactive and 3D live under the "InnerTracker" folder; their three per-source Chip Details dashboards (one each, auto-regenerated from whatever registers currently exist in Prometheus - see `sync_chip_details()` in `dashboards/shared_config/sync_dashboards.py`) live together under a separate "register_dashboards" folder

### Opening a module/chip from the 3D view

Clicking a module or chip in the 3D panel opens its Chip Details dashboard
in a **new tab**, deliberately - the 3D view's camera position/rotation is
only ever saved to `sessionStorage` right before a navigation actually
happens (a `pagehide` listener, since a plain page unmount never fires for
a full navigation), so leaving the 3D tab untouched and opening details
in a second tab means there's nothing to restore at all: closing that
second tab (its own "← Close this tab to return to the detector map" link
calls `window.close()` - only works because the tab was opened via
`window.open()` in the first place) leaves you exactly where you were.
This needs **`panels.disable_sanitize_html = true`** in Grafana's own
config (already set by `components/grafana/start_grafana.sh`) - Grafana's
default HTML sanitizer strips `onclick` from a Text panel, which would
otherwise silently turn that link into a dead one. This only affects the
3D-sourced Chip Details dashboard; Parts and Interactive still navigate
their own Chip Details dashboards normally in the same tab, since neither
has a camera/view state to lose.
- Shared geometry YAMLs: `dashboards/shared_config/{barrel,forward,endcap}_geometry.yaml` - edit these by hand for modules not yet in the cabling DB, or let `components/cabling_db/sync_cabling.sh` populate them; either way `dashboards/shared_config/sync_dashboards.py` (started via `dashboards/shared_config/run_sync.sh`, armed automatically by `components/grafana/start_grafana.sh`) republishes all three dashboards plus the 3D panel within its 10s poll.

### If a default port is already taken

The defaults here (`3333`/`9199`/`9191`) were deliberately moved off
Grafana/Prometheus/this exporter's own upstream conventional ports
(`3000`/`9090`/`9101`) specifically because those are the ones most likely
to already be bound by something else on a shared machine running more
than one install. Check first:

```bash
ss -ltn | grep -E ':3333|:9199|:9191'
```

If any of those are already bound too, set `GRAFANA_HTTP_PORT`,
`PROMETHEUS_LISTEN_ADDRESS`'s port, and/or `EXPORTER_PORT` in `paths.conf` to
whatever's actually free, then `bin/stop_all.sh` (if this install's own old
ports are still running), `bin/bootstrap.sh` (re-renders every generated
config with the new ports), and `bin/start_all.sh`. There's nothing special
about any of these numbers - just values that happened to be free.
