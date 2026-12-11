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

## Second validation sample and touching pairs

A second sample uses ranks 41–80 of the same deterministic image-ID ordering, chosen before scoring the frozen models. All 40 JPEG digests were distinct from the first 40 photos and from the 128 LSCD training JPEGs used for the specialist. Both samples come from the same validation collection; different warehouse sites have not been established. The second sample contains 412 labelled cartons and 514 touching reference pairs.

Use `--second-sample` with stacked-carton-prepare.py. Append `--separation` to any stacked-carton-score.cjs invocation to count touching pairs and segmentation errors. The scorer unites all polygons belonging to the same annotated carton before testing contact at 304 square. Contact includes overlap, edge and corner adjacency. A pair counts as complete only when both references have distinct mask matches. Mixed masks have at least 20% of their pixels uniquely attributable to each of two or more references. The fragmentation count uses the existing mask-coverage criteria. These counts describe the returned masks and must be read alongside misses.

| Sample and model | Matched / labelled | Unmatched masks | Complete touching pairs | Mixed masks | Fragmented references |
| --- | ---: | ---: | ---: | ---: | ---: |
| First, native default or printed option | 1 / 541 | 9 | 0 / 682 | 2 | 1 |
| First, offline specialist at 0.25 | 300 / 541 | 196 | 286 / 682 | 9 | 57 |
| First, offline specialist at 0.50 | 105 / 541 | 15 | 78 / 682 | 0 | 7 |
| Second, native default or printed option | 2 / 412 | 11 | 0 / 514 | 0 | 0 |
| Second, offline specialist at 0.25 | 244 / 412 | 190 | 265 / 514 | 4 | 38 |
| Second, offline specialist at 0.50 | 94 / 412 | 29 | 71 / 514 | 0 | 2 |

Run parcel_rasters with `--printed-cartons` to evaluate the optional pass. For the offline specialist use the same last.pt checkpoint as in the transfer experiment and pass `--confidence .50` to stacked-carton-infer.py for the stricter threshold. The specialist uses a 640-pixel resize of the original photo. The native plugin consumes 304-square RGB. On the second sample the native modes returned byte-identical results and both returned zero masks on 33 of the 40 photos. Their main failure on these scenes is missed cartons. Raising the specialist threshold removed 161 unmatched predictions but lost 150 matched cartons and 194 complete touching pairs.

### Horizontal reflection consistency

Pass `--mirror-check` with the default confidence of 0.25 to run the same checkpoint on the original and horizontally reflected photo. In descending confidence order, match each original mask to one unused reflected mask at IoU ≥ 0.65 on the 304-square scoring grid. Keep the original mask if it matches or its original score is at least 0.50. Only original masks enter the existing per-pixel ownership step.

| LSCD sample | Mode | Matched cartons | Unmatched masks | Complete touching pairs |
| --- | --- | ---: | ---: | ---: |
| First | Mirrored check | 270 | 105 | 251 |
| First | Single pass at 0.35 | 214 | 64 | 183 |
| Second | Mirrored check | 214 | 114 | 227 |
| Second | Single pass at 0.35 | 168 | 79 | 179 |

Across 953 labelled cartons the reflection check removed 167 unmatched predictions relative to the single pass at 0.25. It also lost 60 matches and 73 complete touching pairs. This offline experiment requires a second inference on photos with predictions. Recall and the remaining false detections preclude promoting it to the native runtime.

### Full-frame resolution and visible carton area

Repeat the single-pass specialist run at confidence 0.25 with `--size 480`, `--size 640` and `--size 960`. The scorer groups each reference by the area of its visible mask on the common 304-square evaluation grid. Each area column reports matched / labelled.

| Sample | Inference size | Below 1% | 1% to below 5% | At least 5% | Unmatched masks | Complete touching pairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| First | 480 | 7 / 61 | 132 / 269 | 144 / 211 | 72 | 253 |
| Second | 480 | 3 / 12 | 143 / 195 | 128 / 205 | 110 | 294 |
| First | 640 | 15 / 61 | 178 / 269 | 107 / 211 | 196 | 286 |
| Second | 640 | 2 / 12 | 150 / 195 | 92 / 205 | 190 | 265 |
| First | 960 | 27 / 61 | 157 / 269 | 11 / 211 | 382 | 190 |
| Second | 960 | 4 / 12 | 119 / 195 | 28 / 205 | 357 | 171 |

At the training size of 480, unmatched masks fell on both samples relative to 640. On the first sample the model lost 17 matched cartons and 33 complete touching pairs. On the second it recovered 30 more cartons and 29 more complete pairs. These development results do not establish an operating resolution for other cameras.

### Supplementing the training resolution with small masks

Use `--size 480 --small-pass` on both samples with the transfer checkpoint. The second pass processes the full image at 960 square with confidence at least 0.35. Only proposals covering up to 1.5% of the scoring grid and overlapping previously occupied pixels by at most 20% of their own area are eligible. Original masks retain all their pixels. Supplementary candidates are processed by decreasing confidence.

