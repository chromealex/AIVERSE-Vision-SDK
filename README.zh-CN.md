<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.0 · Preview

检查包裹流量和仓库拥堵情况。在传送带视频上查看包裹轮廓和编号，统计越线次数并人工复核。使用地面上的四个公共点对齐同一区域的两段同步视频。

可用自定义类别标注照片，将数据集保存为 JSON，根据画面绘制仓库平面图，并根据 CSV 统计数据预测两分钟后的通道占用情况。其他物体需要导入 JSON 检测结果。遮挡可能导致漏检。

[Vision-SDK-0.7.0.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.0/Vision-SDK-0.7.0.zip)

将 ZIP 解压到用户的 StudioPlugins 目录，在 Plugin Manager 中依次选择 Reload installed 和 Open Vision SDK。需要 aiverse-panel-1。模型训练单独进行，3D 演示与视频无关。

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`
