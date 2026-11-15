#!/usr/bin/env python3
"""Validate/regenerate in isolation, then atomically publish Grafana dashboards."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
FILES = ('barrel_geometry.yaml', 'forward_geometry.yaml', 'endcap_geometry.yaml')


def fingerprint():
    return hashlib.sha256(b''.join((ROOT / name).read_bytes() for name in FILES)).hexdigest()


def publish(destination):
    # Invalid or partially saved YAML must never replace the last valid dashboard.
    with tempfile.TemporaryDirectory(prefix='cmsit-dashboards-') as directory:
        stage = Path(directory)
        for source in ROOT.glob('*.py'):
            shutil.copy2(source, stage / source.name)
        shutil.copytree(ROOT / 'innertracker_template', stage / 'innertracker_template')
        for name in FILES:
            shutil.copy2(ROOT / name, stage / name)
        subprocess.run([sys.executable, 'generate_dashboard.py'], cwd=stage, check=True)
        destination.mkdir(parents=True, exist_ok=True)
        for source in (stage / 'json_files').glob('*.json'):
            data = source.read_bytes()
            target = destination / source.name
            if target.exists() and target.read_bytes() == data:
                continue
            temporary = target.with_suffix('.json.tmp')
            temporary.write_bytes(data)
            os.replace(temporary, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path,
                        help='Dedicated directory polled by Grafana file provisioning')
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--interval', type=float, default=2)
    args = parser.parse_args()
    if args.interval <= 0:
        parser.error('--interval must be positive')
    previous = None
    while True:
        try:
            current = fingerprint()
            if current != previous:
                publish(args.output.resolve())
                previous = current
                print('Published valid YAML mappings.', flush=True)
        except (OSError, subprocess.CalledProcessError) as error:
            print(f'Update rejected; retaining last valid dashboards: {error}', file=sys.stderr, flush=True)
            if args.once:
                return 1
        if args.once:
            return 0
        time.sleep(args.interval)


if __name__ == '__main__':
    sys.exit(main())
