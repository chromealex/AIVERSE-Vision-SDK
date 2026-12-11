<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.38 · Preview

**내장 · 소포 탐지, 개별 마스크 및 수량 추정**

`cluster-weights.js` · `mask-weights.js` · `dense-count.js`

**외부 모델** · YOLO11s · RTMO · DINOv2 Small

Vision SDK는 영상 분석, 카메라 간 매칭 및 데이터 주석 도구입니다. 영상을 비교하고 FPS와 누락된 프레임을 확인하며 두 시점에서 동일한 물체를 연결하세요.

시간 정보가 있는 모든 범주의 탐지 결과를 JSON으로 가져옵니다. 사진에 윤곽선을 그리고 범주를 만들어 내보냅니다. 내장 탐지기는 소포용이며 교통 예시는 외부 모델을 사용합니다.

[Vision-SDK-0.7.39.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.39/Vision-SDK-0.7.39.zip)

사용자의 StudioPlugins 폴더에 ZIP을 풀고 Plugin Manager에서 Reload installed와 Open Vision SDK를 차례로 선택하세요. aiverse-panel-1이 필요합니다. 학습은 별도이며 3D 데모는 영상과 독립적입니다.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.
