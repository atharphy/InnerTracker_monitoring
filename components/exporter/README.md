# Ph2_ACF CSV Prometheus exporter

This standalone service tails every RD53 and lpGBT monitoring CSV produced by Ph2_ACF and exposes the latest values in Prometheus text format. It uses only the Python standard library.

```bash
python3 csv_exporter.py --config /path/to/Ph2_ACF/settings/monitoring_settings.conf
```

When the CSV directory is beside the hardware XML rather than below Ph2_ACF, pass it explicitly:

```bash
./start_exporter.sh /path/to/monitoring_settings.conf /path/to/monitoring_csv
```

Default paths come from `PH2ACF_MONITORING_CONFIG` / `PH2ACF_MONITORING_CSV` in
this repo's `config/paths.conf` (one directory up from here), so the usual
commands require no arguments:

```bash
./start_exporter.sh
./reset_exporter.sh
```

One or both paths may still be supplied explicitly to override the defaults.

Reset the exporter after changing mappings or removing obsolete CSV files:

```bash
./reset_exporter.sh /path/to/monitoring_settings.conf /path/to/monitoring_csv
```

The reset stops the running exporter, clears only its saved offsets, cached metrics, and lock file, and starts it again. Monitoring CSV files are not deleted.

Prometheus should scrape the configured `exporter_listen_address`, `exporter_port`, and `exporter_metrics_path`. The default target is `localhost:9101` with path `/metrics`.

Example Prometheus job:

```yaml
- job_name: cmsit
  scrape_interval: 1s
  static_configs:
    - targets: ["localhost:9101"]
```

The exporter preserves the existing metric names:

- `cmsit_monitor_value`
- `cmsit_monitor_error`
- `cmsit_monitor_last_update_seconds`
- `cmsit_lpgbt_monitor_value`
- `cmsit_lpgbt_monitor_last_update_seconds`

Ph2_ACF writes `.active.csv` files and atomically finalizes them as `.ready.csv`. The exporter persists its offsets and latest metrics, exposes a generation marker, and keeps completed files whenever Prometheus cannot confirm ingestion. With `archive_after_ack`, a completed file is archived only after the configured number of distinct Prometheus confirmations; archived files are retained for `csv_retention_hours`.

The unified CSV also supports portcard-only setups. Rows without RD53 hardware use `hybrid=-1`, `chip=-1`, `module_id=-1`, and `chip_efuse=-1`; available `LPGBT_*` columns are still exported normally.

## Historical CSV import

Ordinary Prometheus scraping cannot preserve timestamps from old CSV rows. Historical mode creates timestamped OpenMetrics and stages Prometheus TSDB blocks with `promtool`:

```bash
python3 csv_exporter.py \
  --config /path/to/Ph2_ACF/settings/monitoring_settings.conf \
  --import-history /path/to/file.csv /path/to/more_csv_files \
  --history-source cmxitpc79
```

Each input may be a CSV file or a directory. Directories are searched recursively, every valid row keeps its UTC `date` and `time`, and duplicate series at the same timestamp are collapsed. `--history-source` identifies the setup that produced the files and prevents label collisions when importing several setups. Output is written below `exporter_backfill_directory`. Stop Prometheus before copying the generated block directories into its TSDB data directory, then restart it. Do not import blocks that overlap Prometheus's most recent mutable data window; stage and inspect the generated manifest first.
