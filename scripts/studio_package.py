"""Build the external Studio plugin without access to the Studio source tree."""
import hashlib
import json
from pathlib import Path
import zipfile

from studio_panel import build

ROOT = Path(__file__).resolve().parents[1]
VERSION = '0.7.0'
description = (
    'Проверяйте поток посылок и загруженность склада по локальным записям. '
    'Сверяйте контуры, номера и пересечения линии на конвейере. Сопоставляйте '
    'объекты на двух синхронных видео по четырём общим точкам пола. '
    'Размечайте фотографии по своим категориям и экспортируйте JSON. '
    'Стройте план по кадру, осматривайте демонстрационный склад в 3D и '
    'проверяйте прогноз на две минуты по данным CSV. Для других типов объектов '
    'нужны готовые детекции JSON. При перекрытиях возможны пропуски.'
)


def package():
    page = build(ROOT)
    meta = dict(id='vision-sdk', title='Vision SDK', version=VERSION, abi='aiverse-panel-1',
                description=description, sha256=hashlib.sha256(page).hexdigest())
    files = {'panel.json': json.dumps(meta, ensure_ascii=False, indent=2).encode(), 'panel.html': page}
    output = ROOT / 'packages' / f'Vision-SDK-{VERSION}.zip'
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output, 'w') as archive:
        for name, data in files.items():
            entry = zipfile.ZipInfo('vision-sdk/' + name)
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)
    print(hashlib.sha256(output.read_bytes()).hexdigest(), output.name)


if __name__ == '__main__':
    package()
