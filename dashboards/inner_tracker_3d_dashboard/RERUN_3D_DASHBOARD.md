# Rerunning the CMSIT Inner Tracker 3D Dashboard

The 3D dashboard is a Grafana panel plugin. The geometry preparation step
creates `src/generatedModuleMapping.json`; `npm run build` then includes that
mapping in the plugin's `dist/` directory.

The monitoring metrics and the mapping CSV must identify each chip with these
fields:

```text
board, optical, hybrid, chip, efuse, module
```

The 3D dashboard uses `module` to place measurements in the detector geometry
and uses `chip` plus `efuse` to validate the chip assignment. Board, optical
group, and hybrid labels remain available for diagnostics, but they are not the
primary detector identity shown by the dashboard.

## 1. Regenerate the module mapping

From the `QUAD_Gainopt` directory, run the common preparation script with the
DCA lookup CSV:

```bash
cd /home/bootcamp/atahmad/julies_dir/QUAD_Gainopt

python3 prepare_module_geometry.py \
  Run000027_Run000002_CMSIT_RD53B_efuse_modules.csv
```

Verify the generated 3D mapping:

```bash
cat inner_tracker_3d_dashboard/src/generatedModuleMapping.json
```

Each module entry should contain its detector position and a chip-to-eFuse
mapping. For example:

```json
{
  "E4-1069": {
    "subdetector": "TBPX",
    "layer": 3,
    "signed_ladder": 1,
    "z_side": "z+",
    "module_index": 1,
    "chips": {
      "0": "706705",
      "1": "705617",
      "2": "707217",
      "3": "707633"
    }
  }
}
```

## 2. Build the panel plugin

When TypeScript or other frontend source code changes, increment the patch
version in both `package.json` and `package-lock.json` before rebuilding. Also
update the panel's `pluginVersion` in
`provisioning/dashboards/cmsit-inner-tracker-3d.json`. Grafana caches frontend
plugins by version; replacing a bundle without changing its version can leave
the browser running old tooltip and drill-down code.

```bash
cd /home/bootcamp/atahmad/julies_dir/QUAD_Gainopt/inner_tracker_3d_dashboard

export PATH="$HOME/.local/node-v22.23.1-linux-x64/bin:$PATH"
hash -r

# Required only when node_modules is absent or dependencies changed.
npm ci

npm run typecheck
npm run test:ci
npm run build
```

Confirm that the mapping was copied into the build:

```bash
cat dist/generatedModuleMapping.json
```

The source and built mappings should be identical:

```bash
sha256sum \
  src/generatedModuleMapping.json \
  dist/generatedModuleMapping.json
```

## 3. Deploy the updated plugin

Stop only the standalone Grafana instance:

```bash
PID="$(pgrep -f '^./bin/grafana server --homepath=/home/bootcamp/grafana' | head -1)"

if [ -n "$PID" ]; then
  kill -TERM "$PID"
  sleep 3
fi
```

Replace the installed plugin with the new build:

```bash
PLUGIN=/home/bootcamp/grafana/data/plugins/atharphy-cmsitinnertracker3d-panel

rm -rf "$PLUGIN"
mkdir -p "$PLUGIN"
cp -a dist/. "$PLUGIN/"
```

Verify that the installed plugin contains the same mapping and JavaScript
bundle as the build:

```bash
sha256sum \
  dist/module.js \
  "$PLUGIN/module.js"

cat "$PLUGIN/generatedModuleMapping.json"
```

## 4. Install the updated dashboard definition

The dashboard definition must allow the plugin to use its generated mapping.
It must not contain an old `hardwareMappingJson` option keyed by values such as
`0/0/0`. The series legend should use the stable module and chip identities:

```text
{{module}} / eFuse {{efuse}} / Chip {{chip}}
```

Check the source dashboard:

```bash
grep -nE \
  'hardwareMappingJson|legendFormat|detailsDashboardUid' \
  provisioning/dashboards/cmsit-inner-tracker-3d.json
```

The expected detail dashboard UID is:

```text
cmsit-parts-chip-details
```

Copy the dashboard definition to the standalone Grafana provisioning
directory:

```bash
DASHBOARD_SOURCE=provisioning/dashboards/cmsit-inner-tracker-3d.json
DASHBOARD_TARGET=/home/bootcamp/grafana/data/provisioned-dashboards/cmsit-inner-tracker-3d/cmsit-inner-tracker-3d.json

mkdir -p "$(dirname "$DASHBOARD_TARGET")"
cp "$DASHBOARD_SOURCE" "$DASHBOARD_TARGET"
```

## 5. Install the chip-details dashboard

Clicking a measured chip opens the dashboard whose UID is
`cmsit-parts-chip-details`. Generate the current dashboard JSON from the parts
dashboard directory:

```bash
cd /home/bootcamp/atahmad/julies_dir/QUAD_Gainopt/inner_tracker_dashboard_parts

python3 generate_dashboard_chip_details.py
```

Import or update this file in Grafana:

```text
json_files/cmsit_parts_chip_details_dashboard.json
```

The detail dashboard must provide the variables `module`, `efuse`, and `chip`.
Its PromQL selectors should filter on those labels. The 3D panel passes these
variables automatically when a measured chip is selected.

## 6. Restart and verify Grafana

```bash
cd /home/bootcamp/grafana

nohup ./bin/grafana server \
  --homepath=/home/bootcamp/grafana \
  cfg:server.http_port=3300 \
  > grafana.log 2>&1 &

echo $! > grafana.pid
sleep 5
curl http://localhost:3300/api/health
```

Verify the installed dashboard definition:

```bash
grep -nE \
  'hardwareMappingJson|legendFormat|detailsDashboardUid' \
  /home/bootcamp/grafana/data/provisioned-dashboards/cmsit-inner-tracker-3d/cmsit-inner-tracker-3d.json
```

Hard-refresh the browser with `Ctrl+Shift+R` or `Cmd+Shift+R` after Grafana
becomes healthy.

## 7. Verify the live labels and drill-down query

Confirm that the exporter exposes module and eFuse labels:

```bash
curl -s http://localhost:9101/metrics | \
  grep 'cmsit_monitor_value' | \
  head
```

A sample should resemble:

```text
cmsit_monitor_value{...,chip="0",efuse="706705",module="E4-1069",register="VINA",unit="V"} 1.24
```

Confirm that Prometheus can retrieve a particular chip:

```bash
curl -sG http://localhost:9090/api/v1/query \
  --data-urlencode \
  'query=cmsit_monitor_value{module="E4-1069",efuse="706705",chip="0",register="VINA"}'
```

Finally, open the 3D dashboard, select a register, and click a colored chip.
Use a normal click to open all chips belonging to the selected module. Use
`Shift+click` to open only the selected chip and its eFuse. The detail dashboard
should display live register panels for the selected scope.

## Troubleshooting

### The 3D panel shows hardware coordinates

If the legend still shows board, optical group, hybrid, and chip, the active
dashboard JSON is old. Recopy the provisioned dashboard file, restart the
standalone Grafana instance, and hard-refresh the browser.

If the tooltip still shows `HW: board/optical/hybrid` or the detail URL contains
`var-board`, the browser is running an old plugin bundle. Increment the plugin
patch version, rebuild, redeploy `dist/`, restart Grafana, and open the dashboard
again. Confirm the version served by Grafana with:

```bash
curl -s \
  http://localhost:3300/public/plugins/atharphy-cmsitinnertracker3d-panel/plugin.json | \
  grep '"version"'
```

### The geometry is visible but measurements are missing

Check that:

- `generatedModuleMapping.json` contains the module serial number.
- The metric has matching `module`, `chip`, and `efuse` labels.
- The installed plugin and local `dist/` checksums match.
- The dashboard has no stale `hardwareMappingJson` override.

### Clicking a chip opens a detail dashboard with no data

Check that the `cmsit-parts-chip-details` dashboard is imported and that it has
the `module`, `efuse`, and `chip` variables. Then test the same labels directly
against Prometheus using the query above. A successful Prometheus response
separates dashboard configuration problems from exporter or data problems.

## When regeneration is required

Changing only the module population requires regenerating the mapping,
rebuilding the plugin, and redeploying `dist/`. Reinstall the dashboard JSON
when the dashboard is missing, its layout or query changes, or an older version
contains a hardware-map override. Reimport the chip-details dashboard when its
variables, queries, or register panels change.

```text
provisioning/dashboards/cmsit-inner-tracker-3d.json
```