| Sample | Matched / labelled | Unmatched masks | Matched below 1% | Complete touching pairs |
| --- | ---: | ---: | ---: | ---: |
| First | 306 / 541 | 116 | 20 / 61 | 294 / 682 |
| Second | 275 / 412 | 151 | 3 / 12 | 294 / 514 |

All 80 frames retained the exact encoded masks from the 480-only run. On the first sample, the extra pass recovered 23 matches and added 44 unmatched predictions. On the second sample it recovered one match and added 41 unmatched predictions. The small-object gain was confined to the first sample. The option remains an offline experiment.

### Conveyor and background regression at the training resolution

For each of the four prepared non-LSCD regression datasets, run the frozen transfer checkpoint with the same confidence and decoded 304-square RGB input. Change the model input size from 320 to 480. This test measures mask detection on sampled frames. It does not measure video crossing counts.

```sh
python3 tests/belts/parcel_instance_masks.py last.pt DATASET predictions.jsonl --image-size 480
node tests/belts/full-frame-mask-score.cjs DATASET predictions.jsonl score.json --pairs
```

| Sample | Labelled | Matched / false at 320 | Matched / false at 480 | Both touching instances matched at 480 |
| --- | ---: | ---: | ---: | ---: |
| Package-Seg | 2389 | 344 / 338 | 651 / 811 | 68 / 1039 |
| Parcel2D Real | 408 | 174 / 11 | 310 / 78 | 8 / 19 |
| Sorting video frames | 22 | 1 / 3 | 8 / 22 | 0 / 5 |
| Four negative clips | 0 | 0 / 142 | 0 / 350 | N/A |

At 480 the model returned false parcels on 113 of 174 negative frames, compared with 86 at 320. The four clips contain no labelled parcel. Some show other items on a conveyor. Per-clip counts identify the sources of false alarms.

| Negative clip | Frames | Frames with false detections | False detections |
| --- | ---: | ---: | ---: |
| Conveyor.webm | 8 | 0 | 0 |
| Heathrow.ogv | 57 | 56 | 186 |
| Krispy_Kreme.ogv | 93 | 49 | 149 |
| Ramgoolam.webm | 16 | 8 | 15 |

### Continuing training on dense Package-Seg scenes

Starting from the 3-epoch LSCD transfer checkpoint, train for three more epochs with 96 Package-Seg images, 32 previously used stack images and the same 30 reviewed background crops. Select Package-Seg training images by descending instance count, breaking ties by the SHA-256 digest of the filename. Keep one augmentation per original and exclude the previous transfer mix plus validation and test original names. The 96 additions contain 723 labelled parcels (6–24 per image). Their JPEG digests were distinct from all 267 validation and 292 test JPEGs in the package archive. This is a new selection relative to the preceding transfer mix. Earlier weights were already trained on Package-Seg.

```sh
python3 tests/belts/dense-transfer-sample.py PACKAGE_YOLO PREVIOUS/training.txt PACKAGE_TEST/names.json NEW_RUN
yolo segment train data=NEW_RUN/data.yaml model=PREVIOUS/training/weights/last.pt imgsz=480 epochs=3 batch=8 workers=0 device=cpu amp=False optimizer=AdamW lr0=0.0004 warmup_epochs=0 seed=42 plots=False mosaic=0 val=False project=NEW_RUN name=training
```

Evaluate the final checkpoint at 480, confidence 0.25, single pass, using the same fixed input and one-to-one mask matching as its parent.

| Sample | Parent matched / false | Continued matched / false | Parent complete pairs | Continued complete pairs |
| --- | ---: | ---: | ---: | ---: |
| Package-Seg | 651 / 811 | 1068 / 802 | 68 / 1039 | 192 / 1039 |
| Parcel2D Real | 310 / 78 | 346 / 278 | 8 / 19 | 18 / 19 |
| Sorting | 8 / 22 | 15 / 22 | 0 / 5 | 0 / 5 |
| Negative controls | 0 / 350 | 0 / 562 | N/A | N/A |
| First LSCD sample | 283 / 72 | 357 / 152 | 253 / 682 | 353 / 682 |
| Second LSCD sample | 274 / 110 | 286 / 145 | 294 / 514 | 299 / 514 |

Final local checkpoint SHA-256: `63c3dce9ec2aed914bf2ecea292e49d80649623f04f99d56a63511b533caa00d`.

The continued model recovered 417 more matched Package-Seg parcels and 124 more complete touching pairs there. On Parcel2D Real its unmatched masks increased by 200. On the negative recordings the number of frames with false detections increased from 113 to 142 of 174. Keep these weights experimental.

### Confidence calibration for the dense continuation

