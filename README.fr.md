<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# Vision SDK 0.7.0 · Preview

Vérifiez le flux des colis et l’occupation de l’entrepôt. Affichez les contours et numéros sur la vidéo du convoyeur, comptez les franchissements et vérifiez le résultat. Alignez deux vidéos synchronisées avec quatre repères au sol.

Annotez des photos par catégorie, enregistrez le jeu en JSON, tracez un plan et prévoyez l’occupation des allées à deux minutes à partir d’un CSV. Les autres objets nécessitent des détections JSON. Les occultations peuvent fausser le compte.

[Vision-SDK-0.7.0.zip](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.0/Vision-SDK-0.7.0.zip)

Décompressez le ZIP dans le dossier utilisateur StudioPlugins. Dans Plugin Manager, cliquez sur Reload installed puis Open Vision SDK. Nécessite aiverse-panel-1. L’entraînement est séparé. La démo 3D est indépendante de la vidéo.

macOS / Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`

Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`
