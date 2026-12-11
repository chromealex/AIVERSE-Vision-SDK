<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.27 · Preview

**Incluidos · detección, máscaras y recuento de paquetes**

`cluster-weights.js` · `mask-weights.js` · `dense-count.js`

**Modelos externos** · YOLO11s · RTMO · DINOv2 Small

Vision SDK permite analizar vídeos, relacionar dos cámaras y anotar datos. Compara grabaciones, comprueba los FPS y los fotogramas perdidos e identifica el mismo objeto en dos vistas.

Importa detecciones con marcas de tiempo de cualquier categoría en JSON. Delimita objetos en fotos, crea clases y exporta las anotaciones. El detector integrado reconoce paquetes. El ejemplo de tráfico usa un modelo externo.

[Vision-SDK-0.7.27.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.27/Vision-SDK-0.7.27.zip)

Extrae el ZIP en la carpeta de usuario StudioPlugins. En Plugin Manager pulsa Reload installed y Open Vision SDK. Requiere aiverse-panel-1. El entrenamiento es independiente. La demostración 3D no se genera a partir del vídeo.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.
