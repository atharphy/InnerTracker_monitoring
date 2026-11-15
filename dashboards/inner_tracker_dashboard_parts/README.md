# CMS Phase-2 Inner Tracker Detector Parts Dashboard

This project generates a Grafana Business Charts dashboard for building a
custom workspace from independently selected detector parts.

## Selection workflow

The Business Charts panel provides three context-sensitive selectors:

1. Subdetector: `TBPX`, `TEPX`, or `TFPX`.
2. Geometry: Barrel Layer 1--4, TEPX Disk 1--4, or TFPX Disk 1--8.
3. Part:
   - TBPX: `Complete`, `Ladder (+) Z (+)`, `Ladder (+) Z (-)`,
     `Ladder (-) Z (+)`, or `Ladder (-) Z (-)`.
   - TEPX/TFPX: `Complete`, `Left (+Z side)`, `Right (+Z side)`,
     `Left (-Z side)`, or `Right (-Z side)`.

Select `Add panel` to retain the chosen part in the workspace. Every detector
card has its own `Delete` control and `-`/`+` size controls. The three size
presets are Small, Medium, and Large. Large cards span the full workspace
width; Small and Medium cards share rows on wide displays. Cards are
independent, so Barrel, Endcap, and Forward parts can be compared in the same
Business Charts panel.
`Complete` displays one continuous signed-ladder/signed-Z map for a TBPX layer.
For an Endcap or Forward disk it displays the complete circular `+Z` and `-Z`
detector sides together. Selecting a specific part keeps the existing focused
map.
Expanded selector menus move the detector-card area downward to prevent menu,
message, and card overlap. A single ring card uses the full available width and
a taller geometry area; multiple cards switch to the responsive comparison
layout.

Barrel cards retain signed-ladder and module-position-along-Z labels. Ring
cards divide disks on the vertical Y axis, so Left and Right are horizontal
detector sides rather than upper and lower semicircles. Ring cards preserve the
interactive viewer's blue Inner Disk bands, orange Outer Disk bands, module
gaps, dark empty-module fill, lighter internal divisions, and live-chip colors.
Strong module
boundaries open all module chips in the chip-detail dashboard. Individual chip
areas open only the selected chip.

Live chips display their register value inside the geometry. Hovering a live
chip brightens its outline, adds a shadow, and shows detector position,
hardware identifiers, chip number, register, value, and unit. Module-boundary
hover shows the corresponding module and hardware information.

## Requirements

- Python 3
- PyYAML
- Grafana 13.1.0
- Business Charts 7.2.5
- Prometheus datasource UID `prometheus`

```bash
python3 -m pip install --user pyyaml
```

## Generate dashboards

Run from this directory:

```bash
python3 generate_dashboard.py
```

The configured registers produce:

```text
json_files/cmsit_internal_ntc_abs_parts_dashboard.json
json_files/cmsit_internal_ntc_rel_parts_dashboard.json
```

Generate the shared chip-detail dashboard separately:

```bash
python3 generate_dashboard_chip_details.py
```

This produces:

```text
json_files/cmsit_parts_chip_details_dashboard.json
```

Its Grafana UID is `cmsit-parts-chip-details`. Parts detector cards link to
this UID, so it can coexist with the Interactive dashboard's
`cmsit-chip-details` dashboard without replacing it.

All JSON output is written to `json_files/`, which is created automatically.
The geometry mappings remain in `barrel_geometry.yaml`,
`forward_geometry.yaml`, and `endcap_geometry.yaml`.

## Workspace behavior

The selected-card list and current selector values are stored in browser local
storage using the Grafana dashboard path and register as the key. Added cards
survive monitoring refreshes, navigation to chip details, Back navigation,
browser reloads, and reopening the Parts dashboard. A card is removed from the
saved workspace only when its Delete control is used.
The selected Small, Medium, or Large size is saved with each card.

Opening module or chip details also stores the current page position. Returning
with the chip-detail Back control restores the saved cards and scrolls back to
the same area of the Parts workspace.

The saved workspace belongs to the current browser profile and Grafana origin.
Opening the dashboard in another browser or on another computer starts with a
separate workspace.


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
   `/home/bootcamp/grafana/data/provisioned-dashboards/cmsit-parts`.
3. Add the following provider to Grafana's `conf/provisioning/dashboards/cmsit-parts.yaml`
   (or `/etc/grafana/provisioning/dashboards/cmsit-parts.yaml` for a package installation).
   Replace the path with your actual absolute output directory:
   ```yaml
   apiVersion: 1
   providers:
     - name: cmsit-cmsit-parts
       orgId: 1
       folder: CMSIT
       type: file
       disableDeletion: true
       allowUiUpdates: false
       updateIntervalSeconds: 10
       options:
         path: /home/bootcamp/grafana/data/provisioned-dashboards/cmsit-parts
   ```
4. Generate once, then restart Grafana to load the new provider:
   ```bash
   .venv/bin/python watch_geometry.py --once --output /home/bootcamp/grafana/data/provisioned-dashboards/cmsit-parts
   ```
5. Run the watcher continuously (use your service manager for restart on boot):
   ```bash
   .venv/bin/python watch_geometry.py --output /home/bootcamp/grafana/data/provisioned-dashboards/cmsit-parts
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
