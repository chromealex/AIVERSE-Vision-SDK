<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.20 · Preview

**Incluídos · detecção, máscaras e contagem de encomendas**

`cluster-weights.js` · `mask-weights.js` · `dense-count.js`

**Modelos externos** · YOLO11s · RTMO · DINOv2 Small

Vision SDK permite analisar vídeos, combinar duas câmeras e anotar dados. Compare gravações, confira FPS e quadros perdidos e associe o mesmo objeto em duas vistas.

Importe detecções de qualquer categoria com marcas de tempo em JSON. Desenhe contornos, crie classes e exporte anotações. O detector integrado reconhece encomendas. O exemplo de trânsito usa um modelo externo.

[Vision-SDK-0.7.20.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.20/Vision-SDK-0.7.20.zip)

Extraia o ZIP na pasta de usuário StudioPlugins. No Plugin Manager, clique em Reload installed e Open Vision SDK. Requer aiverse-panel-1. O treinamento é separado. A demonstração 3D é independente do vídeo.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.
