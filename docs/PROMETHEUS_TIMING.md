# Prometheus timing standard

These are the gold-standard values this stack uses, already wired into
config/paths.conf.example and the templates under components/:

- Server startup flag: `--query.lookback-delta=3s`
- YAML global `scrape_interval: 1s`
- YAML global `scrape_timeout: 1s`
- YAML global `evaluation_interval: 1s`
- Exporter-side `exporter_stale_seconds = 10` (settings/csvMonitoringSettings.conf.template)

`components/prometheus/start_prometheus.sh` reads `PROMETHEUS_LOOKBACK_DELTA`
from config/paths.conf; `components/prometheus/reset_prometheus.sh` restarts
without removing stored history. A YAML reload alone (`kill -HUP` or the
`/-/reload` endpoint) does **not** change a command-line flag like
lookback-delta - you need a real restart for that.

Verify with `curl http://localhost:<port>/api/v1/status/flags` -
`query.lookback-delta` should read `3s`.

Lookback is a query sample-age limit, not an HTTP timeout or retention
period. It cannot detect an old measurement repeatedly exported with fresh
timestamps; exporter freshness (`exporter_stale_seconds`) and Grafana's own
refresh interval are separate controls that work together with this one.
Range selectors can still deliberately query older samples regardless of
this setting.
