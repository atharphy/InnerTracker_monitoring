#!/usr/bin/env python3

import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

from register_limits import REGISTER_LIMITS


def _prometheus_url():
    """Prometheus's actual listen address, from paths.conf via the
    PROMETHEUS_LISTEN_ADDRESS env var this script inherits from whatever
    launched it (ultimately lib/common.sh). Falls back to the stock default
    only if that's genuinely unset, so a non-default port (set deliberately
    to avoid a collision, as on a shared machine) doesn't leave this script
    silently querying a dead port forever."""
    addr = os.environ.get("PROMETHEUS_LISTEN_ADDRESS", "")
    if addr:
        host, _, port = addr.rpartition(":")
        if not host or host == "0.0.0.0":
            host = "localhost"
        return f"http://{host}:{port}"
    return "http://localhost:9090"


PROMETHEUS_URL = _prometheus_url()

OUTPUT = "cmsit_3d_chip_details_dashboard.json"
DASHBOARD_TITLE = "CMSIT 3D Chip Details"
DASHBOARD_UID = "cmsit-3d-chip-details"

GRAFANA_VERSION = "13.1.0"
PROMETHEUS_DATASOURCE_UID = "prometheus"

FRESHNESS_SECONDS = 120


def prom_query(query):
    url = (
        f"{PROMETHEUS_URL}/api/v1/query?"
        + urllib.parse.urlencode({"query": query})
    )

    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            data = json.load(response)
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Could not connect to Prometheus at {PROMETHEUS_URL}: {exc}"
        ) from exc

    if data.get("status") != "success":
        raise RuntimeError(f"Prometheus query failed: {data}")

    return data["data"]["result"]


def get_register_units():
    # An explicit range selector, not a bare instant query: immune to
    # PROMETHEUS_LOOKBACK_DELTA (set deliberately tight, ~3s, so a panel's
    # own live value disappears quickly once genuinely stale - see
    # fresh_expr()). Using that same tight window here to decide which
    # registers currently *exist* made the panel list itself flicker:
    # chips aren't written in perfect lockstep, so a register one chip
    # happened not to report in the last ~3s at the exact moment this
    # generator ran would vanish from the dashboard that cycle and
    # reappear the next. max_over_time over FRESHNESS_SECONDS decouples
    # "does this register exist at all" from "is this one sample fresh
    # enough to plot," which fresh_expr() below still enforces per panel.
    result = prom_query(f"max_over_time(cmsit_monitor_value[{FRESHNESS_SECONDS}s])")
    register_units = {}

    for item in result:
        metric = item.get("metric", {})

        register = metric.get("register")
        unit = metric.get("unit", "")

        if register and register not in register_units:
            register_units[register] = unit

    return dict(sorted(register_units.items()))


def query_variable(name, label, query):
    return {
        "name": name,
        "type": "query",
        "label": label,
        "hide": 0,
        "datasource": {
            "type": "prometheus",
            "uid": PROMETHEUS_DATASOURCE_UID,
        },
        "query": {
            "query": query,
            "refId": f"StandardVariableQuery-{name}",
        },
        "definition": query,
        "refresh": 1,
        "sort": 1,
        "multi": True,
        "includeAll": True,
        "allValue": ".*",
        "current": {
            "selected": True,
            "text": "All",
            "value": "$__all",
        },
        "options": [],
        "skipUrlSync": False,
    }


def module_variable():
    query = "label_values(cmsit_monitor_value, module_id)"

    return query_variable(
        name="module",
        label="Module",
        query=query,
    )


def efuse_variable():
    query = (
        "label_values("
        'cmsit_monitor_value{module_id=~"${module:regex}"}, '
        "chip_efuse"
        ")"
    )

    return query_variable(
        name="efuse",
        label="eFuse",
        query=query,
    )


def return_url_variable():
    return {
        "name": "return_url",
        "type": "textbox",
        "label": "Return URL",
        "hide": 2,
        "query": "/",
        "current": {
            "selected": True,
            "text": "/",
            "value": "/",
        },
        "options": [],
        "skipUrlSync": False,
    }


def make_back_panel():
    # 3D only: this dashboard is reached by opening a module/chip from the
    # 3D panel in a new tab (so the original 3D view's camera position is
    # never disturbed), so "back" here means closing this tab, not
    # navigating anywhere - window.close() only succeeds on a tab that was
    # opened via window.open(), which this one always is. href stays as a
    # fallback for the rare case a tab wasn't script-opened (e.g. someone
    # bookmarked this exact URL) and the browser refuses to close it.
    # Requires panels.disable_sanitize_html = true in Grafana's own config -
    # the default sanitizer strips onclick from a text panel.
    return {
        "id": 1,
        "type": "text",
        "title": "",
        "pluginVersion": GRAFANA_VERSION,
        "gridPos": {
            "x": 0,
            "y": 0,
            "w": 24,
            "h": 2,
        },
        "options": {
            "mode": "html",
            "content": (
                '<a href="${return_url:raw}" onclick="window.close()">'
                "← Close this tab to return to the detector map"
                "</a>"
            ),
        },
        "transparent": True,
    }


