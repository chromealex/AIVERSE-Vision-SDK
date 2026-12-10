"""Export the panel accepted by a trusted Studio checkout as a project ZIP."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

MEMBER = 'plugins/vision-sdk/warehouse.html'


def build(studio, output):
    tools = studio.resolve(strict=True) / 'tools' / 'medical-sdk'
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        source, target = base / 'Source', base / 'Destination'
        source.mkdir()
        target.mkdir()
        env = dict(os.environ, AIVERSE_PACKAGES_OFFLINE='1',
                   AIVERSE_STUDIO_PLUGIN_HOME=str(base / 'profile'),
                   AIVERSE_STUDIO_PLUGIN_CATALOG=str(tools / 'catalog.json'))

        def run(action, project):
            p = subprocess.run([sys.executable, '-B', str(tools / 'manager.py'),
                                '--json', action, str(project)], env=env, cwd=base,
                               capture_output=True, timeout=30)
            data = json.loads(p.stdout)
            if p.returncode or 'vision' not in data.get('result', {}):
                raise ValueError(data.get('error', 'This Studio build lacks Vision SDK'))
            return data['result']['vision']

        state = run('installProjectVision', source)
        panel = (source / MEMBER).read_bytes()
        if state['scope'] != 'project' or not state['installed'] or len(panel) > 1024**2:
            raise ValueError('Unexpected Studio installation')
        payload = base / 'project.zip'
        with zipfile.ZipFile(payload, 'w') as archive:
            item = zipfile.ZipInfo(MEMBER)
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            archive.writestr(item, panel, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(payload) as archive:
            archive.extract(MEMBER, target)
        opened = run('openVision', target)
        if opened['scope'] != 'project' or opened['html'].encode() != panel:
            raise ValueError('Studio opened a different panel')
        run('removeProjectVision', target)
        if (target / MEMBER).exists():
            raise ValueError('Studio could not remove the extracted panel')
        raw = payload.read_bytes()
        with output.open('xb') as f:
            f.write(raw)
        return dict(version=state['version'], size=len(raw),
                    sha256=hashlib.sha256(raw).hexdigest(),
                    panel_sha256=hashlib.sha256(panel).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('studio', type=Path, help='Trusted Studio source tree with Vision support')
    parser.add_argument('output', type=Path, help='New project ZIP path')
    args = parser.parse_args()
    print(json.dumps(build(args.studio, args.output), indent=2))
