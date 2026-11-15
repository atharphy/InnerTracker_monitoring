import csv
import math
from datetime import datetime, timezone
from pathlib import Path

MONITORING_IDENTITY = ("board", "optical", "portcard_id", "lpgbt_efuse", "hybrid", "chip", "module_id", "chip_efuse")
RD53_IDENTITY = ("board", "optical", "hybrid", "chip", "efuse", "module")
LPGBT_IDENTITY = ("board", "optical", "lpgbt", "lpgbt_efuse", "portcard_efuse")
SCHEMAS = (("monitoring", MONITORING_IDENTITY), ("rd53", RD53_IDENTITY), ("lpgbt", LPGBT_IDENTITY))


def read_config(path):
    values = {}
    with Path(path).open(encoding="utf-8") as source:
        for raw in source:
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            key, separator, value = line.partition("=")
            if not separator:
                raise ValueError(f"invalid setting in {path}: {raw.rstrip()}")
            values[key.strip().lower()] = value.strip()
    return values


def resolve_path(value, base):
    path = Path(value).expanduser()
    return path if path.is_absolute() else (Path(base) / path).resolve()


def physical_unit(register):
    if any(name in register for name in ("TEMPSENS", "RADSENS", "INTERNAL_NTC", "LPGBT_TEMP")):
        return "C"
    if "CURR" in register:
        return "uA"
    if register in {"VDDA", "VDDD", "VINA", "VIND", "VOFS"}:
        return "V"
    return ""


def load_virtual_units(path):
    units = {}
    path = Path(path)
    if path.is_file():
        with path.open(encoding="utf-8") as source:
            for raw in source:
                fields = [field.strip() for field in raw.split("#", 1)[0].split("|")]
                if len(fields) in (3, 4) and fields[0]:
                    units[fields[0]] = fields[1]
    return units


def schema_for(header):
    fields = set(header or ())
    return next(((name, identity) for name, identity in SCHEMAS if set(identity).issubset(fields)), (None, ()))


def row_timestamp(row):
    return datetime.strptime(f"{row['date']} {row['time']}", "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc).timestamp()


def row_samples(row, schema, identity_columns, units):
    identity = tuple(row.get(name, "") for name in identity_columns)
    timestamp = row_timestamp(row)

    if "register" in row and "value" in row:
        register = row.get("register", "")
        raw_value = row.get("value", "")
        if not register or raw_value in (None, ""):
            return
        try:
            value = float(raw_value)
        except ValueError:
            return
        if not math.isfinite(value):
            return
        unit = row.get("unit") or units.get(register, physical_unit(register))
        yield f"{schema}_value", identity + (register,), value, timestamp, unit

        raw_error = row.get("error", "")
        if raw_error not in (None, ""):
            try:
                error_value = float(raw_error)
            except ValueError:
                error_value = None
            if error_value is not None and math.isfinite(error_value):
                yield f"{schema}_error", identity + (register,), error_value, timestamp, unit
        return

    ignored = set(identity_columns) | {"date", "time"}
    for column, raw in row.items():
        if column in ignored or raw in (None, ""):
            continue
        is_error = column.endswith("__error")
        is_value = column.endswith("_value")
        if schema == "monitoring" and not (is_error or is_value):
            continue
        register = column[:-7] if is_error else column[:-6] if is_value else column
        try:
            value = float(raw)
        except ValueError:
            continue
        if not math.isfinite(value):
            continue
        kind = f"{schema}_error" if is_error else f"{schema}_value"
        yield kind, identity + (register,), value, timestamp, units.get(register, physical_unit(register))


def csv_candidates(inputs):
    paths = set()
    for item in inputs:
        path = Path(item).expanduser().resolve()
        if path.is_dir():
            paths.update(path.rglob("*.csv"))
        elif path.is_file():
            paths.add(path)
    return sorted(path for path in paths if path.name != "dca_mapping.csv" and not path.name.endswith("_efuse_modules.csv") and "_lpgbt_portcards" not in path.name)


def escape_label(value):
    return str(value).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def labels(identity_names, key, unit, source=""):
    values = {"source": source} if source else {}
    values.update(zip(identity_names, key[:-1]))
    if "optical" in values:
        values["optical_group"] = values.pop("optical")
    values.update(register=key[-1], unit=unit)
    return ",".join(f'{name}="{escape_label(value)}"' for name, value in values.items())