Run `python3 tests/belts/calibrate-parcel-masks.py last.pt PACKAGE_DEVELOPMENT` on the 147 development frames. This sample shares no pre-augmentation filenames with the 292 Package-Seg test frames. The selection rule maximizes recall among thresholds reaching 95% mask precision. If no threshold qualifies it maximizes F0.5, which favors precision. The tested grid is 0.25 to 0.75 in increments of 0.10. Ties use the lower threshold. Add `--single-pass` to run CPU inference once at 0.25 and score the six confidence cutoffs from those masks. On the suitcase-negative checkpoint at input size 480, both methods produced identical validation reports across 147 frames. All six mask lists also matched for each of the eight most densely annotated validation frames.

No tested threshold reached 95% validation precision. The fallback selected 0.55. Apply it unchanged with `--confidence .55` at 480 square on each of the six regression samples.

| Sample | Matched / false at 0.25 | Matched / false at 0.55 | Complete touching pairs at 0.55 |
| --- | ---: | ---: | ---: |
| Package-Seg | 1068 / 802 | 647 / 179 | 76 / 1039 |
| Parcel2D Real | 346 / 278 | 290 / 18 | 12 / 19 |
| Sorting | 15 / 22 | 8 / 4 | 0 / 5 |
| Negative controls | 0 / 562 | 0 / 170 | N/A |
| First LSCD sample | 357 / 152 | 174 / 20 | 150 / 682 |
| Second LSCD sample | 286 / 145 | 168 / 22 | 166 / 514 |

At 0.55 the model produced false parcels on 86 of 174 negative frames. On Package-Seg it missed 1,742 of 2,389 labels. A global confidence change alone does not meet the precision, recall and empty-belt release criteria.

### Three-frame check on the Studio sorting demo

The three-second sorting demo contains 90 frames. In the source video, frames 0, 45 and 89 each show four parcels, including a partly visible box behind a gripper at frame 45. Approximate polygons trace visible portions in the 304-square analysis grid. These are twelve appearances of four physical parcels in one scene. The sample is a development check, with no independent camera or full-video accuracy claim.

Use the exported sidecar for sorting-3s.mp4 and run `node tests/belts/sorting-demo-score.cjs sorting-3s.mp4.parcels.json`. The reader verifies the source hash stored in the sidecar, validates the masks and selects rows using presentation timestamps. The scorer matches each reference to at most one prediction at mask IoU ≥ 0.50.

| Dense continuation at size 480 | Matches / 12 | Unmatched predictions | Misses | Frames with exact count / 3 |
| --- | ---: | ---: | ---: | ---: |
| Confidence 0.25 | 11 | 18 | 1 | 0 |
| Confidence 0.55, selected on separate validation data | 8 | 3 | 4 | 0 |

For a native comparison, build parcel_rasters from the same checkout and export the same video with tests/native/export_parcel_video.py. Pass the learned sidecar first and the native sidecar second to sorting-demo-score.cjs. It validates both mask timelines and requires identical presentation timestamps. It reports reference appearances found by both or either detector, and scores the learned masks that also match one native mask at IoU ≥ 0.50 without reference labels.

On the three marked frames the native segmenter returned eight correct masks and zero unmatched predictions with the verified printed-carton pass enabled. At confidence 0.25, the dense checkpoint found all eight of these and three additional correct masks among its 29 predictions. Requiring agreement retained eight correct masks, removed 18 unmatched predictions and lost three correct ones. The native default produced the same agreement counts. On frame 45 neither mode recovered all four parcels. The either-detector count uses annotations for diagnosis and cannot serve as a runtime selection rule.

### Supplementing native masks with verified dense predictions

Run the C++ detector with the printed-carton pass enabled. Generate separate candidate masks using the dense continuation at 480 square and confidence 0.55. A candidate is eligible only if it has no pixel in common with any native mask. Evaluate the existing printed crop verifier and the stable crop verifier separately, using the full frame without reference locations.

```sh
parcel_rasters --printed-cartons < DATASET/test.rgb > native.jsonl
node tests/native/confirmed_frame_masks.cjs native.jsonl candidates.jsonl DATASET --printed > combined.jsonl
node tests/belts/full-frame-mask-score.cjs DATASET combined.jsonl result.json --pairs
```

| Sample | Labels | Native matched / false | With printed verification | With stable verification |
| --- | ---: | ---: | ---: | ---: |
| Sorting demo, three reviewed frames | 12 | 8 / 0 | 10 / 0 | 8 / 1 |
| Six sorting frames | 22 | 6 / 0 | 7 / 1 | 6 / 1 |
| Package-Seg | 2389 | 338 / 85 | 338 / 85 | 385 / 91 |
| Parcel2D Real | 408 | 21 / 17 | 21 / 17 | 39 / 17 |
| Four negative clips | 0 | 0 / 0 | 0 / 0 | 0 / 2 |

For the demo use identical presentation timestamps, source hash and 304-square RGB frames for both exports. Printed verification produced the exact count on two of three reviewed frames and zero false detections on the separate negative controls. Overall recall on Package-Seg and Parcel2D Real remains below the release requirement.
