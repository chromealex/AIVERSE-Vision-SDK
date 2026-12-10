<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.0 · Preview

Vision SDK помогает проверить поток посылок и загруженность склада. Откройте видео конвейера, чтобы увидеть контуры и номера посылок, подсчитать пересечения линии и сверить результат вручную. Сопоставьте две синхронные записи одной зоны по четырём точкам на полу.

В Studio можно размечать фотографии по своим категориям, сохранить набор в JSON, начертить план склада по кадру и получить прогноз на две минуты по данным CSV. Для других типов объектов нужны готовые детекции JSON. При перекрытиях возможны пропуски.

[Vision-SDK-0.7.0.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.0/Vision-SDK-0.7.0.zip)

Распакуйте ZIP в папку пользователя StudioPlugins. В Plugin Manager нажмите Reload installed, затем Open Vision SDK. Нужен общий загрузчик aiverse-panel-1. Обучение выполняется отдельно. 3D-сцена демонстрационная и не строится из видео.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`
