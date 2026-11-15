import csv
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .common import LPGBT_IDENTITY, MONITORING_IDENTITY, RD53_IDENTITY, csv_candidates, labels, row_samples, schema_for

METRICS = {
    "monitoring_value": ("cmsit_monitor_value", MONITORING_IDENTITY),
    "monitoring_error": ("cmsit_monitor_error", MONITORING_IDENTITY),
    "rd53_value": ("cmsit_monitor_value", RD53_IDENTITY),
    "rd53_error": ("cmsit_monitor_error", RD53_IDENTITY),
    "lpgbt_value": ("cmsit_lpgbt_monitor_value", LPGBT_IDENTITY),
}


def collect_history(inputs, units):
    samples = {}
    files = csv_candidates(inputs)
    for path in files:
        with path.open(encoding="utf-8", newline="") as source:
            reader = csv.DictReader(source)
            schema, identity = schema_for(reader.fieldnames)
            if schema is None:
                continue
            for row in reader:
                try:
                    parsed = row_samples(row, schema, identity, units)
                    for kind, key, value, timestamp, unit in parsed:
                        if kind in METRICS:
                            samples[(kind, key, timestamp)] = (value, unit)
                except (KeyError, ValueError):
                    continue
    return files, samples


def write_openmetrics(path, samples, source=""):
    grouped = {}
    for (kind, key, timestamp), (value, unit) in samples.items():
        metric, identity = METRICS[kind]
        grouped.setdefault(metric, []).append((identity, key, value, timestamp, unit))
    lines = []
    for metric, entries in sorted(grouped.items()):
        lines.extend((f"# HELP {metric} Historical Ph2_ACF monitoring sample.", f"# TYPE {metric} gauge"))
        for identity, key, value, timestamp, unit in sorted(entries, key=lambda item: (item[1], item[3])):
            lines.append(f"{metric}{{{labels(identity, key, unit, source)}}} {value:.12g} {timestamp:.3f}")
    lines.append("# EOF")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def create_backfill(inputs, units, output_root, promtool="promtool", source=""):
    files, samples = collect_history(inputs, units)
    if not samples:
        raise ValueError("no monitoring samples found in the supplied CSV input")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    stage = Path(output_root).expanduser().resolve() / stamp
    stage.mkdir(parents=True, exist_ok=False)
    openmetrics = stage / "monitoring.openmetrics"
    blocks = stage / "blocks"
    write_openmetrics(openmetrics, samples, source)
    executable = shutil.which(str(promtool)) if not Path(promtool).is_file() else str(Path(promtool).resolve())
    if not executable:
        raise FileNotFoundError(f"promtool not found: {promtool}")
    subprocess.run([executable, "tsdb", "create-blocks-from", "openmetrics", str(openmetrics), str(blocks)], check=True)
    timestamps = [key[2] for key in samples]
    manifest = {"source": source, "files": [str(path) for path in files], "samples": len(samples), "first_utc": min(timestamps), "last_utc": max(timestamps)}
    (stage / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return stage, len(samples)
