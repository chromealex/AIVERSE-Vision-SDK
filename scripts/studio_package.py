"""Build the external Studio plugin without access to the Studio source tree."""
import hashlib
import json
from pathlib import Path
import zipfile

from studio_panel import build

ROOT = Path(__file__).resolve().parents[1]
VERSION = '0.7.40'
description = (
    'В пакете — детектор, сегментация и оценка количества посылок. '
    'Внешние модели в примерах — YOLO11s, RTMO, DINOv2 Small. '
    'Vision SDK — инструменты компьютерного зрения для анализа видео, сопоставления объектов '
    'с разных камер и подготовки данных. Подключайте записи камер, проверяйте FPS и пропущенные '
    'кадры, сопоставляйте наблюдения по времени и общим точкам сцены. Импортируйте детекции '
    'произвольных категорий из JSON. Размечайте фотографии, создавайте свои категории и '
    'экспортируйте разметку. Встроенный детектор работает с посылками. В разделе «Позы людей» можно открыть видео с готовыми скелетами и проверить пропуски по кадрам. Обучение выполняется отдельно.'
)


def package():
    if 'id="beltQuality"' not in (ROOT / 'warehouse.html').read_text(encoding='utf-8'):
        raise ValueError('Rebuild the parcel panel with npm run build before packaging')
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
