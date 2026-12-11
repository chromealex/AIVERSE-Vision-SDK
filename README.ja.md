<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.25 · Preview

**内蔵 · 小包検出、個別マスク、個数推定**

`cluster-weights.js` · `mask-weights.js` · `dense-count.js`

**外部モデル** · YOLO11s · RTMO · DINOv2 Small

Vision SDK は動画解析、複数カメラ間の照合、データのアノテーションに使えるツールです。録画を比較し、FPS や欠落フレームを確認して、2つの視点の物体を対応付けます。

任意のカテゴリの時刻付き検出結果を JSON で読み込めます。写真に輪郭を描き、クラスを作成して書き出せます。内蔵検出器は小包用です。交通例は外部モデルを使用します。

[Vision-SDK-0.7.25.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.25/Vision-SDK-0.7.25.zip)

ZIP をユーザーの StudioPlugins に展開し、Plugin Manager で Reload installed、Open Vision SDK の順に選択します。aiverse-panel-1 が必要です。学習は別途実行します。3D デモは動画と独立しています。

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.
