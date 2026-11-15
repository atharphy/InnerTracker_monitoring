#!/usr/bin/env python3
"""Validate one detector YAML and publish mappings to Parts, Interactive and 3D."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import yaml

FILES = {'TBPX': 'barrel_geometry.yaml', 'TFPX': 'forward_geometry.yaml', 'TEPX': 'endcap_geometry.yaml'}


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == data:
        return
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_bytes(data)
    os.replace(tmp, path)


def synchronize(root, grafana):
    sources = {region: root / 'shared_config' / filename for region, filename in FILES.items()}
    raw = {region: source.read_bytes() for region, source in sources.items()}
    modules = {}
    for region, content in raw.items():
        entries = yaml.safe_load(content)
        if entries is None:
            entries = {}
        if not isinstance(entries, dict):
            raise ValueError(FILES[region] + ' must contain a module-name mapping')
        for name, position in entries.items():
            if name in modules:
                raise ValueError('Module name repeated across subdetectors: ' + str(name))
            if not isinstance(position, dict):
                raise ValueError('Module location must be a mapping: ' + str(name))
            if 'subdetector' in position and position['subdetector'] != region:
                raise ValueError('Wrong subdetector in ' + FILES[region])
            modules[name] = dict(position, subdetector=region)
    groups = {region: {} for region in FILES}
    occupied, efuses = set(), set()
    for name, location in modules.items():
        if not isinstance(location, dict):
            raise ValueError('Module location must be a mapping: ' + str(name))
        position = dict(location)
        region = position.pop('subdetector', None)
        if region not in groups:
            raise ValueError('Invalid subdetector for ' + str(name))
        keys = ('layer', 'signed_ladder', 'z_side', 'module_index') if region == 'TBPX' else ('detector_side', 'disk', 'ring', 'half', 'module_index')
        address = (region,) + tuple(position.get(k) for k in keys)
        if address in occupied:
            raise ValueError('Two modules occupy the same position: ' + str(name))
        occupied.add(address)
        chips = position.get('chips', {})
        if not isinstance(chips, dict):
            raise ValueError('chips must be a mapping: ' + str(name))
        for efuse in chips.values():
            if str(efuse) in efuses:
                raise ValueError('Duplicate chip eFuse: ' + str(efuse))
            efuses.add(str(efuse))
        groups[region][name] = position
    pending = []
    normalized = {}
    with tempfile.TemporaryDirectory(prefix='cmsit-shared-') as directory:
        for kind in ('parts', 'interactive'):
            project = root / ('inner_tracker_dashboard_' + kind)
            stage = Path(directory) / kind
            stage.mkdir()
            for p in project.glob('*.py'):
                shutil.copy2(p, stage / p.name)
            shutil.copytree(project / 'innertracker_template', stage / 'innertracker_template')
            for region, filename in FILES.items():
                (stage / filename).write_text(yaml.safe_dump(groups[region], sort_keys=False))
            subprocess.run([sys.executable, 'generate_dashboard.py'], cwd=str(stage), check=True,
                           stdout=subprocess.DEVNULL)
            # Reuse strict geometry validation and canonical chip-string conversion for 3D too.
            result = subprocess.check_output([sys.executable, '-c',
                'import json; from geometry import load_all_geometry; print(json.dumps(load_all_geometry()))'], cwd=str(stage))
            for region, mappings in zip(FILES, json.loads(result)):
                normalized.update({name: dict(position, subdetector=region) for name, position in mappings.items()})
            for p in (stage / 'json_files').glob('*.json'):
                destination = ('cmsit-' + kind) if p.name == ('cmsit_' + kind + '_dashboard.json') else 'cmsit-legacy'
                pending.append((grafana / 'data/provisioned-dashboards' / destination / p.name, p.read_bytes()))
            # These project YAML files are generated mirrors; edit only shared_config/detector.yaml.
            for filename in FILES.values():
                pending.append((project / filename, (stage / filename).read_bytes()))
    three_dir = grafana / 'data/provisioned-dashboards/cmsit-inner-tracker-3d'
    found = False
    for path in three_dir.glob('*.json'):
        dashboard = json.loads(path.read_text())
        def visit(panels):
            nonlocal found
            for panel in panels:
                if panel.get('type') == 'atharphy-cmsitinnertracker3d-panel':
                    panel.setdefault('options', {})['hardwareMappingJson'] = json.dumps(normalized)
                    found = True
                visit(panel.get('panels', []))
        visit(dashboard.get('panels', []))
        pending.append((path, (json.dumps(dashboard, indent=2) + '\n').encode()))
    if not found:
        raise ValueError('No provisioned 3D panel found; nothing published')
    # A save during generation is retried on the next poll, never published as a mixed snapshot.
    if any(source.read_bytes() != raw[region] for region, source in sources.items()):
        raise ValueError('YAML changed during generation; retrying')
    for path, data in pending:
        atomic(path, data)
    print('Published shared positions for %d modules to all three dashboards.' % len(normalized), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument('--grafana', type=Path, default=Path('/home/bootcamp/grafana'))
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    previous = None
    while True:
        try:
            current = hashlib.sha256(b''.join((args.root / 'shared_config' / name).read_bytes() for name in FILES.values())).hexdigest()
            if current != previous:
                synchronize(args.root, args.grafana)
                previous = current
        except Exception as error:
            print('Update rejected; retaining last valid dashboards: ' + str(error), file=sys.stderr, flush=True)
            if args.once:
                return 1
        if args.once:
            return 0
        time.sleep(2)


if __name__ == '__main__':
    sys.exit(main())
