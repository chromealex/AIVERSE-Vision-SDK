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
