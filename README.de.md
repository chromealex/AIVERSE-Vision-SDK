<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.23 · Preview

**Enthalten · Paketerkennung, Masken und Zählung**

`cluster-weights.js` · `mask-weights.js` · `dense-count.js`

**Externe Modelle** · YOLO11s · RTMO · DINOv2 Small

Vision SDK unterstützt Videoanalyse, Kameraabgleich und Datenannotation. Vergleiche Aufnahmen, prüfe Bildrate und ausgelassene Frames und ordne Objekte aus zwei Ansichten einander zu.

Importiere zeitgestempelte Erkennungen beliebiger Klassen als JSON. Markiere Konturen in Fotos und exportiere eigene Klassen und Annotationen. Die integrierte Erkennung gilt für Pakete. Das Verkehrsbeispiel nutzt ein externes Modell.

[Vision-SDK-0.7.23.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.23/Vision-SDK-0.7.23.zip)

Entpacke das ZIP in den Benutzerordner StudioPlugins. Wähle im Plugin Manager „Reload installed“ und „Open Vision SDK“. Erfordert aiverse-panel-1. Training erfolgt separat. Die 3D-Demo ist unabhängig vom Video.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.
