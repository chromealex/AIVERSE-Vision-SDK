# Stacked carton instance-mask regression

Use the authors' one-category COCO archive linked under LSCD, "only containing carton", on the [Stacked Carton Dataset project page](https://github.com/yancie-yjr/scd.github.io). The evaluation uses 40 entries from its 1,000-image validation file, selected by sorting the SHA-256 digest of each COCO image ID. Selection is independent of model output. Each visible labelled carton is one instance, including truncated and partly hidden cartons. These are still images. They measure separation in stacks, not line crossings or video latency.

Use Python with Pillow and Node. Prepare from the original annotation file and validation images. Preparation checks the annotation digest and corrects EXIF orientation when necessary. The 304-square RGB raster covers the complete source image. Score on that raster with one-to-one mask IoU at least 0.50. An unmatched proposal, including one with no remaining mask pixels, counts as a false positive.

```sh
python3 tests/belts/stacked-carton-prepare.py annotations/instances_val2017.json images/val2017 sample
node tests/belts/stacked-carton-score.cjs sample studio.json
build/parcel_rasters < sample/test.rgb > native.jsonl
node tests/belts/stacked-carton-score.cjs sample native.json native.jsonl --native
python3 tests/belts/parcel_instance_masks.py pilot.pt sample pilot.jsonl
node tests/belts/stacked-carton-score.cjs sample pilot.json pilot.jsonl
python3 tests/belts/stacked-carton-infer.py pilot.pt sample images/val2017 pilot640.jsonl --size 640
node tests/belts/stacked-carton-score.cjs sample pilot640.json pilot640.jsonl
```

The initial run used the frozen Studio model from version 0.7.39, the experimental single-pass native model, and the five-epoch Package-Seg training checkpoint from the README. No LSCD images were used to fit these models in these experiments. The 640 experiment resizes the full original image before inference and averages predicted mask pixels when reducing to the scoring raster. Both pilot runs used confidence 0.25.

| Detector | Cartons matched / 541 | Unmatched predictions | Exact counts / 40 |
| --- | ---: | ---: | ---: |
| Studio, three scales | 1 | 14 | 0 |
| Native engine, single pass | 1 | 9 | 0 |
| Offline pilot, 304 source to 320 inference | 28 | 80 | 0 |
| Same pilot, 640 source and inference | 43 | 177 | 2 |

The additional resolution recovered some cartons and produced more spurious masks. The 40 images contain no empty scene. Use separate negative recordings to assess false positives on empty belts. This sample now serves as a development regression and requires a separate untouched set for release acceptance.

## Training on stacked cartons

The mixed training set contained 128 LSCD training images (1,391 carton polygons), 128 Package-Seg training images with distinct original names before Roboflow augmentation, and the 30 reviewed empty training crops from the background experiment. Selection is deterministic. None of the 128 stacked training files had the same byte digest as a selected validation image. The validation photos and training photos may include similar scenes. No unseen-site claim follows from this split.

```sh
python3 tests/belts/stacked-carton-train.py LSCD_TRAIN PACKAGE_SEG REVIEWED_BACKGROUNDS LSCD_SAMPLE_IMAGES NEW_RUN
yolo segment train data=NEW_RUN/data.yaml model=pilot.pt imgsz=480 epochs=3 batch=8 workers=0 device=mps amp=False optimizer=AdamW lr0=0.0004 warmup_epochs=0 seed=42 plots=False mosaic=0 val=False project=NEW_RUN name=training
```

LSCD_TRAIN contains instances_train2017.json and images/ with the training JPEGs. Use the validation JPEGs selected by the sample preparation for LSCD_SAMPLE_IMAGES. The final epoch, selected in advance, is training/weights/last.pt. The MPS training validator reported NMS timeouts. All numbers below come from separate CPU replay of the saved weights at confidence 0.25. For the 40 stacked scenes use the original images at 640 as above. For the four existing regression sets use parcel_instance_masks.py on each prepared RGB directory and full-frame-mask-score.cjs to score predictions at the original 320 inference setting.

| Sample | Labelled | Pilot matched / false | Transfer matched / false |
| --- | ---: | ---: | ---: |
| LSCD, 40 stacked scenes | 541 | 43 / 177 | 300 / 196 |
| Package-Seg, 292 frames | 2,389 | 960 / 1,653 | 344 / 338 |
| Parcel2D Real, 294 frames | 408 | 251 / 98 | 174 / 11 |
| Sorting videos, 6 labelled frames | 22 | 10 / 51 | 1 / 3 |
| Four negative clips, 174 frames | 0 | 0 / 617 | 0 / 142 |

The specialist reached 55.5% mask recall on the stacks and returned a correct count on 6/40 frames. It lost recall on all three earlier positive sets. On the negative recordings, 86/174 frames still had a false positive. Keep this checkpoint experimental. The Studio and native defaults use their existing models. See [the full metrics and checkpoint digest](stacked-carton-transfer.json).
