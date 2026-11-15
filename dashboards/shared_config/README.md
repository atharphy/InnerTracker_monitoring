# Shared detector positions

Edit these three files here; they supply Parts, Interactive and 3D:

- barrel_geometry.yaml — TBPX
- forward_geometry.yaml — TFPX
- endcap_geometry.yaml — TEPX

Each file maps module names directly to locations and chip/eFuse mappings,
just like the original project YAML files. No outer `modules:` key is needed;
the subdetector is determined by the filename. Empty files can contain `{}`.
Project-level YAML files are generated mirrors; edit only this shared directory.

The watcher validates all three together and publishes only valid mappings.
Refresh Grafana after about 15 seconds. No JSON import or 3D rebuild is needed.
Run `python3 shared_config/sync_dashboards.py --root ../dashboards --grafana ../components/grafana --once`
for a manual update, or just use `bin/start_all.sh` / `bin/reset_all.sh` from
the repo root, which arms the watcher (`run_sync.sh`) automatically. Logs:
`sync.log`.