def fresh_expr(register):
    value_selector = (
        "cmsit_monitor_value{"
        f'register="{register}",'
        'module_id=~"${module:regex}",'
        'chip_efuse=~"${efuse:regex}"'
        "}"
    )

    update_selector = (
        "cmsit_monitor_last_update_seconds{"
        f'register="{register}",'
        'module_id=~"${module:regex}",'
        'chip_efuse=~"${efuse:regex}"'
        "}"
    )

    return (
        f"{value_selector} "
        "and on(module_id,chip_efuse,register,unit) "
        f"(time() - {update_selector} < {FRESHNESS_SECONDS})"
    )


def thresholds_for(register):
    info = REGISTER_LIMITS.get(register)

    if not info:
        return {
            "mode": "absolute",
            "steps": [
                {
                    "color": "green",
                    "value": None,
                }
            ],
        }

    return {
        "mode": "absolute",
        "steps": [
            {
                "color": "red",
                "value": None,
            },
            {
                "color": "green",
                "value": info["min"],
            },
            {
                "color": "red",
                "value": info["max"],
            },
        ],
    }


def y_axis_label(register, unit):
    if unit:
        return f"{register} [{unit}]"

    return register


def make_panel(register, unit, panel_id, x, y, w=12, h=8):
    ylabel = y_axis_label(register, unit)

    return {
        "id": panel_id,
        "type": "timeseries",
        "title": register,
        "pluginVersion": GRAFANA_VERSION,
        "datasource": {
            "type": "prometheus",
            "uid": PROMETHEUS_DATASOURCE_UID,
        },
        "gridPos": {
            "x": x,
            "y": y,
            "w": w,
            "h": h,
        },
        "targets": [
            {
                "refId": "A",
                "datasource": {
                    "type": "prometheus",
                    "uid": PROMETHEUS_DATASOURCE_UID,
                },
                "editorMode": "code",
                "expr": fresh_expr(register),
                "legendFormat": (
                    "{{module_id}} / eFuse {{chip_efuse}} / Chip {{chip}}"
                ),
                "range": True,
            }
        ],
        "fieldConfig": {
            "defaults": {
                "thresholds": thresholds_for(register),
                "custom": {
                    "axisLabel": ylabel,
                    "axisCenteredZero": False,
                    "axisColorMode": "text",
                    "axisPlacement": "auto",
                    "drawStyle": "line",
                    "lineInterpolation": "linear",
                    "lineWidth": 2,
                    "fillOpacity": 0,
                    "gradientMode": "none",
                    "showPoints": "auto",
                    "pointSize": 4,
                    "spanNulls": FRESHNESS_SECONDS * 1000,
                },
            },
            "overrides": [],
        },
        "options": {
            "legend": {
                "displayMode": "list",
                "placement": "bottom",
                "showLegend": True,
            },
            "tooltip": {
                "mode": "multi",
                "sort": "none",
            },
        },
    }


def make_dashboard():
    register_units = get_register_units()

    if not register_units:
        raise RuntimeError(
            "No registers were found in cmsit_monitor_value. "
            "Make sure Prometheus is receiving CMSIT monitoring metrics."
        )

    panels = [make_back_panel()]

    for index, (register, unit) in enumerate(register_units.items()):
        x = 0 if index % 2 == 0 else 12
        y = 2 + (index // 2) * 8

        panels.append(
            make_panel(
                register=register,
                unit=unit,
                panel_id=index + 2,
                x=x,
                y=y,
            )
        )

    return {
        "annotations": {
            "list": [],
        },
        "editable": True,
        "fiscalYearStartMonth": 0,
        "graphTooltip": 0,
        "id": None,
        "uid": DASHBOARD_UID,
        "title": DASHBOARD_TITLE,
        "tags": [
            "cmsit",
            "rd53",
            "monitoring",
            "details",
        ],
        "timezone": "browser",
        "schemaVersion": 41,
        "version": 1,
        "refresh": "5s",
        "time": {
            "from": "now-15m",
            "to": "now",
        },
        "templating": {
            "list": [
                module_variable(),
                efuse_variable(),
                return_url_variable(),
            ]
        },
        "panels": panels,
    }


def main():
    dashboard = make_dashboard()

    output_directory = Path("json_files")
    output_directory.mkdir(parents=True, exist_ok=True)
    output_path = output_directory / OUTPUT
    output_path.write_text(
        json.dumps(dashboard, indent=2),
        encoding="utf-8",
    )

    print(f"Wrote {output_path.resolve()}")
    print(f"Discovered {len(dashboard['panels'])} registers.")
    print(
        "Module and eFuse variables "
        "will be queried dynamically by Grafana."
    )


if __name__ == "__main__":
    main()
