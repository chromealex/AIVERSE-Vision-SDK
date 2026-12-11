# Carton proposals from D-FINE

The frozen D-FINE Small checkpoint detected 395 of 408 independently labelled boxes in Parcel2D Real but missed 1,762 of 2,389 in Package-Seg. It also proposed 1,339 boxes on 174 negative control frames. Keep this checkpoint experimental. The output consists of axis-aligned box proposals in the 304 × 304 evaluation coordinate system.

The publisher identifies the training data as Nevico/remia-ned1-cam1-cartons-v2 and the base as D-FINE Small COCO. The model card declares Apache-2.0. No project test split was used for fitting. The publisher does not supply an image-level training manifest for a duplicate audit. [Pinned model card and files](https://huggingface.co/Nevico/dfine-small-remia-cartons-v2/tree/45bab258749ff82c95c223d3f58920ac7662366b)

## Results

The primary evaluation used the same 0.50 confidence threshold on each split, with one-to-one confidence-ordered matching at box IoU ≥ 0.50. The 800 px run uses the same fixed 40 LSCD scenes, drawn from the one-class validation set, and repeats the evaluation using original image detail. The other runs use the SDK evaluation rasters. All counts describe individual RGB frames.

| Split | Frames | Labelled | Matched | False positives | Missed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Package-Seg test | 292 | 2,389 | 627 | 505 | 1,762 |
| Parcel2D Real test | 294 | 408 | 395 | 74 | 13 |
| LSCD validation sample | 40 | 541 | 116 | 48 | 425 |
| Same LSCD sample, original detail at 800 px | 40 | 541 | 114 | 52 | 427 |
| Negative control recordings | 174 | 0 | 0 | 1,339 | 0 |

The accompanying JSON reports the secondary 0.90 and 0.95 cutoffs as exploratory sensitivity checks. At 0.95, all negative controls were clear but just 5 Package-Seg boxes remained matched.

## Reproduce

Use the repository's decoded split directories containing names.json, test.rgb and test.json, or the LSCD sample prepared by stacked-carton-prepare.py. Download only the three pinned data files. The runner verifies their hashes before using the installed Transformers model implementation.

```sh
hf download Nevico/dfine-small-remia-cartons-v2 config.json preprocessor_config.json model.safetensors \
  --revision 45bab258749ff82c95c223d3f58920ac7662366b --local-dir "$MODEL"
python tests/belts/remia_carton_proposals.py "$MODEL" "$SPLIT" proposals.jsonl
```

Install PyTorch, Torchvision, Transformers 4.57.6, safetensors, Pillow and NumPy in the evaluation environment. For the native-detail LSCD run add `--image-root "$LSCD_IMAGES"`. The per-frame output includes the image name, model confidence and XYXY coordinates for each proposal. The command prints matched, missed and false-positive counts.
