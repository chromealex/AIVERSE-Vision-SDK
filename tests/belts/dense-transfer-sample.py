"""Prepare the fixed dense-carton continuation of the LSCD transfer experiment."""
import argparse
import hashlib
import json
from pathlib import Path


def original(path):
    return path.name.split('.rf.')[0]


def prepare(package, previous, test_names, output):
    old = [Path(p) for p in previous.read_text().splitlines()]
    excluded = {original(p) for p in old}
    excluded.update(original(Path(p)) for p in json.loads(test_names.read_text()))
    for split in ('test', 'val'):
        excluded.update(original(p) for p in (package/'images'/split).glob('*.jpg'))
    candidates = sorted((package/'images/train').glob('*.jpg'),
                        key=lambda p: hashlib.sha256(p.name.encode()).digest())
    ranked = []
    for image in candidates:
        key = original(image)
        if key in excluded:
            continue
        label = package/'labels/train'/image.with_suffix('.txt').name
        count = len(label.read_text().strip().splitlines())
        if count >= 4:
            ranked.append((count, image))
    dense = []
    for _, image in sorted(ranked, key=lambda row: -row[0]):
        if original(image) not in excluded:
            dense.append(image)
            excluded.add(original(image))
            if len(dense) == 96:
                break
    stacks = [p for p in old if p.name.startswith('lscd-')][:32]
    empty = [p for p in old if p.suffix == '.png']
    if (len(dense), len(stacks), len(empty)) != (96, 32, 30):
        raise ValueError('Incomplete training mix')
    output.mkdir(parents=True, exist_ok=False)
    (output/'training.txt').write_text(''.join(f'{p}\n' for p in dense + stacks + empty))
    (output/'data.yaml').write_text(f'path: {json.dumps(str(output))}\ntrain: training.txt\n'
                                    f'val: {json.dumps(str(package/"images/val"))}\nnames: [parcel]\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'previous', 'test_names', 'output'):
        parser.add_argument(name, type=lambda s: Path(s).resolve())
    prepare(**vars(parser.parse_args()))
