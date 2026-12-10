<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.0 · Preview

소포 흐름과 창고 혼잡도를 확인하세요. 컨베이어 영상에서 윤곽과 번호를 보고 선을 통과한 소포 수를 직접 검토할 수 있습니다. 바닥의 공통 지점 네 곳으로 동기화된 영상 두 개를 정렬합니다.

사용자 범주로 사진에 주석을 달아 JSON으로 저장하고 창고 평면도를 그리세요. CSV 집계로 2분 후 통로 점유율을 예측합니다. 다른 물체에는 JSON 감지 결과가 필요합니다. 물체가 겹치면 누락될 수 있습니다.

[Vision-SDK-0.7.0.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.0/Vision-SDK-0.7.0.zip)

사용자의 StudioPlugins 폴더에 ZIP을 풀고 Plugin Manager에서 Reload installed와 Open Vision SDK를 차례로 선택하세요. aiverse-panel-1이 필요합니다. 학습은 별도이며 3D 데모는 영상과 독립적입니다.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`
