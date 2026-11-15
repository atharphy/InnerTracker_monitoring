#!/usr/bin/env python3

import argparse
import csv
from collections import defaultdict
from pathlib import Path

try:
    import yaml
except ImportError as exc:
    raise SystemExit(
        "PyYAML is required. Install it with: python3 -m pip install --user pyyaml"
    ) from exc


GEOMETRY_FILES = (
    "barrel_geometry.yaml",
    "forward_geometry.yaml",
    "endcap_geometry.yaml",
)


def value(row, *names):
    for name in names:
        candidate = row.get(name)
        if candidate is not None and str(candidate).strip():
            return str(candidate).strip()
    return ""


def load_lookup(filename):
    by_hardware = defaultdict(list)
    seen_efuses = {}

    with Path(filename).open(newline="", encoding="utf-8-sig") as stream:
        for line, row in enumerate(csv.DictReader(stream), start=2):
            board = value(row, "board")
            optical = value(row, "optical", "optical_group")
            hybrid = value(row, "hybrid")
            chip_text = value(row, "chip", "chip_id")
            efuse = value(row, "efuse", "efuse_code")
            module = value(row, "module", "module_serial", "module_name")

            if not all((board, optical, hybrid, chip_text, efuse, module)):
                raise ValueError(f"Incomplete lookup row {line}: {row}")
            try:
                chip = int(chip_text)
            except ValueError as exc:
                raise ValueError(f"Invalid chip ID on lookup row {line}: {chip_text}") from exc
            if chip not in range(4):
                raise ValueError(f"Chip ID on row {line} must be between 0 and 3.")

            identity = (module, chip)
            previous = seen_efuses.get(efuse)
            if previous is not None and previous != identity:
                raise ValueError(f"eFuse {efuse} is assigned to both {previous} and {identity}.")
            seen_efuses[efuse] = identity
            by_hardware[(board, optical, hybrid)].append(
                {"module": module, "chip": chip, "efuse": efuse}
            )

    return by_hardware


def chip_map(records, source_key):
    modules = {record["module"] for record in records}
    if len(modules) != 1:
        raise ValueError(f"{source_key} resolves to multiple modules: {sorted(modules)}")

    chips = {}
    for record in records:
        chip = record["chip"]
        if chip in chips and chips[chip] != record["efuse"]:
            raise ValueError(f"{source_key} has conflicting eFuses for chip {chip}.")
        chips[chip] = record["efuse"]

    expected = {0, 1} if len(chips) == 2 else {0, 1, 2, 3}
    if set(chips) != expected:
        raise ValueError(
            f"{source_key} has chip IDs {sorted(chips)}; "
            "expected [0, 1] or [0, 1, 2, 3]."
        )
    return next(iter(modules)), dict(sorted(chips.items()))


def convert_geometry(data, by_hardware, filename):
    converted = {}
    for source_key, location in data.items():
        if not isinstance(location, dict):
            raise ValueError(f"Invalid geometry entry {source_key!r} in {filename}.")

        parts = str(source_key).split("/")
        if len(parts) != 3:
            raise ValueError(
                f"Geometry key {source_key!r} in {filename} must be board/optical/hybrid."
            )
        records = by_hardware.get(tuple(parts), [])
        if not records:
            raise ValueError(f"No lookup rows match {source_key!r} in {filename}.")

        module, chips = chip_map(records, source_key)
        if module in converted:
            raise ValueError(f"Module {module!r} occupies multiple positions in {filename}.")
        converted[module] = dict(location)
        converted[module]["chips"] = chips
    return converted


def main():
    parser = argparse.ArgumentParser(
        description="Generate this dashboard's module/eFuse geometry YAML files."
    )
    parser.add_argument(
        "lookup_csv",
        help="CSV containing board,optical,hybrid,chip,efuse,module",
    )
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    templates = root / "hardware_geometry"
    by_hardware = load_lookup(args.lookup_csv)

    for name in GEOMETRY_FILES:
        source = templates / name
        output = root / name
        data = yaml.safe_load(source.read_text(encoding="utf-8")) or {}
        converted = convert_geometry(data, by_hardware, source)
        if args.dry_run:
            print(f"Would write {output} ({len(converted)} module(s)).")
            continue
        output.write_text(
            yaml.safe_dump(converted, sort_keys=False, allow_unicode=False),
            encoding="utf-8",
        )
        print(f"Updated {output} ({len(converted)} module(s)).")


if __name__ == "__main__":
    main()
