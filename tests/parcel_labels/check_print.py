"""Independent OCR audit. No images, identifiers or decoded strings are logged.

Python 3.10, install requirements-ocr.txt. Place the Tesseract English model
from https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/eng.traineddata
in a local directory, then run:
  python -B check_print.py /path/to/tessdata /path/to/ean13-1 /path/to/ean13-2
Use files from https://github.com/zxing/zxing/tree/master/core/src/test/resources/blackbox
with their .txt references. ean13-1 uses the ten check_photos.py fixtures.
ean13-2 uses 01..28. Repeated views of a product are not independent products.
"""
from collections import Counter
import hashlib
from io import BytesIO
from pathlib import Path
import sys

from PIL import Image
from tesserocr import PyTessBaseAPI

from check_photos import FIXTURES, load
from photo_ocr import recognize_print
from reader import _locate, _upright, valid_ean13

MODEL_SHA = '7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2'
HOLDOUT = {
    '01': ('2118c72d5486fd8a3ba5f1c8b3e7454e1d87195d9f6b742a84f1d6cdf7b1af50',
           '5e3f03ce127b501c67eb2c6dd2615ece2c9c90a0a0bff5e604728bd490934b16'),
    '02': ('03213cf23de20ff4786d6b86e8db51c5de4b31fc3ab472fd2f89f7e413bd1c01',
           '5e3f03ce127b501c67eb2c6dd2615ece2c9c90a0a0bff5e604728bd490934b16'),
    '03': ('62c038fe8fa025341a28ad0c8ca8f7385ca5997d75c53a6295996179a6090431',
           '5e3f03ce127b501c67eb2c6dd2615ece2c9c90a0a0bff5e604728bd490934b16'),
    '04': ('0e2009aca5b8f2654c96a853d5bbc0085fa6f10e03a5d7882e943f1b806f62d8',
           '5e3f03ce127b501c67eb2c6dd2615ece2c9c90a0a0bff5e604728bd490934b16'),
    '05': ('4a5ac068a255d8cd6ee0edc78ad195b270090bf47b58f177dc17334b842a3236',
           '5e3f03ce127b501c67eb2c6dd2615ece2c9c90a0a0bff5e604728bd490934b16'),
    '06': ('c0e17539b61b98c3a56ddf98a0f83881014a3ce259ac233a010489c5e5de8b79',
           '5e3f03ce127b501c67eb2c6dd2615ece2c9c90a0a0bff5e604728bd490934b16'),
    '07': ('449dc5aeddd91d7223ea63e0ff0380c9ae115771fe13827917895f9e56b30e00',
           '5e3f03ce127b501c67eb2c6dd2615ece2c9c90a0a0bff5e604728bd490934b16'),
    '08': ('564acc0ffac4889a1d153e82938bb3702b9ca29258593ecebc0fcaee8f608949',
           '3bc85e212a551cb3474b090ae62565347a797ab5290474c17e70b2cfee74611d'),
    '09': ('5edb9fac2f1660b1da551afa28468d58379f2c28ed92cb8e6ffdda606c87e6f8',
           '3bc85e212a551cb3474b090ae62565347a797ab5290474c17e70b2cfee74611d'),
    '10': ('9453adff9eb6d9c08e7f8bfa3f2eb67737acc09621177781d2d0a984c1fdda67',
           '3bc85e212a551cb3474b090ae62565347a797ab5290474c17e70b2cfee74611d'),
    '11': ('7aea40a97e01ed32cec04b92cf59562befebd9d73faa6ed5ee0656a36c3afbb4',
           '3bc85e212a551cb3474b090ae62565347a797ab5290474c17e70b2cfee74611d'),
    '12': ('319a1b4cba8ae29101820b92d14de1d7497ef8dfe94b222323d76224550fe20f',
           '3bc85e212a551cb3474b090ae62565347a797ab5290474c17e70b2cfee74611d'),
    '13': ('76ce1332b267913cc5daeb3bc56aaeb1d9d049e27f097f10ff8fbdfec0722d5f',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '14': ('a777859e84b924fc4d67cf59c3db0aa36bfca4a3fafc235343028553d8dbc582',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '15': ('49932dae5e2c59190199c0c484c7cdccc8f7fe4ec846c36d3efd5933dc206919',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '16': ('af72d6353469c3f731f5367409afb76b5e64417dbc68aa612670c1245049898c',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '17': ('bd97da158203200d6baedc51ab85195077c2b476e955d8ed5e076077eaffe532',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '18': ('8ac3ef148d8bba003f1e8e4cc641501bccc46780981742c3b853997a1ca2447e',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '19': ('c2a94ffaeb33d36f753726683c40e6807754acb1a36a63188aed156b2b67901d',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '20': ('d128c67bc0eb6a39841c8e5fabcf98e8bc7d981c1d5441d4cab9c3b79e8f698e',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '21': ('2a599fdd3344a43a3fc2a687993ac120c7e0b4f8e5c5d699ae693a4f52674bf1',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '22': ('824978dfe346d02c33d2bdb780f92ae3ebaae45541afa04e40f5307690287c02',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '23': ('2d8ccafc62ce5d069888b7628e1b25700fb3ff9632bd993bbb1178236d31547f',
           '22939c35ef146cdd163a8a647cbab60e7fbff9d4e835f3c48d8a54f2c4d1624b'),
    '24': ('d4b843f708c2429de8841e477c623ec72bbce45a4c1f410916d71635ba98429c',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '25': ('b465b11c8806706a45db4bd0c6731d38fe1c6278a136603300b255d828c6b78c',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '26': ('ce42114ab6b3b2c3b4ad41222f99d5e09050a3e6305ad00092c362a8adc7a42e',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '27': ('a9f834e155f7a618b4b034602540952179928c9ef8ec9e534a77e59a9e43f469',
           '43c593840b5baea368070cb4b5efca69c12be75bd3e9516049625e2f690abc76'),
    '28': ('07e08e23404f675dc78724129b24cab53d30c1fa27b128cd4739452573d4458e',
           '22939c35ef146cdd163a8a647cbab60e7fbff9d4e835f3c48d8a54f2c4d1624b'),
}


def inspect_photo(image, api):
    view, codes = _locate(image.convert('L'))
    if len(codes) != 1:
        return None, None
    # Geometry is used only to localize the line. The OCR call receives
    # neither the decoded code nor a ground-truth value.
    printed = recognize_print(_upright(view, codes[0]), api)
    return codes[0].text, printed


def audit_print(directory, fixtures, model):
    counts, products, verified = Counter(), set(), set()
    with PyTessBaseAPI(path=str(model), lang='eng') as api:
        for name, (photo, truth) in fixtures.items():
            raw = load(f'{name}.png', photo, directory)
            with Image.open(BytesIO(raw)) as image:
                bars, printed = inspect_photo(image, api)
            expected = load(f'{name}.txt', truth, directory).decode('ascii').strip()
            if not valid_ean13(expected):
                raise ValueError('Invalid reference')
            products.add(expected)
            counts['photos'] += 1
            if bars is None:
                counts['no_location'] += 1
                continue
            counts['bars_correct' if bars == expected else 'bars_wrong'] += 1
            if printed is None:
                counts['ocr_abstained'] += 1
                continue
            counts['ocr_correct' if printed == expected else 'ocr_wrong'] += 1
            if bars != printed:
                counts['disagreement'] += 1
            elif printed == expected:
                counts['verified'] += 1
                verified.add(expected)
            else:
                counts['false_accept'] += 1
    counts.update(products=len(products), verified_products=len(verified))
    return counts, products


def main(model, dev, holdout):
    if hashlib.sha256((model / 'eng.traineddata').read_bytes()).hexdigest() != MODEL_SHA:
        raise ValueError('Unexpected Tesseract model')
    a, first = audit_print(dev, FIXTURES, model)
    b, second = audit_print(holdout, HOLDOUT, model)
    if first & second:
        raise ValueError('Product overlap between the development and holdout sets')
    print('ZXing ean13-1 (development)', dict(a))
    print('ZXing ean13-2 (held out)', dict(b))
    if a['false_accept'] or b['false_accept']:
        raise SystemExit('Incorrect joint match')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
