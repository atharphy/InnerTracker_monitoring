import csv
import json
import os
import shutil
import socket
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .common import LPGBT_IDENTITY, MONITORING_IDENTITY, RD53_IDENTITY, labels, physical_unit, row_samples, schema_for


class CsvMetricStore:
    def __init__(self, csv_directory, virtual_units, state_path=None, archive_directory=None, cleanup_mode="keep", retention_hours=168, source=None, prometheus_url="", minimum_confirmations=2, stale_seconds=10, abandoned_after_seconds=3600):
        self.csv_directory = Path(csv_directory)
        self.virtual_units = virtual_units
        self.state_path = Path(state_path) if state_path else self.csv_directory / ".csv_exporter_state.json"
        self.archive_directory = Path(archive_directory) if archive_directory else self.csv_directory / "archive"
        self.cleanup_mode = cleanup_mode
        self.retention_seconds = max(0, float(retention_hours)) * 3600
        self.source = source or socket.gethostname()
        self.prometheus_urls = [url.strip().rstrip("/") for url in prometheus_url.split(",") if url.strip()]
        self.minimum_confirmations = max(1, int(minimum_confirmations))
        self.stale_seconds = max(0, float(stale_seconds))
        self.abandoned_after_seconds = max(0, float(abandoned_after_seconds))
        self.files = {}
        self.metrics = {kind: {} for kind in ("monitoring_value", "monitoring_error", "rd53_value", "rd53_error", "lpgbt_value")}
        self.generation = 0
        self.lock = threading.Lock()
        self._load_state()

    def _load_state(self):
        if not self.state_path.is_file():
            return
        try:
            state = json.loads(self.state_path.read_text(encoding="utf-8"))
            self.files = state.get("files", {})
            self.generation = int(state.get("generation", 0))
            for kind, entries in state.get("metrics", {}).items():
                if kind in self.metrics:
                    self.metrics[kind] = {
                        tuple(entry[0]): (tuple(entry[1]) + (None,))[:3]
                        for entry in entries
                    }
        except (OSError, ValueError, TypeError):
            self.files = {}
            self.generation = 0
            self.metrics = {kind: {} for kind in self.metrics}

    def _save_state(self):
        state = {"generation": self.generation, "files": self.files, "metrics": {kind: [[list(key), list(value)] for key, value in entries.items()] for kind, entries in self.metrics.items()}}
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_name(self.state_path.name + ".tmp")
        temporary.write_text(json.dumps(state, separators=(",", ":")), encoding="utf-8")
        temporary.replace(self.state_path)

    def _state_for(self, path, stat):
        key = str(path)
        state = self.files.get(key)
        if state and state.get("inode") == stat.st_ino and stat.st_size >= state.get("offset", 0):
            return state
        for previous_path, previous in list(self.files.items()):
            if previous.get("inode") == stat.st_ino:
                self.files.pop(previous_path)
                self.files[key] = previous
                return previous
        state = {"inode": stat.st_ino, "offset": 0, "header": None, "generation": 0, "confirmations": 0, "last_confirmation": 0}
        self.files[key] = state
        return state

    def _read_file(self, path):
        stat = path.stat()
        state = self._state_for(path, stat)
        if stat.st_size < state["offset"]:
            state.update(offset=0, header=None, generation=0, confirmations=0, last_confirmation=0)
        with path.open(encoding="utf-8", newline="") as source:
            if state["offset"] == 0:
                header_line = source.readline()
                if not header_line.endswith("\n"):
                    return
                state["header"] = next(csv.reader([header_line]))
            else:
                source.seek(state["offset"])
            schema, identity = schema_for(state["header"])
            if schema is None:
                return
            while True:
                start = source.tell()
                line = source.readline()
                if not line:
                    break
                if not line.endswith("\n"):
                    source.seek(start)
                    break
                fields = next(csv.reader([line]))
                if len(fields) != len(state["header"]):
                    continue
                row = dict(zip(state["header"], fields))
                try:
                    for kind, key, value, timestamp, unit in row_samples(row, schema, identity, self.virtual_units):
                        previous = self.metrics[kind].get(key)
                        if previous is None or timestamp >= previous[1]:
                            self.metrics[kind][key] = (value, timestamp, unit)
                except (KeyError, ValueError):
                    continue
            state["offset"] = source.tell()
        if path.name.endswith(".ready.csv") and state["offset"] == path.stat().st_size and not state["generation"]:
            self.generation += 1
            state["generation"] = self.generation

    def scan(self):
        self.csv_directory.mkdir(parents=True, exist_ok=True)
        with self.lock:
            paths = set()
            for pattern in ("*.active.csv", "*.ready.csv", "*.csv"):
                paths.update(self.csv_directory.glob(pattern))
            for path in sorted(path for path in paths if path.name != "dca_mapping.csv" and not path.name.endswith("_efuse_modules.csv") and "_lpgbt_portcards" not in path.name):
                self._read_file(path)
            self._confirm_generations()
            self._cleanup_confirmed()
            self._expire_archive()
            self._save_state()

    def _prometheus_generation(self):
        if not self.prometheus_urls:
            return None
        expression = f'cmsit_csv_exporter_generation{{source="{self.source}"}}'

        def query_values(base_url, query):
            url = f"{base_url}/api/v1/query?{urllib.parse.urlencode({'query': query})}"
            with urllib.request.urlopen(url, timeout=3) as response:
                results = json.load(response).get("data", {}).get("result", [])
            return [float(result["value"][1]) for result in results if len(result.get("value", [])) == 2]

        # Every configured Prometheus must have scraped a generation/timestamp
        # for this to count - a file is only confirmed once it is durably
        # visible everywhere, not just on whichever instance answers first.
        observed = []
        for base_url in self.prometheus_urls:
            generations = query_values(base_url, expression)
            scrape_times = query_values(base_url, f"timestamp({expression})")
            if not generations or not scrape_times:
                return None
            observed.append((max(generations), max(scrape_times)))
        return (int(min(g for g, _ in observed)), min(t for _, t in observed))

    def _confirm_generations(self):
        if self.cleanup_mode == "keep":
            return
        try:
            observed = self._prometheus_generation()
        except (OSError, ValueError, KeyError):
            return
        if observed is None:
            return
        generation, sample_time = observed
        for state in self.files.values():
            if state.get("generation", 0) and generation >= state["generation"] and sample_time > state.get("last_confirmation", 0):
                state["confirmations"] = state.get("confirmations", 0) + 1
                state["last_confirmation"] = sample_time

    def _cleanup_confirmed(self):
        for name, state in list(self.files.items()):
            path = Path(name)
            if not path.exists():
                continue
            if path.name.endswith(".ready.csv"):
                if state.get("confirmations", 0) < self.minimum_confirmations:
                    continue
            elif (
                path.name.endswith(".active.csv")
                and self.abandoned_after_seconds > 0
                and (time.time() - path.stat().st_mtime) >= self.abandoned_after_seconds
            ):
                # The run that owned this file never finalized it (e.g. it
                # aborted instead of shutting down cleanly - MonitoringCsvWriter
                # only renames .active.csv -> .ready.csv on a clean stop or
                # rotation). The generation counter that drives "confirmations"
                # only ever bumps on a completed .ready.csv, so it can never
                # reach minimum_confirmations for a file stuck as .active.csv -
                # that gate doesn't apply here. By the time a file has been
                # idle this long, exporter_stale_seconds has already dropped
                # its data from live scraping anyway, so there is nothing
                # further to confirm; being abandoned long enough is enough.
                ready_path = path.with_name(path.name[: -len(".active.csv")] + ".ready.csv")
                path.rename(ready_path)
                path = ready_path
            else:
                continue
            if self.cleanup_mode == "archive_after_ack":
                self.archive_directory.mkdir(parents=True, exist_ok=True)
                target = self.archive_directory / path.name
                shutil.move(str(path), str(target))
                os.utime(target, None)
            elif self.cleanup_mode == "delete_after_ack":
                path.unlink()
            else:
                continue
            self.files.pop(name, None)

    def _expire_archive(self):
        if self.cleanup_mode != "archive_after_ack" or not self.archive_directory.is_dir() or self.retention_seconds <= 0:
            return
        cutoff = time.time() - self.retention_seconds
        for path in self.archive_directory.glob("*.ready.csv"):
            if path.stat().st_mtime < cutoff:
                path.unlink()

    def render(self):
        with self.lock:
            metrics = {kind: dict(entries) for kind, entries in self.metrics.items()}
            generation = self.generation
        if self.stale_seconds:
            cutoff = time.time() - self.stale_seconds
            metrics = {kind: {key: entry for key, entry in entries.items() if entry[1] >= cutoff} for kind, entries in metrics.items()}
        output = ["# HELP cmsit_csv_exporter_generation Latest fully consumed completed-CSV generation.", "# TYPE cmsit_csv_exporter_generation gauge", f'cmsit_csv_exporter_generation{{source="{self.source}"}} {generation}']
        definitions = (
            ("cmsit_monitor_value", "Ph2_ACF corrected monitoring value read from CSV.", (("monitoring_value", MONITORING_IDENTITY), ("rd53_value", RD53_IDENTITY))),
            ("cmsit_monitor_error", "Ph2_ACF corrected monitoring uncertainty read from CSV.", (("monitoring_error", MONITORING_IDENTITY), ("rd53_error", RD53_IDENTITY))),
            ("cmsit_lpgbt_monitor_value", "Ph2_ACF lpGBT monitoring value read from CSV.", (("lpgbt_value", LPGBT_IDENTITY),)),
        )
        for metric, help_text, sources in definitions:
            output.extend((f"# HELP {metric} {help_text}", f"# TYPE {metric} gauge"))
            for kind, identity in sources:
                for key, (value, timestamp, stored_unit) in sorted(metrics[kind].items()):
                    unit = stored_unit or self.virtual_units.get(key[-1], physical_unit(key[-1]))
                    output.append(f"{metric}{{{labels(identity, key, unit, self.source)}}} {value:.12g} {round(timestamp * 1000)}")
        for metric, sources in (("cmsit_monitor_last_update_seconds", (("monitoring_value", MONITORING_IDENTITY), ("rd53_value", RD53_IDENTITY))), ("cmsit_lpgbt_monitor_last_update_seconds", (("lpgbt_value", LPGBT_IDENTITY),))):
            output.extend((f"# HELP {metric} Unix timestamp of the latest CSV monitoring sample.", f"# TYPE {metric} gauge"))
            for kind, identity in sources:
                for key, (_, timestamp, stored_unit) in sorted(metrics[kind].items()):
                    unit = stored_unit or self.virtual_units.get(key[-1], physical_unit(key[-1]))
                    output.append(f"{metric}{{{labels(identity, key, unit, self.source)}}} {timestamp:.0f}")
        return "\n".join(output) + "\n"
