<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.0 · Preview

荷物の流れと倉庫の混雑を確認できます。コンベヤーの映像に荷物の輪郭と番号を表示し、ライン通過数を手動で照合できます。床の共通点4か所を使って、同期した2つの映像を重ね合わせます。

独自カテゴリで写真に注釈を付け、JSONで保存できます。映像から倉庫の平面図を描き、CSVの集計値で2分後の通路の混雑を予測できます。他の物体にはJSONの検出結果が必要です。重なりで見落とすことがあります。

[Vision-SDK-0.7.0.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.0/Vision-SDK-0.7.0.zip)

ZIP をユーザーの StudioPlugins に展開し、Plugin Manager で Reload installed、Open Vision SDK の順に選択します。aiverse-panel-1 が必要です。学習は別途実行します。3D デモは動画と独立しています。

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`
