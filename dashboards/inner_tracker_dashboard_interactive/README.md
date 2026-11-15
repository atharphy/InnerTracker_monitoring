# CMS Phase-2 Inner Tracker Grafana Dashboard Generator

This directory generates interactive Grafana detector-monitoring dashboards for
the CMS Phase-2 Inner Tracker using the Business Charts panel and Apache ECharts
custom series.

## Requirements

- Python 3
- PyYAML
- Grafana with Business Charts installed
- A Prometheus data source with UID `prometheus`

```bash
python3 -m pip install PyYAML
```

The configured versions are Grafana `13.1.0` and Business Charts `7.2.5`.

## Generate dashboards

Run from this directory:

```bash
python3 generate_dashboard.py
```

The configured registers currently produce:

```text
json_files/cmsit_internal_ntc_abs_dashboard.json
json_files/cmsit_internal_ntc_abs_barrel_dashboard.json
json_files/cmsit_internal_ntc_abs_forward_dashboard.json
json_files/cmsit_internal_ntc_abs_endcap_dashboard.json
json_files/cmsit_internal_ntc_rel_dashboard.json
json_files/cmsit_internal_ntc_rel_barrel_dashboard.json
json_files/cmsit_internal_ntc_rel_forward_dashboard.json
json_files/cmsit_internal_ntc_rel_endcap_dashboard.json
```

The combined dashboard retains the complete Barrel, Forward, and Endcap views.
The Barrel-only dashboard has one panel for each of its four layers. Forward and
Endcap dashboards have one panel for every disk on both detector sides.

Generate the chip-detail dashboard separately:

```bash
python3 generate_dashboard_chip_details.py
```

This produces `json_files/cmsit_chip_details_dashboard.json`. Both generators
create the `json_files` directory automatically when it does not exist.
Chip and module links pass the originating detector dashboard URL to the detail
dashboard. Its Back control returns to that originating dashboard.

## Interactive navigation

Forward and endcap:

```text
Overview → Disk → Left or right half
```

Barrel:

```text
Overview → Quadrant in the selected layer
```

Every barrel layer has invisible hit regions in the empty horizontal and
vertical gaps between its central axes and its modules. Hovering an axis-adjacent
gap previews that quadrant; clicking expands it while preserving the other
three layer plots. Every detail view keeps Back and Home controls. X and Y axes,
ticks, labels, and names remain visible in active barrel views.

Selecting a forward/endcap disk enlarges it while preserving the other disks as
clickable thumbnails in the same panel.

The individual Forward dashboard uses three disk panels per row. The individual
Endcap dashboard uses two disk panels per row. Isolated disk panels use a
tighter detector viewport and omit the duplicate in-chart heading.

Module and chip monitoring are separate actions:

- click the stronger module boundary to open the detail dashboard with
  `chip=All`;
- click a colored chip to open the detail dashboard for that chip only.

## Source layout

```text
inner_tracker_dashboard/
├── generate_dashboard.py
├── generate_dashboard_chip_details.py
├── config.py
├── geometry.py
├── templates.py
├── panels.py
├── register_limits.py
├── barrel_geometry.yaml
├── forward_geometry.yaml
├── endcap_geometry.yaml
├── INTERACTIVE_VIEWER_DESIGN.md
└── innertracker_template/
    ├── interaction.js
    ├── navigation.js
    ├── hover.js
    ├── barrel.js
    └── ring.js
```

Business Charts requires one `getOption` program per panel. `templates.py`
combines the three shared JavaScript files with either `barrel.js` or `ring.js`
and injects the detector configuration.

- `interaction.js` manages chart state, events, hover identity, ECharts updates,
  and module/chip dashboard URLs.
- `navigation.js` manages selection, history, Back/Home, and breadcrumbs.
- `hover.js` contains shared transition and highlight styling.
- `ring.js` renders forward/endcap disks, halves, modules, and chips.
- `barrel.js` renders layers, quadrants, modules, and chips.

## Geometry and registers

Hardware mappings are stored in:

```text
barrel_geometry.yaml
forward_geometry.yaml
endcap_geometry.yaml
```

