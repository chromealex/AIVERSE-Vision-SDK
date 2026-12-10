"""Frame lists shared by the Package-Seg RGB and polygon decoders."""
from argparse import ArgumentParser
from pathlib import Path


def arguments():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--development', action='store_true',
                        help='Use only the 147 validation frames outside the count_wugu training group')
    return parser.parse_args()


def frames(entries, development=False):
    prefix = 'images/val/' if development else 'images/test/'
    names = sorted(n for n in entries if n.startswith(prefix) and n.endswith('.jpg'))
    if development:
        keep = [n for n in names if '_wugu20230215_' in n]
        train = [n for n in names if '_count_wugu_' in n]
        if len(set(train)) != 120 or len(train) != 120 or len(keep) != 147 or set(train) & set(keep) or len(names) != 267:
            raise ValueError('Unexpected validation groups')
        names = keep
    elif len(names) != 292:
        raise ValueError('Expected 292 test images')
    if len(set(names)) != len(names):
        raise ValueError('Duplicate Package-Seg frames')
    return names
