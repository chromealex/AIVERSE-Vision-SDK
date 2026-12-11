<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/wordmark-on-dark.svg">
  <img alt="AIVERSE / Vision SDK" src="docs/brand/wordmark-on-light.svg" width="600">
</picture>

[en](README.md) · [ru](README.ru.md) · [de](README.de.md) · [fr](README.fr.md) · [es](README.es.md) · [pt-BR](README.pt-BR.md) · [ja](README.ja.md) · [ko](README.ko.md) · [zh-CN](README.zh-CN.md)

# AIVERSE Vision SDK

**Included · parcel detection, instance masks and dense counts**

`cluster-weights.js` · `dense-parcel-weights.js` · `mask-weights.js` · `dense-count.js`

**External models** · YOLO11s · RTMO · DINOv2 Small

Vision SDK is a computer vision toolkit for video analysis, multi-camera matching and dataset annotation. Compare recordings, inspect frame rate and dropped frames, and match objects across two views.

Import timestamped detections for any category as JSON. Draw outlines on photos, create classes and export annotations. The built-in detector covers parcels. The traffic example uses an external model.

![Vehicle detections](docs/examples/vehicles.jpg)

![Parcel contours](docs/examples/parcels.jpg)

[Motorway A40](https://commons.wikimedia.org/wiki/File:Motorway_A40_-_on_bridge_above_the_traffic.webm) · Kathinka Engels, Sounds of Changes · [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) · resized frames with vehicle detections and English labels.

[SLAM machine](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm) · Marc Auledas Noguera (Auledas) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · resized frame with parcel annotations.

## Independent Studio panel · preview

[Download Vision SDK 0.7.38](https://github.com/chromealex/AIVERSE-Vision-SDK/releases/download/v0.7.38/Vision-SDK-0.7.38.zip). Extract the ZIP into the StudioPlugins user directory. Open Plugin Manager, click Reload installed, then Open Vision SDK. Requires the generic aiverse-panel-1 loader. Training is separate. The 3D demo is independent of the video. Older Studio builds without the panel loader cannot open this package. The UI is in Russian. WebGL and gzip support are required. The first 3D load can take more than 30 seconds.

- macOS and Linux · `~/.aiverse/StudioPlugins/vision-sdk/panel.json`
- Windows · `%LOCALAPPDATA%/AIVERSE/StudioPlugins/vision-sdk/panel.json`

Keep `panel.html` beside the manifest. Verify the SHA-256 from the release before extraction. To update, close the panel and replace its folder. To uninstall, move the folder out of StudioPlugins. Click **Reload installed** after either operation. The application ships independently of this archive.

| Task | Input and result |
| --- | --- |
| Video and metrics | Open two local videos, synchronize playback and inspect frame rate, drift, buffer and dropped frames. |
| Camera comparison | Align two synchronized recordings with four shared floor points. Review shared session numbers and uncertain matches. Other categories require JSON detections. |
| Example · Parcels | Inspect contours, temporary IDs and line crossings in a local video. Check counts manually or load a precomputed analysis. Occlusion and skipped frames can lose events. |
| Datasets | Outline objects in photos, create classes and export annotations as JSON. Model training runs separately. |
| Example · Aisle occupancy | Compare a two-minute forecast against recorded counts for four aisles from a CSV. |
| Example · Warehouse layout | Trace shelves and aisles on a paused overhead frame. Heights are illustrative. |
| Example · 3D warehouse | Inspect a sample warehouse with selectable cameras, lighting and roof. The 3D scene is independent of the video. |

Build from this checkout with `python3 -B scripts/studio_package.py`. The media desk, camera and example pages, and the logo are the inputs. No Studio checkout is required. Run `node tests/studio-package-browser.cjs packages/Vision-SDK-0.7.38.zip path/to/conveyor.mp4` with Playwright and Chrome for a smoke test.

### Offline review in 0.7.38

The parcel panel displays per-instance mask pixels from a local video analysis. Boxes, timestamps, and masks are checked when the file opens. The pose panel also opens locally generated skeleton reviews using the clip name and playback rate in the report. Training and inference for these offline reports run outside the plugin.

### Model output in 0.7.37

Pass a synchronous detector to `detectFrame(detector, pixels, width, height)` in `vision/object-frame.js`. It returns frame dimensions and the detected objects. Each detection supplies pixel coordinates `x, y, w, h`. The SDK preserves additional model outputs, including scores and masks. Labels are optional.

In the multi-size conveyor example, a stationary parcel can recover its number after a brief detection gap when its position and sampled appearance agree. Validate counts on the intended camera.

### Grouped printed cartons in 0.7.36

Multi-size parcel detection can now recover adjacent light cartons carrying blue print. It checks for a second distinct proposal with similar area, a mirrored detection, local patch evidence in four orientations and agreement at a finer scale. A finer view that splits a proposal vetoes it. The mask must also remain consistent across smaller and larger crops. Existing accepted boxes retain priority. Single-pass detection is unchanged.

At one-to-one mask IoU >= 0.50, matches increased from 26 to 35 of 70 and from 12 to 14 of 31 in two earlier sorting samples. All eleven gains were in close groups. On six disjoint frames traced after freezing the detector, matches rose from 9 to 12 of 22, including two new matches in close groups. No previously matched instance was lost or unmatched mask added in these three samples. They share cameras and recordings.

On the Package-Seg test split the multi-size mode still matched only 406 of 2,389 reference masks, with 78 unmatched predictions. All 292 frame results were identical. This specialist improves printed cartons in the sorting scene and does not establish general parcel readiness.

To reproduce the six-frame sample, use the commands in the 0.7.29 section with a fresh work directory, replacing --outlines and --sorting with --groups in both steps. Use the same new audit tool and choose the baseline and candidate model checkouts for the two runs. See the release report for per-frame gains, other datasets, timings and limitations.

### Repeated pose export checks in 0.7.35

The source checkout now compares repeated pairs of five-clip pose exports. The report separates wall time including startup from the combined clip rate, checks each camera against 12 FPS, and compares decoded pixels, label positions, per-frame matches and joint scores. Use fresh export folders for each run.

```sh
python3 tests/pose/paired_speed.py --pair base1 test1 --pair base2 test2 speed.json
```

The measured quality checks cover partial annotations and familiar clips. Pixel equality verifies reproducibility on those inputs only.

### Shop entrance pose review in 0.7.34

The source checkout adds an optional offline --detail-grid pass for anonymous pose evaluation and a synchronized before/after viewer. The default detector and Studio runtime are unchanged.

On two views of the same CAVIAR shop entrance event, the baseline matched 268 of 417 annotated person appearances. After inspecting this baseline, we tried overlapping crops. Matches rose to 278, with 20 unmatched predictions in both runs. All ten gains came from the corridor, where complete groups improved from 26 to 32 of 66 and visible shoulder hits from 372 to 384 of 470. The storefront remained at 48 of 128, with no visible shoulders annotated. The second pass added about 129 ms per sampled frame on this machine. Video playback speed does not measure inference throughput.

On three earlier clips, matches rose from 115 to 117 of 182 and unmatched predictions from 83 to 87. No previously matched reference was lost. Unmatched predictions can include people omitted from annotations. These are exploratory results on familiar camera views. A fresh independent evaluation is still required.

See tests/pose/README.txt for reproduction. Data from the [EC Funded CAVIAR project/IST 2001 37540](https://homepages.inf.ed.ac.uk/rbf/CAVIAR/) under CC BY-SA. No shop footage is bundled.

### Printed parcel verification in 0.7.33

Three-scale detection can recover additional small cartons with blue print. A local classifier checks the proposal and its surroundings in four orientations. A mirrored detector proposal and foreground evidence are also required. Previously accepted boxes retain priority. Single-pass detection is unchanged.

At mask IoU >= 0.50 the 16-frame sorting regression improved from 17 to 26 matches out of 70. Seven gains were in close groups. One newly accepted mask met the threshold even though its rectangle did not. Eight additional frames from the same recordings, annotated after freezing the model and before scoring, improved from 8 to 12 of 31. Neither sample gained an unmatched mask or lost a match. Counts were exact on only 1 of 24 frames. This does not establish accuracy on new cameras.

For the additional sample, use the commands in the 0.7.29 section with a fresh directory, replacing --outlines and --sorting with --replay for the decoder and browser mask audit respectively. To compare two versions, run the new audit with the old and new warehouse directories in separate checkouts. Pass the resulting JSON pair to mask-changes.cjs and mask_review.py with --multi-size on the latter. The 16-frame sorting-metrics.cjs report remains specific to the original sample.

For training, prepare the same work folder as in 0.7.30. The classifier uses 3,987 positive crops from file-001 pseudo-labels and 6,910 negative examples including shifted crops and proposals on Package-Seg training images. The negative label means the specialist should abstain. Other models still handle general packaging.

```sh
python3 tests/belts/train_printed_patch.py package-seg.zip work
python3 tests/belts/cluster-export.py work/verified-patch-24.pt work/verified.js --printed-patch
```

Replace printedPatchLayers in warehouse/dense-parcel-weights.js with the exported declaration and run python3 package.py.

### Rendered pose comparison in 0.7.32

Run `python3 tests/pose/compare_pose_runs.py BASELINE CANDIDATE comparison.json --verify-video` on two complete offline five-clip runs. The optional FFmpeg check compares decoded RGB pixels at all 157 frame positions, verifies geometry and 12 fps timestamps, and reports changed frames with unchanged counts. Badge record differences are listed separately. The JSON contains no video or joint coordinates. Without the flag, videoComparison is null.

Re-encoding can propagate visual changes across frames. Inspect the reported clips before diagnosing detection errors. Unchanged counts and a passing comparison against sparse labels cannot establish identical overlays or independent accuracy. This source tool leaves the Studio runtime and model weights unchanged.

### Faster parcel masks in 0.7.31

The browser panel embeds a 276-byte WebAssembly SIMD kernel for parcel convolutions. Each lane accumulates in double precision in the original order. If compilation is restricted, SIMD is unavailable or a layer exceeds the fixed workspace, the original JavaScript path handles it. No network request or Studio dependency is needed.

Run `node tests/belts/vector-benchmark.cjs path/to/test.rgb` on a decoded 304 x 304 RGB split. This checks exact boxes and masks, alternates backend order and reports throughput after warm-up. On this Mac the three-scale detector plus masks went from 17.1 to 33.2 frames/s on 51 Package-Seg development images and from 16.6 to 33.2 on 16 sorting frames. This excludes video decode, tracking, UI and drawing. Results depend on the host. A separate replay against 0.7.30 found identical outputs on 1,049 benchmark frames and 174 samples across seven clips. Detection limitations below still apply.

To rebuild the embedded code use WABT 1.0.37 with `wat2wasm warehouse/parcel-dot.wat -o parcel-dot.wasm`. Encode that binary in base64 without line breaks for parcelVectorKernel in warehouse/cluster-boxes.js, then run `python3 package.py`.

### Printed cartons in 0.7.30

The optional three-scale browser mode adds a small detector for light cartons with blue print. It checks mirrored proposals, the original detector and foreground support before appending boxes. The single-pass mode is unchanged. This is a narrow supplement. Dark, unprinted or very small parcels still rely on the original detector.

On the sorting regression below, one-to-one mask matches rose from 4 to 17 of 70 (11 gains in close groups). No previous matches were lost and no unmatched predictions were added. All 16 counts are still incomplete. The 174 parcel-negative controls remained clear. Package-Seg and Parcel2D predictions were unchanged. Thresholds were reviewed on these sets. Treat these numbers as regression results, not independent validation. On 51 local Package-Seg samples the detector plus masks went from 20.4 to 16.9 frames/s in Node, excluding decoding and rendering.

To repeat training, use an empty output directory, the pinned file-001 recording, the offline DINOv2 backbone and the original Package-Seg ZIP. Only load a checkpoint you produced locally. The offline detector generated 1,169 proposals on 405 frames. Every fifth sorted training image from Package-Seg serves as an abstention example for this supplement. Device and decoder differences can change the weights.

```sh
python3 tests/belts/prepare_printed_cartons.py file-001.mp4 backbone.safetensors work
python3 tests/belts/train_printed_cartons.py work package-seg.zip
python3 tests/belts/cluster-export.py work/sorting-60.pt work/printed.js --sorting
```

Replace the sortingLayers declaration in warehouse/dense-parcel-weights.js with the exported declaration and run python3 package.py to rebuild the panels.

### Sorting mask benchmark in 0.7.29

The [sorting manifest](tests/belts/sorting-polygons.json) pins two further overhead recordings from [puheliang](https://huggingface.co/datasets/puheliang/dual_arm_collaborative_express_parcel_sorting_20260525_all_merged) (Apache 2.0) by SHA-256. It contains approximate visible polygons drawn for this review before running inference. Each sample is the midpoint of one eighth of the clip. Partially visible parcels are included. The same setup appears in training. The 16 frames are now regression data and cannot validate performance on a new camera.

| Mode on identical 304 px frames | Mask matches at IoU >= 0.50 | Unmatched predictions | Exact counts |
| --- | ---: | ---: | ---: |
| Browser single pass | 4 / 70 | 0 | 0 / 16 |
| Browser three scales | 4 / 70 | 0 | 0 / 16 |
| Offline DINOv2 | 57 / 70 | 2 | 8 / 16 |
| Offline DINOv2 with zoom | 60 / 70 | 2 | 10 / 16 |

All three additional matches were in close groups. The zoom run retained all previous matches. Two predictions had no matching reference and ten labels were missed. These clips contain no empty controls. Model weights and defaults are unchanged.

Download both files from the manifest's source URLs into the same directory. Set `VIDEOS` to that directory, `DINO` to the verified DINOv2 Small checkpoint described below and `WORK` to an existing scratch directory. The decoder creates a fresh split. The browser checks run the same quantized code as the panel using Node.js. The offline checks require the Python parcel dependencies. FFmpeg is required.

```sh
B=tests/belts
S="$WORK/sorting"
python3 "$B/sorting-split.py" "$VIDEOS" "$S" --outlines
node "$B/mask-audit.cjs" "$S" - "$S/single-mask.json" --sorting --single
node "$B/mask-audit.cjs" "$S" - "$S/multi-mask.json" --sorting --multi-size
for mode in base zoom; do
  extra=""
  if [ "$mode" = zoom ]; then extra=--retry-zoom; fi
  python3 "$B/parcel_model/audit_dual.py" "$S" "$S/$mode.json" --backbone "$DINO" --retry-empty --retry-reduced --retry-gaps $extra
  node "$B/mask-audit.cjs" "$S" "$S/$mode.json" "$S/$mode-mask.json" --sorting --cached
done
node "$B/sorting-metrics.cjs" "$S" "$S/metrics.json"
python3 "$B/mask_review.py" "$S/test.rgb" "$S" "$S/base-mask.json" "$S/zoom-mask.json" "$S/review.html"
```

The report verifies one-to-one mask scores from pixel runs, lists missed label numbers per frame, and separates the two recordings. The local interactive HTML embeds the sampled frames. The release includes metrics and no footage.

### Enlarged neighbour checks in 0.7.28

Add `--retry-zoom` to the offline parcel commands below (video.py or audit_dual.py). It requires refinement. The primary detector still scans the entire frame. Selected 192-pixel crops are enlarged to 304 pixels for a closer check of small, uncertain neighbours. Both the original proposal and the enlarged detection must align with the same accepted parcel. A borderline overlap needs another agreeing crop. Added boxes cannot seed further checks.

This optional step consumes additional inference time. It cannot recover an object with no initial proposal, an isolated parcel, or a candidate too close to the image boundary. The Studio ZIP can review the exported sidecar. Its browser model and weights are unchanged. See parcel-checks.json in the release for results on familiar data.

### Secondary pose scan in 0.7.27

The offline five-clip benchmark accepts `--reuse-empty-tiles` together with `--retail-detector`. This optional optimization skips one secondary check on a nearly unchanged tile if the last scan found no person candidate at confidence 0.25 or higher. The primary full-frame and tiled passes still run on every frame. No skeleton carries over. Each clip starts with an empty cache.

A small or low-contrast entry can be missed by the secondary pass for one frame. Leave this option off for full comparisons on a new camera. See tests/pose/README.txt for the procedure and pose-benchmark.json in the release for paired measurements. The Studio ZIP can review the exported files. Inference runs separately from Studio.

### Offline parcel recovery in 0.7.26

With `--retry-gaps`, the offline detector keeps the original refined proposals until both transformed views have been checked. An initially rejected proposal can be restored if the three views agree. Previously accepted boxes keep priority. All views come from one frame and are correlated. No extra inference pass or new weights are required.

This change is in the source checkout. The Studio ZIP can load the exported sidecar. Its built-in browser detector is unchanged. See parcel-checks.json in the release for comparisons on familiar data and remaining errors.

### Reflected parcel masks in 0.7.25

In the optional three-scale mode, a rejected carton gets one more check when its location agrees with the 160-pixel pass and its patch passes the classifier in both orientations. After mapping pixels back to the original image, masks from mirrored crops at 90%, 100% and 110% must each overlap the original mask by at least 90% IoU. At least 55% of the original box must contain foreground. The middle half of the foreground brightness distribution must span at least 16 levels on a 0-255 scale. This can miss uniform or overexposed cartons. Existing boxes retain priority. The reflected image comes from the same frame and provides no additional camera information.

The training weights and single-pass mode are unchanged. See parcel-checks.json in the release for regression counts and limitations. These familiar images were used during development and cannot establish accuracy on new cameras.

### Comparing offline pose runs in 0.7.24

Run `python3 tests/pose/compare_pose_runs.py BASELINE CANDIDATE comparison.json` with two complete five-clip output directories and a new filename. The command exits with status 1 on measured quality regressions. Inspect the separate speed and sample checks even on exit 0. An overall rate can hide a slow camera. The folder audit now requires export timing and at least 12 FPS on every clip to pass. Initialization is included in the overall wall rate only.

The detector is unchanged. None of the five smaller input sizes tested preserved all previously matched annotations. See the [replay guide](tests/pose/README.txt) for limitations.

### Small standing figures in offline pose review in 0.7.23

Add `--retry-small` to the [five-clip review](tests/pose/README.txt) with `--retail-detector`. If the first skeleton is rejected and its source crop is at most 64 pixels tall, the tool checks for hip, knee and ankle evidence and tries 15% more context. Recovered poses need both legs and shoulders and have lower priority than first-pass poses. The default stays unchanged. Studio plays the exported files.

On the familiar compact-grid sample, matches rose from 34 to 35 of 45. Only one of the four additional badges was on an annotated frame. All 18 empty frames stayed clear. The benchmark has partial labels and cannot establish overall precision, performance on new cameras or real-time readiness.

### Parcel inference in 0.7.22

The local CPU implementation reuses up to 24 spatial lookup tables for convolution. It processes groups of eight output pixels across row boundaries, preserving per-pixel accumulation order and zero padding. The cache contains no video pixels, predictions or weights. Model weights and thresholds are unchanged. Run `node --test tests/parcel-kernels.test.js` to compare against scalar convolution.

### Patch verification for neighbouring parcels in 0.7.21

In **Три масштаба**, the bundled 32 × 32 classifier rechecks rejected proposals after the existing boxes have been selected. It compares the original and reflected crops. Borderline scores require additional reflections. Both a smaller and a larger crop must preserve at least 80% mask IoU with the original. The larger box must fit in the frame. Accepted boxes keep priority. This check can only restore proposals already found by the 224 detector.

The model was fitted to 52,202 proposals including 13,125 positives at box IoU ≥ 0.50. The 1,638 training images and 120 reserved dense images are the same Package-Seg training groups used by the bundled detector. Validation and replay images used for the reported comparisons were excluded from fitting. The decision thresholds were reviewed against familiar regression data. New cameras may behave differently.

Run from the repository root with PyTorch, NumPy and Pillow. Use a fresh output directory and export only your own trusted checkpoint. Hardware and library versions can affect training results.

```sh
python3 -B tests/belts/train_carton_patch.py "$ARCHIVE" "$OUT"
python3 -B tests/belts/cluster-export.py "$OUT/patch-24.pt" "$OUT/carton-patch-weights.js" --carton-patch
```

The packaged weights are in `warehouse/carton-patch-weights.js`. The Package-Seg replay commands below use the updated verifier. Only 401 of 2,389 reference masks matched on the familiar evaluation split. See parcel-checks.json for the paired counts, timings and failed readiness checks.

### Isolated cartons on a uniform surface in 0.7.20

In **Три масштаба**, an additional check looks for isolated cartons even when the frame filter rejects the primary view. It estimates the background colour on each image row, compares connected regions at three contrast thresholds and requires an overlapping detector proposal at 160 or 112 pixels. The same instance mask model processes the resulting boxes. This uses the entire frame without camera coordinates or a reference image. The original three-view check still runs as described below.

On the familiar Parcel2D Real test images, matches at mask IoU ≥ 0.50 rose from 28 to 272 of 408. All 28 previous matches remained and unmatched predictions stayed at 16. Validation rose from 1 to 26 of 124 with zero unmatched predictions. The new check depends on background contrast and can miss touching cartons, clipped edges, shadows and printed surfaces. These sets informed development. The improvement did not transfer to the dense Package-Seg split or seven sampled videos. The release report includes both datasets and the unmet quality criteria.

To reproduce the test comparison, prepare the Parcel2D Real test split with the decoder below and set SPLIT and OUT to the decoded and output directories. BEFORE points to the 0.7.19 three-scale mask audit on the same images.

```sh
node tests/belts/package-seg.cjs "$SPLIT" tests/belts/multi-size.cjs "$OUT/boxes.json" --details
node tests/belts/mask-audit.cjs "$SPLIT" "$OUT/boxes.json" "$OUT/masks.json" --multi-size --parcel2d-test
node tests/belts/mask-changes.cjs "$SPLIT" "$BEFORE" "$OUT/masks.json" "$OUT/changes.json"
python3 -B tests/belts/mask_review.py "$ARCHIVE" "$SPLIT" "$BEFORE" "$OUT/masks.json" "$OUT/review.html" --multi-size
```

### Three-scale parcel review in 0.7.19

Select **Три масштаба** in the parcel panel. The experimental mode starts with the existing 224 detector and checks additional cartons at 160 and 112 pixels. In the original check, a new box needs agreement across all three scales at IoU ≥ 0.70, local appearance and mask support. The extra checks can still miss long, clipped or stacked items. Manual counts are kept separately and exported as `multi224-160-112`. Switching modes resets the live numbers.

On the familiar Package-Seg evaluation split the mode recovered 13 masks with no new unmatched predictions. The seven sampled videos showed no difference. On 51 development frames detection and masks ran at 20.6 versus 29.1 FPS in Node, excluding decoding and display. This mode is optional and still misses most labelled parcels. See parcel-checks.json for the full comparison.

Run these commands from the repository root with the prepared Package-Seg test split and a writable output directory. The interactive report compares against the existing single-pass quality mask audit.

```sh
node tests/belts/package-seg.cjs "$SPLIT" tests/belts/multi-size.cjs "$OUT/boxes.json" --details
node tests/belts/mask-audit.cjs "$SPLIT" "$OUT/boxes.json" "$OUT/masks.json" --multi-size
python3 -B tests/belts/mask_review.py "$ARCHIVE" "$SPLIT" "$BEFORE" "$OUT/masks.json" "$OUT/review.html" --multi-size
node tests/belts/sorting-video.cjs "$CLIP" "$OUT/sorting.mp4" 30 --multi-size
```

### Faster offline pose review in 0.7.18

Add `--compact-grid` to the five-clip `tile_review.py` run with `--retail-detector` in [the replay guide](tests/pose/README.txt). Only the secondary scan changes. Overlapping squares cover all four edges, using eight crops instead of fifteen on the benchmark videos. Keep the primary fraction at 0.25.

The default keeps the finer scan. Wider crops can miss distant figures or produce extra badges. On dock-2 frame 6 the faster scan lost the only badge. The Studio panel plays the resulting local files. Pose inference runs in the separate offline tool.

### Small parcel checks in 0.7.17

With proposal checks enabled, the 224 mode rechecks ambiguous small boxes that have strong mask support. It samples up to eight 88 × 88 crops at four scales with and without reflection. At least four centre predictions must agree with the original box at IoU ≥ 0.75 and score ≥ 0.5. The check can restore a rejected box without changing its coordinates. It adds work on ambiguous frames and cannot recover parcels missing from the initial proposals.

The published mask comparisons reuse development and evaluation images for regression testing. They do not measure performance on new cameras. See parcel-checks.json in the release for counts and limitations.

### Proposal checks in 0.7.16

In **Один проход · 224**, the **Проверка рамок** checkbox enables the new classifier by default. Clear it to compare with the 0.7.15 rule. Changing the setting resets the live counter. Manual checks stay separate and CSV distinguishes single224-quality from single224. The other modes are unchanged.

The classifier uses 51 measurements of local colour, edge contrast, geometry and overlapping centre votes. It evaluates each candidate from the original full-frame detector without requiring a second frame or camera coordinates. The training data consists of 13,847 candidate boxes from the same training groups as 0.7.15, including translated observations from file-001. Of these, 7,565 overlapped a training box at IoU ≥ 0.50. Dataset attributions and the sorting preparation command appear below. Only use the training split for fitting.

| Instance masks at IoU ≥ 0.50 | Labels | 0.7.15 matches / unmatched | With checks |
| --- | ---: | ---: | ---: |
| Package-Seg development | 1,538 | 169 / 34 | 205 / 31 |
| Package-Seg familiar test | 2,389 | 339 / 84 | 372 / 78 |
| Parcel2D Real test | 408 | 21 / 17 | 24 / 16 |

Package-Seg test gained 53 matches and lost 20. Sixteen new unmatched masks appeared and 22 disappeared. Small parcels near other parcels fell from 36 to 31 matches out of 585. All 174 parcel-negative controls remained clear. In a paired Node benchmark of detector and masks only, mean throughput fell from 34.1 to 31.7 FPS. This is still experimental. Overall recall is low and manual verification remains necessary.

On the 12 familiar file-002 frames, visible box matches rose from 4 to 12 of 57. Unmatched predictions fell from 3 to 1. Six additional timestamps marked before running the new comparison gave 7 of 24 matches versus 6, with zero unmatched predictions versus one. These are approximate boxes, not polygon masks. The two samples share a recording and the same camera setup as training. Familiar benchmarks informed selection of the checks.

With the previous training prerequisites and decoded file-001 folder, rebuild the classifier and run the six additional checks as follows. The last command renders a silent 4:3 constant-rate MP4 directly from the browser detector. It requires Chrome, Playwright, FFmpeg and ffprobe. Use the actual integer FPS of the input.

```sh
python3 -B tests/belts/quality_data.py /path/to/package-seg.zip "$OUT/sorting" > "$OUT/train.jsonl"
python3 -B tests/belts/train_quality.py "$OUT/train.jsonl" warehouse/parcel-quality-weights.js
python3 -B tests/belts/sorting-split.py /path/to/file-002.mp4 "$OUT/extra" --extra
node tests/belts/package-seg.cjs "$OUT/extra" tests/belts/dense-model.cjs "$OUT/extra.json" --details
node tests/belts/sorting-video.cjs /path/to/clip.mp4 "$OUT/demo.mp4" 30 --single
```

### Experimental single-pass parcel detector in 0.7.15

In Examples → Parcels, load a local conveyor video and select **Один проход · 224**. The optional detector processes the entire frame on a 224 × 224 input and shares the instance mask model, callouts and crossing counter. It needs no separate weights or network connection. Saved manual counts are isolated from the earlier **Плотная укладка** mode. CSV rows use the mode name single224. Both detectors remain available.

| Dataset | Labels | Earlier matches / unmatched | Single-pass matches / unmatched |
| --- | ---: | ---: | ---: |
| Package-Seg development | 1,538 | 157 / 43 | 169 / 34 |
| Package-Seg familiar test | 2,389 | 231 / 102 | 339 / 84 |
| Parcel2D Real test | 408 | 3 / 11 | 21 / 17 |

One-to-one instance mask IoU ≥ 0.50. On Package-Seg test the new model recovered 203 labels and missed 95 previously matched labels. For small parcels with neighbours it matched 36 of 585, up from 8. Both detectors stayed clear on 174 parcel-negative controls. These are exploratory results. The new mode still misses most parcels and can confuse conveyor equipment with packages. Check counts manually.

Training uses the 1,638 Package-Seg training images plus the 120 count_wugu images previously reserved for training. The 147 wugu20230215 validation images are used for tuning. The new detector learns from both whole images and 2 × 2 mosaics drawn from the training split. No test images enter training. The score cutoff and mask-core rule were chosen on development images. On development images the single-pass masks matched 169 labels versus 168 for rectangles. At IoU 0.75 the comparison was 117 versus 34. The --single audit repeats detection and checks both thresholds.

The second training stage uses 12 annotated frames of [puheliang’s overhead sorting recording file-001](https://huggingface.co/datasets/puheliang/dual_arm_collaborative_express_parcel_sorting_20260525_all_merged/tree/f60bfb6f888988a319c54c65a9adf1b19ef2bfb1/videos/observation.images.top/chunk-000) ([Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0)). The 25 translated variants of each frame are training examples. Any earlier evaluation using file-001 or the mixed grasp set now overlaps training. On 12 separate file-002 frames from the same setup, only 4 of 57 boxes matched, with 3 false positives. These are box labels only. The video replay measures changes in predictions and cannot establish accuracy. Browser and FFmpeg resizing can give different detections on the same frame.

To retrain locally, use the parcel model Python dependencies and an existing output directory. Only export your own trusted checkpoint. For evaluation use the decoded split described below and add --development or --parcel2d-test when appropriate.

```sh
python3 tests/belts/train_dense_parcels.py /path/to/package-seg.zip "$OUT"
python3 tests/belts/sorting-split.py /path/to/file-001.mp4 "$OUT/sorting"
python3 tests/belts/train_dense_parcels.py /path/to/package-seg.zip "$OUT" "$OUT/sorting"
python3 tests/belts/cluster-export.py "$OUT/dense-30.pt" warehouse/dense-parcel-weights.js --dense
node tests/belts/package-seg.cjs "$P" tests/belts/dense-model.cjs "$OUT/boxes.json" --details
node tests/belts/mask-audit.cjs "$P" "$OUT/boxes.json" "$OUT/masks.json" --single
npm ci
npm run build
python3 -B scripts/studio_package.py
```

The embedded 3D viewer source is gzip-compressed to keep both standalone panels under 1 MiB. Its JavaScript is unpacked locally using DecompressionStream. The plugin and standalone examples require a browser with gzip support.

### Stable parcel masks in 0.7.14

For a weak direct-view detection, the compact model checks agreement with another view (box IoU ≥ 0.80). It rechecks the instance mask at 85% and 135% of the original box size. Both masks must agree with the original (IoU ≥ 0.85 and ≥ 0.80 respectively). The expanded crop including its padding must fit inside the frame. Previously accepted boxes take priority. Run node --test tests/parcel-stability.test.js for crop and suppression checks.

On the familiar Package-Seg test split, matches at mask IoU ≥ 0.50 increased from 228 to 231 of 2,389. One of the three recovered parcels had a nearby neighbour. There were still 102 unmatched predictions. Development gained one match, with 43 unmatched predictions. No previously matched label was lost. All 174 parcel-negative controls remained clear. Parcel2D Real remained at 3 of 408, with 11 unmatched predictions. Most dense scenes still need manual review.

### Studio pose review in 0.7.13

Run the offline grid export and tile_report.py described in tests/pose/README.txt. In Vision SDK choose Позы людей → Открыть записи and select one or more .pose.json files. Step through frames or select a reviewed frame to compare the visible skeleton count against manual labels. Amber marks indicate a missed figure or an unmatched prediction. Unlabelled frames have no accuracy score.

Each file embeds the rendered MP4. Treat it as video footage even though the report omits individual coordinates and persistent IDs. Playback accepts local pose reports with a clip name and a positive constant frame rate, up to 32 MiB and 10,000 frames per file. Existing benchmark reports use 12 FPS. The panel does not run inference. To check a built ZIP, run node tests/pose-review-browser.cjs packages/Vision-SDK-0.7.38.zip /path/to/grid-output with Playwright and Chrome installed.

### Distant poses in 0.7.12

The offline `--small-poses` evaluation now checks weak candidates from two overlapping crops for agreement on at least nine corresponding joints. Weak pairs require at least 20 pixels of vertical joint span in both crops to limit rounding artifacts. It retains a single observed pose. A left/right consistency check rejects conflicting shoulder and hip layouts. See the [replay guide](tests/pose/README.txt) for the five-clip evaluation.

The fixed review gained two labelled figures in dock-2, reaching 34/45 overall, with 8/15 complete groups and 54/57 sampled joints. The controls remained clear. Recall remains below target. This affects the offline source tools only.

### Offline pose export in 0.7.11

The optional Core ML `--prefetch-grid` flag overlaps one supplemental scan with the next frame's primary pass. The [replay guide](tests/pose/README.txt) describes paired checks with `compare_batches.py --prefetch`. On five fixed clips the full export took 35.73 seconds versus 44.01 seconds with the parallel grid alone. All 157 frame results, five videos and 29 review images were unchanged. This option is for the offline tools in the source checkout. It does not enable live pose estimation in Studio.

### Importing instance masks from a parcel model

The parcel panel can display the exact pixels supplied by an offline segmentation model. Open the source video, import its analysis JSON, and enable the mask overlay. Older box-only files continue to use local mask estimation. A video hash and presentation timestamps bind the analysis to its source. Each optional mask is stored as alternating pixel offsets and row lengths on the 304 × 304 analysis raster. Pixels can belong to only one instance in a frame.

To reproduce the offline experiment, extract the images/train, labels/train, images/val and labels/val directories from the Ultralytics Package-Seg archive. In package.yaml set path to the dataset root, train to images/train, val to images/val, and names to [parcel]. Use Python 3.11 with ultralytics 8.3.228, torch 2.7.1, and torchvision 0.22.1.

```sh
yolo segment train data=package.yaml model=yolo11n-seg.pt imgsz=320 batch=16 epochs=5 workers=0 device=mps plots=False seed=42 amp=False
python3 tests/belts/parcel_instance_masks.py best.pt "$P" masks.jsonl
node tests/belts/full-frame-mask-score.cjs "$P" masks.jsonl scores.json
python3 tests/belts/parcel_instance_video.py input.mp4 best.pt input.mp4.parcels.json
```

The Python exports run locally on CPU by default and accept --device for another supported device. Use the same decoded images and scoring command for the Studio comparison. The panel loads results from the file and does not install Python dependencies.

On the five-epoch pilot, with a confidence threshold of 0.25 and one-to-one mask IoU of at least 0.5, the offline weights produced the following results. The SDK comparison uses its three-scale detector on the same decoded inputs.

| Sample | Reference instances | Studio matches / unmatched predictions | Pilot matches / unmatched predictions |
| --- | ---: | ---: | ---: |
| Package-Seg test, 292 images | 2,389 | 406 / 78 | 960 / 1,653 |
| Parcel2D real test, 294 images | 408 | 272 / 16 | 251 / 98 |
| Two other sorting recordings, 6 frames | 22 | 12 / 0 | 10 / 51 |
| Four control recordings, 174 frames | 0 | 0 / 0 | 0 / 617 |

The pilot detected more test parcels on Package-Seg and produced spurious masks on 146 control frames. Its weights remain experimental. The training-time validator on MPS reported NMS timeouts. These comparison counts were recomputed separately on CPU with the saved checkpoint.

A second offline experiment used supplemental masks when the same model agreed on the original and horizontally reflected image (mask IoU ≥ 0.65). Existing Studio masks kept their pixels. On 147 validation frames a minimum confidence of 0.85 on both views recovered eight annotations from eight additions. With that threshold fixed, the experiment recovered 26 annotations from 27 additions on Package-Seg, one from one on Parcel2D, and zero on six sorting frames. No previously matched annotation was lost. On 174 negative control frames the additional pass introduced 25 false masks. The shipped detector stays unchanged.

Fine-tuning the same pilot on the 1,638 original training images and 30 manually reviewed empty training crops failed the release checks. The final third epoch at the fixed 0.85 cutoff matched 427/2,389 on Package-Seg versus 432 previously. It recovered 18 annotations but lost 23. On Parcel2D it recovered 18 without losing a match (291/408), while six sorting frames remained at 12/22. On 174 negative control frames unmatched masks increased from 25 to 33. Eight prior false masks disappeared and 16 new ones appeared. Keep these weights experimental.

Training with 169 extra dense mosaics raised Package-Seg matches from 432 to 457 of 2,389 at the same two-view cutoff. False masks on the 174 control frames rose from 25 to 39. The checkpoint remains an offline experiment.

These controls include conveyor footage with moving non-parcel objects. Of the 39 spurious masks, 36 occurred in 32 of 57 Heathrow baggage-carousel frames and three in 3 of 93 Krispy Kreme frames. The remaining two recordings had zero. At one sample per second, 25 of the Heathrow masks overlapped a mask in an adjacent sample at IoU ≥ 0.50. Examples include suitcases. Requiring persistence alone would still admit false parcel detections.

Requiring both the original and the dense-mosaic checkpoints to agree (each two-view score ≥ 0.85, cross-checkpoint mask IoU ≥ 0.65) reduced false supplemental masks from 39 to 19 across the 174 controls. On Package-Seg all 22 supplemental predictions matched labels, reaching 428/2,389 total. Validation gained three matches. Sorting and Parcel2D gained none. The zero-false-mask release criterion remains unmet.


An optional offline audit uses a second segmentation model to screen supplemental detections for visually similar objects. Class names come from that model. For the baggage experiment the following command used the stock YOLO11n segmentation weights (SHA-256 `55ed65c56c91713d23e8402371c6c49a6fd84f257f7dce452e8d70e41dcbe152`). It discards supplemental proposals below 0.85 and those with mask IoU ≥ 0.50 against a suitcase prediction at confidence ≥ 0.25.

```sh
python3 tests/belts/filter_confounders.py yolo11n-seg.pt "$P" dense-mirror-proposals.jsonl filtered.jsonl --labels suitcase --min-proposal-score .85
node tests/belts/mirror-score.cjs "$P" studio-baseline.json filtered.jsonl .85
```

On the dense-mosaic checkpoint the audit reduced false masks from 39 to eight across 174 parcel-negative samples. Five remained at Heathrow and three at Krispy Kreme. Every final mask was pixel-identical before and after the filter on 147 Package-Seg validation, 292 Package-Seg test, 294 Parcel2D test and six sorting images. Package-Seg test recall remained 457/2,389. Heathrow informed the choice of the suitcase label. Specificity on unfamiliar baggage footage and end-to-end video throughput require separate checks.

On a separate 22-second recording of baggage handling equipment by Z22 (see tests/belts/SOURCES.txt), we reviewed 22 one-second samples. The supplemental model produced zero proposals above 0.85, so the suitcase filter never ran. The Studio multi-size detector independently outlined a stationary component on 18 samples. Reproduce this control with `node tests/belts/baggage-control.cjs Baggage_handling_system_in_operation.webm`. Across three warm CPU runs on the original 174 controls, processing the cached proposals through the filter took 1.90–2.01 seconds. The second model ran on 35 frames with median inference time of 53–56 ms. These timings exclude video decoding, primary detection and display.

The stationary equipment box already appears in the primary 224-pixel detector. A tested filter screened boxes with a long-to-short side ratio above two when both the original and reflected carton-patch score fell below two. This removed 17/18 equipment boxes but also removed 23 correctly matched Package-Seg test masks and five validation matches. Requiring absence of a FastSAM-s contour with mask-to-box IoU ≥ 0.25 still removed five test matches and one validation match. The detector keeps its prior behavior. The 23 test examples in `tests/belts/elongated-carton-regression.json` identify narrow cartons for regression review. Coordinates are on the 304 × 304 analysis raster. Mask IoU is the original one-to-one score.

To reproduce the 640-pixel fine-tuning sample, start with the original 1,638 Package-Seg training images. The helper selects 128 training scenes with the most small parcels and 128 from the remaining training scenes with a fixed seed. The 256 scenes contain 1,332 polygons, including 510 with a bounding-box area below 900 pixels on the 304-pixel evaluation raster. The selected filenames before the Roboflow augmentation suffix and original JPEG digests were disjoint from the 147 validation and 292 test images used in scoring.

```sh
python3 tests/belts/detail_training_sample.py "$DATASET" "$RUN"
yolo segment train model="$DENSE169_FINAL" data="$RUN/data.yaml" imgsz=640 epochs=2 batch=8 workers=0 device=mps amp=False seed=42 plots=False save_period=1 mosaic=0 project="$RUN" name=training
python3 tests/belts/parcel_resolution_audit.py "$RUN/training/weights/epoch1.pt" "$P" package-seg.zip "$EVAL" --source-size 640 --model-size 640
node tests/belts/full-frame-mask-score.cjs "$P" "$EVAL/source-640-model-640.jsonl" scores.json
```

With confidence fixed at 0.25, the second epoch reduced unmatched Package-Seg test masks from 960 to 437 while reducing matches from 1,092 to 769 of 2,389. Among 585 small parcels with neighbours it gained eight matches and lost 86. Parcel2D Real matches dropped from 337 to 246 of 408. False masks fell from 864 to 508 across 174 parcel-negative samples and from 210 to 42 across 22 samples of conveyor equipment. These figures were rescored on CPU from the final epoch after the training-time Metal validator reported NMS timeouts. The candidate fails the recall and negative-control gates.

For a separate contour experiment, export raw masks at 0.25 as above, then run the following commands with the official [FastSAM-s checkpoint](https://github.com/ultralytics/assets/releases/download/v8.3.0/FastSAM-s.pt). The script checks the checkpoint digest. It uses only image pixels and model predictions. Use the same input directory and scorer before and after refinement.

```sh
python3 tests/belts/parcel_contour_refinement.py FastSAM-s.pt "$P" masks.jsonl refined.jsonl
node tests/belts/full-frame-mask-score.cjs "$P" refined.jsonl refined-score.json
```

On four wrist-camera frames with five annotated parcels, refinement increased final-epoch matches from one to three. Both variants produced six predictions and reported the correct count in three frames. On the first-epoch checkpoint the same procedure reduced validation matches from 487 to 473 of 1,538. A separate grayscale input experiment is available with `parcel_instance_masks.py --grayscale`.


Run `python3 tests/belts/background-training.py DATASET PILOT_WEIGHTS EMPTY_OUTPUT_DIR` with the original YOLO-format training and validation directories. The command reconstructs the reviewed background crops and writes the training configuration. Use the final epoch for the comparison above.

Reproduce the supplemental check with the same decoded inputs, five-epoch weights and baseline frames from the mask audit.

```sh
python3 tests/belts/mirror-proposals.py weights.pt "$D" proposals.jsonl
node tests/belts/mirror-score.cjs "$D" baseline.json proposals.jsonl .85
```

### Offline full-frame parcel mask experiment

The experiment learns parcel interiors from polygons in the Package-Seg training split. It predicts one mask for each connected foreground region. Run it on the decoded 304 px test images prepared by `package-seg.py` and `mask-data.py`. The output stays separate from Studio's models. The audit uses the same rasterization, one-to-one assignment, and mask IoU threshold as the SDK benchmark.

```sh
python3 tests/belts/full_frame_masks.py package-seg.zip "$P" "$OUT" --extra "$SORTING"
node tests/belts/full-frame-mask-score.cjs "$P" "$OUT/masks.jsonl" "$OUT/package-score.json"
node tests/belts/full-frame-mask-score.cjs "$SORTING" "$OUT/extra-masks.jsonl" "$OUT/sorting-score.json"
```

The optional extra dataset uses names.json, polygons.json, and test.rgb in the same format. For a comparison using the original pixel frequencies, run again with --unweighted and a separate output directory. Tested with OpenCV 4.13, NumPy 2.4.6, scikit-learn 1.9.1, and joblib 1.6.0.

### Compact segmentation performance in 0.7.10

The cluster detector and mask model process eight adjacent output positions per kernel. The texture extractor reuses exact 4 × 4 pixel sums for overlapping histogram windows. No model weights, cutoffs or camera settings changed. Run `node --test tests/parcel-kernels.test.js` for direct comparisons with scalar convolution and pixel-by-pixel pooling, including partial rows and dilated filters.

Run `node tests/belts/cluster-speed.cjs "$D" /path/to/previous-sdk` with the decoded Package-Seg development directory and a local checkout of v0.7.9. The 51 timed RGBA samples include three edge checks. The benchmark compares boxes and mask pixels, excludes decoding and display, and alternates the order of the two models.

### Clipped packages in 0.7.9

In the compact 304 × 304 cluster detector, a box within two pixels of an edge can now survive a low score if two or more views agree and the instance mask has a confident core. The additional proposals are ranked behind existing detections. No new model pass is required. Run `node --test tests/parcel-edge.test.js` to check the four edges, weak evidence and duplicate suppression.

The paired Package-Seg mask audit at IoU ≥ 0.50 gained two matches on 147 development images and one on 292 familiar test images, with no lost labels or new unmatched masks. The resulting 228 matches out of 2,389 test parcels still leave most dense parcels undetected. The proposal audit below reports the 0.7.8 baseline.

### Conveyor overlap handling in 0.7.8

The local counter keeps two broad carton labels through a short shared silhouette even if their last separate observations differ by up to 60 ms. A joined outline cannot trigger a crossing. Labels expire 450 ms after the last joined observation or 900 ms after the older separate observation, whichever comes first. Ordinary gaps still expire after 450 ms. Blank frames without a shared outline can still lead to missed passes.

Run `node --test tests/parcel-overlap.test.js` for intermittent visibility, expiry and replay. Use `node tests/parcel-passes-browser.cjs /path/to/cartons.mp4 1` for live playback. Results depend on the frames the browser delivers.

### Touching printed packages in 0.7.7

The local conveyor detector checks both axes of a connected pale blue print region for a narrow bridge between two substantial sections. It retains the existing padding for unsplit packages. This targets a specific packaging appearance. A single print with a narrow waist can still look like two packages.

Run `node --test tests/parcel-sleeves.test.js` for horizontal and vertical pairs, mask ownership, and uniform prints. Run `node tests/belts/external.cjs VIDEO_ROOT/Independent` with FFmpeg for the 32-frame foreground review. To compare both versions, save `git show v0.7.6:warehouse/parcels.js > previous.cjs` and append `previous.cjs warehouse/parcels.js` to the external command. On these familiar frames the detector matched 66/101 boxes at IoU 0.5 versus 52/101 previously. The review uses partial box annotations and does not measure pixel-level mask accuracy or generalization. The separate cluster model has not changed.

### Conveyor shadow filtering in 0.7.6

On the local conveyor path, a dark low-texture patch with a strongly negative material score now needs contrast across opposite sides when the global material check is uncertain. Clipped candidates bypass this extra check. Dark parcels with very little contrast against the belt can still be missed or split.

Run `node tests/belts/shadow-control.cjs VIDEO_ROOT` with FFmpeg and the original `Extra/Krispy_Kreme.ogv` from the [belt sources](tests/belts/SOURCES.txt). The check covers every one-second sample plus six synthetic dark rectangles on gray backgrounds. Run `node --test tests/parcel-shadows.test.js` for two adjacent rectangles in RGB and RGBA. Synthetic controls do not establish performance on real black packages.

### Offline pose diagnostics in 0.7.5

The five-clip report now separates the cost of the supplemental pass and lists missed, recovered and lost annotation boxes per frame. A lost match fails the preservation check even if the total stays unchanged. These indices refer only to the annotation file for the selected frame. Model weights and Studio recognition behavior are unchanged.

### Offline pose tools in 0.7.4

The optional Core ML grid pass can now evaluate overlapping tiles concurrently. See [the reproduction steps](tests/pose/README.txt) for the five-clip comparison and [the benchmark dependencies](tests/pose/requirements-fast.txt). The Studio panel still uses external models for pose examples. The new speed measurements apply only to the separate offline tools. The five-clip sample still falls short of 12 FPS and has partial figure annotations.

### Parcel detector performance in 0.7.2

The detector now evaluates four trees together. On predecoded RGB frames at 360 × 202, the SLAM clip went from 22.5 to 44.3 FPS and Cartons from 22.2 to 35.1 FPS in one local run. These figures exclude video decoding, drawing and the Studio UI. The ordered boxes matched the previous implementation on all 884 frames. The original SLAM annotation missed one envelope. With the corrected reference, 0.7.2 matched 10 of 13 crossings on SLAM and 3 of 3 on Cartons.

To reproduce this historical timing comparison, check out tag `v0.7.2` and save the previous detector with `git show 0e78724:warehouse/parcels.js > /tmp/previous-parcels.cjs`. Run `node tests/belts/parcel-speed.cjs CLIP_DIRECTORY /tmp/previous-parcels.cjs` with FFmpeg and both original files listed in `tests/belts/parcel-passes.json`. The test checks input hashes, alternates evaluation order and compares every box.

## Multi-camera observations

Open **Multi-Camera-Desk.html** directly in Chrome, or choose **Совмещение камер** in the standalone Media Desk. The offline panel is generated by package.py and has no network dependencies. The editable source is multi-camera.html. The initial scene is synthetic. Its two projections start with unrelated local IDs. The second view loses the employee for 1.1 seconds while the first view remains visible.

For local footage choose two synchronized recordings with a common floor or conveyor surface. Set B's offset in milliseconds (time in B minus time in A for the same event). Click four convex perimeter corners in A, then the same physical corners in B in the same order. No image is uploaded. The built-in browser detector handles parcels. For other categories, load two sets of timestamped observations as documented in the panel. Local IDs must persist within each view. Imported class names are case-sensitive. Coordinates are normalized to each video's image. Supply foot for the floor contact point or the bottom centre of the box is used. Detections outside the common plane cannot receive a shared number.

The JavaScript API in warehouse/multi-camera.js accepts two or more views. Map support points using floorMap(corners).project([x,y]) before calling multiCamera().frame(views). Each view has camera, ms (already corrected for clock offset), and objects with localId, category and point. Each output preserves the input ordering with globalId and state. No appearance embedding or persistent identity is stored. Call reset() after seeking or changing calibration. Keep one tracker per session. The default 0.06 matching radius is a fraction of the unit square. Supply radius, maxSkewMs and holdMs as options when appropriate. Batches beyond 80 ms skew are rejected. A short gap up to 800 ms can bridge different views on the same plane. In crowded scenes conflicting associations remain pending. A prolonged absence, incorrect calibration, a changed local ID or an unobserved crossing can split or misassign a number. The session total counts assigned IDs, not verified unique people.

Run node --test tests/multi-camera.test.js. With Playwright and Chrome installed, run PANEL=Multi-Camera-Desk.html node tests/multi-camera-browser.cjs first.webm mirrored.mp4 using a clip and horizontally mirrored copy lasting at least four seconds. The browser test checks playback, calibration and sample JSON observations. It does not measure detection accuracy on a physical camera pair.

## Dataset Manager (0.6.0)

Open **Dataset Manager · Датасеты** inside the Vision SDK warehouse panel. Add local JPEG, PNG or WebP files or a folder. The panel works in the Studio sandbox without a network connection. Use anonymized input. The saved JSON includes original image bytes with any metadata they contain. Save before closing the panel. There is no background upload or automatic save.

Select a built-in class or enter your own name and click **+ Категория**. Trace one outline per object, finish it and repeat. Undo reopens the most recent outline. Confirm the frame only when all objects of interest have been marked. A confirmed empty conveyor frame is a negative example. Select **К неразмеченному** to find the next unconfirmed frame. The split applies to the whole source series. A folder uses its top-level name as the source, and each loose-file selection is a separate series. Keep frames from the same recording together. The manager cannot identify related recordings or re-encoded copies.

**Сохранить набор** downloads a portable JSON file. **Открыть набор** appends to the current session, skipping duplicate image data URLs. Open in a fresh panel to restore a snapshot instead of merging. The limits are 500 images, approximately 32 MiB of image data, 16 MP per image, 48 MiB per JSON file and 100 additional categories. The schema name is `aiverse.review.1`. Each object has a class key and an array of normalized [x,y] polygon vertices. User labels use the `user/` prefix. Marking a person outlines the figure without assigning identity or producing joint labels.

### Optional offline parcel adaptation

Use Node.js 22, the parcel model dependencies and the documented DINOv2 Small file below. This workflow adapts only the last layer of the coarse parcel box model. It skips unconfirmed, mixed-class and test images. Use confirmed parcel-only conveyor frames and empty conveyor negatives. Include separate train and validation series with parcels. Keep an independent test set for subsequent evaluation.

```sh
python3 -m pip install -r tests/belts/parcel_model/requirements.txt
python3 tests/belts/parcel_model/review_parcels.py vision-review.json candidate.pt --backbone dino.safetensors
# Only if the report says saved=true
python3 tests/belts/parcel_model/video.py sample.mp4 --parcel-weights candidate.pt --backbone dino.safetensors
```

The trainer refuses to overwrite a checkpoint. Saving requires lower validation loss and improvements for both boxes and masks. Each must gain at least one match or remove a false positive, retain every previous match and add no false positives by count on any photo. Matches are one-to-one at IoU ≥ 0.50. Masks are computed by the Studio implementation at 304 × 304. A polygon with no pixels at this resolution stops validation. The report lists zero-based validation photo indices in `lostFrames` and `extraFalseFrames`. Top-level counts describe boxes and `masks` describes contours.

In a trial using 24 Package-Seg training photos and 24 separate validation photos (253 parcels), box matches fell from 87 to 86 and mask matches from 86 to 85. False masks rose from 9 to 10. The trainer rejected the candidate. Keep demo videos separate from training. Any saved candidate still requires independent checks and is never activated automatically. Custom categories remain available for manual review only.

For small-parcel experiments, append `--mosaic --epochs 10` to the training command using the original review file. This optional mode needs at least four eligible training photos and at least one small validation parcel. Only confirmed training images are combined. Each of four seeded shuffles partitions the images into groups of four, dropping any incomplete final group for that shuffle. The four images fill a 304 × 304 canvas with the split at 152, 112, 192 or 132 pixels on both axes. Outlines are rescaled and translated with their images. Original training photos are retained. The generated examples reuse the same objects and must never be treated as independent evaluation images. Do not augment an already mosaicked export again.

The report separates `trainLabels`, `trainSmall` and generated `mosaics` counts. A small parcel has bounding-box area below 900 pixels at 304 × 304. The top-level `small` and `masks.small` fields measure validation box and mask matches on this subset. Mosaic mode also requires a strict increase in small mask matches to save weights.

Using 24 training photos with 165 labels (18 small) produced 24 extra mosaics with 660 label placements (508 small). On 24 unchanged validation photos, 5 of 153 small masks matched both before and after the ten-epoch trial. Overall mask matches fell from 86 to 84 and false masks rose from 9 to 10 despite lower validation loss. The candidate was rejected.

Run `node tests/datasets-browser.cjs` after building the panel. Pass an optional reviewed JSON path to check the full import and export cycle in an isolated frame.

## Warehouse demo

**Simulation SDK sample** loads the bundled synthetic series from `warehouse/aisle_load.csv`. **Import CSV** accepts up to 32 KiB of plain CSV with header `minute,A,B,C,D` and 8–60 data rows. Minutes start at zero and increase by one. Each aisle holds 0–10 occupied robot spaces. **Default series** restores the original example.

The dashboard extrapolates the last three minutes of change two minutes forward. Amber indicates projected occupancy of 80% or higher. Compare the earlier forecast with the current count to see where this simple estimate misses.

In **3D layout**, select a local overhead video, pause and choose **Use paused frame**. Click opposite corners to mark each rack or aisle. Draw aisles in A–D order. The schematic uses illustrative heights and has no perspective correction or metric scale. The video is only a tracing reference. Occupancy comes from the selected series. The page does not infer positions or counts from video. Reloading discards edits.

Run `python3 package.py` after changing the source files to rebuild the self-contained warehouse page. Open **Media desk** there to use its embedded player, or open **index.html** for webcam support.

## Work with video

1. Open a local video in each pane. Native controls work independently. **Play both** aligns the second file to the first file's position and playback rate. **Pause both** and **Rewind both** affect both local files.
2. With sync enabled, the desk checks the playback clocks every 250 ms and seeks B when drift exceeds 150 ms. This is approximate playback alignment, not frame-accurate synchronization. Live inputs and network URLs do not support shared controls.
3. **Webcam** requests video only. Use **Clear** to release the device. If a browser disallows camera access from a file, serve the repository on localhost using the command below.
4. **Open URL** accepts a direct browser-playable HTTPS media resource or a localhost HTTP resource. A request goes to the supplied host. No proxy, RTSP conversion or separate adaptive streaming client is included. Only open trusted URLs. Browser codec support and operating system settings determine hardware acceleration.
5. While a local video or webcam is playing, press **Record**, then **Stop recording** and **Save clip**. Save before closing the page. Video-only clips are kept in memory, with automatic stop at 60 seconds or approximately 100 MiB per clip. Browsers must support MediaRecorder and, for files, captureStream. Remote URL recording is disabled.

## Diagnostics

**Save diagnostics** downloads the latest snapshot as JSON without filenames or URLs. Resolution is the native video size. FPS is the change in total minus dropped frames per second over the last sampling interval. Dropped frames are cumulative browser counters. Buffer measures remaining playable seconds within the current buffered range. It does not measure transport latency. Missing metrics show a dash. Background tabs can throttle sampling.

This preview concerns playback and media quality only. It does not analyze image content or predict motion.

## Local server and checks

Run these commands from the repository root. The optional server binds to loopback only.

```sh
python3 -m http.server 8090 --bind 127.0.0.1
```

Open http://127.0.0.1:8090/ in Chrome. To test, use Node.js 22, Chrome, Playwright and FFmpeg. The browser test uses a fake camera, synthetic color bars and an intercepted media URL. No real device or third-party media server is required.

```sh
node --test tests/*.test.js
npm install --no-save --package-lock=false playwright
ffmpeg -f lavfi -i testsrc2=size=480x270:rate=25 -t 9 -c:v libx264 -pix_fmt yuv420p demo.mp4
node tests/browser.cjs demo.mp4
node tests/warehouse-browser.cjs demo.mp4
```

## Warehouse 3D (0.4)

Open Warehouse-3D.html directly in a WebGL 2 browser. In the Plugin Manager panel use Warehouse 3D. Orbit, zoom, pan or switch between the reference, overhead, aisle, interior, pallet and floor cameras. Back to data returns to the occupancy dashboard. The four rack rows and seven robots are a hand-authored interpretation of the warehouse concept, not a reconstruction or a live feed. Robot placement is illustrative. The manual floor tracing tool and synthetic occupancy counts stay independent.

Run npm ci, npm run build and npm run model to regenerate the offline HTML and the GLB with baked geometry and vertex colors. Run node tests/warehouse-model.mjs to reload the exported mesh. With Playwright and Chrome installed, node tests/model-browser.cjs checks the standalone viewer and the sandboxed panel.

### Lighting

The WebGL viewer uses a directional shadow map, environment lighting, Three.js SAOPass with bilateral blur, and a separate mirrored camera with roughness-dependent mip filtering for matte concrete. Both SAO and Floor reflections default to on. The viewer redraws on demand. These renderer effects are not baked into the portable GLB. The native AIVERSE renderer is unchanged.

### Warehouse materials and daylight

Floor detail brings the camera down to the concrete surface. World-space abrasion, fine cuts, wheel wear and aggregate vary the color, roughness and normal of the floor. The light source and the actual openings in the wall and door geometry determine daylight. Sun angle rotates the light and Close shutters turns the glazed openings opaque for comparison. No window pattern or fixed contact shadows are painted onto the floor. The GLB contains the detailed geometry and base materials. The procedural finishes, SAO, shadows and reflected camera run in the interactive viewer.


The closed roof and twelve ceiling lights remain in the shadow, reflection and room illumination captures even when Show roof is off. Ceiling lights switches the fixtures independently. Indirect light controls the prefiltered room probe. Floor stripes are baked into a 4096 × 3072 texture shared with the GLB.

The interactive concrete finish uses [Smooth Concrete Floor](https://polyhaven.com/a/smooth_concrete_floor) by Dimitrios Savva, Poly Haven (CC0). The 1K diffuse, OpenGL normal and roughness maps are stored as WebP in warehouse/textures and embedded in each offline HTML file. The shader blends two orientations and uses neutral gray tones. The GLB uses a simpler matte material with the same markings.

### Media checks

For local playback, pausing and tracing tests, download a clip from Wikimedia Commons and pass its path to `node tests/warehouse-browser.cjs`. These recordings by Marc Auledas Noguera (Auledas) are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

- [Fanuc sorting robot, original 1080p](https://commons.wikimedia.org/wiki/File:Fanuc_robot_sorting_in_BRS2_Amazon_fulfilment_centre_in_Swindon.webm)
- [SICK measuring gate, 480p](https://commons.wikimedia.org/wiki/File:SICK_measuring_gate_at_BRS2_Amazon_fulfilment_centre_in_Swindon.webm)
- [SLAM labeling machine, 480p](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_01.webm)

For forecast evaluation, import either `warehouse.csv` or `warehouse_staffed.csv` from the Simulation SDK examples. The history table compares the mean absolute error of completed two-minute forecasts against using the latest available count. Video playback and forecast evaluation use independent inputs.

## Stable parcel callouts during playback

The Studio panel and the sorting-video exporter place each label close to its parcel and follow its movement. Adjacent labels can switch sides to avoid collisions. A short dead band reduces flicker in stationary bounds, side labels and projected lids. Large movements update immediately. Rendering does not change the detector output, masks used for scoring or line-crossing counts. A missing detection is never drawn from history. After a gap of more than 450 ms or a seek, the same parcel may receive a new number. Two lines can cross, and frame-local recognition errors remain visible.

The ten-second exports used file-001.mp4 from 35 s, top.mp4 from 35 s and held.mp4 from 109 s at 30 fps. The last two inputs were converted with FFmpeg using the same ten-second recipe below, adding `-vf fps=30`. These are three recordings from the same sorting setup. Across 686, 1,030 and 914 successive comparisons sharing a number, the label offset relative to its parcel changed by more than 16 pixels in 5, 1 and 5 cases respectively. The median distance from box center to label edge was 73, 81 and 97 pixels. Run `node tests/belts/sorting-video.cjs input.mp4 output.mp4` after generating the sidecar. New, missing and renumbered detections are excluded from displacement counts.

## Checking for large parcels at reduced scales

Add `--retry-reduced` to the offline parcel video or audit command to check frames with no detections after any requested orientation retry. The option defaults to off. It uses centered 152 and 190 pixel views on a neutral 304 pixel canvas. Each box requires one-to-one confirmation at box IoU ≥ 0.65 and room for the 20% mask context inside real image pixels. Masks are computed on the original input. Weights and previously populated frames stay unchanged.

With `--retry-empty` as baseline, matched masks at IoU ≥ 0.50 rose from 85 to 113 of 124 on Parcel2D Real validation and 355 to 388 of 408 on its test split. Unmatched predictions stayed at zero and three respectively. These are regression sets. Package-Seg gained only one match (917/2389, 181 unmatched). All 174 parcel-negative controls remained clear. On one 72-frame sorting clip two previously empty frames changed. Processing took 7.58 vs 8.07 seconds on Metal, excluding playback. This does not establish real-time performance or stable video counts.

For an external diagnostic use the 14 selected [Open Images](https://storage.googleapis.com/openimages/web/download_v7.html) photos with 50 Box masks. The manifest preserves credits, source URLs and hashes. The optional download fetches whole annotation shards. The selection includes household and moving boxes with partial labels. It informed scale experiments and is unsuitable for independent certification. With reduced retries only 1/50 masks matched, with five unmatched predictions. Keep these photos out of adaptation.

```sh
python3 -B tests/belts/open_boxes.py "$WORK/cache" "$WORK/open-304" --side 304 --download
python3 -B tests/belts/parcel_model/audit_dual.py "$WORK/open-304" "$WORK/open-boxes.json" --backbone "$WORK/dino.safetensors" --retry-empty --retry-reduced
node tests/belts/open-boxes.cjs "$WORK/open-304" "$WORK/open-masks.json" "$WORK/open-boxes.json"
```

Omit the final predictions file to evaluate the built-in panel detector. Use separate output folders for artificial scale probes with `--side 152` or `--side 76`.

## Empty-frame recovery and independent parcel masks

For offline processing add `--retry-empty` to `tests/belts/parcel_model/video.py` or `audit_dual.py`. The usual result has priority. Only when it is empty does the detector retry the whole image with axes transposed. If this finds candidates, a quarter turn must confirm each box at IoU ≥ 0.60 in original coordinates. Each supporting box is used at most once. No weights or camera regions change. Retrying costs extra inference time, especially on empty scenes. This option is off by default.

The Studio mask renderer also checks for narrow masks that may cover just the lid. It can extend those masks into connected high-contrast pixels inside the box when most border samples agree on a background color. It avoids other detections and never overwrites an assigned pixel. Shadows and textured backgrounds can still distort boundaries. The normal renderer and the offline audit share this change.

[Parcel2D Real](https://doi.org/10.5281/zenodo.8031971) by Naumann, Hertlein, Zhou, Dörr and Furmans is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Use the pinned Omni3D split manifest and only its annotated RGB files. The archive contains other PNGs too. The evaluation rescales each frame and its visible polygons to 304 × 304. Metrics use one-to-one mask IoU ≥ 0.50. Each split contains only positive images of cuboid parcels. These are still images, so the results do not establish video throughput or empty-belt performance.

| Sample | Prior mask matches | Updated mask matches | Unmatched predictions before → after | Exact counts before → after |
| --- | ---: | ---: | ---: | ---: |
| Parcel2D Real validation, used for development | 67/124 | 85/124 | 0 → 0 | 47/96 → 61/96 |
| Parcel2D Real test, evaluated after freezing the changes | 284/408 | 355/408 | 4 → 3 | 186/294 → 244/294 |
| Package-Seg, familiar test images | 910/2,389 | 916/2,389 | 181 → 181 | 19/292 → 19/292 |

On the Parcel2D Real test split all 284 prior matches remained matched. The new run matched 137/182 single parcels and 218/226 parcels in multi-box images. All 358 detector boxes matched at box IoU ≥ 0.50. Three masks fell short at mask IoU ≥ 0.50, all on single-parcel images. A correct count therefore occurred on 244 frames, while only 241 had all masks correct. There were 53 missed reference masks, including 42 images without predictions. The detector took 13.22 s before and 23.52 s after on the same 294 images with Metal, excluding mask computation, decoding and display. Recall (87.0%) and exact counts (83.0%) still fall below the proposed 90% thresholds. Further tuning on these results will require a new independent test.

All 174 existing negative frames stayed clear. The three 300-frame sorting clips had byte-identical detector sidecars with the optional retry. Their processing times on one development Mac with Metal were 17.03 s for top, 16.52 s for held and 16.96 s for sorting, excluding browser rendering. No claim of real-time performance follows from these runs.

For a fresh run, supply the verified DINOv2 Small checkpoint below as BACKBONE, and run from the SDK root. The release checker intentionally returns status 1 when a threshold or negative coverage is missing. To compare to the prior renderer, use the mask model and detector from commit `a930aa3` with the current dataset reader and audit harness. For the optional offline HTML review, supply that baseline mask JSON as BEFORE and install Pillow.

```sh
WORK=$(mktemp -d)
curl -fL https://zenodo.org/records/8031971/files/parcel2d_real.zip -o "$WORK/parcel2d_real.zip"
# Verify archive MD5 c08fad5d0f388f6b26da4e12bf416603 before decoding.
SPLIT=test
python3 -B tests/belts/parcel2d.py "$WORK/parcel2d_real.zip" "$WORK/images" --split "$SPLIT"
python3 -B tests/belts/parcel_model/audit_dual.py "$WORK/images" "$WORK/boxes.json" --backbone "$BACKBONE" --retry-empty
node tests/belts/mask-audit.cjs "$WORK/images" "$WORK/boxes.json" "$WORK/masks.json" --cached "--parcel2d-$SPLIT"
python3 -B tests/belts/mask_review.py "$WORK/parcel2d_real.zip" "$WORK/images" "$BEFORE" "$WORK/masks.json" "$WORK/review.html"
node tests/belts/parcel-release.cjs "$WORK/masks.json" "$WORK/checks.json"
```

### Crowded-frame checks and isolated video dropouts

Two optional experiments keep the default pipeline unchanged. Use `--retry-gaps` in the offline video and box audit commands to recheck populated frames with at least two parcels. A box recovered from neighbours must be distinct, have room for the mask context, agree between two transformed views, align with at least two original neighbours and have similar dimensions to at least one of them. The separate three-view check can also restore a distinct refined proposal without two aligned neighbours. Added boxes cannot seed further matches. This can add two extra full detector passes.

With both empty-frame retries enabled, the additional gap check recovered two medium nearby masks on the familiar Package-Seg test split (917 to 919 of 2,389, 181 unmatched) and one on the 147-image development split (472 to 473, 67 unmatched). No previously matched label was lost. Results use cached full-frame detections for the two transformed views. On four sorting groups the box matches increased from 187 to 189 of 248, with five unmatched. These data informed design and cannot certify generalization. A rejected alternative combining enlarged crops with reflected copies gained 211 test matches but lost one and increased unmatched masks from 181 to 372.

For offline video only, `--bridge-single` checks isolated misses in nonempty frames. Both neighbouring timestamps must be within 100 ms. The two surrounding detections must match uniquely at IoU ≥ 0.70, with similar RGB pixels in the same location in all three images. It does not propagate repairs. Stationary equipment can still produce repeated errors. Longer gaps, moving cartons and completely empty results remain unresolved. The 48-frame example restored seven observations on existing parcels. It is a visual regression example without independent frame labels.

Run the paired audit against two mask-audit outputs for the same split. It validates both against the polygons. Exit code 1 flags a lost label, a new unmatched mask on any frame, increased absolute count error, or a new pair of parcels mixed in a prediction on any frame. The audit flags a pair when each label contributes at least 20% of the predicted mask by exclusive pixel area. Pixels inside multiple reference polygons count toward neither label. This diagnostic can catch merged neighbours even above the 0.50 IoU threshold. It can miss smaller intrusions. The JSON uses zero-based label indices within each frame and compares pair multiplicities independently of prediction order. Review individual changes in the JSON file. Equal false-positive counts can hide replacements within a frame. Passing this check does not imply release readiness.

Unmatched masks are paired one-to-one between the two runs on each frame using mask IoU ≥ 0.50. An empty prediction can only pair with another empty prediction. The per-frame `unmatched.added` and `unmatched.removed` arrays give zero-based prediction indices in the candidate and reference runs respectively. The signed `unmatchedDelta` can stay zero even when both arrays contain entries. This stricter check flags displaced false detections and large changes of an existing unmatched mask for review. It does not establish that every unmatched prediction is a background object on partially annotated data.

```sh
node tests/belts/mask-changes.cjs "$WORK/test" "$WORK/before.json" "$WORK/after.json" "$WORK/changes.json"
python3 -B tests/belts/parcel_model/video.py "$WORK/belt.mp4" --backbone "$WORK/dino.safetensors" --retry-empty --retry-reduced --retry-gaps --bridge-single
node tests/belts/sorting-video.cjs "$WORK/belt.mp4" "$WORK/overlay.mp4" 12
```

The silent renderer expects 4:3 video and constant integer frames per second (default 30). For the example use 48 frames at 12 fps from the sorting source file-001.mp4, starting at 745.333333 seconds, resized to 960 × 720. The renderer verifies timestamps and the source digest.

### Diagnosing crowded parcel masks

Run this offline check after `mask-audit.cjs` with the same decoded split and its mask report. No annotations enter inference. The command reconstructs exclusive pixel ownership from the stored runs, rasterizes the original polygons at 304 × 304 and rechecks every one-to-one mask match at IoU ≥ 0.50. It rejects inconsistent image order, overlaps, scores and totals.

```sh
node tests/belts/mask-coverage.cjs "$WORK/test" "$WORK/masks.json" > "$WORK/coverage.json"
```

The report groups annotations by bounding-box area in model pixels (small below 900, medium below 2,500, large otherwise) and by proximity (a gap of at most three pixels on each axis to another bounding box). These descriptive bins do not change prediction thresholds. Each instance has one outcome. After matches, empty raster references are unscorable and remain in the denominator. Misses with no predicted pixels are untouched. A shared majority means one predicted mask covers more than half of this label and more than half of another label. It flags a possible merge. Minority means less than half of the label is covered by all predictions combined. The remaining misses include fragmented or oversized masks. Coverage is distinct from IoU.

| Familiar split | Nearby labels | Matched | Untouched | Shared majority | Minority | Other misses |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Package-Seg test | 1,700 | 590 | 841 | 90 | 139 | 40 |
| Parcel2D Real test | 64 | 59 | 5 | 0 | 0 | 0 |

On Package-Seg test, only 74 of 585 small nearby labels matched. There was also one isolated label with no raster pixels. A development experiment adding detections from four enlarged crops on 147 Package-Seg validation images increased mask matches from 471 to 503 and unmatched predictions from 67 to 133. The extra pass was rejected. The default detector is unchanged.


## Recovering missed parcels in the offline preprocessor

With the default settings, the offline detector now checks unused proposals after equipment rejection. Recovery requires a refined score of at least 0.30, support at the other scale with IoU ≥ 0.50, cosine similarity ≥ 0.80 to a parcel example and a margin ≥ 0.15 over equipment. Existing detections take priority. Neither the feature bank nor the model weights changed. Regenerate the video sidecar before importing it into Studio. Use `--no-appearance` in video.py or audit_dual.py to reproduce equipment rejection alone. Older presets also disable recovery.

| Box review at IoU ≥ 0.50 | Matches before → after | Unmatched before → after | Exact counts before → after |
| --- | ---: | ---: | ---: |
| Conveyor samples | 63 → 68 of 101 | 3 → 3 | 10 → 14 of 32 |
| file-001.mp4 | 31 → 34 of 48 | 0 → 0 | 2 → 2 of 12 |
| file-002.mp4 | 39 → 44 of 57 | 2 → 2 | 5 → 7 of 12 |
| Grasp sequences | 41 → 41 of 42 | 0 → 0 | 11 → 11 of 12 |

All previously matched boxes remained matched. All 174 parcel-negative controls remained clear. The 292 Package-Seg box and mask reports were byte-identical to the prior version, with only 910 of 2,389 masks matched. These are regression checks. We inspected file-002 during development after an earlier variant added an unmatched box. The recordings share sorting equipment and the grasp samples overlap other footage. Generalization to unfamiliar packaging and cameras remains unverified.

Across the three 300-frame excerpts above, all prior boxes were retained. Recovery added 19, 2 and 72 frame-level boxes on file-001, top and held, respectively. These additions include repeated views. The clips lack exhaustive frame labels. Metal preprocessing took 17.49, 22.94 and 18.93 seconds respectively on a development Mac under concurrent load, excluding export. The 12 file-001 review frames produced identical CPU and Metal reports.

## Sorting equipment rejection in the offline preprocessor

The equipment filter checks already accepted boxes against 19 robot and 20 parcel feature examples. It pools nine samples inside each box from the existing fine feature map. Rejection requires cosine similarity of at least 0.75 to equipment and a margin of at least 0.17 over parcels. This is a per-frame appearance check without manually configured camera regions. The compact Studio panel still needs a newly generated video sidecar to use the result. Pass `--no-equipment` to audit_dual.py or video.py to replay the previous version. The older ablation switches also bypass this filter.

| Box review at IoU ≥ 0.50 | Matches retained | Unmatched before → after | Exact counts before → after |
| --- | ---: | ---: | ---: |
| Grasp sequences | 41/42 | 3 → 0 | 8/12 → 11/12 |
| Conveyor samples | 63/101 | 14 → 3 | 12/32 → 10/32 |
| file-001.mp4 | 31/48 | 2 → 0 | 1/12 → 2/12 |
| file-002.mp4 | 39/57 | 7 → 2 | 3/12 → 5/12 |

No previously matched reference was lost. On four conveyor frames an extra box had offset an existing miss, while two other counts became exact. On the ten-second file-001 excerpt the filter removed 61 boxes in 57 of 300 frames. Inspection showed robot components. Preprocessing took 22.97 seconds on one Mac with Metal, excluding the separate annotated export. The 174 parcel-negative controls remained clear. The 292 Package-Seg box and mask reports were byte-identical to the previous run, including only 910/2,389 matched masks.

The first eight frames in equipment-examples.json supply the bank. Four more check the examples. Each row lists equipment boxes followed by parcel boxes in 304-square xywh coordinates on held.mp4 frames 350 + 960 × i. The starting thresholds of 0.80 and 0.20 missed some equipment. The final settings were selected after inspecting development footage. The first three table rows overlap or informed development. The last row uses a different recording from the same setup with approximate boxes fixed before prediction. Occluded packages remain difficult, especially in piles. Similar-looking parcels on other rigs could be rejected. This evidence does not establish release readiness.

To rebuild the bank in a fresh file and replay the extra recording, use the same paths and dependencies as below. The supplied bank is loaded from the model directory. Rebuilding in WORK does not replace it.

```sh
python3 "$MODEL/prepare_equipment.py" "$VIDEOS/Independent/held.mp4" "$WORK/dino.safetensors" "$WORK/equipment.pt"
SOURCE=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["source"])' "$SDK/tests/belts/sorting-holdout.json")
curl -fL "$SOURCE" -o "$WORK/file-002.mp4"
python3 "$SDK/tests/belts/sorting-split.py" "$WORK/file-002.mp4" "$WORK/holdout" --holdout
python3 "$MODEL/audit_dual.py" "$WORK/holdout" "$WORK/before.json" --backbone "$WORK/dino.safetensors" --no-equipment
python3 "$MODEL/audit_dual.py" "$WORK/holdout" "$WORK/after.json" --backbone "$WORK/dino.safetensors" --no-appearance
node "$SDK/tests/belts/sorting-review.cjs" "$WORK/holdout" "$WORK/after.json" "$WORK/holdout.html" --holdout
```

## Additional parcel checks in the offline preprocessor

In a frame with at least four accepted packages, two weaker detections can now support a neighbouring package when their corrected geometry agrees with both original boxes at IoU ≥ 0.80. At least one crop must have strong appearance evidence. Only previously trusted neighbours can seed a new detection. The extra box cannot exceed the largest accepted parcel area. The compact panel model is unchanged. For the comparison recipe below pass `--no-consensus` to the prior run to reproduce the original 0.5.20 preprocessor. Use fresh output paths for each run.

The updated detector retained all 1,089 earlier mask rasters pixel for pixel on 292 Package-Seg images. At IoU ≥ 0.50 it gained two matches, reaching 910 of 2,389, with 181 unmatched predictions. Exact counts remained at 19/292. All 174 parcel-negative controls stayed clear. The development runs informed the thresholds, including a rejected change that outlined a gripper in top.mp4 frame 1198. The initial version also outlined grippers on held.mp4. With the final restrictions no extra boxes remained on the four familiar clips (16,812 frames). This comparison rechecked all changed batches after tightening the acceptance conditions. It measures changes against the old model, not ground-truth accuracy. These results do not meet the release criteria.

### Gripper regression on the two sorting recordings

Use the pinned top.mp4 and file-001.mp4 recordings described below. Save the first run as the baseline and compare later runs with that file. The 12 development frames span two pickup sequences. One frame overlaps the previous sorting sample. Do not combine the counts as independent evidence.

```sh
python3 "$SDK/tests/belts/sorting-split.py" "$VIDEOS/Independent/top.mp4" "$WORK/grasp" --grasp-second "$WORK/file-001.mp4"
python3 "$MODEL/audit_dual.py" "$WORK/grasp" "$WORK/grasp-base.json" --backbone "$WORK/dino.safetensors"
python3 "$SDK/tests/belts/grasp_audit.py" "$WORK/grasp-base.json"
# After running the candidate on the same split and saving grasp-next.json
python3 "$SDK/tests/belts/grasp_audit.py" "$WORK/grasp-next.json" --baseline "$WORK/grasp-base.json"
```

The audit recomputes one-to-one matches at box IoU ≥ 0.50. It fails on loss of any previously matched reference or an increase in unmatched boxes on any individual frame. A passing comparison permits existing errors. The following baseline predates equipment rejection. The first label in each frame marks the parcel being approached or held. It matched in all 12 frames. Overall, 41 of 42 visible parcel observations matched. The remaining parcel was partially hidden at the right edge of file-001.mp4 frame 1198. Three extra boxes outlined the robot on top.mp4 frames 1162 and 1180 and file-001.mp4 frame 1180. The comparison does not test mask quality or new cameras.

### Compact detector proposal audit

Run `node tests/belts/parcel-proposals.cjs "$P"` after decoding Package-Seg with both `package-seg.py` and `mask-data.py`. Use the same directory and split for both commands. The audit uses the panel's four views, exclusive pixel ownership and one-to-one mask IoU ≥ 0.50. Only the production row measures automatic recognition.

| Input to the mask model | Development (147 images) | Familiar test (292 images) |
| --- | ---: | ---: |
| Production detections | 154 / 1,538 | 227 / 2,389 |
| Label-assisted choice among raw proposals | 775 / 1,538 | 1,136 / 2,389 |
| Exact floating-point annotation bounds | 1,516 / 1,538 | 2,122 / 2,389 |

The second run selects the highest positive box IoU per label from the captured proposals and reuses a shared proposal only once. The last run supplies unrounded bounds, unlike the rounded crops in `parcel-diagnostics.py`. Both runs intentionally use labels after detection. Neither is an accuracy estimate or a strict upper bound. Replacing the whole set of crops also changes pixel competition.

Each label belongs to the first successful column below. Border means less than two pixels from an edge. Small interior parcels have a shorter side below 24 pixels.

| Familiar test region | Production | Recovered by selection | Recovered only by exact bounds | Still missed |
| --- | ---: | ---: | ---: | ---: |
| border | 3 | 99 | 391 | 113 |
| smallInterior | 36 | 207 | 359 | 37 |
| otherInterior | 188 | 610 | 246 | 100 |

### Reproduce the error analysis and video review

Use the decoded test split, backbone, SDK, MODEL, WORK and VIDEOS paths from the instructions below. The diagnostic reruns segmentation on manual boxes in a temporary directory. It only returns grouped counts and never sends reference boxes to the detector. It assigns boxes within two pixels of the 304×304 boundary to the border group first. Remaining boxes with a shorter side below 24 pixels are small. The other boxes form the third group.

| Region | Labels | Matched masks | Missed with predicted boxes but matched with reference boxes |
| --- | ---: | ---: | ---: |
| Border | 606 | 74 | 450 |
| Small interior | 639 | 151 | 450 |
| Other interior | 1,144 | 685 | 362 |

Supplying reference boxes yielded 2,172 matches. This diagnostic uses ground truth at input and must stay separate from production quality metrics.

```sh
python3 "$SDK/tests/belts/parcel-diagnostics.py" "$WORK/test" "$WORK/current-masks.json"
node "$SDK/tests/belts/external.cjs" "$VIDEOS/Independent" --export-304 "$WORK/conveyor"
python3 "$MODEL/audit_dual.py" "$WORK/conveyor" "$WORK/conveyor.json" --backbone "$WORK/dino.safetensors"
```

The reproducible export scales each sampled frame directly to 304×304 using FFmpeg. Before equipment rejection, both versions matched 63/101 foreground boxes with 14 unmatched and 12/32 exact counts. The older 65/101 report could not be reproduced bit for bit with this decode path. Sampled background cartons are outside the manual counting definition.

The additional [sorting recording](https://huggingface.co/datasets/puheliang/dual_arm_collaborative_express_parcel_sorting_20260525_all_merged/tree/f60bfb6f888988a319c54c65a9adf1b19ef2bfb1/videos/observation.images.top/chunk-000) uses the same camera setup. Twelve evenly spaced frames were annotated before inference. The 48 approximate visible boxes include partly obscured parcels. Before equipment rejection, both versions matched 31, missed 17 and produced two unmatched boxes. Only one count was exact. One false detection covers the gripper at frame 1180. The HTML shows masks and estimated faces for visual review. Only boxes have manual labels. Numbers reset each frame.

```sh
SOURCE=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["source"])' "$SDK/tests/belts/sorting-reference.json")
curl -fL "$SOURCE" -o "$WORK/file-001.mp4"
python3 "$SDK/tests/belts/sorting-split.py" "$WORK/file-001.mp4" "$WORK/sorting"
python3 "$MODEL/audit_dual.py" "$WORK/sorting" "$WORK/sorting.json" --backbone "$WORK/dino.safetensors"
node "$SDK/tests/belts/sorting-review.cjs" "$WORK/sorting" "$WORK/sorting.json" "$WORK/sorting.html"
```

To reproduce the separate ten-second annotated excerpt, install Chrome and expose Playwright to Node. The exporter checks the sidecar digest and cadence. The video is re-encoded and may differ from the original sample. The 30 fps playback rate does not measure processing speed.

```sh
ffmpeg -ss 35 -i "$WORK/file-001.mp4" -t 10 -map 0:v:0 -an -c:v libx264 -preset fast -crf 16 -pix_fmt yuv420p -movflags +faststart "$WORK/sorting-35s.mp4"
python3 "$MODEL/video.py" "$WORK/sorting-35s.mp4" --backbone "$WORK/dino.safetensors"
node "$SDK/tests/belts/sorting-video.cjs" "$WORK/sorting-35s.mp4" "$WORK/annotated.mp4"
```

## Adjacent parcels in the offline preprocessor (0.5.20)

The DINOv2 preprocessor reuses the two full-frame feature maps to check weaker local peaks beside an accepted parcel. Both resolutions must support the original parcel and the new box. Recovery requires room for the entire mask crop. It never uses a manual camera region, motion or an earlier frame. A recovered box cannot start a chain of additions. The original boxes keep their indices. The mask model can still redistribute boundary pixels when boxes overlap.

Use `--no-neighbours` with video.py or audit_dual.py to reproduce the 0.5.19 baseline. The compact panel detector has not changed. The new comparison page opens on the newly matched polygons when available. Run these commands in the scratch directory described below with the decoded test split, backbone and archive. Use fresh mask reports from both runs so each annotation has an explicit match flag.

```sh
python3 "$MODEL/audit_dual.py" test prior.json --no-neighbours
python3 "$MODEL/audit_dual.py" test current.json
node "$SDK/tests/belts/mask-audit.cjs" test prior.json prior-masks.json --cached
node "$SDK/tests/belts/mask-audit.cjs" test current.json current-masks.json --cached
python3 "$SDK/tests/belts/mask_review.py" "$ARCHIVE" test prior-masks.json current-masks.json review.html
```

On the 292 familiar Package-Seg frames the new pass retained all 903 previous mask matches and added five at IoU ≥ 0.50. Unmatched masks stayed at 181. Precision was 83.38%, recall 38.01%, and 19 frame counts were exact. One earlier mask changed at the pixel level without losing its match. The separate 147-frame development group gained one match with 67 unmatched masks. All 174 parcel-negative controls remained clear. On 32 familiar conveyor samples the 65 box matches and 13 unmatched proposals were unchanged.

The 482-frame SLAM output was byte-identical to the 0.5.19 sidecar and took 20.11 seconds on the development Mac, excluding panel rendering. An early prototype added seven false boxes on equipment. Requiring strong support for the original neighbour eliminated those additions. On an eight-second overhead sorting excerpt, 133 of 242 frames gained one proposal. This is a difference count, not a count of verified parcels. Some stacked packages were still missed. These recordings and benchmark results informed development and cannot certify performance on new cameras.

## Offline evaluation update (0.5.19)

The anonymized pose demo uses thin joint links and dark callouts with colored number badges. The tiled replay and mall demo retain each badge number and color across short gaps of up to five frames. Numbers reset for each clip. Prolonged occlusion or ambiguous crossings can still cause switches. The count shows how many of 12 body joints the model reported. See [replay instructions](tests/pose/README.txt) for the five fixed clips and the separate tiled pass. On this small development sample, matched figures rose from 16 to 21 of 45 and matched landmarks from 50 to 54 of 57 at 10% of figure height. These are separate annotations. The second dock view still missed all 12 annotated figures. One of 18 empty frames had a false pose. Throughput fell from 5.53 to 1.39 frames per second before drawing. The MP4 files show offline results.

The optional parcel preprocessor now checks each proposed region against fine image features and adjusts its edges. Use `--no-refine` with video.py or audit_dual.py to reproduce the previous two-scale results below. Studio's compact detector is unchanged.

| Development measurement | Two scales | With region check |
| --- | ---: | ---: |
| Package-Seg masks at IoU ≥ 0.50, out of 2,389 | 867 | 903 |
| Unmatched masks | 195 | 181 |
| Precision / recall | 81.64% / 36.29% | 83.30% / 37.80% |
| Exact counts on 292 frames | 17 | 19 |
| Matched boxes on 32 familiar conveyor frames, out of 101 | 63 | 65 |
| Unmatched boxes on those frames | 24 | 13 |

The paired mask audit gained 66 matches and lost 30. The conveyor comparison gained five and lost three. All 174 parcel-negative controls remained clear. SLAM preprocessing took 17.41 seconds for 482 frames on the development Mac, excluding Studio rendering. These samples informed threshold selection. They do not establish release readiness on unseen video.

To retrain the region model with the fine features below, run `python3 "$MODEL/prepare_refiner.py" "$ARCHIVE" . crops` followed by `python3 "$MODEL/train_refiner.py" crops checkpoints`. Both output directories must be new. Use the eighth epoch (checkpoints/verify7.pt) as refiner.pt next to dual.py. Training used the training split, the same 120 validation images with _count_wugu_ in their names as the fine head, and negative crops. The other 147 validation images informed checkpoint selection. The published model was trained on Apple Metal.

## Local parcel video analysis (0.5.18 baseline)

The compact detector remains the default. The optional DINOv2 mode runs offline in two steps. The Python tool decodes each full frame and saves proposals with their presentation times. Studio verifies the SHA-256 of the selected local video, then computes instance masks, callouts and supported lid outlines during playback. The model weights stay outside the 1 MiB HTML panel.

1. Use the Python environment and verified DINOv2 Small weights described below. Install FFmpeg and ffprobe. From the SDK root run `python3 tests/belts/parcel_model/video.py /path/to/clip.mp4 --backbone /path/to/dino.safetensors`.
2. In the warehouse panel open **Открыть видео**, select that same local file, then use **Анализ JSON** to select the generated `clip.mp4.parcels.json`. The control appears only for local video. Check or clear **DINOv2 · эксперимент** to compare. Switching videos discards the analysis. Selecting a different counting mode also turns it off. Manual comparisons are tagged `dino` in the CSV.
3. The tool replaces its generated JSON on rerun. Use short clips. Browser verification reads the video into memory and the JSON import limit is 64 MiB. A hash binds the results to the clip but does not authenticate the producer. Use locally generated results.

During continuous playback with an imported analysis, the counter processes intermediate rows even when the browser skips a video callback. Seeking, changing the line or switching modes starts a fresh count. The live pixel detector only sees displayed frames.

**Conveyor crossing audit.** Put the exact `SLAM.webm` and `cartons.mp4` clips and their generated analysis files in one directory. Run `node tests/belts/parcel-passes.cjs /path/to/directory` with FFmpeg and ffprobe installed. The audit checks the movie hashes and presentation times, then compares every twentieth display callback with full playback, including visible IDs and event times. It uses full-frame RGB input for the lightweight detector. Browser resampling can differ.

The reference in `tests/belts/parcel-passes.json` marks inclusive zero-based frame intervals for parcel centres moving left across the vertical midpoint. Each window accepts one event. Wrong-way, duplicate and out-of-window events count as extras. The intervals are a manual review of familiar footage. A timed match alone cannot verify identity, especially for the last adjacent envelopes.

| Clip | Reviewed passes | Lightweight matches | Offline matches | Extra events (light / offline) |
| --- | ---: | ---: | ---: | ---: |
| SLAM | 13 | 13 | 2 | 0 / 0 |
| Cartons | 3 | 3 | 0 | 0 / 0 |

In 0.7.3, the last two SLAM windows were replaced by three. Frames 426–456 show three separate flat mailers crossing near frames 428, 438 and 447. Check the original with `ffmpeg -i SLAM.webm -vf "select=between(n\,426\,456)*not(mod(n\,3)),scale=1080:606,crop=300:114:390:492,drawbox=x=150:w=1:h=114:t=fill:color=red@0.65,tile=3x4:padding=1" -frames:v 1 review.png`. On this corrected reference the 0.7.2 local counter matches 10/13. The new detector groups staggered rows of kraft material within a broad proposal and retires the merged track when separate faces appear. It also narrows the counting dead band for thin packages. This is a material-specific heuristic. Count accuracy on these familiar clips does not establish mask quality or independent accuracy.

The original Cartons review overcounted by two. A vertical slice of the centre column over all 402 frames shows three moving cartons. To inspect it, run `ffmpeg -i cartons.mp4 -vf "scale=360:202,format=rgb24,crop=1:202:180:0,transpose=2,tile=1x402" -frames:v 1 centre.png`. Each output row is one successive frame. The previous lightweight detector found one of these three passes.

The lightweight detector now separates broad kraft faces at sustained reverse brightness steps. When a single silhouette covers two previously separate large cartons, numbering retains the last separate boxes for up to the normal 450 ms timeout. Repeated folds, long occlusions and mixed lighting still cause errors. On the eight Cartons development frames in `external.cjs`, matches at IoU ≥ 0.5 rose from 3/14 to 6/14 and unmatched predictions fell from 4 to 2. Only 3/8 counts were exact. The other 24 sorting samples retained their totals and matches. On the 413 one-second samples from `parcel-audit.cjs` no boxes changed, including the existing false positive on one of 174 negative frames.

With Playwright and Chrome installed, run `node tests/parcel-passes-browser.cjs /path/to/cartons.mp4 1` and repeat with `0.5` and with `SLAM.webm`. The test verifies the clip hash and the time of each displayed count change. Browser frame cadence can change the visible IDs and counts across runs. IDs only apply within a single run. In a previous build, two of three normal-speed runs counted all three cartons. One missed the middle carton with 139 display updates for 402 source frames. Both quarter-speed runs counted all three. The browser check remains an open release gate.

With every twentieth display callback, sampling only displayed rows lost both offline SLAM events. Replay preserved both. The large deficit on crowded cartons remains a release blocker. This check is separate from frame-level mask and count evaluations.

The fine pass uses a 48 × 48 grid. It needs support from the original 32 × 32 pass before a frame can produce proposals. The fine head trained on Package-Seg train, negatives and 120 additional count_wugu images from the official validation split. The other 147 validation images selected the checkpoint. The two sources may share scenes. No official test images were used for gradients. Thresholds were reviewed on familiar data, including test errors. These are development results.

| Sample | Prior offline model | Two scales |
| --- | ---: | ---: |
| 292 test images, polygon matches at IoU ≥ 0.50 | 826 | 867 |
| Unmatched masks | 237 | 195 |
| Recall on 2,389 polygons | 34.58% | 36.29% |
| Exact box counts on 292 images | 23 | 17 |
| 32 external conveyor frames, matched boxes out of 101 | 57 | 63 |
| Unmatched boxes on those frames | 28 | 24 |

The external comparison gained 11 matches and lost 5. On Package-Seg the **box** comparison gained 97 and lost 54. The 174 familiar negative samples remained empty. Preprocessing SLAM on the development Mac took 14.86 seconds for 482 frames including decoding. That figure excludes mask rendering in Studio. The model often misses piled cartons, and 306 SLAM frames had no proposals. This mode does not meet release targets.

To reproduce the two-scale report using the decoded test folder from the single-scale instructions, run `python3 "$MODEL/audit_dual.py" test dual.json` then `node "$SDK/tests/belts/mask-audit.cjs" test dual.json dual-masks.json --cached`. To retrain the additional head, repeat the feature extraction below with `--fine` and run `python3 "$MODEL/train.py" "$ARCHIVE" . fine-vision511-neg.f16 --fine`. The generated checkpoint is large.pt. The two-scale audit uses the two checkpoints next to dual.py.

## Original pose evaluation on anonymized recordings

See [the reproduction notes](tests/pose/README.txt) for the five fixed, locally supplied clips, model checksums, independent manual joint samples and replay commands. Dependencies and recordings are external. The joint audit counts each visible manual landmark once. At 10% of annotated figure height, 50 of 57 points matched. At 5%, 46 matched. Six annotated warehouse points were missed. The metric does not verify left/right identity or count extra poses. The benchmark is separate from the Studio parcel panel.

## Conveyor overlay (0.5.17)

The 2D and 3D views use the same thin outline and the same three position colors. When a fitted lid is visible the leader ends at its projected center. A number is local to the current conveyor session. The embedded panel still runs the compact 0.5.16 detector.

### Experimental dense parcel evaluation

The separate offline experiment uses [DINOv2 Small](https://huggingface.co/facebook/dinov2-small) (Meta, Apache 2.0) with a locally trained detection head, then the panel's existing mask model. The detector head uses the Package-Seg training split and every third negative training frame. The validation split selects the checkpoint and a 0.50 center score threshold. The test data has been inspected in prior development. On 292 familiar Package-Seg images the new model matched 826 of 2,389 polygons with 237 unmatched predictions, versus 227 matches and 102 unmatched for the embedded panel. On the 32 conveyor foreground samples from external.cjs it matched 57 of 101 reference boxes with 28 unmatched. None of the 174 familiar control frames triggered a box. These measurements do not establish readiness for deployment.

Run from the SDK root in a writable scratch directory with these variables. Use Python 3.10, PyTorch 2.5.1, NumPy, SciPy, Node and FFmpeg. Set ARCHIVE to the original Package-Seg ZIP. The checkpoint loader verifies the backbone hash. The included head is loaded with weights_only enabled.

```sh
SDK="$PWD"
MODEL="$SDK/tests/belts/parcel_model"
WORK=$(mktemp -d)
cd "$WORK"
curl -fL https://huggingface.co/facebook/dinov2-small/resolve/main/model.safetensors -o dino.safetensors
python3 "$SDK/tests/belts/package-seg.py" "$ARCHIVE" test
python3 "$SDK/tests/belts/mask-data.py" "$ARCHIVE" test
python3 "$MODEL/predict.py" test/test.rgb
python3 "$MODEL/score.py" test.npy test 0.5 boxes.json
node "$SDK/tests/belts/mask-audit.cjs" test boxes.json masks.json --cached
```

For retraining, first decode train and val using dense-data.py into a folder named vision-dense. Generate vision511/neg.rgb using cluster-controls.cjs in train mode. Run extract.py on vision-dense/train.rgb, vision-dense/val.rgb and vision511/neg.rgb in that order. Then run `python3 "$MODEL/train.py" "$ARCHIVE" . vision511-neg.f16` in the scratch directory. The resulting head.pt stays there. The inference script always uses its adjacent bundled head. Training may vary by hardware.

## Mirror verification for anonymized pose samples

The optional `--mirror-check` pass in [the offline replay guide](tests/pose/README.txt) rechecks rejected tile poses against their mirrored image. It preserves accepted skeletons and requires one-to-one agreement on at least five joints. On the familiar five clips the figure score rose from 22/45 to 26/45 and complete groups from 5/15 to 6/15. Joint accuracy stayed at 54/57. The second dock still scored 1/12. All 18 empty frames remained clear. On nine additional development stills the result was 18/27 with one uncertain prediction, no background poses and no duplicates. These stills informed the choice of settings.

The earlier fixed-label Core ML run processed 5.48 fps with drawing and 4.91 fps including export. No badge moved over 8 pixels across 233 comparable slot pairs. Pose counts changed 30 times, and the second dock had no consecutive occupied slots. The sample checks still fail for recall, per-scene joint accuracy and speed.

With `--steady-overlay`, captions now sit near the torso and can change sides to avoid other figures and labels. Across 252 captions the median leader length dropped from 201 to 67 pixels compared with the fixed positions. All captions were checked against the encoded frames for visibility, bounds and mutual overlap. Screen displacement includes actual movement and changes in left-to-right order.

## Optional Core ML pose replay on macOS

Add `--coreml` to the verified `tile_review.py --fraction .25 --verify-moderate` run described in [the replay guide](tests/pose/README.txt). Use a fresh output directory. CPU remains the default. The verifier and unsupported operations run on CPU. Requesting Core ML requires an ONNX Runtime build with that provider.

| Same 157 frames on one Mac | Processing with drawing | Export including startup and video I/O | Matched figures | Joints within 10% |
| --- | ---: | ---: | ---: | ---: |
| CPU | 0.64 fps | unmeasured | 22/45 | 54/57 |
| Core ML | 5.24 fps | 4.63 fps | 22/45 | 54/57 |

The two runs agreed on the annotated counts per frame. The shop showed 14/15 figures, the two loading scenes 4/9 and 1/12, and the baggage scene 3/9. All 18 empty frames stayed clear. The figure and joint samples cover different frames. Sparse labels cannot establish precision on new footage. The 12 fps target remains unmet. Export timing excludes HTML generation and the separate audit.

## Clean installation and sample checks

Use a fresh Python 3.10 virtual environment and install both sets of requirements from the repository root. The pose video renderer was exercised on macOS arm64 with the system Arial fonts. The recordings, pretrained backbone and pose model archives remain external.

```sh
python3.10 -m venv /tmp/vision-check
PY=/tmp/vision-check/bin/python
"$PY" -m pip install -r tests/pose/requirements.txt -r tests/belts/parcel_model/requirements.txt
"$PY" -m pip check
"$PY" -B -m unittest discover -s tests/pose
"$PY" -B -m unittest discover -s tests/belts/parcel_model
npm ci
npm run build
npm test
```

For the five fixed pose clips, see [the sample criteria and commands](tests/pose/README.txt). Each clip with figure labels must reach 90% recall. Each clip with joint labels must reach 90% at the 10% height tolerance. The empty control must remain clear and every clip must sustain 12 rendered frames/s before encoding. These proposed minimums can reject a build. Shipping also requires exhaustive labels on unseen recordings, at least 95% figure precision, a check of extra joints and sustained end-to-end playback on target hardware. The current sparse annotations leave precision unknown.

## Recognition readiness checks

Run `node tests/belts/parcel-release.cjs mask-audit.json readiness.json` on an audit with one row per labelled frame. Include empty belt frames for negative coverage. The command recomputes one-to-one matches at IoU ≥ 0.50 from the audit scores, reports missed instances and incorrect counts separately, and exits nonzero when a sample check fails. The proposed targets are at least 95% precision, 90% recall, exact counts on 90% of frames, and zero detections on sampled empty belts. A missing negative sample fails the check. The Package-Seg benchmark alone contains no empty belts. The exact-count gate applies both overall and to positive frames alone. To include the four existing negative clips with the offline model, set SDK, MODEL and WORK as above and VIDEOS to the local directory containing Extra. Use a fresh controls directory and the same backbone and options as for the positive set.

```sh
node "$SDK/tests/belts/cluster-controls.cjs" "$VIDEOS" negative "$WORK/controls"
python3 "$MODEL/audit_dual.py" "$WORK/controls" "$WORK/controls.json" --backbone "$WORK/dino.safetensors"
node "$SDK/tests/belts/parcel-release.cjs" "$WORK/dual-masks.json" "$WORK/readiness.json" "$WORK/controls.json"
```

The negative pass samples one frame per second. Every proposed box on these clips counts as a false positive, even if its mask is empty. The same source recordings were sampled during training. In the 0.5.19 development run all 174 controls were clear and 19 of 292 positive frames had exact counts. Pooling them gives 41.42% exact counts, compared with 6.51% on positive frames alone.

These targets are engineering defaults for the preview. Require separate evaluation on unseen recordings from multiple locations, per-camera results and measured end-to-end playback on the target hardware before shipping. The current model fails the sample checks. A successful sample report alone does not establish release readiness.

## Conveyor demo (0.5.16)

Dense mode verifies borderline scale proposals with the parcel mask network. A candidate scoring from 0.8 up to 1.19 needs at least 176 of 576 crop logits above 2. Stronger detections and original-view anchors keep priority. The standard belt counter is unchanged.

Across 292 familiar Package-Seg images all 325 previous mask rasters stayed identical. Four new masks reached IoU ≥ 0.50, increasing matches from 223 to 227 with 102 unmatched. Recall remains low at 227 / 2,389 (9.50%). Box matches increased from 189 to 193 on the 245 close-packed images, with 78 unmatched. Thresholds were tightened after inspecting test errors, so these numbers measure regression on familiar data. The four control clips also supplied alternate timestamps during detector development. All 174 sampled control frames remained empty.

Regenerate the detailed box report before running the mask audit because the candidate list changed. Compare dense boxes against the 0.5.13 baseline using the commands below. The fixed-coordinate mask comparison for 0.5.15 only applies to identical proposal lists.

## Conveyor demo (0.5.15)

The parcel mask now expands at uncertain boundaries when nearby pixels support the same material and a contrasting edge is visible. The original positive predictions take priority where two instances compete. Detached fragments up to 24 pixels and below 5% of the largest component of the same parcel are removed. Dense mode cycles six mask colors by parcel number so adjacent boxes in the same part of the frame are easier to distinguish.

On the 292 Package-Seg test images the mean IoU across 325 predictions changed from 0.5822 to 0.5843. Scores rose on 196 predictions and fell on 60. All 223 IoU ≥ 0.5 matches remained above threshold, with 102 unmatched predictions as before. On the separate validation set the mean rose from 0.6314 to 0.6333 but matches fell from 306 to 305. Parameter choices were reviewed against both sets. These are regression measurements on familiar data. There is no demonstrated gain in detection recall.

Run the 0.5.14 mask audit below and use `node tests/belts/mask-compare.cjs previous.json current.json comparison.json` with the two audit reports to compare per-detection scores. This check fails if a previously matched prediction falls below IoU 0.5, the unmatched total increases, or the mean does not improve.

### Instance masks (0.5.14)

**Маски** enables a per-parcel segmentation head. **Выноски** and **Грани 3D** can be switched independently. The 2D and 3D strokes share an outline style. In standard mode a supported carton fit supplies the same silhouette in both views. The dense mode shows the learned masks, with optional fitted edges where a fold is visible. Depth remains an approximation. The aggregate count mode has no individual detections.

The mask head uses a 24 × 24 crop including belt context, local channel normalization and a center prior. It was trained on Package-Seg training polygons with perturbed boxes and selected on validation crops. The quantized offline model assigns each pixel to the highest positive instance logit, or to the background. The ownership array uses 0 for background and one-based detection indices. Masks cannot create detections or recover missed packages. Adjacent parcels merged by the detector can still share a single proposal.

The test audit reproduced all 325 box coordinates from 0.5.13 across 292 images. Both columns below use polygon ground truth rasterized at 304 × 304 and one-to-one matching. Prior box-to-box numbers use a different reference.

| Metric | Filled rectangles | Instance masks |
|---|---:|---:|
| Mean IoU over predictions | 0.478 | 0.582 |
| Matches at IoU ≥ 0.50 | 195 | 223 |
| Matches at IoU ≥ 0.75 | 16 | 126 |
| Unmatched at IoU ≥ 0.50 | 130 | 102 |

Mask recall is 223 / 2,389 (9.3%). None of the 325 detected instances produced empty masks. The 174 familiar control samples had zero dense detections and zero mask pixels. These clips supplied alternate training timestamps for the earlier detector. The standard detector still has its known occasional control error.

Use the 0.5.11 data preparation steps below. $D contains the training and validation RGB rasters, $P contains the test rasters and names, and $V points to the original video folder. The training script needs NumPy and PyTorch. The audit uses the shipped JavaScript model.

```sh
python3 tests/belts/mask-train.py /path/to/package-seg.zip "$D" "$D/mask-weights.js"
python3 tests/belts/mask-data.py /path/to/package-seg.zip "$P"
node tests/belts/package-seg.cjs "$P" tests/belts/cluster-model.cjs "$D/boxes.json" --details
node tests/belts/mask-audit.cjs "$P" "$D/boxes.json" "$D/masks.json"
# Run the three-scale detector directly on the same held-out rasters and polygons.
node tests/belts/mask-audit.cjs "$P" - "$D/multiscale-masks.json" --multi-size
node tests/belts/cluster-controls.cjs "$V" audit "$D/controls.json"
```

For a cross-version regression check, use a saved 0.5.13 box report with details in place of boxes.json. Each mask is stored as alternating row-major start indices and run lengths.

### Multi-scale detector (0.5.13)

The experimental **Плотная укладка · рамки** mode now checks three input sizes (112, 152 and 224 pixels), including a mirrored pass at 152. It measures agreement between box boundaries, keeps strong two-view fits and suppresses duplicate proposals. The model weights, standard detector and aggregate estimator are unchanged. Local median time over 50 validation frames after five warmups was 42 ms versus 32 ms in Node, excluding decoding and rendering.

| Package-Seg split | Matched before → after | Unmatched predictions before → after |
|---|---:|---:|
| Validation (267) | 251 → 323 | 73 → 67 |
| Test (292) | 191 → 230 | 101 → 95 |
| Close-packed test (245) | 156 → 189 | 82 → 78 |
| Eight or more test (180) | 109 → 128 | 52 → 51 |

Of 2,389 test annotations, 171 were matched in both runs, 59 newly matched, 20 lost and 2,139 missed by both. Precision reached 70.8%, recall 9.6%. All 292 test images still had an undercount. Some errors moved between frames. Unmatched predictions increased on 20 images and decreased on 26. The four familiar control clips retained zero detections in 174 samples. Treat these numbers as regression results since prior runs on this dataset informed development.

To compare individual annotations, use the commands below for 0.5.12 with baseline commit `6d7ca3f` in place of `0897d39`. Append `--details` to both package-seg.cjs invocations and the cluster-check.cjs invocation. The comparison groups parcels by the shorter side of the reference box in the 304 px test raster. Each label is evaluated by its index within the same image.

### Two-view detector (0.5.12)

**Плотная укладка · рамки** now evaluates the original and horizontally reflected parcel raster. It maps predictions back to the original belt, pairs overlapping boxes once across views, averages the edges by confidence and suppresses duplicate boxes. Strong single-view predictions can survive. The texture rejection step runs once before both views. The default detector and aggregate estimator are unchanged.

Compared with the 0.5.11 cluster mode, one-to-one matches at IoU ≥ 0.5 on 267 validation images rose from 206 to 251 with 76 → 73 unmatched predictions. The model weights are unchanged. We chose the two-view implementation on validation data. Local Node timing on 50 validation frames after five warmups was about 26 ms median per frame versus 17 ms previously, excluding decoding and rendering.

| Package-Seg test subset | Matched before → after | Unmatched predictions before → after |
|---|---:|---:|
| All 292 | 158 → 191 | 120 → 101 |
| 245 close-packed | 136 → 156 | 90 → 82 |
| 180 with eight or more | 102 → 109 | 61 → 52 |

Overall precision reached 65.4% and recall 8.0%. The detector still misses most labels. Matches fell on 26 images and rose on 54. Unmatched predictions increased on 29 images and decreased on 48. The four familiar nonparcel clips still had zero detections in 174 samples. Their alternate timestamps were used for training.

Reproduce the comparison with the test rasters in $P and the original videos in $V. The temporary baseline loads the same weights and texture functions as the current release.

```sh
D=$(mktemp -d)
git show 0897d39:warehouse/cluster-boxes.js > "$D/old.js"
cat warehouse/dense-count.js warehouse/cluster-weights.js "$D/old.js" > "$D/before.cjs"
echo 'module.exports={beltParcels:clusterParcels}' >> "$D/before.cjs"
node tests/belts/package-seg.cjs "$P" "$D/before.cjs" "$D/before.json"
node tests/belts/package-seg.cjs "$P" tests/belts/cluster-model.cjs "$D/after.json"
node tests/belts/cluster-check.cjs "$P/test.json" "$D/before.json" "$D/after.json" "$D/comparison.json"
node tests/belts/cluster-controls.cjs "$V" audit "$D/controls.json"
```

### First cluster model (0.5.11)

Select **Плотная укладка · рамки** for experimental parcel boxes on crowded belts. The default belt detector remains unchanged. **Общая оценка** retains the separate aggregate estimate. Manual reviews and CSV exports distinguish all three modes. The cluster model processes a 304 × 304 raster and restores the source aspect ratio for display. It uses a frame texture check, a small quantized convolutional network trained on Package-Seg training polygons converted to boxes, and overlap suppression. A rejected frame can hide real parcels. Use manual review for counts.

Results compare 0.5.10 default boxes to 0.5.11 cluster boxes at one-to-one IoU ≥ 0.5. The proximity subset uses the same three-pixel criterion as dense-test.cjs.

| Test images | Labeled parcels | Matched before → after | Unmatched predictions before → after |
|---|---:|---:|---:|
| All 292 | 2,389 | 23 → 158 | 120 → 120 |
| 245 close-packed | 2,164 | 21 → 136 | 107 → 90 |
| 180 with eight or more | 1,806 | 20 → 102 | 91 → 61 |

Recall is still only 6.6% overall. Unmatched predictions increased on 74 images and decreased on 72. At 1 fps the new mode produced zero boxes across 174 frames from four nonparcel videos. Training used those same videos at 2 fps, so this is a regression check on familiar scenes. Default boxes were identical across 413 frames including one remaining control error.

Use the Package-Seg attribution and preparation steps below. With train and val RGB files and feature JSON in $D, test rasters in $P and the original video directory in $V, reproduce with Python 3.10, NumPy, SciPy, PyTorch 2.5.1, FFmpeg and Node. Only load a checkpoint you produced locally. The distributed JavaScript includes folded batch normalization and per-channel quantization. The panel runs offline.

```sh
node tests/belts/cluster-controls.cjs "$V" train "$D/neg.rgb"
node tests/belts/dense-features.cjs "$D" neg
python3 tests/belts/cluster-gate.py "$D" "$D"
python3 tests/belts/cluster-train.py /path/to/package-seg.zip "$D" "$D"
python3 tests/belts/cluster-export.py "$D/cluster.pt" warehouse/cluster-weights.js
node tests/belts/cluster-controls.cjs "$V" audit "$D/controls.json"
node tests/belts/package-seg.cjs "$P" warehouse/parcels.js "$D/standard.json"
node tests/belts/package-seg.cjs "$P" tests/belts/cluster-model.cjs "$D/cluster.json"
node tests/belts/cluster-check.cjs "$P/test.json" "$D/standard.json" "$D/cluster.json" "$D/comparison.json"
```

### Parcel material check (0.5.10)

A second filter checks each candidate, its surrounding belt and the full frame. It keeps low-chroma, highly textured or near-flat scenes when material evidence is unreliable. The regularized logistic model uses color and contrast statistics from labeled belt crops, a printed-sleeve frame from held.mp4, Package-Seg training crops (including red/blue channel swaps) and nonparcel samples. The four negative videos also supplied hard negatives at 2 fps. The following 1 fps results are regression checks on familiar footage. The thresholds were selected during review, so these numbers do not estimate accuracy on unseen cameras.

Compared with 0.5.9, false boxes fell from 55 to 1 on 174 control frames (38 to 1 affected frames). One low-chroma Krispy_Kreme sample remains at about 85.5 s. All 454 boxes on the other 239 frames stayed identical, including unscored warehouse panoramas. The 25 fps SLAM excerpt retained 173 boxes and two passes. On 32 annotated external frames both versions matched 49 of 101 parcels at IoU ≥ 0.5 with 70 predictions. On 292 Package-Seg test images the box detector still matched only 23 of 2,389 instances. The separate dense count estimator is unchanged.

Run `git show 364e39e:warehouse/parcels.js > /tmp/parcel059.cjs` and `node tests/belts/parcel-audit.cjs samples /tmp/parcel059.cjs /tmp/audit.json --preserve`. This fails if any non-control box changes, passes change, or control errors increase. Run `node tests/belts/external.cjs samples/Independent /tmp/parcel059.cjs warehouse/parcels.js` for the annotated comparison.

### Conveyor paint and callouts (0.5.9)

**Выноски** shows parcel numbers and leader lines. **Грани 3D** independently enables thin projected edges. The fit uses visible kraft or blue packaging boundaries and a lid fold under a weak-perspective approximation. Uncertain fits show only the callout. A single uncalibrated view cannot establish physical depth or hidden dimensions. Neither switch changes counts.

A narrow conveyor-paint check rejects some fragments that include strong yellow markings inside and beyond the candidate. At 2.5 seconds in the Chrome SLAM example the false guide box disappeared and three parcel boxes remained. The numbered label on the blue parcel can now read 02. IDs are local to the playback run.

Reproduce with `git show d711135:warehouse/parcels.js > /tmp/parcel058.cjs` and `node tests/belts/parcel-audit.cjs samples /tmp/parcel058.cjs /tmp/parcel-audit.json`. Use the 11 original clips and Independent/preview.mp4. At 25 fps the short SLAM sample changed two frames (175 → 173 detections, two line passes in both versions). The separate 1 fps sweep had identical boxes on all 413 samples. Chrome and FFmpeg use different decoding and scaling paths. Control clips still gave false detections on 38 of 174 frames. The check is specific to conveyor markings and does not resolve all nonparcel scenes.

### Parcel passes (0.5.7)

In standard box mode each visible parcel has a temporary number. Place the vertical or horizontal line across the belt using the slider. The current frame count is separate from **Прошло**, the number of parcel IDs that have crossed the line in either direction. A check mark means that ID has already contributed. Pausing, toggling overlays and moving the same ID back and forth do not add passes. Seeking, changing video, line or mode, and **Сбросить счёт** start a new run. Review CSV records still measure per-frame totals only.

IDs depend on overlapping observations during continuous playback. They can change after occlusion, abrupt motion, dropped frames or a gap longer than 450 ms. Merged or split boxes can cause missed or repeated counts. These numbers are not barcode identities. Dense mode has only an aggregate estimate.

Reproduce the browser smoke test with FFmpeg, Playwright and Chrome:

```sh
ffmpeg -f lavfi -i "color=c=0x5a5a5a:s=360x202:r=20:d=5" -f lavfi -i "color=c=0x101010:s=50x24:r=20:d=5" -filter_complex "[0][1]overlay=x='40+46*t':y=74" -c:v libx264 -pix_fmt yuv420p -crf 10 one.mp4
node tests/parcel-numbers-browser.cjs one.mp4 warehouse.html
```

### Fallback (0.5.6)

In dense mode, if the current estimate and the last six eligible model estimates are zero while at least four of those six reviews reported parcels, the calibrated field uses the ordinary box total on the current video frame. The raw estimate stays visible. CSV records the fallback as `estimate_method=boxes`. No count is inferred solely from earlier frames. Box counting adds a second pass only during fallback.

Run `node tests/belts/video-calibration.cjs samples/Independent /tmp/video.json /tmp/frames` with the three videos below and the optional RGB controls from frames.py. The replay uses six earlier manual reviews per clip and excludes 15 ambiguous samples from 56 sampled frames. Counts are visual estimates, including visible parcels in grippers. The 23 scored frames are from familiar clips with light loads and are a development check, not an independent warehouse trial.

| Method | Mean absolute count error | Exact / 23 |
|---|---:|---:|
| Raw dense | 3.26 | 0 |
| Calibrated 0.5.5 | 3.13 | 0 |
| Calibrated 0.5.6 | 1.00 | 8 |
| Standard boxes | 0.91 | 10 |
| Median of six earlier counts | 0.78 | 10 |

The two sorting clips had a persistent zero estimate. On the third clip the fallback never ran. Across 32 nonparcel controls, raw dense counts were positive 27 times and box counts four times. With six prior empty reviews per source, all eight remaining controls had calibrated count zero. The fallback did not run on these controls. This does not measure an occupied belt becoming empty. Package-Seg replay is unchanged because no raw prediction was zero.

### Per-video calibration (0.5.5)

In **Плотная укладка**, pause and review six frames of the same video at least one second apart. Select representative loads. One second after the sixth reviewed frame the raw and calibrated counts appear together. The optional correction uses only prior dense reviews in the 0–24 range from this source, with a regularized slope from zero to one. A flat calibration can return a constant. Zero stays zero. No camera settings or reviews are stored after closing the panel. Selecting a local file again starts a separate source.

CSV adds calibration_samples, calibrated and calibrated_difference. Each saved row captures the estimate at review time. Updating an earlier review changes future playback estimates but does not rewrite previous scores. Summary comparisons use only rows where both estimates were available.

Replay with `node tests/belts/calibration.cjs /tmp/parcel-dense/dense.json /tmp/parcel-dense/calibrated.json`. Within each of three recordings, take one variant of each of the first six numeric source IDs and exclude every variant of those IDs from scoring. IDs order samples for replay and are not video timestamps. This is a development comparison on previously examined data. Several possible corrections were compared on the same recordings. No claim of independent accuracy.

| Subset | Frames | 0.5.4 MAE | Median of six reviews | Calibrated MAE | Exact before → after |
|---|---:|---:|---:|---:|---:|
| All remaining images | 244 | 2.45 | 1.80 | 1.64 | 22 → 43 |
| Close neighbors | 204 | 2.34 | 1.77 | 1.61 | 17 → 34 |

The calibrated result beat the median on one recording, tied on one and trailed slightly on the third (1.96 vs 1.95). Counts are estimates. This option changes neither the image model nor the box mode.

### Whole-frame counting (0.5.4)

**Плотная укладка** selects an experimental whole-frame estimate for crowded parcel conveyors. The counter updates during playback. It returns a single number from 0 to 24 and does not produce individual boxes or identities. Turn it off for sparse loads and empty belts. The default box mode is unchanged. Review records use source, time and mode as their key. CSV includes both modes, with blank light columns for dense rows. The summary reflects only the selected mode.

The model pools texture statistics on a 304 × 304 image and fits a ridge regression to counts from 1,638 training images. The 267 validation images were used for development. The train-only fit had validation MAE 4.16. We also evaluated a train + validation refit, which scored 3.30 MAE on the test split. We kept the train-only fit after comparing both results, so the 292 test images are a development benchmark. No test images or labels were used to fit weights. This is not a blind deployment estimate.

| Package-Seg subset | Frames | Box MAE | Dense MAE | Dense exact | Within one |
|---|---:|---:|---:|---:|---:|
| All | 292 | 7.69 | 2.46 | 27 | 112 |
| Close neighbors | 245 | 8.31 | 2.36 | 21 | 91 |
| At least eight | 180 | 9.42 | 2.43 | 13 | 55 |
| Two or three | 14 | 2.79 | 4.07 | 0 | 8 |

Close neighbors means at least half the annotated rectangles have another rectangle within 3 pixels at 304 × 304. Rectangles can overlap even when parcels do not touch. These subsets overlap. The original box code is identical in 0.5.1 and 0.5.3. Constant four (the development median) scores 4.28 MAE overall. A hindsight constant eight (the test median) scores 2.33, beating this model. Counts remain unreliable for inventory. This test does not measure box quality.

Derived weights use the [factorypackage 2024 dataset](https://universe.roboflow.com/factorypackage/factory_package), with revised annotations and recording splits by [Ultralytics](https://docs.ultralytics.com/datasets/segment/package-seg/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Each annotation was reduced to one unit of the image total. No media is included in the repository.

Reproduction with Python, NumPy, FFmpeg and Node (run outside the source tree for data storage):

```sh
D=/tmp/parcel-dense
for split in train val; do
  python3 tests/belts/dense-data.py /path/to/package-seg.zip "$D" "$split"
  node tests/belts/dense-features.cjs "$D" "$split"
done
python3 tests/belts/dense-train.py "$D"  # prints the parcelWeights declaration
python3 tests/belts/package-seg.py /path/to/package-seg.zip "$D"
node tests/belts/package-seg.cjs "$D" warehouse/parcels.js "$D/base.json"
node tests/belts/dense-test.cjs "$D" "$D/base.json" "$D/dense.json"
```

### Standard mode and lighting comparison (0.5.3)

Pausing a video also shows an experimental lighting-adjusted parcel total. It does not replace the live count or visible boxes. The two estimates can disagree on dark belts, glare and crowded scenes. CSV columns light_count and light_difference record the second estimate and its signed error.

Run `node tests/belts/light-count.cjs /tmp/frames` after frames.py or `node tests/belts/light-count.cjs /tmp/parcel-test package-seg` after package-seg.py. Each error field is the sum of absolute count errors. Divide by frames for the mean. Groups use manual counts of zero, 1–3 and 4 or more.

Across 72 annotated frames from nine videos (two sampling offsets, including 33 empty frames), mean absolute count error changed as follows. The same frames were used to explore the adjustment. These synthetic RGB multipliers do not represent independent cameras.

| Brightness | Original | Adjusted | Exact counts before and after |
|---|---:|---:|---:|
| 70% | 1.35 | 0.42 | 31 → 48 |
| Original | 0.40 | 0.40 | 48 → 48 |
| 130% | 1.21 | 0.58 | 27 → 41 |

Some empty scenes worsened. In the darker review subset, empty frames with a false count increased from one to three out of 17. On Package-Seg, mean absolute count error changed from 7.69 to 7.59, with zero exact counts in either run. Do not rely on this estimate for crowded scenes.

Pause a video, enter the visible parcel count (including zero) and choose **Сверить**. Repeating the same mode, source and millisecond updates one record. The summary combines reviewed samples from all videos until reload. **Скачать CSV** saves the source ID, timestamp in milliseconds, automatic and manual counts and their signed difference (automatic minus manual). Each local file selection starts a new numbered source without exposing its filename. Export before closing the panel. This measures count error only and leaves the detector unchanged.

Open **Parcel counter** in warehouse.html and load a local video. The sample selector in Parcel-Demo.html only switches clips. One offline model processes the entire image without a camera name, per-view coordinates or a preselected direction. Labels indicate the left, middle or right of the image. They do not establish progress through a sorting machine. The counter reports visible parcels in a single frame, independently of aisle forecasts.

The model scores packaging appearance and contrast with surrounding belt material. It groups adjacent positive samples into boxes. Small, touching, reflective and partly hidden packages remain difficult. The contrast example has one 50 × 24 rectangle on a gray background at 90/255. Levels 0, 15 and 32 produced one box, while 56 and 90 produced none. This is a synthetic illustration, not a threshold guaranteed on real dark mailers.

### Reproduce the demo and checks

Use SLAM.webm, SICK.webm and Fanuc.webm from the sources above. Add the 480p Wikimedia versions of [SLAM-2](https://commons.wikimedia.org/wiki/File:SLAM_machine_in_BRS2_Amazon_fulfilment_centre_in_Swindon_02.webm) and [Fanuc-2](https://commons.wikimedia.org/wiki/File:Fanuc_robot_sorting_in_BRS2_Amazon_fulfilment_centre_in_Swindon_02.webm) under samples/Extra with those short names and .webm extensions. Both are by Marc Auledas Noguera under CC BY 4.0. Other test sources are listed in tests/belts/SOURCES.txt. Browser tests use local MP4 copies of the two OGV clips. FFmpeg checks use the originals.

```sh
ffmpeg -i samples/Fanuc.webm -vf scale=960:540 -c:v libx264 -preset veryfast -crf 20 -an -movflags +faststart samples/Fanuc.mp4
for n in Heathrow Krispy_Kreme; do
  ffmpeg -i samples/Extra/$n.ogv -vf scale=720:-2,setsar=1 -c:v libx264 -crf 21 -preset veryfast -an -movflags faststart samples/Extra/$n.mp4
done
python3 parcel_demo.py samples samples/Fanuc.mp4
node tests/parcels-browser.cjs samples
python3 tests/belts/frames.py samples /tmp/belt-frames
node tests/check-belts.cjs /tmp/belt-frames
node tests/belts/scan.cjs samples/Extra
```

The check uses four separate frames per clip at approximately 18%, 43%, 68% and 93%. Manual counts matched 11 of 20 parcel frames, with a mean absolute error of 0.55 parcels. Fourteen of 16 negative controls had no boxes. The two distant loading dock views have no reliable manual counts. The one-frame-per-second sweep processed 285 samples across the eight additional clips. False positives occurred in 9/57 Heathrow, 0/16 Ramgoolam, 28/93 Krispy Kreme and 1/8 animated conveyor samples. Counts alone do not measure box alignment.

Training and review use different frames from the same clips. These numbers do not estimate accuracy on unseen cameras. For reproducibility, tests/belts/labels.json stores raster dimensions, a vertical crop offset and per-frame training rectangles in that crop. These annotations are never loaded during playback. To regenerate the embedded model, run `node tests/belts/train.cjs /tmp/belt-frames` followed by `python3 package.py`. The checked-in model is ready to use.

### Additional packaging checks in 0.5.1

The existing weights are supplemented by checks for white cartons with pale blue printed sleeves and broad kraft surfaces. A separate retraining experiment added 96 synthetic packaging scenes with different shades, tape, seams and labels. It reduced exact count matches on the previous parcel frames from 11/20 to 8/20, so the demo retains the original weights. Reproduce the experiment with `node tests/belts/train.cjs /tmp/belt-frames /tmp/experimental.cjs`. No external review footage is used for fitting.

Run `node tests/belts/external.cjs samples/Independent` with these local files.

- top.mp4 and held.mp4 correspond to file-000.mp4 and file-003.mp4 in [puheliang's parcel sorting dataset](https://huggingface.co/datasets/puheliang/dual_arm_collaborative_express_parcel_sorting_20260525_all_merged/tree/f60bfb6f888988a319c54c65a9adf1b19ef2bfb1/videos/observation.images.top/chunk-000).
- cartons.mp4 is the original [carton conveyor clip](https://github.com/daniyar-s/Conveyor_Belt_Cardboard). No review media is committed.
- Optional preview.mp4 is a muted 25-second excerpt of held.mp4 in the same folder. The offline demo builder includes it when present.

The final eight samples start 210 seconds into held.mp4, separate from the development frames but from the same setup. One-to-one matching at IoU ≥ 0.5 found 17 matches among 22 predictions for 34 manually marked items, compared with zero predictions in 0.5.0. Two of eight frames had an exact count. On the carton development clip only 3 of 14 cartons matched. On the original 174 negative samples, frames with false positives increased from 31 to 38. These results are exploratory.

### Package-Seg development replay

Use the 147 `_wugu20230215_` validation frames for development. The other 120 validation frames (`_count_wugu_`) were used for training. The 292 test images remain a separate regression set. The decoders check the archive groups and frame order. Always use separate output directories. With the parcel model dependencies and DINO backbone installed, run

```sh
D=/tmp/parcel-development
python3 tests/belts/package-seg.py /path/to/package-seg.zip "$D" --development
python3 tests/belts/mask-data.py /path/to/package-seg.zip "$D" --development
python3 tests/belts/parcel_model/audit_dual.py "$D" "$D/boxes.json" --backbone /path/to/dino.safetensors
node tests/belts/mask-audit.cjs "$D" "$D/boxes.json" "$D/masks.json" --cached --development
python3 -B -m unittest discover -s tests/belts -p test_parcel_split.py
```

The development baseline matched 488 boxes and 471 instance masks from 538 predictions against 1,538 annotations at IoU ≥ 0.50. There were 67 unmatched masks. Replaying the saved boxes reproduced the mask report byte for byte for both splits. This checks decoding, ordering and mask generation. It does not establish generalization to new cameras.

### Package-Seg evaluation

Use the [Ultralytics Package-Seg archive](https://docs.ultralytics.com/datasets/segment/package-seg/) with Python 3, FFmpeg and Node. Keep the archive, decoded images and reports outside the repository.

```sh
python3 tests/belts/package-seg.py /path/to/package-seg.zip /tmp/parcel-test
node tests/belts/package-seg.cjs /tmp/parcel-test warehouse/parcels.js /tmp/parcel-report.json
```

The test converts the 292 square test images to 304 × 304 RGB and takes the bounding rectangle of each annotated polygon. It greedily pairs predictions with annotations by descending IoU, using each box at most once at IoU ≥ 0.5. The optional JSON report contains the counts for each image. Exact counts alone do not guarantee correct box placement.

Version 0.5.1 matched 23 of 2,389 annotations with 143 predicted boxes (16.1% precision, 0.96% recall). All 292 images were undercounted, including 198 with no predictions. The demo is unreliable on these scenes. This aggregate test does not establish performance on black parcels on gray belts. Two experimental filters for sparse fragments reduced matches to 5 and 4 and were discarded. Treat this split as a regression benchmark for future changes.

### Public JavaScript package verification

Install the API tarball into a separate Node project. Run `node tests/belts/public-api-audit.cjs CONSUMER DATASET report.json` against a decoded 304 × 304 RGB set with names.json and polygons.json. It checks every box and instance-mask pixel against the Studio implementation and scores predictions against the annotations. On package version 0.1.0, all 792 tested frames agreed. Package-Seg produced 406/2,389 matches and 78 unmatched predictions. Parcel2D Real produced 272/408 and 16. The original 174 parcel-negative samples were clear, while 18 of 22 samples of conveyor equipment produced a false box. On Package-Seg the API averaged 29.3 frames/s, excluding decode, rendering and reference checks.

To compare the browser ESM entry against the installed Node package, run `node tests/belts/public-api-browser.cjs CONSUMER DATASET` with Playwright available. CHROME_BIN optionally selects an installed Chromium executable. Across six sorting frames the 12 predicted boxes and all mask rasters agreed in Chrome and Node.
