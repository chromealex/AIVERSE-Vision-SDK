"""Build isolated native whole-frame scale experiments without editing plugin sources."""
import argparse
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]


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
            source = replace_one(source, 'auto result = segmentPass(pixels,channels,false);',
                                 'auto result = segmentPass(pixels,channels,true);')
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
