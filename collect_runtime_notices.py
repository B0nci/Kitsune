"""Collect available license files from the actual build environment."""
import importlib.metadata as metadata
import json
from pathlib import Path
import re
import shutil
import sys


def safe_name(name):
    return re.sub(r'[^A-Za-z0-9._-]', '_', name).strip('.') or 'unknown'


def collect(destination, distributions=None):
    root = Path(destination)
    root.mkdir(parents=True, exist_ok=True)
    records = []
    packages = metadata.distributions() if distributions is None else distributions
    for index, dist in enumerate(sorted(packages, key=lambda d: (d.metadata.get('Name') or '').lower())):
        name = dist.metadata.get('Name') or 'unknown'
        folder = root / f'{index:03d}-{safe_name(name)}'
        base = Path(dist.locate_file('')).resolve()
        notices = []
        for relative in dist.files or ():
            parts = relative.parts
            if not parts:
                continue
            filename = parts[-1]
            if not (re.match(r'^(license|licence|copying|notice|copyright|authors)([._-]|$)', filename, re.I)
                    or any(part.lower() == 'licenses' for part in parts[:-1])):
                continue
            source = Path(dist.locate_file(relative)).resolve()
            if not source.is_relative_to(base) or not source.is_file() or source.stat().st_size > 2_000_000:
                continue
            folder.mkdir(exist_ok=True)
            target = folder / f'{len(notices):03d}-{safe_name(filename)}'
            shutil.copyfile(source, target)
            notices.append(target.relative_to(root).as_posix())
        records.append({'name': name, 'version': dist.version, 'license_expression': dist.metadata.get('License-Expression'),
                        'notices': notices})
    prefix = Path(sys.base_prefix)
    python_notices = []
    for index, source in enumerate((prefix / 'LICENSE.txt', prefix / 'LICENSE',
                                   prefix / 'tcl/tcl8.6/license.terms', prefix / 'tcl/tk8.6/license.terms')):
        if source.is_file():
            target = root / f'python-runtime-{index}-{source.name}'
            shutil.copyfile(source, target)
            python_notices.append(target.name)
    (root / 'inventory.json').write_text(json.dumps({
        'scope': 'Build environment; not an exact list of bundled files. Missing notices require review.',
        'python': sys.version, 'python_notices': python_notices, 'distributions': records,
    }, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    collect(sys.argv[1])
