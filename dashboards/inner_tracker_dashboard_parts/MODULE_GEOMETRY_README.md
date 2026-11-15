# Module and eFuse geometry

This dashboard is self-contained. Its local `prepare_module_geometry.py` joins
the hardware positions in `hardware_geometry/*.yaml` with a DCA lookup CSV and
writes the module/eFuse geometry YAML files used by the dashboard generator.

The lookup CSV must contain:

```csv
board,optical,hybrid,chip,efuse,module
0,0,0,0,706705,E4-1069
0,0,0,1,705617,E4-1069
0,0,0,2,707217,E4-1069
0,0,0,3,707633,E4-1069
```

Install the only additional Python dependency and run the generator from this
directory:

```bash
python3 -m pip install --user pyyaml
python3 prepare_module_geometry.py /full/path/to/efuse_module_lookup.csv
```

Use `--dry-run` to validate the inputs without changing files. Edit the files
under `hardware_geometry/` when the board/optical/hybrid-to-detector placement
changes. The generated files are `barrel_geometry.yaml`,
`forward_geometry.yaml`, and `endcap_geometry.yaml` in this directory.
