# Anatomical shoulder accuracy on shopping-centre footage

This offline regression runs the default RTMO + RTMPose CPU inference from the Studio pose review exporter. It compares its anatomical left and right shoulder coordinates to the original CAVIAR team's hand-labelled XML. Three clips cover one Lisbon shopping centre. These clips have been used in SDK development. The labels were collected externally, and the sequences are a development benchmark.

## Reproduce

Use the pose evaluation Python environment, FFmpeg and the two model archives listed in README.txt. The recorded run used ONNX Runtime 1.23.2, NumPy 2.2.6, Pillow 13.0.0 and FFmpeg 9.1. From the repository root, download the source clips and XML into one directory:

```sh
mkdir -p "$OUT/caviar"
for pair in 'ShopAssistant1cor csa1gt' 'ThreePastShop2front f3ps2gt' 'TwoEnterShop1front f2es1gt'; do
  clip=${pair% *}
  xml=${pair#* }
  for file in "$clip.mpg" "$xml.xml"; do
    curl -fL "https://homepages.inf.ed.ac.uk/rbf/CAVIARDATA2/$clip/$file" -o "$OUT/caviar/$file"
  done
done
python -B tests/pose/caviar_shoulders.py "$OUT/caviar" "$RUNTIME" > "$OUT/shoulders.json"
```

The evaluator verifies the SHA-256 digests of both model archives, each video and each XML file, samples presentation frames 12, 37, 62 and so on, and processes complete images at 640 × 480 with the backend's default thresholds. The XML enters scoring after inference. Predictions are assigned to annotated boxes once per frame using the existing mall benchmark matcher. Coordinates are transformed back to the original 384 × 288 raster.

Shoulders enter the denominator when their XML entry has evaluation 1 and is visible. An unmatched person or missing predicted shoulder contributes a miss. A left shoulder is only compared to a left shoulder. PCK counts Euclidean errors within 5% or 10% of the annotated box height. The median Euclidean error and mean absolute x/y errors are in original pixels and cover returned shoulders only. The report includes exposure by clip and anatomical side. The source also marks hands and feet; their annotation centres refer to different landmarks from the model's wrists and ankles, so this test reports shoulders only.

