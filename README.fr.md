<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.36 · Preview

**Inclus · détection, masques et comptage de colis**

`cluster-weights.js` · `mask-weights.js` · `dense-count.js`

**Modèles externes** · YOLO11s · RTMO · DINOv2 Small

Vision SDK permet d’analyser des vidéos, de relier deux vues et d’annoter des données. Comparez les enregistrements, la cadence et les images perdues. Repérez le même objet dans les deux vues.

Importez des détections horodatées de toute catégorie en JSON. Tracez les contours et exportez les annotations par classe. Le détecteur intégré reconnaît les colis. La démo routière utilise un modèle externe.

[Vision-SDK-0.7.36.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.36/Vision-SDK-0.7.36.zip)

Décompressez le ZIP dans le dossier utilisateur StudioPlugins. Dans Plugin Manager, cliquez sur Reload installed puis Open Vision SDK. Nécessite aiverse-panel-1. L’entraînement est séparé. La démo 3D est indépendante de la vidéo.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.
