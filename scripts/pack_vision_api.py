"""Pack the portable Vision API from the same model sources as the Studio panel."""
import argparse
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ('dense-count', 'cluster-weights', 'cluster-boxes', 'mask-weights', 'parcel-masks',
           'dense-parcel-weights', 'parcel-quality-weights', 'carton-patch-weights',
           'parcel-quality', 'dense-parcels')
PUBLIC = 'objectFrame, detectFrame, cornerDetections, segmentParcels, poseCounts'


def pack(destination):
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    source = ROOT/'sdk/js'
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        files = [ROOT/'vision/object-frame.js', *(ROOT/'warehouse'/f'{n}.js' for n in SOURCES), source/'api.js']
        implementation = '\n'.join(path.read_text(encoding='utf-8') for path in files)
        # Isolate the original browser scripts and their optional CommonJS fallbacks.
        bundle = f'const api = (() => {{\nconst module = undefined;\n{implementation}\nreturn {{{PUBLIC}}};\n}})();\n'
        (stage/'index.cjs').write_text(bundle + 'module.exports = api;\n')
        (stage/'index.mjs').write_text(bundle + f'export const {{{PUBLIC}}} = api;\n')
        for name in ('package.json', 'README.md', 'index.d.ts'):
            shutil.copyfile(source/name, stage/name)
        for name in ('index.d.mts', 'index.d.cts'):
            shutil.copyfile(source/'index.d.ts', stage/name)
        shutil.copytree(ROOT/'skills', stage/'skills')
        subprocess.run(['npm', 'pack', '--ignore-scripts', '--pack-destination', str(destination)], cwd=stage, check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    pack(parser.parse_args().destination)
