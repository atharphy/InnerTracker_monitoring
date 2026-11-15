#!/usr/bin/env python3
"""Generate shared_config/{barrel,forward,endcap}_geometry.yaml directly from
the cabling DB export.

Replaces the board/optical/hybrid join used by prepare_module_geometry.py: the
cabling DB's observed layer already carries module_serial and chip eFuses next
to the module's physical position, so this goes straight from the DB export to
the module-keyed geometry YAML that shared_config/sync_dashboards.py watches
and propagates to all three Grafana dashboards (and the 3D panel) on its own.

Usage:
    python3 geometry_from_cabling_db.py TBPX_export.csv TFPX_export.csv TEPX_export.csv
    python3 geometry_from_cabling_db.py --dry-run cabling_export.csv
"""

import argparse
import csv
import importlib.util
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

try:
    import yaml
except ImportError as exc:
    raise SystemExit(
        "PyYAML is required. Install it with: python3 -m pip install --user pyyaml"
    ) from exc

ROOT = Path(__file__).resolve().parent
DASHBOARDS_ROOT = ROOT.parent
PARTS_PROJECT = DASHBOARDS_ROOT / "inner_tracker_dashboard_parts"

NOMINAL_POSITIONS = (
    DASHBOARDS_ROOT
    / "inner_tracker_3d_dashboard"
    / "exports"
    / "module_counts"
    / "module_positions.csv"
)

OUTPUTS = {
    "TBPX": "barrel_geometry.yaml",
    "TFPX": "forward_geometry.yaml",
    "TEPX": "endcap_geometry.yaml",
}

HEADERS = {
    "TBPX": "# Shared TBPX module positions for Parts, Interactive and 3D.\n",
    "TFPX": "# Shared TFPX module positions for Parts, Interactive and 3D.\n",
    "TEPX": "# Shared TEPX module positions for Parts, Interactive and 3D.\n",
}


