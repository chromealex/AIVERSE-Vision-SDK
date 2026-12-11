<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)


Для интеграции в приложение доступны [API JavaScript и TypeScript](sdk/js/README.md) и [навыки Codex](skills) для анализа кадров и работы с записями поз.
# Vision SDK 0.7.38 · Preview

**В пакете · детектор посылок, отдельные маски и оценка количества**

`cluster-weights.js` · `mask-weights.js` · `dense-count.js`

**Внешние модели** · YOLO11s · RTMO · DINOv2 Small

Vision SDK — инструменты компьютерного зрения для анализа видео, сопоставления объектов с разных камер и подготовки данных. Сравнивайте записи, проверяйте FPS и пропущенные кадры, находите один объект в двух ракурсах.

Импортируйте детекции любых категорий из JSON с отметками времени. Обводите объекты на фото, создавайте категории и экспортируйте разметку. Встроенный детектор распознаёт посылки. Для автомобилей в примере использована внешняя модель.

[Vision-SDK-0.7.39.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.39/Vision-SDK-0.7.39.zip)

Распакуйте ZIP в папку пользователя StudioPlugins. В Plugin Manager нажмите Reload installed, затем Open Vision SDK. Нужен общий загрузчик aiverse-panel-1. Обучение выполняется отдельно. 3D-сцена демонстрационная и не строится из видео.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.
