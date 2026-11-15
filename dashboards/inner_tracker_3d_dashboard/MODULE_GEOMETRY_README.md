# Module and eFuse geometry

This 3D dashboard is self-contained. Its local `prepare_module_geometry.py`
joins the hardware positions in `hardware_geometry/*.yaml` with a DCA lookup
CSV. It writes local module/eFuse geometry YAML files and
`src/generatedModuleMapping.json`.

The lookup CSV must contain:

```csv
board,optical,hybrid,chip,efuse,module
0,0,0,0,706705,E4-1069
0,0,0,1,705617,E4-1069
0,0,0,2,707217,E4-1069
0,0,0,3,707633,E4-1069
```

Install the dependencies and generate the mapping from this directory:

```bash
python3 -m pip install --user pyyaml
python3 prepare_module_geometry.py /full/path/to/efuse_module_lookup.csv
npm install
npm run build
```

Use `--dry-run` to validate the inputs without changing files. Edit the files
under `hardware_geometry/` when the board/optical/hybrid-to-detector placement
changes. Rebuild the plugin after every mapping update because the generated
JSON is bundled into the 3D dashboard.

## Physical installation and inventory

Mark actual installation explicitly in each placement in `hardware_geometry/*.yaml`:

```yaml
"0/0/0":
  layer: 3
  signed_ladder: 1
  z_side: "z+"
  module_index: 1
```

Every valid module placement in the YAML counts as installed, even without measurements. No installation or connection flags
are needed; legacy flags do not change installation status. Remove a module's
placement from the YAML to remove it from the installed inventory.

Run the existing `prepare_module_geometry.py <lookup.csv>` command and rebuild.
The placements are preserved in the generated module mapping. If a saved Grafana
panel overrides **Hardware mapping JSON**, replace that override with the newly
generated JSON too. The plugin reads the bundled mapping or panel override;
it does not watch files on the server for changes.

Open **Module inventory** above the 3D view. It groups modules by subdetector
and quarter/Dee, then orders layer/disk, ladder/ring and module numerically.
Search serials or locations; filter installed modules or modules with measurements in the selected time range. Clicking a row enables
that module's own part and focuses the camera. Installation and data availability
are independent. Malformed locations and conflicting positions appear as mapping issues. Conflicting entries are excluded from installation.

Visibility is now **subdetector → layer/disk → quarter/Dee**. Every layer/disk
owns its four part switches independently. Parent checkboxes show a mixed state
when only some children are enabled. Existing saved section visibility migrates
without enabling previously hidden parts.

## Portcard IDs and connections

Edit `hardware_geometry/portcards.yaml`. Leave it empty until real board IDs are available.
Use a model mounting slot and the **module serial** (not eFuse or board/optical/hybrid):

```yaml
PC-YOUR-SERIAL:
  slot: "TBPX:+z:right:W1:R1:C1"
  connections:
    - module: "E4-1069"
      lpgbt: 0
```

This example is not a real cabling assignment. Slots are `SUBSYSTEM:SIDE:HALF:LOCATION:ROW:COLUMN`.
Side is `+z` or `-z`; half is `right` (+X) or `left` (−X).
TBPX W1 has R1–R2/C1–C9; W2 has R1–R3/C1–C6, with the final
slots unpopulated according to the modeled layout. TFPX D1–D8 uses R1/C1–C8.
TEPX D1–D4 uses R1–R2/C1–C5. The actual physical board ID is the YAML key.
lpGBT 0–2 identifies a logical bank, not an electrical pin or a complete channel map.
Multiple module links can share a bank. TEPX banks share its long connector.

Run `python prepare_module_geometry.py --portcards-only` after editing portcards
(or the normal command with lookup CSV to regenerate both mappings), then
`npm run build` and deploy. The generator writes `src/generatedPortcardMapping.json`.
Update a saved **Portcard connections (JSON)** panel override if one exists.
These files are bundled at build time, not watched live.

A mapped board with an empty connections list is placed but not connected.
**Connected portcards only** shows boards with at least one valid explicit module link.
Unknown modules, wrong regions, duplicate physical slots and conflicting module assignments
are reported in the inventory and excluded from connected status.
The module must have a valid installed YAML placement. Live measurements do not imply a cable connection.
A module is assigned to one card and lpGBT bank in this first schema; split readout
across banks would require a channel-level schema extension.

**Subsystems only** is the initial assembly view. **Full assembly** enables the cylinder,
portcards, antlers, wiring and cooling, resets regional visibility and clears installed/connected-only filters.
Both presets leave the module appearance choice intact. The default preset can be changed in panel settings.