def _load_layouts():
    # config.py's load_template() reads "innertracker_template/..." relative
    # to the CWD, so import it with the CWD switched to its own directory.
    cwd = os.getcwd()
    os.chdir(PARTS_PROJECT)
    try:
        spec = importlib.util.spec_from_file_location(
            "inner_tracker_dashboard_parts_config", PARTS_PROJECT / "config.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    finally:
        os.chdir(cwd)
    return module.BARREL_LAYOUT, module.FORWARD_LAYOUT, module.ENDCAP_LAYOUT


BARREL_LAYOUT, FORWARD_LAYOUT, ENDCAP_LAYOUT = _load_layouts()


def phi_deg(x, y):
    return math.degrees(math.atan2(float(y), float(x))) % 360


def angular_distance(a, b):
    diff = abs(a - b) % 360
    return min(diff, 360 - diff)


def load_ladder_phi_table(nominal_csv):
    by_layer_sign = defaultdict(dict)
    with Path(nominal_csv).open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            if row["subdetector"] != "TBPX":
                continue
            layer = int(row["layer"])
            ladder = int(row["ladder"])
            sign = 1 if ladder > 0 else -1
            if ladder in by_layer_sign[(layer, sign)]:
                continue
            by_layer_sign[(layer, sign)][ladder] = phi_deg(row["x_mm"], row["y_mm"])
    return by_layer_sign


def nearest_ladder(ladder_phi_table, layer, sign, phi):
    candidates = ladder_phi_table.get((layer, sign))
    if not candidates:
        raise ValueError(f"No nominal ladders known for layer {layer}, sign {sign}.")
    return min(candidates, key=lambda ladder: angular_distance(candidates[ladder], phi))


def load_cabling_rows(csv_paths):
    rows = []
    for csv_path in csv_paths:
        with Path(csv_path).open(newline="", encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                if row.get("module_serial", "").strip():
                    rows.append(row)
    return rows


def chip_dict(row):
    chips = {}
    for chip in range(4):
        efuse = row.get(f"chip{chip}_efuse", "").strip()
        if efuse:
            chips[str(chip)] = efuse
    return chips


def build_barrel(rows, ladder_phi_table, warnings):
    buckets = defaultdict(list)
    for row in rows:
        if row["module_section"] != "TBPX":
            continue
        layer = int(row["module_layer"])
        sign = 1 if row["is_plus_x_side"] == "1" else -1
        phi = float(row["module_phi_deg"])
        ladder = nearest_ladder(ladder_phi_table, layer, sign, phi) * sign
        z_side = "z+" if row["is_plus_z_end"] == "1" else "z-"
        buckets[(layer, ladder, z_side)].append(row)

    modules = {}
    for (layer, ladder, z_side), bucket_rows in buckets.items():
        bucket_rows.sort(key=lambda row: int(row["module_ring"]))
        max_modules = (
            BARREL_LAYOUT[layer]["z_plus_modules"]
            if z_side == "z+"
            else BARREL_LAYOUT[layer]["z_minus_modules"]
        )
        for index, row in enumerate(bucket_rows, start=1):
            module = row["module_serial"].strip()
            if index > max_modules:
                warnings.append(
                    f"{module}: layer {layer} ladder {ladder} {z_side} rank {index} "
                    f"exceeds {max_modules} expected modules; skipped."
                )
                continue
            chips = chip_dict(row)
            if not chips:
                warnings.append(f"{module}: has no chip eFuses; skipped.")
                continue
            if len(chips) < 4:
                warnings.append(f"{module}: only {len(chips)} of 4 chip eFuse(s); showing module with the chips available.")
            if module in modules:
                warnings.append(f"{module}: appears more than once; skipped duplicate.")
                continue
            modules[module] = {
                "layer": layer,
                "signed_ladder": ladder,
                "z_side": z_side,
                "module_index": index,
                "chips": chips,
            }
    return modules


def build_ring(rows, section, layout, warnings):
    buckets = defaultdict(list)
    for row in rows:
        if row["module_section"] != section:
            continue
        disk = int(row["module_layer"])
        ring = int(row["module_ring"])
        half = "upper" if row["is_plus_x_side"] == "1" else "lower"
        detector_side = "+z" if row["is_plus_z_end"] == "1" else "-z"
        buckets[(disk, ring, half, detector_side)].append(row)

    modules = {}
    for (disk, ring, half, detector_side), bucket_rows in buckets.items():
        def signed_phi(row):
            phi = float(row["module_phi_deg"])
            return phi - 360 if phi > 180 else phi

        bucket_rows.sort(key=signed_phi)
        max_modules = layout["rings"][ring]["modules_per_half"]
        for index, row in enumerate(bucket_rows):
            module = row["module_serial"].strip()
            if index >= max_modules:
                warnings.append(
                    f"{module}: disk {disk} ring {ring} {half} {detector_side} rank {index} "
                    f"exceeds {max_modules} expected modules; skipped."
                )
                continue
            chips = chip_dict(row)
            if not chips:
                warnings.append(f"{module}: has no chip eFuses; skipped.")
                continue
            if len(chips) < 4:
                warnings.append(f"{module}: only {len(chips)} of 4 chip eFuse(s); showing module with the chips available.")
            if module in modules:
                warnings.append(f"{module}: appears more than once; skipped duplicate.")
                continue
            modules[module] = {
                "detector_side": detector_side,
                "disk": disk,
                "ring": ring,
                "half": half,
                "module_index": index,
                "chips": chips,
            }
    return modules


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cabling_csv", nargs="+", help="cabling DB export CSV(s)")
    parser.add_argument("--nominal-positions", default=str(NOMINAL_POSITIONS))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    ladder_phi_table = load_ladder_phi_table(args.nominal_positions)
    rows = load_cabling_rows(args.cabling_csv)

    warnings = []
    by_section = {
        "TBPX": build_barrel(rows, ladder_phi_table, warnings),
        "TFPX": build_ring(rows, "TFPX", FORWARD_LAYOUT, warnings),
        "TEPX": build_ring(rows, "TEPX", ENDCAP_LAYOUT, warnings),
    }

    for warning in warnings:
        print(f"WARNING: {warning}")

    for section, modules in by_section.items():
        output = ROOT / OUTPUTS[section]

        # Merge onto whatever is already there (manually-added modules this
        # script never saw) rather than replacing the file outright. A module
        # name present in both wins from the DB export, since that's the
        # fresher, authoritative read for that module.
        existing = {}
        if output.exists():
            existing = yaml.safe_load(output.read_text(encoding="utf-8")) or {}
            if not isinstance(existing, dict):
                raise ValueError(f"{output} must contain a module-name mapping.")
        merged = {**existing, **modules}

        if args.dry_run:
            added = sorted(set(modules) - set(existing))
            print(
                f"Would write {output} ({len(merged)} module(s) total, "
                f"{len(added)} new/updated from the DB export)."
            )
            continue
        output.write_text(
            HEADERS[section]
            + yaml.safe_dump(merged, sort_keys=False, allow_unicode=False),
            encoding="utf-8",
        )
        print(f"Updated {output} ({len(merged)} module(s) total).")


if __name__ == "__main__":
    main()