Source and annotations courtesy of the EC Funded CAVIAR project/IST 2001 37540, under the Creative Commons BY-SA terms stated by the publisher. [CAVIAR dataset and terms](https://homepages.inf.ed.ac.uk/rbf/CAVIARDATA1/).

## Before correcting the reflected pass

Across 194 sampled frames, 176 shoulders were marked visible. The backend returned 140 sided points and missed 36. Of all annotated shoulders, 55/176 (31.25%) were within 5% of the person's box height and 63/176 (35.80%) within 10%. Among returned shoulders, median Euclidean error was 13.93 original pixels. Mean absolute error was 13.90 px horizontally and 1.82 px vertically. The per-clip counts in [the recorded JSON](caviar-shoulders-baseline.json) include one entrance sequence with zero scorable shoulders on its 66 sampled frames. Only the other two clips contribute to joint accuracy. This evidence does not establish accuracy on an unseen site, other joints, or complete skeletons.

## Checking left and right

The CAVIAR annotation tool describes its shoulder segment as (right, left) in Body.java and writes endpoints 1 and 2 into separate XML right and left elements in AllData.java. MMPose COCO names keypoint 5 left_shoulder and 6 right_shoulder and declares them flip partners. Original image dimensions are 384 × 288, exporter dimensions are 640 × 480; each axis uses the same positive 0.6 factor plus the pixel-centre offset. Changing from a simple scale to pixel-centre scaling shifts each coordinate by only 0.2 source pixels. [CAVIAR annotation tool source](https://homepages.inf.ed.ac.uk/rbf/CAVIARDATA1/xmlcaviarguibob.zip) · [MMPose keypoint definitions](https://github.com/open-mmlab/mmpose/blob/main/configs/_base_/datasets/coco.py).

The diagnostic recomputes each inference pass and attributes the exported pose to a pass only when its joint dictionary exactly matches. It compares the declared side to the opposite side without changing production predictions, matching or visibility. XML orientation describes the box axis. Both clips with visible shoulders have only the value 90° in the sample; it cannot establish shoulder handedness or performance across body headings.

| Model pass | Visible reference points | PCK10 hits as returned | PCK10 hits with sides swapped |
|---|---:|---:|---:|
| Original | 63 | 60 | 8 |
| Reflected | 79 | 3 | 79 |
| No matching person | 34 | 0 | 0 |

In ShopAssistant1cor, swapping labels on the reflected pass changed 0/74 to 74/74, while swapping the original pass changed 52/55 to 3/55. ThreePastShop2front showed 3/5 to 5/5 for reflected and 8/8 to 5/8 for original. The earlier decoder reflected x back to the original raster while retaining the flipped model's joint indices. This diagnostic isolated the incorrect indices in reflected observations.

## After correcting the reflected pass

The default exporter now also restores the COCO side labels when mapping reflected coordinates back to the original image. The original pass and scoring procedure are unchanged. The rerun on the same 194 frames yielded:

| Metric | Before | After |
|---|---:|---:|
| Returned visible shoulders | 140/176 | 141/176 |
| Within 5% of person height | 55/176 (31.25%) | 126/176 (71.59%) |
| Within 10% of person height | 63/176 (35.80%) | 139/176 (78.98%) |
| Median error, returned shoulders | 13.93 px | 2.53 px |
| Mean absolute x/y error, returned shoulders | 13.90/1.82 px | 1.99/1.57 px |

At the 10% threshold, the original pass scored 60/63 before and after the change; the reflected pass went from 3/79 to 79/79. Thirty-four annotated shoulders were attached to people without a corresponding predicted pose. Counts of predicted and matched people stayed the same on each sampled clip. [Corrected per-clip results](caviar-shoulders-corrected.json).

## Prespecified additional sequence

OneShopOneWait2front (fosow2gt.xml) was selected from the publisher's list of clips with body-part labels before examining model predictions. The sequence name and annotation identifier had no matches in the available SDK Git history or in the local evaluation inventory. This is a new sequence for the SDK audit, from the same shopping centre. It does not test a different site or establish independence from the training records of the external models.

Use the same model archives, sampling indices, image processing, default operating point, matching and coordinate tolerances. The number of visible reference shoulders is 160. To reproduce the corrected run and the historical comparison:

```sh
for file in OneShopOneWait2front.mpg fosow2gt.xml; do
  curl -fL "https://homepages.inf.ed.ac.uk/rbf/CAVIARDATA2/OneShopOneWait2front/$file" -o "$OUT/caviar/$file"
done
python -B tests/pose/caviar_shoulders.py --held-out "$OUT/caviar" "$RUNTIME" > "$OUT/heldout-corrected.json"
before=$(mktemp -d)
cp tests/pose/*.py tests/pose/assets.json "$before/"
git show f2f4741:tests/pose/backend.py > "$before/backend.py"
python -B "$before/caviar_shoulders.py" --held-out "$OUT/caviar" "$RUNTIME" > "$OUT/heldout-before.json"
```

On this additional sequence, 58 frames contained 120 annotated person appearances; 63 were matched, with zero unmatched predictions in both versions. Both returned 112 of 160 visible shoulders. PCK10 improved from 79/160 (49.38%) to 100/160 (62.50%) and PCK5 from 61/160 (38.13%) to 83/160 (51.88%). Median returned-point error improved from 3.08 to 2.13 pixels. The original pass remained at 62/64 PCK10, and the reflected pass improved from 17/48 to 38/48. The other 48 visible shoulders were on missed people. [Before and after, same sequence](caviar-shoulders-heldout.json).

## Frames with multiple annotated people

The coverage field groups frames by zero, one or multiple XML person boxes. Each person appearance is eligible once per frame. A complete frame requires one distinct matched pose per reference and no unmatched pose. Assignment uses the same full-frame matcher for every configuration. The alternative YOLO11m-pose checkpoint can be compared with the same four source recordings using:

```sh
python -B tests/pose/caviar_single_pass.py "$OUT/caviar" /path/to/yolo11m-pose.pt
```

The measured checkpoint SHA-256 was 29b17eaf3a3117cbea906090dbedf9159f7c6a49db58ec8b99ed2dfde1cf6eb2. Its single pass used a 640-pixel inference size, box confidence 0.30 and joint confidence 0.55. A pose required four visible body joints and three connected edges. Results below report matched appearances, unmatched skeletons and complete frames, in that order.

| Configuration | Three development clips (217 appearances, 81 group frames) | Additional sequence (114 appearances, 42 group frames) |
| --- | ---: | ---: |
| Original pass, initial confidence gate | 103 / 9 / 14 | 64 / 0 / 10 |
| Original and reflected passes, before crop verification | 117 / 19 / 12 | 69 / 0 / 13 |
| Default exporter | 86 / 16 / 8 | 58 / 0 / 9 |
| Experimental mirror agreement | 107 / 18 / 11 | 66 / 0 / 11 |
| Single-pass YOLO11m-pose | 60 / 0 / 15 | 15 / 0 / 0 |

Among the 81 development frames with no annotated person, the default exporter produced ten skeletons, mirror agreement eleven and YOLO none. All three produced zero skeletons on the ten such frames of the additional sequence. Agreement recovers group members on both splits, but also raises the number of unpaired poses on development. YOLO at this operating point misses 99 of 114 group appearances on the additional sequence. This comparison evaluates frame-local person coverage; only the separate anatomical benchmark evaluates shoulder accuracy.

## Consecutive group frames

Run `python -B tests/pose/group_sequence.py CAVIAR_DIR RUNTIME` and repeat with `--mirror-agreement`. Using only the XML counts, select the first 25-frame run in each third of OneShopOneWait2front with at least two annotated people on every frame. Run the exporter backend over each entire 640×480 frame independently. Annotations supply no inference regions. A frame is complete when every annotated person matches one pose and there are no unpaired poses. Count adjacent complete pairs only within each run. This measures continuous group coverage, not joint jitter or identity.

| Inclusive frame range | Annotated appearances | Default matched | Mirror matched | Default complete frames | Mirror complete frames |
| --- | ---: | ---: | ---: | ---: | ---: |
| 255–279 | 50 | 3 | 12 | 0 | 1 |
| 487–511 | 51 | 35 | 47 | 11 | 21 |
| 974–998 | 50 | 25 | 25 | 0 | 0 |

Neither run produced an unpaired pose. Both adjacent frames were complete in 8/72 pairs by default and 19/72 with mirror agreement. The local serial CPU measurements were 168.02 and 170.27 ms median inference time respectively, with aggregate throughput of 5.87 and 5.90 frames/s. Timing excludes decoding, rendering, encoding and model initialization. This is one camera and three selected group intervals.

### Magnified side views

Run the same command with `--mirror-agreement --clip OneShopOneWait2front`, then add `--side-views`. Repeat both runs with `--clip ThreePastShop2front`. The latter selects frames 397–421, 507–531 and 1495–1519. The experimental benchmark supplements the full-frame output with two 427×480 crops at opposite sides of the 640×480 frame. It maps joints back to full-frame pixels and uses the existing tile duplicate check. Each run uses the same model weights.

| Video and configuration | Matched / annotated appearances | Unpaired poses | Complete frames / 75 | CPU inference frames/s |
| --- | ---: | ---: | ---: | ---: |
| OneShopOneWait2front, full frame | 84 / 151 | 0 | 22 | 5.69 |
| OneShopOneWait2front, with side views | 91 / 151 | 3 | 25 | 1.94 |
| ThreePastShop2front, full frame | 76 / 200 | 0 | 1 | 5.69 |
| ThreePastShop2front, with side views | 94 / 200 | 0 | 1 | 1.88 |

Side views recovered 16 additional appearances in the four-person interval at frames 507–531. Every frame in that interval still missed at least one group member. The extra passes remain a benchmark option given the measured throughput, incomplete coverage and three unpaired poses.

### Group coverage on frames retained by Studio export

Add `--export-cadence` to group_sequence.py and run each clip with and
without `--mirror-agreement`. Both source videos have square 384×288 pixels
and a 4:3 display aspect. Every decoded RGB frame retained by the actual
12 fps export filter matched a 640×480 source benchmark frame by checksum.
The audit requires an unambiguous source annotation for every sample in the
six group intervals. They retain 12 frames each. Only these intervals are
scored, with one-to-one person matching by reference box.

| Clip | Annotated appearances | Default matched | Mirror matched | Default complete frames | Mirror complete frames |
| --- | ---: | ---: | ---: | ---: | ---: |
| OneShopOneWait2front | 72 | 31 | 39 | 6 / 36 | 10 / 36 |
| ThreePastShop2front | 96 | 19 | 35 | 0 / 36 | 0 / 36 |

Both modes had zero unpaired poses on these samples. On the second clip
mirror agreement recovered 16 additional appearances but still missed at
least one person in every group frame. This check isolates export cadence
and person coverage. It does not evaluate anatomical joint accuracy.

### Contrast in group scenes

Run `python tests/pose/group_contrast.py CAVIAR_DIR RUNTIME --clip CLIP`
once for each of the two clips above. Use the same export-cadence group
samples, plus every 25th source frame starting at 12 that has zero reference
people. Use mirror agreement for every inference. The alternative view applies
CLAHE to the Lab luminance channel with clip limit 2 and an 8×8 tile grid.
The combined pass retains original poses and adds distinct poses from the
enhanced frame, using the existing tile duplicate check.

| Recording | Annotated appearances | Original matched | Enhanced matched | Combined matched | Complete frames (original / enhanced / combined) |
| --- | ---: | ---: | ---: | ---: | ---: |
| OneShopOneWait2front | 72 | 39 | 41 | 43 | 10 / 11 / 11 |
| ThreePastShop2front | 96 | 35 | 34 | 39 | 0 / 0 / 0 |

All three modes produced zero unpaired poses on group frames and zero
skeletons on the 10 and 40 negative frames respectively. Combining the
two inferences recovered eight appearances, but the second recording still
had no frame with full group coverage. This is an offline benchmark. The
additional inference cost and anatomical accuracy need separate evaluation.

The same command scores anatomically labelled left and right shoulders on
the group frames, including missing people and missing joints in the
denominator. Only visible CAVIAR landmarks marked for evaluation are counted.
A hit is within 10% of the annotated person's height. The CPU timing includes
contrast preparation and merging where applicable, measured across group and
empty samples. It excludes decoding, loading weights, scoring and rendering.

| Recording and mode | Left shoulder hits | Right shoulder hits | Inference frames/s |
| --- | ---: | ---: | ---: |
| OneShopOneWait2front original | 36 / 68 | 27 / 43 | 5.75 |
| Enhanced | 38 / 68 | 27 / 43 | 5.58 |
| Combined | 40 / 68 | 27 / 43 | 2.83 |
| ThreePastShop2front original | 26 / 72 | 28 / 52 | 5.77 |
| Enhanced | 28 / 72 | 29 / 52 | 5.71 |
| Combined | 30 / 72 | 30 / 52 | 2.87 |

Combined inference gained ten correct shoulder placements across 235
annotated points. Eight of the ten additional hits were left shoulders.
The measured CPU throughput was below the Studio export rate of 12 fps in
all three configurations.

### Second full-frame model on grouped shoppers

Repeat the group contrast command above with `--weights /path/to/yolo11m-pose.pt`
and `--image-size 640` or `--image-size 1280`. The external checkpoint SHA-256
is `29b17eaf3a3117cbea906090dbedf9159f7c6a49db58ec8b99ed2dfde1cf6eb2`.
Both passes see identical source frames. Only the secondary model rescales
its input. The combined pass retains the original pose when detections overlap.

| Secondary input size | Mode | Matched / 168 | Unmatched on group frames | Predictions on 50 empty frames | Shoulder hits / 235 | CPU inference fps, OneShop / ThreePast |
| ---: | --- | ---: | ---: | ---: | ---: | --- |
| 640 | original | 74 | 0 | 0 | 117 | 5.82 / 5.98 |
| 640 | single_pass | 3 | 0 | 0 | 5 | 9.59 / 10.26 |
| 640 | combined | 75 | 0 | 0 | 119 | 3.62 / 3.78 |
| 1280 | original | 74 | 0 | 0 | 117 | 5.47 / 5.46 |
| 1280 | single_pass | 83 | 0 | 0 | 119 | 3.32 / 3.3 |
| 1280 | combined | 88 | 0 | 0 | 131 | 2.07 / 2.06 |

These six windows are development samples. Release validation requires independently held-out footage.

### Lightweight checkpoint and separate shop exit recording

With the same 1280 input, YOLO11n-pose alone matched 56/168 group
appearances and 73/235 visible shoulder landmarks in the six development
windows. It added 18 unmatched poses on group frames and returned 21 poses
on 50 empty frames. Combining with the original pass matched 81/168
appearances and 124/235 shoulders with the same unwanted predictions.
The corresponding medium model combined result was 88/168 and 131/235
with zero unmatched or empty-scene predictions. Nano inference alone ran
at 1.16 and 2.82 frames/s on the two recordings in this run. Other jobs
overlapped, so these timings cannot establish a controlled speed ratio.
Nano checkpoint SHA-256:
`869e83fcdffdc7371fa4e34cd8e51c838cc729571d1635e5141e3075e9319dc0`.

For a transfer check, use the separate
[TwoLeaveShop2front recording and XML](https://groups.inf.ed.ac.uk/vision/DATASETS/CAVIAR/CAVIARDATA2/TwoLeaveShop2front/)
from the same shopping centre. The thresholds from the preceding experiments
were retained. Score native-resolution source frames 12, 37, 62 and so on
with internal model input size 1280. No review or fitted model from this
recording is needed for either run:

```sh
python tests/pose/caviar_single_pass.py "$DATA" yolo11n-pose.pt --image-size 1280 --shop-exit
python tests/pose/caviar_single_pass.py "$DATA" yolo11m-pose.pt --image-size 1280 --shop-exit
```

| Mode | Matched on 14 two-person frames / 28 | Both correct with no extras / 14 | Matched on four solo frames / 4 | Unmatched on occupied frames | Predictions on six empty frames |
| --- | ---: | ---: | ---: | ---: | ---: |
| Nano | 12 | 3 | 0 | 1 | 0 |
| Medium | 15 | 4 | 0 | 1 | 1 |

The shop exit check measures one-to-one person coverage, not anatomical
landmark accuracy. This recording adds another scenario in the same camera
view; an independent warehouse location remains outstanding.

Run the existing default offline Studio export on the complete shop exit MPG,
then score the rendered counts with the following commands:

```sh
python tests/pose/process_video.py "$DATA/TwoLeaveShop2front.mpg" "$RUNTIME" shop-exit.pose.json
python tests/pose/shop_exit_counts.py "$DATA" shop-exit.pose.json
node tests/pose/studio_playback.cjs "$PANEL_ZIP" shop-exit.pose.json
```

All 288 output frames had an unambiguous annotated person count after comparing
decoded pixel hashes. The exported count was zero on all 78 empty frames
and on all 41 single-person frames. On 169 two-person frames it equaled two
on nine frames; the total count deficit was 277 across that group. Equal
counts alone do not validate shoulder placement. The embedded 24-second
MP4 contained 288 decoded frames at 12 fps and matched the review digest.
In the packaged 0.7.40 panel under Chrome, the first two-skeleton frame
was 128 (one-based); all 20 sampled playback frame indicators matched the
presented video frames.

### Pose coverage by source pixel height on the shop exit clip

All 32 annotated appearances on the 24 sampled source frames have the XML
role `walker`. The four solo boxes are 13, 21, 22 and 24 pixels tall. The
paired appearances range from 15 to 60 pixels. Keep the medium model and
1280 full-frame input unchanged. Repeat the shop exit command above with
`--tile-input 640` or `--tile-input 960` to scan six overlapping
192-square windows on the 384 × 288 raster. Translate the tile joints back
to source coordinates and suppress duplicates with the existing pose matcher.
Neither inference nor tile placement uses reference boxes. A matched
appearance measures localization and does not verify each joint.

| Mode | Matched under 32 px / 8 | Matched 32–63 px / 24 | Complete two-person frames / 14 | Unmatched on occupied frames | Predictions on six empty frames |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full frame | 0 | 15 | 4 | 1 | 1 |
| Plus 640 tile input | 0 | 15 | 4 | 1 | 3 |
| Plus 960 tile input | 0 | 15 | 3 | 3 | 3 |

### Do small person boxes survive the skeleton checks?

Run `python tests/pose/shop_exit_stages.py "$DATA" yolo11m-pose.pt` on the same
24 samples. Each detection cutoff uses a separate 1280 full-frame inference.
Match the centre of every returned person box, then repeat for boxes that
have four supported body joints and three links. Finally match retained
skeletons using their mean joint position. All three stages use the same
one-to-one matcher. Confidence values are model scores. The experimental
mirror check retains poses scoring at least 0.30 and requires agreement on
anatomically corresponding joints in a reflected pass for weaker poses.

| Cutoff | Stage | Matched under 32 px / 8 | Matched 32–63 px / 24 | Unmatched on occupied frames | Predictions on six empty frames |
| ---: | --- | ---: | ---: | ---: | ---: |
| 0.3 | boxes | 0 | 15 | 1 | 1 |
| 0.3 | supported_boxes | 0 | 15 | 1 | 1 |
| 0.3 | poses | 0 | 15 | 1 | 1 |
| 0.1 | boxes | 1 | 16 | 14 | 9 |
| 0.1 | supported_boxes | 1 | 16 | 13 | 8 |
| 0.1 | poses | 1 | 16 | 13 | 8 |
| 0.1 | weak_mirror_check | 0 | 16 | 4 | 4 |

At the original cutoff none of the eight small figures had a matching
person box. Relaxing the body-joint display check in isolation cannot recover
these misses. The results only establish localization on this recording;
the XML does not provide joint coordinates for anatomical verification.

### Separate full-frame person detector and crop pose estimator

Run `python tests/pose/shop_exit_stages.py "$DATA" yolo11s.pt --joint-archive "$DATA/rtm.zip"`.
The detector uses the person class only. The existing RTMPose crop transform
and joint decoder process every returned person box; reference locations are
used only in scoring. The optional `--partial` mode uses the existing 0.20
partial-joint cutoff and requires four in-frame body joints and three links.
The strict crop decoder uses 0.25, both shoulders and hips, six joints and five
links. The YOLO11s detector file SHA-256 is
`85a76fe86dd8afe384648546b56a7a78580c7cb7b404fc595f97969322d502d5`.
The RTMPose archive is verified at load. All rows use the same 24 shop exit
frames and 1280 detector input.

| Person box source | Cutoff | Small boxes matched / 8 | Small poses / 8 | Larger poses / 24 | Unmatched poses on occupied frames | Poses on empty frames |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| YOLO11n-seg | 0.3 | 0 | 0 | 10 | 2 | 0 |
| YOLO11n-seg | 0.1 | 0 | 0 | 13 | 3 | 0 |
| YOLO11s | 0.3 | 0 | 0 | 13 | 0 | 0 |
| YOLO11s | 0.1 | 2 | 0 | 16 | 1 | 0 |
| YOLO11m-pose boxes | 0.3 | 0 | 0 | 15 | 0 | 0 |
| YOLO11m-pose boxes | 0.1 | 1 | 0 | 15 | 1 | 0 |
| YOLO11s, partial joints | 0.3 | 0 | 0 | 14 | 3 | 0 |
| YOLO11s, partial joints | 0.1 | 2 | 0 | 19 | 11 | 2 |

Repeat the YOLO11s + strict RTMPose command with `--shop-entrance` for the
separate 66-frame entrance sample. This includes seven empty frames and up
to four annotated people per frame.

| Cutoff | Small boxes | Small poses | Larger poses | Unmatched poses on occupied frames | Poses on empty frames |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.3 | 1 / 45 | 0 / 45 | 26 / 83 | 1 | 0 |
| 0.1 | 5 / 45 | 0 / 45 | 43 / 83 | 5 | 0 |

These are centre-based localization results. They do not measure anatomical
joint accuracy or prove performance in a different building.

Use the same YOLO11s + strict RTMPose command with `--shop-wait` to score
anatomical shoulders on OneShopOneWait2front. The entrance sample has zero
scorable shoulders. The shop-wait sample has 58 frames, 120 person appearances
and 160 visible reference shoulders (92 left and 68 right). Missing poses and
missing joints count as misses at both coordinate tolerances.

| Detector cutoff | People matched | Unmatched poses | Shoulders returned | Within 5% of height | Within 10% of height (left, right) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.30 | 55/120 | 4 | 95/160 | 85/160 | 88/160 (47, 41) |
| 0.10 | 69/120 | 17 | 115/160 | 96/160 | 105/160 (57, 48) |
| 0.10 with weak-box mirror check | 64/120 | 13 | 108/160 | 93/160 | 99/160 (54, 45) |

All unmatched poses occurred on occupied frames. All three settings missed
all 14 person appearances under 32 pixels tall. The median error among returned
shoulders was 1.41 source pixels on either side at each setting.

### Visible shoulder when its counterpart is occluded

The default Studio review backend was rerun on OneShopOneWait2front with the
`caviar_shoulders.py --held-out` evaluation above. Each row scores only visible
shoulders. The opposite shoulder's XML visibility determines the group. A
missing person or missing visible joint counts as a miss.

| Opposite shoulder | Visible points | Returned | Within 5% of person height | Within 10% |
| --- | ---: | ---: | ---: | ---: |
| Visible | 128 | 100 | 74 | 88 |
| Occluded | 32 | 12 | 9 | 12 |

On these 58 frames the default matched 63 of 120 person appearances and had
zero unmatched poses. With one shoulder occluded, all 12 returned visible
shoulders fell within 10% of annotated height. The other 20 had no returned
coordinate. This comparison covers one camera and only the shoulder joints.

Add `--review-video shop-wait.mp4` to the held-out command to render all 58
scored frames with the default inferred skeletons on blurred footage. The
footer gives annotation count, inferred count and matched people for the
displayed frame. The 29-second review presents two samples per second,
each sampled one second apart in the source.

### Additional full-frame COCO pose pass

Run the same CAVIAR shoulder command with `--supplement /path/to/yolo11m-pose.pt` and
`--supplement-size 640` or `1280`. Keep default poses. Append a candidate only if the
existing tile-review duplicate check finds no nearby pose already present. Both passes
consume the same full frame before the matching step reads the annotations. Values below
count person appearances across sampled frames. Extra is the number of unmatched poses.

| Recording | Reference | Default matched / extra | 640 matched / extra | 1280 matched / extra |
| --- | ---: | ---: | ---: | ---: |
| ShopAssistant1cor | 75 | 66 / 32 | 66 / 32 | 68 / 45 |
| ThreePastShop2front | 46 | 11 / 0 | 11 / 0 | 25 / 0 |
| TwoEnterShop1front | 128 | 21 / 0 | 21 / 0 | 41 / 3 |
| OneShopOneWait2front | 120 | 63 / 0 | 64 / 0 | 76 / 0 |

On OneShopOneWait2front the default, 640 and 1280 modes respectively put
100, 100 and 110 of 160 visible shoulders within 10% of annotated person height.
For a visible shoulder with its counterpart marked occluded, the totals were
12, 12 and 18 out of 32. The 1280 mode still missed 44 of 120 person appearances.
These are offline runs in one building. The comparison does not measure throughput.

### Second-model crop confirmation at 1280

Add `--verify-supplement` to the 1280 command above. Each new nonduplicate pose
must pass the existing RTMPose crop check, which requires four joints to agree
within 10% of crop span and accepts either anatomical side for the same joint type.
The default skeletons are retained. The XML is read for evaluation only.

| Recording | Reference | Default matched / extra | With additional pass | With crop confirmation |
| --- | ---: | ---: | ---: | ---: |
| ShopAssistant1cor | 75 | 66 / 32 | 68 / 45 | 66 / 42 |
| ThreePastShop2front | 46 | 11 / 0 | 25 / 0 | 11 / 0 |
| TwoEnterShop1front | 128 | 21 / 0 | 41 / 3 | 21 / 0 |
| OneShopOneWait2front | 120 | 63 / 0 | 76 / 0 | 63 / 0 |

On OneShopOneWait2front the crop check rejected all 13 additional correct
person appearances. Visible shoulders within 10% of person height dropped
from 110/160 to the default 100/160.

For the baseline full-frame model, rerun group_sequence.py with --export-cadence
and without --mirror-agreement on each group clip. The report now distinguishes
frames with misses, extras or both. longest_miss_streak counts consecutive
output frames with at least one annotated person missing, independently in
each window. The missed person can differ between frames. Each of the six
windows contains 12 output frames at 12 fps.

| Clip | Matched appearances | Frames with misses | Frames with extras | Longest missed-group stretches in the three windows |
|---|---:|---:|---:|---|
| OneShopOneWait2front | 31/72 | 30/36 | 0/36 | 12, 4, 12 frames |
| ThreePastShop2front | 19/96 | 36/36 | 0/36 | 12, 12, 12 frames |

The older window totals reproduced exactly. The boundaries limit each
measured stretch to one second; continuation outside the window is unknown.

Repeat group_sequence.py with --export-cadence, --weights and --image-size
for a whole-frame CPU COCO pose comparison. The source frames, export
cadence, one-to-one matcher and three windows per clip are fixed. The
single-pass model uses the joint confidence and connectivity rules from
caviar_single_pass.py. The model file digest is included in each report.

| Model | Network size | Matched appearances | Complete frames | Frames with extras | Inference FPS per clip (OneShop, ThreePast) |
|---|---:|---:|---:|---:|---|
| YOLO11n-pose | 640 | 32/168 | 0/72 | 0/72 | 26.11, 25.02 |
| YOLO11m-pose | 640 | 3/168 | 0/72 | 0/72 | 10.64, 9.49 |
| YOLO11n-pose | 1280 | 56/168 | 9/72 | 16/72 | 10.05, 9.48 |
| YOLO11m-pose | 1280 | 83/168 | 14/72 | 0/72 | 3.45, 3.5 |

Rates exclude decoding, rendering and encoding. The 1280 runs shared CPU
time with a separate verification during part of the measurement. Extra
poses are unmatched to the frame's references. These samples cover two
recordings from one benchmark. No alternate checkpoint was promoted.

For the archive model on macOS, run group_sequence.py with --coreml and
--export-cadence on both group clips. Use --empty-control in place of
--export-cadence to score every 25th source frame starting at index 12
where the CAVIAR object list is empty. The mirror mode enables
--mirror-agreement; sides also enables --side-views.

| Mode | Matched appearances | Complete frames | Unpaired group poses | Extra poses / empty frames | Model FPS (OneShop, ThreePast) |
|---|---:|---:|---:|---:|---|
| base | 50/168 | 6/72 | 0 | 0/50 | 35.37, 35.81 |
| mirror | 74/168 | 10/72 | 0 | 0/50 | 35.41, 35.15 |
| sides | 89/168 | 13/72 | 1 | 6/50 | 12.99, 11.9 |

Both raw and reflected estimates already run in base mode. Agreement can
recover poses from those results. Two further overlapping crops in sides
mode cost additional inference. The FPS figures exclude decode, rendering,
packaging and model initialization. These are familiar benchmark clips.

With --coreml --mirror-agreement --side-views, compare --crop-check edge
and --crop-check joints. Edge rejects supplemental poses with a joint
within 2% of the crop width of an artificial vertical boundary. Joints
forces the existing joint verifier on the full frame for each distinct
supplemental pose. On the preceding two clips the edge check reproduced
89/168 appearances, 13/72 complete frames, one unpaired group pose and
six empty-frame detections. Forced joint verification gave 74/168, 10/72,
zero unpaired group poses and zero detections on the 50 empty frames.
The extra views with this verifier matched the aggregate scores of the
less expensive full-frame mirror mode on these two clips.

Running the same checks on TwoLeaveShop2front without changing the settings:

| Crop check | Matched appearances | Complete frames | Unpaired group poses | Extra poses / empty frames |
|---|---:|---:|---:|---:|
| original | 19/72 | 4/36 | 0 | 0/6 |
| edge | 19/72 | 4/36 | 0 | 0/6 |
| joints | 10/72 | 1/36 | 0 | 0/6 |

With --crop-check scale, each supplemental pose requires at least four
matching joints in an overlapping view spanning five sixths of the frame
width. This view is evaluated only if its two-thirds-width counterpart
produces a distinct candidate. Use the same Core ML, side-view, mirror and
sampling flags as above. Each wider-view candidate can confirm at most one
additional pose from its corresponding crop.

| Clip | Matched appearances | Complete frames | Unpaired group poses | Extra poses / empty frames | Inference FPS |
|---|---:|---:|---:|---:|---:|
| OneShopOneWait2front | 43/72 | 13/36 | 0 | 0/10 | 12.26 |
| ThreePastShop2front | 44/96 | 0/36 | 0 | 0/40 | 10.68 |
| TwoLeaveShop2front | 16/72 | 3/36 | 0 | 0/6 | 11.51 |

Run `python tests/pose/retail_scale_review.py DATA RUNTIME --coreml` to
compare these options on the ShopAssistant1cor corridor view, uniformly
sampling every 25th source frame starting at frame 12. Among 67 frames,
34 had no annotated person, nine had one and 24 had groups. This camera
was previously reviewed in the shoulder benchmark. Full uses mirror
agreement; sides and scale also process overlapping side views. Exact group
frames require every annotated person and zero extra skeletons.

| Mode | Single matches | Group matches | Exact group frames | Unpaired group poses | Poses on empty frames | Group shoulders within 10% of height |
|---|---:|---:|---:|---:|---:|---:|
| default | 8/9 | 58/66 | 6/24 | 16 | 10 | 114/120 |
| full | 8/9 | 58/66 | 5/24 | 18 | 11 | 114/120 |
| sides | 8/9 | 59/66 | 0/24 | 44 | 41 | 115/120 |
| scale | 8/9 | 58/66 | 4/24 | 28 | 16 | 114/120 |
