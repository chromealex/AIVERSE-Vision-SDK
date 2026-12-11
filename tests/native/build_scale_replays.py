"""Build isolated native whole-frame scale experiments without editing plugin sources."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
PRINTED_CORE = """int blue = 0, white = 0;
        for (int y = b.y; y < b.y+b.h; ++y) {
            for (int x = b.x; x < b.x+b.w; ++x) {
                const auto* p = pixels + (y*side+x)*channels;
                blue += p[1]-p[0] > 12 && p[2]-p[0] > 20 && p[1] > 140 && p[2] > 165;
                white += std::min({p[0],p[1],p[2]}) > 185;
            }
        }
        if (core < 90 || blue <= .1*b.w*b.h || white <= .4*b.w*b.h) continue;"""


def replace_one(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'Native replay source has changed: {old}')
    return source.replace(old, new)


def build(output, compiler):
    output.mkdir()
    for model, sizes in [('dense', (112, 160, 192)), ('sorting', (224, 256))]:
        tree = output/model
        src = tree/'plugins/vision-sdk/src'
        tools = tree/'tests/native'
        src.mkdir(parents=True)
        tools.mkdir(parents=True)
        original = ROOT/'plugins/vision-sdk/src'
        for name in ('ParcelSegmentation.h', 'ParcelWeights.inc'):
            shutil.copyfile(original/name, src/name)
        shutil.copyfile(ROOT/'tests/native/parcel_rasters.cpp', tools/'parcel_rasters.cpp')
        source = (original/'ParcelSegmentation.cpp').read_text()
        if model == 'sorting':
            warehouse = tree/'warehouse'
            warehouse.mkdir()
            for name in ('dense-parcel-weights.js', 'mask-weights.js', 'cluster-weights.js'):
                shutil.copyfile(ROOT/'warehouse'/name, warehouse/name)
            generator = ROOT/'tests/native/generate_parcel_weights.py'
            local = tools/generator.name
            local.write_text(replace_one(generator.read_text(), "'denseParcelLayers'", "'sortingLayers'"))
            subprocess.run([sys.executable, local], check=True)
            source = replace_one(source, 'if (!passesTextureGate(pixels,channels)) return result;', '')
            source = replace_one(source, 'if (core + 45*b.score < 140) continue;', PRINTED_CORE)
        for size in sizes:
            variant = src/'ParcelSegmentation.cpp'
            variant.write_text(replace_one(source, 'constexpr int size = 224, grid',
                                          f'constexpr int size = {size}, grid'))
            subprocess.run([compiler, '-O3', '-std=c++17', '-pthread', tools/'parcel_rasters.cpp',
                            variant, '-o', output/f'{model}-{size}'], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--compiler', default='c++')
    build(**vars(parser.parse_args()))
