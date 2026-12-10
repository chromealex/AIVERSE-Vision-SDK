"""Reproduce the public ZXing EAN-13 audit without saving decoded values.

From tests/parcel_labels, with Python 3.10+ and requirements.txt installed:
  python -B -m unittest -v
  python -B check_photos.py
  python -B check_photos.py /path/to/local/ean13-1

Only aggregate results are emitted. Public fixtures are loaded into memory.
"""
from collections import Counter
import hashlib
from io import BytesIO
from pathlib import Path
import sys
from urllib.request import urlopen

from PIL import Image

from reader import verify_frame

SOURCE = 'https://raw.githubusercontent.com/zxing/zxing/master/core/src/test/resources/blackbox/ean13-1/'
ANGLES = (0, 30, 45, 90, 180, 270)
# SHA-256 hashes lock each public image and its corresponding ground truth.
FIXTURES = {
    1: ('4bf8ecf4ab02dc88b20e5f4824c068e772a9e8bbe8a45ffb1bd0ef3dd92ce65a',
        '3176e55d93cf978dddff9a8bfb90e6dd3fb1bca6b221e47bf4a79315195199f3'),
    2: ('278352e3af32ef20b28e75280fef85514268c590a980db80a39e7fe561f74d91',
        '66ad4833855ee9eddcb9c9465e256bfd74611c1faeea0b92ce706dfc3c0397a9'),
    10: ('0d158db4efb78e6156a10e4f0e3c6dd4b23ba3e15a51712ec47f7152067bce0d',
        '37c83e30c262501d3a4827d4b4da3c094914c5d3e8596bbc37257f0a27d863e2'),
    12: ('fa9f8925ca9dc3acc65ab1ece0f65adfb9036b1f11dcb9702e933206ed984b94',
        'a2148097bf7a40d1e8258f2c5393334e5576909af12575e9bd7e3bd05eb8c07d'),
    13: ('face5f03c9ab5fea2e486e9bffab52f465415586e7d5dcbfe29bfa0f46e3691a',
        '3971c966a75fd84624f659683bd1cdbb5737f268cd798136e7a3096211a96cdc'),
    14: ('ccc14717a62f3876685c99f9c570076fd3777821e0ef715b813ae3d93bc007ec',
        'dce3a0da30bbe98acbab9448272187ead58961a7ac72d39b73131e1e639bc4aa'),
    15: ('9ee1ba3117268705323dde5d4d65fae8434be78ab7f05e90da6c40d13517cfd3',
        'f0a208c369d504d1e632c3f0113331b5e8ad3d6b0db5826a9fb6d6c223756087'),
    18: ('3b50be93f7aa788b93414017eb690fab81405e8099accffba607a5c5a15e7879',
        '4fadef68e5e001cb7f3c4f4430e70abbee47b8bb68195256324bc2fdeadc8bb0'),
    19: ('b8989a1cab43a59f2a09f10d1562a5f52a64f1f0e8a5f75b198bdefa86b15e24',
        '6a2bd952c1cc8a5c14c6a98fe9a4cfdd9d510b3380d86a79511592e62324b397'),
    20: ('ba673cfe327d0e955a8c88459d9b1cb3aed6972a8888c453e57d27c34d7f62cd',
        '62f1848a1e248d6b6ff9a6b0c358d73733eb3dd7345dd048a359ab14a33c00ef'),
}


def load(name, sha, directory):
    if directory is not None:
        data = (directory / name).read_bytes()
    else:
        with urlopen(SOURCE + name, timeout=30) as response:
            data = response.read()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f'Fixture digest changed: {name}')
    return data


def main(directory=None):
    results = {a: Counter() for a in ANGLES}
    for number, (photo, truth) in FIXTURES.items():
        image = Image.open(BytesIO(load(f'{number}.png', photo, directory))).convert('L')
        expected = load(f'{number}.txt', truth, directory).decode('ascii').strip()
        for angle in ANGLES:
            rotated = image.rotate(angle, resample=Image.Resampling.BICUBIC,
                                   expand=True, fillcolor=255)
            bars, digits = verify_frame(rotated, expected=expected)
            results[angle][bars] += 1
            results[angle][digits] += 1
    for angle, counts in results.items():
        print(f'{angle:3}° ({len(FIXTURES)} photos) {dict(counts)}')
    if any(counts['reference_mismatch'] for counts in results.values()):
        raise SystemExit('Incorrect barcode accepted')
    if any(results[a]['decoded'] < len(FIXTURES) for a in (0, 90, 180, 270)):
        raise SystemExit('A previously readable quarter-turn fixture was missed')


if __name__ == '__main__':
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
