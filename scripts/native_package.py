"""Build the native AIVERSE runtime plugin ZIP for extraction under a game's plugins directory."""
import hashlib
from pathlib import Path
import zipfile

from studio_package import VERSION

ROOT = Path(__file__).resolve().parents[1]


def package():
    output = ROOT / 'packages' / f'Vision-SDK-Runtime-{VERSION}.zip'
    output.parent.mkdir(exist_ok=True)
    plugin = ROOT / 'plugins' / 'vision-sdk'
    files = {f'vision-sdk/{path.relative_to(plugin).as_posix()}': path
             for path in plugin.rglob('*') if path.is_file()}
    for path in (ROOT / 'skills').glob('*/SKILL.md'):
        files[f'vision-sdk/skills/{path.parent.name}/SKILL.md'] = path
    with zipfile.ZipFile(output, 'w') as archive:
        for name, path in sorted(files.items()):
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            data = path.read_bytes()
            if path.suffix in {'.cpp', '.h', '.inc', '.json', '.md'}:
                data = data.replace(b'\r\n', b'\n')
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    print(hashlib.sha256(output.read_bytes()).hexdigest(), output.name)


if __name__ == '__main__':
    package()
