<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.38 · Preview

**内置 · 包裹检测、实例掩码和数量估计**

`cluster-weights.js` · `mask-weights.js` · `dense-count.js`

**外部模型** · YOLO11s · RTMO · DINOv2 Small

Vision SDK 用于视频分析、多摄像头匹配和数据标注。对比录像、检查帧率和丢帧情况，并匹配两个视角中的相同物体。

可导入任意类别带时间戳的 JSON 检测结果，在照片中绘制轮廓、创建类别并导出标注。内置检测器用于包裹。交通示例使用外部模型。

[Vision-SDK-0.7.38.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.38/Vision-SDK-0.7.38.zip)

将 ZIP 解压到用户的 StudioPlugins 目录，在 Plugin Manager 中依次选择 Reload installed 和 Open Vision SDK。需要 aiverse-panel-1。模型训练单独进行，3D 演示与视频无关。

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.
