#!/usr/bin/env python3

import argparse
import socket
from pathlib import Path

from cmsit_csv import CsvMetricStore
from cmsit_csv.common import load_virtual_units, read_config, resolve_path
from cmsit_csv.history import create_backfill
from cmsit_csv.server import serve


def context(config_path):
    path = config_path.expanduser().resolve()
    config = read_config(path)
    ph2_base = path.parent.parent
    virtual_path = resolve_path(config.get("virtual_register_config", "settings/virtual_registers.conf"), ph2_base)
    return config, ph2_base, load_virtual_units(virtual_path)


def main():
    parser = argparse.ArgumentParser(description="Export live or historical Ph2_ACF monitoring CSV data")
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--csv-directory", type=Path)
    parser.add_argument("--import-history", nargs="+", type=Path, metavar="CSV_OR_DIRECTORY")
    parser.add_argument("--promtool", default=None)
    parser.add_argument("--backfill-directory", type=Path)
    parser.add_argument("--history-source")
    args = parser.parse_args()
    config, ph2_base, units = context(args.config)

    if args.import_history:
        output = args.backfill_directory or resolve_path(config.get("exporter_backfill_directory", "monitoring_backfill"), ph2_base)
        promtool = args.promtool or config.get("exporter_promtool_path", "promtool")
        source = args.history_source or config.get("csv_exporter_source", "auto")
        source = socket.gethostname() if source.lower() == "auto" else source
        stage, count = create_backfill(args.import_history, units, output, promtool, source)
        print(f"Created {count} timestamped samples in {stage}")
        print(f"Copy the directories below {stage / 'blocks'} into the stopped Prometheus TSDB, then restart Prometheus.")
        return 0

    csv_directory = args.csv_directory or resolve_path(config.get("exporter_csv_directory", config.get("csv_output_directory", "monitoring_csv")), ph2_base)
    archive = resolve_path(config.get("csv_archive_directory", "archive"), csv_directory)
    state = resolve_path(config.get("csv_state_file", ".csv_exporter_state.json"), csv_directory)
    source = config.get("csv_exporter_source", "auto")
    source = socket.gethostname() if source.lower() == "auto" else source
    prometheus_url = config.get("prometheus_server_url", "") if config.get("csv_acknowledgement", "none").lower() == "prometheus_api" else ""
    store = CsvMetricStore(csv_directory, units, state, archive, config.get("csv_cleanup_mode", "keep").lower(), config.get("csv_retention_hours", "168"), source, prometheus_url, config.get("csv_min_confirmed_scrapes", "2"), config.get("exporter_stale_seconds", "10"), config.get("csv_abandoned_after_seconds", "3600"))
    serve(store, config.get("exporter_listen_address", "localhost"), int(config.get("exporter_port", "9101")), config.get("exporter_metrics_path", "/metrics"), float(config.get("exporter_scan_interval_seconds", "1")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