Mapping keys use the module serial number. Each module entry also records the
expected eFuse for local chip IDs 0--1 or 0--3. Detector layout constants and
the register list are in `config.py`. Limits and units are in
`register_limits.py`.

After changing geometry, layouts, registers, or JavaScript, rerun
`generate_dashboard.py` and import the generated JSON files into Grafana.

Python caches, `.DS_Store`, and temporary files are not required when
transferring the directory. Generated JSON files may be transferred directly or
regenerated on the destination computer.


## Complete disk population and Dee-face shading

Disk maps include both faces of the paired Dees. Per full disk (one Z side),
TFPX rings 1–4 contain **20, 32, 24, 32** modules (108 total), and TEPX
rings 1–5 contain **20, 28, 36, 44, 48** (176 total). Each spatial half has
half these counts. Together with 756 TBPX modules this gives 3892 positions.

Blue/orange bands retain the ring grouping. Empty module sectors use a lighter
shade for the front face and a darker shade for the back face; measured chips
retain their measurement/status colors. Here front means the face toward larger
absolute Z, not the face toward the viewer. Hover metadata identifies the face.
TFPX index parity selects the face; TEPX ring parity selects the face, matching
the 3D model. These are schematic sector maps, not dimensioned mechanical views.

Disk `module_index` is zero-based across **all positions in a half/ring**,
matching the 3D dashboard: TFPX ranges are 0–9, 0–15, 0–11, 0–15;
TEPX ranges are 0–9, 0–13, 0–17, 0–21, 0–23. Existing disk mappings from the
old half-population layout should be checked against the 3D location convention;
do not automatically double indices. TBPX addressing is unchanged.

## Automatic YAML updates without JSON imports

One-time setup on the Grafana host:

1. Create a Python environment in this project and install PyYAML:
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install PyYAML
   ```
2. Choose a dedicated output directory readable by Grafana, for example
   `/home/bootcamp/grafana/data/provisioned-dashboards/cmsit-interactive`.
3. Add the following provider to Grafana's `conf/provisioning/dashboards/cmsit-interactive.yaml`
   (or `/etc/grafana/provisioning/dashboards/cmsit-interactive.yaml` for a package installation).
   Replace the path with your actual absolute output directory:
   ```yaml
   apiVersion: 1
   providers:
     - name: cmsit-cmsit-interactive
       orgId: 1
       folder: CMSIT
       type: file
       disableDeletion: true
       allowUiUpdates: false
       updateIntervalSeconds: 10
       options:
         path: /home/bootcamp/grafana/data/provisioned-dashboards/cmsit-interactive
   ```
4. Generate once, then restart Grafana to load the new provider:
   ```bash
   .venv/bin/python watch_geometry.py --once --output /home/bootcamp/grafana/data/provisioned-dashboards/cmsit-interactive
   ```
5. Run the watcher continuously (use your service manager for restart on boot):
   ```bash
   .venv/bin/python watch_geometry.py --output /home/bootcamp/grafana/data/provisioned-dashboards/cmsit-interactive
   ```

Edit this project's **root** `barrel_geometry.yaml`, `forward_geometry.yaml`,
and `endcap_geometry.yaml`: module name, location and chip/eFuse mapping, using
the existing examples. The watcher checks every two seconds and publishes only
validated dashboards; Grafana polls the directory every ten seconds. Invalid
YAML leaves the previous dashboards intact and logs an error. Refresh the browser
to load a changed dashboard definition; the panel's normal five-second data
refresh does not necessarily reload Grafana's dashboard definition. No JSON
import is needed after setup. Measurement data still requires matching exporter
labels and the existing Prometheus datasource.

If using `hardware_geometry/` plus a lookup CSV instead, first run
`prepare_module_geometry.py LOOKUP.csv` to update the root YAML files. The watcher
then picks those up. It watches root mapping YAML, not the lookup CSV itself.
Use separate output directories/providers for Parts and Interactive. Never point
two provisioning providers at the same dashboard UID. Back up existing dashboards
before moving their UIDs under provisioning; subsequent UI edits are intentionally
disabled because YAML and generator source are authoritative.
